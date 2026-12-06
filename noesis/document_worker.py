"""One request per child. Never open document-provided links or execute embedded code."""
import base64
from io import BytesIO
import json
import os
import sys
from zipfile import ZipFile


def parse(data):
    suffix = data["suffix"]
    raw = base64.b64decode(data["content"], validate=True)
    pages = []
    total = 0

    def add(label, text, original=None):
        nonlocal total
        text = text.strip()
        if text:
            total += len(text)
            if len(pages) >= 2000:
                raise ValueError("Document exceeds 2,000 sections.")
            if total > 300000:
                raise ValueError("Document exceeds 300,000 extracted characters.")
            pages.append({"label": label, "text": text, **({"original":original} if original and original != text else {})})

    if suffix == ".pdf":
        from docling_parse.pdf_parser import ContentConfig, ContentLevel, DoclingPdfParser
        if not raw.startswith(b"%PDF-"):
            raise ValueError("The selected file has no PDF signature.")
        doc = DoclingPdfParser(loglevel="fatal").load(BytesIO(raw), lazy=True,
            content_config=ContentConfig(char_cells_content_level=ContentLevel.SKIP,
                word_cells_content_level=ContentLevel.SKIP, shapes_content_level=ContentLevel.SKIP,
                bitmaps_content_level=ContentLevel.SKIP,
                line_cells_content_level=ContentLevel.COMPUTE_AND_MATERIALIZE))
        extracted = {}
        missing = []
        try:
            if doc.number_of_pages() > 100:
                raise ValueError("PDFs are limited to 100 pages.")
            for number, page in doc.iterate_pages():
                text = "\n".join(cell.text for cell in page.textline_cells).strip()
                if text:
                    from .layout import transcript
                    extracted[number] = (f"page {number}", transcript(page.textline_cells) or text, text)
                else:
                    missing.append(number)
        finally:
            doc.unload()
        if missing:
            if len(missing) > 20:
                raise ValueError("Split scans into files with at most 20 pages that need OCR.")
            from .ocr import recover_pages
            for number, text in recover_pages(raw, missing):
                extracted[number] = (f"page {number} (OCR)", text)
        for number in sorted(extracted):
            add(*extracted[number])
    elif suffix == ".docx":
        from docx import Document
        with ZipFile(BytesIO(raw)) as archive:
            if len(archive.infolist()) > 1500 or sum(i.file_size for i in archive.infolist()) > 32*1024**2:
                raise ValueError("Expanded Word document exceeds import limits.")
        from docx.table import Table
        from docx.text.paragraph import Paragraph
        for n, block in enumerate(Document(BytesIO(raw)).iter_inner_content(), 1):
            if isinstance(block, Paragraph):
                add(f"paragraph {n}", block.text)
            elif isinstance(block, Table):
                add(f"table {n}", "\n".join(" | ".join(c.text for c in r.cells) for r in block.rows))
    else:
        add("text", raw.decode("utf-8-sig"))
    if not pages:
        raise ValueError("No readable text found. Check the scan quality or file encoding.")
    return pages


if __name__ == "__main__":
    try:
        if os.name == "nt" and sys.argv[1] == "parse":
            import win32api
            import win32job
            job = win32job.CreateJobObject(None, "")
            info = win32job.QueryInformationJobObject(job, win32job.JobObjectExtendedLimitInformation)
            info["BasicLimitInformation"]["LimitFlags"] |= win32job.JOB_OBJECT_LIMIT_PROCESS_MEMORY
            info["ProcessMemoryLimit"] = 1024 ** 3
            win32job.SetInformationJobObject(job, win32job.JobObjectExtendedLimitInformation, info)
            win32job.AssignProcessToJobObject(job, win32api.GetCurrentProcess())
        request = json.load(sys.stdin)
        if sys.argv[1] == "parse":
            result = parse(request)
        elif sys.argv[1] == "rerank":
            from pathlib import Path
            from sentence_transformers import CrossEncoder
            path = Path(request["path"]).resolve(strict=True)
            encoder = CrossEncoder(str(path),device="cpu",local_files_only=True,trust_remote_code=False,
                                   model_kwargs={"use_safetensors":True})
            scores = encoder.predict([(request["question"],item) for item in request["items"]],batch_size=8)
            result = sorted(range(len(scores)),key=lambda i:float(scores[i]),reverse=True)
        else:
            from .semantic import search
            result = search(request)
        print(json.dumps({"result": result}))
    except ValueError as exc:
        print(json.dumps({"error": str(exc)[:240]}))
    except Exception as exc:
        print(json.dumps({"error": f"Document processing failed ({type(exc).__name__})."}))

