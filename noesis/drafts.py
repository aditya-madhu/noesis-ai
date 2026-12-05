import json
from contextlib import closing
from html import escape
from io import BytesIO
import re

from docx import Document
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field
from typing import Literal

from .exports import sections
from .render import render_pdf


class Span(BaseModel):
    text: str = Field(max_length=30000, pattern=r"^[^\x00-\x08\x0b\x0c\x0e-\x1f]*$")
    bold: bool = False
    italic: bool = False


class Block(BaseModel):
    level: Literal[0, 1, 2, 3] = 0
    spans: list[Span] = Field(max_length=250)


class Draft(BaseModel):
    version: int = Field(ge=0)
    blocks: list[Block] = Field(min_length=1, max_length=300)


router = APIRouter(prefix="/api/runs/{key}/draft")


def read(store, key):
    run = store.get(key)
    if not run:
        raise HTTPException(404, "Research run not found")
    if run["status"] != "complete":
        raise HTTPException(409, "Complete the inquiry before editing")
    with closing(store.connect()) as db:
        row = db.execute("SELECT version,blocks FROM drafts WHERE run_id=?", (key,)).fetchone()
    if row:
        return Draft(version=row["version"], blocks=json.loads(row["blocks"]))
    levels = {"title":1, "section":2, "heading":3}
    return Draft(version=0, blocks=[Block(level=levels.get(kind, 0), spans=[Span(text=text)])
                                    for kind, text in sections(run)])


@router.get("")
def get(key: str, request: Request):
    return read(request.state.store, key)


@router.post("")
def save(key: str, draft: Draft, request: Request):
    store = request.state.store
    read(store, key)
    blocks = json.dumps([b.model_dump() for b in draft.blocks])
    with closing(store.connect()) as db, db:
        db.execute("BEGIN IMMEDIATE")
        if draft.version == 0:
            cursor = db.execute("INSERT OR IGNORE INTO drafts VALUES (?,1,?)", (key, blocks))
        else:
            db.execute("""INSERT OR IGNORE INTO draft_history
                          SELECT run_id,version,blocks FROM drafts WHERE run_id=? AND version=?""",
                       (key, draft.version))
            cursor = db.execute("UPDATE drafts SET blocks=?,version=version+1 WHERE run_id=? AND version=?",
                                (blocks, key, draft.version))
        if cursor.rowcount != 1:
            raise HTTPException(409, "Another editor saved a newer draft. Reopen it before saving.")
    return {"version": draft.version + 1}


@router.get("/history")
def history(key: str, request: Request):
    store = request.state.store
    read(store, key)
    with closing(store.connect()) as db:
        return [row["version"] for row in db.execute(
            "SELECT version FROM draft_history WHERE run_id=? ORDER BY version DESC LIMIT 50", (key,))]


@router.get("/history/{version}")
def previous_version(key: str, version: int, request: Request):
    store = request.state.store
    read(store, key)
    with closing(store.connect()) as db:
        row = db.execute("SELECT blocks FROM draft_history WHERE run_id=? AND version=?",
                         (key, version)).fetchone()
    if row is None:
        raise HTTPException(404, "Draft revision not found")
    return Draft(version=version, blocks=json.loads(row["blocks"]))


@router.get("/{fmt}")
async def export(key: str, fmt: Literal["html","docx","md","pdf"], request: Request):
    draft = read(request.state.store, key)
    html = ['<!doctype html><html lang="en"><meta charset="utf-8"><title>NOESIS report</title><main>']
    md = []
    doc = Document()
    for b in draft.blocks:
        tag = f"h{b.level}" if b.level else "p"
        paragraph = doc.add_heading(level=b.level) if b.level else doc.add_paragraph()
        html.append(f"<{tag}>")
        line = "#" * b.level + " " if b.level else ""
        for s in b.spans:
            run = paragraph.add_run(s.text)
            run.bold, run.italic = s.bold, s.italic
            content = escape(s.text)
            markup = re.sub(r"([^\w\s])", r"\\\1", s.text)
            for flag, mark, delim in ((s.bold,"strong","**"),(s.italic,"em","*")):
                if flag:
                    content = f"<{mark}>{content}</{mark}>"
                    markup = delim + markup + delim
            html.append(content)
            line += markup
        html.append(f"</{tag}>")
        md.append(line)
    html.append("</main></html>")
    if fmt == "pdf":
        if request.app.state.print_slot.locked():
            raise HTTPException(429, "Another PDF is being exported")
        async with request.app.state.print_slot:
            try:
                data, mime = await render_pdf("".join(html)), "application/pdf"
            except Exception as exc:
                raise HTTPException(503, "The local browser PDF renderer is unavailable.") from exc
    elif fmt == "docx":
        stream = BytesIO()
        doc.save(stream)
        data = stream.getvalue()
        mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    else:
        data, mime = ("".join(html), "text/html") if fmt == "html" else ("\n\n".join(md), "text/markdown")
    return Response(data, media_type=mime, headers={"Content-Disposition":
        f'attachment; filename="noesis-draft-{key[:8]}.{fmt}"'})

