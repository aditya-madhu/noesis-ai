"""Private document storage and bounded parser execution."""
import asyncio
import base64
import hashlib
import json
import os
from pathlib import Path
import sys
from contextlib import closing

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field


class Upload(BaseModel):
    name: str = Field(min_length=1, max_length=180)
    content: str = Field(min_length=1, max_length=11_184_812)


def model_path():
    return Path(os.environ.get("NOESIS_EMBEDDINGS", Path.home() / ".noesis-models" / "all-MiniLM-L6-v2"))


async def worker(action, data, timeout):
    environment = dict(os.environ, HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
                       HF_HUB_DISABLE_TELEMETRY="1", TOKENIZERS_PARALLELISM="false", OMP_NUM_THREADS="2",
                       PYTHONIOENCODING="utf-8")
    process = await asyncio.create_subprocess_exec(sys.executable, "-m", "noesis.document_worker", action,
        stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
        env=environment, cwd=Path(__file__).resolve().parents[1])
    try:
        output, _ = await asyncio.wait_for(process.communicate(json.dumps(data).encode()), timeout)
    except TimeoutError as exc:
        raise ValueError("Document processing exceeded its time limit.") from exc
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()
    if process.returncode:
        raise ValueError("Document worker stopped before finishing.")
    response = json.loads(output)
    if "error" in response:
        raise ValueError(response["error"])
    return response["result"]


def library_router():
    router = APIRouter(prefix="/api/library")
    import_slot = asyncio.Semaphore(1)

    @router.get("")
    def inventory(request: Request):
        with closing(request.app.state.store.connect()) as db:
            rows = db.execute("SELECT id,name,page_count FROM documents ORDER BY name,id").fetchall()
        return {"documents": [dict(row) for row in rows], "semantic": (model_path()/".revision").is_file()}

    @router.post("")
    async def add(upload: Upload, request: Request):
        name = Path(upload.name.replace("\\", "/")).name.strip()
        suffix = Path(name).suffix.lower()
        if suffix not in {".pdf", ".docx", ".md", ".txt"}:
            raise HTTPException(422, "Choose PDF, DOCX, Markdown or plain text.")
        try:
            raw = base64.b64decode(upload.content, validate=True)
        except ValueError:
            raise HTTPException(422, "Invalid file encoding.")
        if len(raw) > 8 * 1024**2:
            raise HTTPException(413, "Choose a file no larger than 8 MiB.")
        key = hashlib.sha256(suffix.encode() + b"\x00" + raw).hexdigest()
        store = request.app.state.store
        with closing(store.connect()) as db:
            existing = db.execute("SELECT id,name,page_count FROM documents WHERE id=?", (key,)).fetchone()
            if existing:
                return dict(existing)
        if import_slot.locked():
            raise HTTPException(429, "Another document is being imported.")
        async with import_slot:
            try:
                pages = await worker("parse", {"suffix": suffix, "content": upload.content}, 75)
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from exc
            with closing(store.connect()) as db, db:
                db.execute("INSERT OR IGNORE INTO documents VALUES(?,?,?,?)",
                           (key, name, len(pages), json.dumps(pages)))
        return {"id": key, "name": name, "page_count": len(pages)}

    return router


def selected_documents(store, ids):
    docs = []
    with closing(store.connect()) as db:
        for key in dict.fromkeys(ids):
            row = db.execute("SELECT name,pages FROM documents WHERE id=?", (key,)).fetchone()
            if row is None:
                raise ValueError("A selected document is unavailable.")
            docs.append({"id": key, "name": row["name"], "pages": json.loads(row["pages"])})
    return docs


def chunks(doc):
    for page in doc["pages"]:
        text = page["text"]
        start = 0
        while start < len(text):
            end = min(start + 750, len(text))
            if end < len(text):
                space = text.rfind(" ", start + 350, end)
                if space >= 0:
                    end = space
            excerpt = text[start:end].strip()
            if excerpt:
                yield {"text": excerpt, "title": doc["name"] + " · " + page["label"], "url": ""}
            start = end

