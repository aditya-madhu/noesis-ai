import asyncio
import csv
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

from . import library
from .drafts import router as draft_router
from .exports import report_docx, report_html
from .engine import workflow
from .providers import fetch
from .store import Store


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


async def local_models():
    data = json.loads(await fetch("http://127.0.0.1:11434/api/tags"))
    return [m["name"] for m in data.get("models", []) if m.get("size", 0) > 10_000_000
            and "cloud" not in m.get("name", "").lower() and not m.get("remote_model")]


def markdown(run):
    r = run["result"]
    def safe(text):
        # Escape Markdown punctuation and collapse newlines in untrusted source fields.
        return re.sub(r"([^\w\s])", r"\\\1", " ".join(text.split()))

    lines = ["# " + safe(run["question"]), "", "## Findings"]
    lines.extend(f"- {safe(c['claim'])} [S{c['id']}]" for c in r.get("claims", []))
    lines.extend(["", "## Evidence"])
    for e in r.get("evidence", []):
        lines.extend([f"### [S{e['id']}] {safe(e['title'])}", "", "> " + safe(e["quote"]), safe(e["url"]), ""])
    lines.extend(["## Limitations", *r.get("gaps", [])])
    return "\n".join(lines)


def create_app(folder=None):
    jobs = {}

    @asynccontextmanager
    async def lifespan(app):
        app.state.store = Store(folder)
        yield
        active = list(jobs.values())
        for task in active:
            task.cancel()
        await asyncio.gather(*active, return_exceptions=True)

    app = FastAPI(title="NOESIS", lifespan=lifespan, docs_url=None, redoc_url=None)
    app.include_router(draft_router)
    app.include_router(library.library_router())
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

    @app.get("/api/models")
    async def models():
        try:
            return {"available": True, "models": await local_models()}
        except Exception:
            return {"available": False, "models": []}

    @app.get("/api/runs")
    async def history():
        return app.state.store.list()

    @app.get("/api/runs/{key}")
    async def detail(key: str):
        record = app.state.store.get(key)
        if record is None:
            raise HTTPException(404, "Research run not found")
        return record

    @app.get("/api/runs/{key}/markdown")
    async def export(key: str):
        record = await detail(key)
        if record["status"] != "complete":
            raise HTTPException(409, "Research is unfinished")
        return PlainTextResponse(markdown(record), headers={"Content-Disposition":
            f'attachment; filename="noesis-{key[:8]}.md"'})

    @app.get("/api/runs/{key}/export/{fmt}")
    async def rich_export(key: str, fmt: Literal["html", "docx"]):
        record = await detail(key)
        if record["status"] != "complete":
            raise HTTPException(409, "Research is unfinished")
        if fmt == "html":
            data, mime = report_html(record), "text/html"
        else:
            data = await asyncio.to_thread(report_docx, record)
            mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        return Response(data, media_type=mime, headers={"Content-Disposition":
            f'attachment; filename="noesis-{key[:8]}.{fmt}"'})

    async def run(key, inquiry, parent):
        store = app.state.store
        try:
            async with asyncio.timeout((540 if inquiry.model else 160) + (240 if inquiry.semantic else 0)):
                if inquiry.model:
                    if inquiry.model not in await local_models():
                        raise ValueError("Selected local model is unavailable")
                    metadata = json.loads(await fetch("http://127.0.0.1:11434/api/show",
                                                      payload={"model": inquiry.model}))
                    if metadata.get("remote_model") or metadata.get("remote_host") or not metadata.get("model_info"):
                        raise ValueError("Local model weights could not be verified")
                with tracing_context(enabled=False):
                    graph = workflow(lambda event: store.event(key, event))
                    initial = inquiry.model_dump()
                    if inquiry.documents:
                        docs = library.selected_documents(store, inquiry.documents)
                        if inquiry.semantic:
                            store.event(key, "Searching selected documents with local MiniLM and Qdrant")
                            async with index_slot:
                                initial["semantic_hits"] = await library.worker("search", {
                                    "model": str(library.model_path()), "index": str(store.path.parent / "vectors"),
                                    "question": inquiry.question, "documents": docs}, 240)
                        else:
                            for doc in docs:
                                initial["sources"].extend(library.chunks(doc))
                    if parent:
                        initial["context"] = parent["question"]
                        initial["sources"] = [dict(title=e["title"], text=e["quote"], url=e["url"])
                                              for e in parent["result"]["evidence"]]
                        store.event(key, "Opened cited passages from the parent inquiry")
                    state = await graph.ainvoke(initial, {"recursion_limit": 10})
                result = {k: state[k] for k in ("claims", "evidence", "gaps", "papers", "plan")}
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
    async def start(inquiry: Inquiry):
        if len(jobs) >= 3:
            raise HTTPException(429, "Three runs are already active")
        parent = await detail(inquiry.parent_id) if inquiry.parent_id else None
        if parent and (parent["status"] != "complete" or not parent["result"].get("evidence")):
            raise HTTPException(409, "Follow-up requires a completed brief with evidence")
        key = app.state.store.create(inquiry.question, inquiry.mode)
        jobs[key] = asyncio.create_task(run(key, inquiry, parent))
        jobs[key].add_done_callback(lambda _: jobs.pop(key, None))
        return {"id": key}

    @app.post("/api/runs/{key}/cancel")
    async def cancel(key: str):
        await detail(key)
        if key in jobs:
            app.state.store.finish(key, "cancelled", {})
            jobs[key].cancel()
        return await detail(key)

    dist = Path(__file__).resolve().parents[1] / "dist"
    if dist.is_dir():
        app.mount("/", StaticFiles(directory=dist, html=True), name="workspace")
    return app


app = create_app()

