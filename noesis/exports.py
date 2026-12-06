from html import escape
from io import BytesIO
import re

from docx import Document


def sections(record):
    yield "title", record["question"]
    result = record["result"]
    if result["claims"]:
        yield "section", "Findings"
        for claim in result["claims"]:
            refs = dict.fromkeys(r["id"] for r in [claim,*claim.get("also",[])])
            yield "text", claim["claim"] + " " + " ".join(f"[S{key}]" for key in refs)
    yield "section", "Evidence"
    for item in result["evidence"]:
        yield "heading", f"[S{item['id']}] {item['title']}"
        yield "quote", item["quote"]
        if item["url"]:
            yield "text", item["url"]
    if result.get("papers"):
        yield "section", "Academic comparison"
        for paper in result["papers"]:
            yield "heading", f"[S{paper['id']}] {paper['title']}"
            for field in ("method", "finding", "limitation"):
                section = paper.get(field + "_section") or "Abstract"
                yield "text", f"{field.title()} ({section}) — {paper[field]}" if paper[field] else f"{field.title()} — No matching passage"
            if paper.get("full_text_url"):
                yield "text", paper["full_text_url"]
    if result["gaps"]:
        yield "section", "Limitations"
        for gap in result["gaps"]:
            yield "text", gap


def report_html(record):
    tags = {"title":"h1", "section":"h2", "heading":"h3", "quote":"blockquote", "text":"p"}
    body = [f"<{tags[kind]}>{escape(text)}</{tags[kind]}>" for kind, text in sections(record)]
    return ('<!doctype html><html lang="en"><meta charset="utf-8"><title>NOESIS evidence brief</title>'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<style>body{max-width:48rem;margin:4rem auto;padding:0 1.5rem;font:1.1rem/1.65 Georgia,serif;'
            'overflow-wrap:anywhere}blockquote{border-left:3px solid #477864;padding-left:1rem}</style>'
            '<main>' + "".join(body) + '</main></html>')


def report_docx(record):
    doc = Document()
    levels = {"title":0, "section":1, "heading":2}
    for kind, text in sections(record):
        clean = re.sub(r"[^\x09\x0a\x0d\x20-\ud7ff\ue000-\ufffd\U00010000-\U0010ffff]", "", text)
        if kind in levels:
            doc.add_heading(clean, level=levels[kind])
        else:
            doc.add_paragraph(clean, style="Quote" if kind == "quote" else "Normal")
    data = BytesIO()
    doc.save(data)
    return data.getvalue()

