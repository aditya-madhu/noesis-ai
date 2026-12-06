import asyncio
import csv
import os
import sqlite3
from contextlib import closing
from uuid import uuid4
import json
import re
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from langsmith import tracing_context
from pydantic import BaseModel, ConfigDict, Field, model_validator
from starlette.middleware.trustedhost import TrustedHostMiddleware

from . import library, diagnostics
from .models import installed_metadata, local_models, model_router
from .drafts import router as draft_router
from .render import render_pdf
from .exports import report_docx, report_html, sections
from .engine import workflow
from .providers import configure_context
from .store import Store


class WorkspaceName(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    name: str = Field(min_length=1, max_length=80)


class CsvInput(BaseModel):
    text: str = Field(min_length=1, max_length=250000)


class Passage(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    title: str = Field(min_length=1, max_length=300)
    text: str = Field(min_length=1, max_length=30000)


class Inquiry(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    parent_id: str = Field(default="", pattern=r"^(?:[a-f0-9]{32})?$")
    question: str = Field(min_length=3, max_length=600)
    mode: Literal["local", "academic", "web"] = "local"
    documents: list[str] = Field(default_factory=list, max_length=6)
    style: Literal["Quick Answer","Detailed Explanation","Document Chat","Deep Research","Academic Research","Extractive Evidence"] = "Quick Answer"
    semantic: bool = False
    sources: list[Passage] = Field(default_factory=list, max_length=10)
    model: str = Field(default="", max_length=120, pattern=r"^[a-zA-Z0-9_./:-]*$")

    @model_validator(mode="after")
    def check_sources(self):
        if self.documents and (self.mode != "local" or self.parent_id):
            raise ValueError("Library documents can only be used for local inquiries.")
        if self.semantic and not self.documents:
            raise ValueError("Select library documents for semantic search.")
        if any(not re.fullmatch(r"[0-9a-f]{64}", key) for key in self.documents):
            raise ValueError("Invalid document identifier.")
        if self.parent_id and (self.mode != "local" or self.sources):
            raise ValueError("Follow-ups use only the parent run's evidence.")
        if self.mode == "local" and not self.sources and not self.parent_id and not self.documents:
            raise ValueError("Attach a document or paste source text.")
        return self


def markdown(run):
    prefixes = {"title": "# ", "section": "## ", "heading": "### ", "quote": "> ", "text": ""}
    lines = []
    for kind, value in sections(run):
        escaped = re.sub(r"([\\*_`<>#!|])", r"\\\1", " ".join(value.split()))
        escaped = escaped.replace("](", r"]\(").replace("][", r"]\[")
        lines.append(prefixes[kind] + escaped)
    return "\n\n".join(lines)


def create_app(folder=None):
    jobs = {}
    workspace_stores = {}

    @asynccontextmanager
    async def lifespan(app):
        app.state.store = Store(folder)
        app.state.print_slot = asyncio.Semaphore(1)
        yield
        active = list(jobs.values())
        for task in active:
            task.cancel()
        await asyncio.gather(*active, return_exceptions=True)

    app = FastAPI(title="NOESIS", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.include_router(draft_router)
    app.include_router(library.library_router())
    app.include_router(model_router())
    index_slot = asyncio.Semaphore(1)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])

    @app.middleware("http")
    async def boundary(req: Request, call_next):
        origin = req.headers.get("origin")
        if origin and origin != str(req.base_url).rstrip("/") and origin not in {
                "http://localhost:5173", "http://127.0.0.1:5173"}:
            return JSONResponse({"detail": "Cross-origin request blocked"}, 403)
        if req.method == "POST":
            length = req.headers.get("content-length", "")
            limit = 11_200_000 if req.url.path == "/api/library" else 1_300_000
            if not length.isascii() or not length.isdigit() or len(length) > 8 or int(length) > limit:
                return JSONResponse({"detail": "Request size exceeds limit or is unknown"}, 413)
            if req.headers.get("content-type", "").split(";")[0] != "application/json":
                return JSONResponse({"detail": "JSON required"}, 415)
        root = app.state.store
        scope = req.query_params.get("workspace")
        if scope:
            if not re.fullmatch(r"[0-9a-f]{32}", scope):
                return JSONResponse({"detail": "Invalid workspace"}, 404)
            if scope not in workspace_stores:
                with closing(root.connect()) as db:
                    if not db.execute("SELECT 1 FROM workspaces WHERE id=?", (scope,)).fetchone():
                        return JSONResponse({"detail": "Unknown workspace"}, 404)
                workspace_stores[scope] = Store(root.path.parent / "workspaces" / scope)
            req.state.store = workspace_stores[scope]
        else:
            req.state.store = root
        response = await call_next(req)
        response.headers.update({"Cache-Control": "no-store", "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff", "Content-Security-Policy":
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"})
        return response

    analysis_slots = asyncio.Semaphore(2)

    @app.post("/api/analyze")
    async def analyze(data: CsvInput):
        from .analysis import analyze_csv
        if analysis_slots.locked():
            raise HTTPException(429, "Two analyses are already active")
        try:
            async with analysis_slots:
                return await asyncio.to_thread(analyze_csv, data.text)
        except (ValueError, csv.Error) as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.get("/api/workspaces")
    def workspaces():
        with closing(app.state.store.connect()) as db:
            return [dict(r) for r in db.execute("SELECT id,name FROM workspaces ORDER BY name")]

    @app.post("/api/workspaces", status_code=201)
    def new_workspace(data: WorkspaceName):
        key = uuid4().hex
        try:
            with closing(app.state.store.connect()) as db, db:
                db.execute("INSERT INTO workspaces VALUES(?,?)", (key,data.name))
        except sqlite3.IntegrityError:
            raise HTTPException(409, "A workspace with that name already exists")
        return {"id":key, "name":data.name}

    @app.get("/api/search-service")
    async def search_service():
        import httpx
        try:
            async with httpx.AsyncClient(trust_env=False, timeout=1.5) as client:
                response = await client.get("http://127.0.0.1:8080/healthz")
                return {"available": response.is_success and response.text.strip() == "OK"}
        except httpx.HTTPError:
            return {"available": False}

    @app.get("/api/models")
    async def models():
        try:
            return {"available": True, "models": await local_models()}
        except Exception:
            return {"available": False, "models": []}

    @app.get("/api/runs")
    async def history(request: Request):
        return request.state.store.list()

    @app.get("/api/runs/{key}")
    async def detail(key: str, request: Request):
        record = request.state.store.get(key)
        if record is None:
            raise HTTPException(404, "Research run not found")
        return record

    @app.get("/api/runs/{key}/markdown")
    async def export(key: str, request: Request):
        record = await detail(key, request)
        if record["status"] != "complete":
            raise HTTPException(409, "Research is unfinished")
        return PlainTextResponse(markdown(record), headers={"Content-Disposition":
            f'attachment; filename="noesis-{key[:8]}.md"'})

    @app.get("/api/runs/{key}/export/{fmt}")
    async def rich_export(key: str, request: Request, fmt: Literal["html", "docx", "pdf"]):
        record = await detail(key, request)
        if record["status"] != "complete":
            raise HTTPException(409, "Research is unfinished")
        if fmt == "pdf":
            if app.state.print_slot.locked():
                raise HTTPException(429, "Another PDF is being exported")
            async with app.state.print_slot:
                try:
                    data, mime = await render_pdf(report_html(record)), "application/pdf"
                except Exception as exc:
                    raise HTTPException(503, "The local browser PDF renderer is unavailable.") from exc
        elif fmt == "html":
            data, mime = report_html(record), "text/html"
        else:
            data = await asyncio.to_thread(report_docx, record)
            mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        return Response(data, media_type=mime, headers={"Content-Disposition":
            f'attachment; filename="noesis-{key[:8]}.{fmt}"'})

    async def run(store, key, inquiry, parent):
        try:
            diagnostics.start(store.path.parent,key)
            async with asyncio.timeout((540 if inquiry.model else 160) + (240 if inquiry.semantic else 0)):
                if inquiry.model:
                    configure_context(await installed_metadata(inquiry.model))
                reviewer = os.getenv("NOESIS_REVIEW_MODEL") or inquiry.model
                if inquiry.model and reviewer != inquiry.model:
                    await installed_metadata(reviewer)
                with tracing_context(enabled=False):
                    graph = workflow(lambda event: store.event(key, event))
                    initial = inquiry.model_dump()
                    initial["reviewer"] = reviewer
                    if inquiry.documents:
                        docs = library.selected_documents(store, inquiry.documents)
                        if inquiry.semantic:
                            store.event(key, "Searching selected documents with local MiniLM and Qdrant")
                            async with index_slot:
                                initial["semantic_hits"] = await library.worker("search", {
                                    "model": str(library.model_path()), "index": str(store.path.parent / "vectors"),
                                    "question": inquiry.question, "documents": docs}, 240)
                        for doc in docs:
                            initial["sources"].extend(library.chunks(doc))
                    if parent:
                        trail = [parent]
                        seen = {parent["id"]}
                        while len(trail) < 4:
                            previous_id = trail[-1]["result"].get("parent_id")
                            if not previous_id or previous_id in seen:
                                break
                            previous = store.get(previous_id)
                            if not previous or previous["status"] != "complete":
                                break
                            seen.add(previous_id)
                            trail.append(previous)
                        initial["context"] = "\n".join(turn["question"] for turn in reversed(trail))
                        passages = {}
                        for turn in trail:
                            for item in turn["result"]["evidence"]:
                                source = item["title"], item["quote"], item["url"]
                                passage = dict(zip(("title", "text", "url"), source))
                                for field in ("document","page","page_index"):
                                    if item.get(field):
                                        passage[field] = item[field]
                                passages.setdefault(source, passage)
                        initial["sources"] = list(passages.values())
                        store.event(key, f"Opened cited passages from {len(trail)} previous inquiries")
                    state = await graph.ainvoke(initial, {"recursion_limit": 10})
                result = {k: state[k] for k in ("claims", "evidence", "gaps", "papers", "plan", "outcome")}
                result["parent_id"] = inquiry.parent_id
                result["model"] = inquiry.model
                store.finish(key, "complete", result)
        except asyncio.CancelledError:
            store.finish(key, "cancelled", {})
            raise
        except Exception as exc:
            reason = str(exc) if type(exc) in (ValueError, RuntimeError) else type(exc).__name__
            store.event(key, "Research stopped: " + reason[:240])
            store.finish(key, "failed", {})

    @app.post("/api/runs", status_code=202)
    async def start(inquiry: Inquiry, request: Request):
        if len(jobs) >= 3:
            raise HTTPException(429, "Three runs are already active")
        parent = await detail(inquiry.parent_id, request) if inquiry.parent_id else None
        if parent and (parent["status"] != "complete" or not parent["result"].get("evidence")):
            raise HTTPException(409, "Follow-up requires a completed brief with evidence")
        key = request.state.store.create(inquiry.question, inquiry.mode)
        jobs[key] = asyncio.create_task(run(request.state.store, key, inquiry, parent))
        jobs[key].add_done_callback(lambda _: jobs.pop(key, None))
        return {"id": key}

    @app.post("/api/runs/{key}/cancel")
    async def cancel(key: str, request: Request):
        await detail(key, request)
        if key in jobs:
            request.state.store.finish(key, "cancelled", {})
            jobs[key].cancel()
        return await detail(key, request)

    dist = Path(__file__).resolve().parents[1] / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="workspace")
    return app


app = create_app()

