import base64
from io import BytesIO
import tempfile
import json
import sqlite3
from pathlib import Path
from contextlib import closing
import time
import unittest

from docx import Document
from fastapi.testclient import TestClient

from noesis.api import create_app
from noesis.document_worker import parse
from noesis.library import chunks


def example_pdf(texts=("Apples grow in orchards.", "The bicycle was stored inside the garage.")):
    # Hand-authored two-page PDF with a valid xref table and independent page streams.
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R 4 0 R] /Count 2 >>",
    ]
    for stream in (6, 7):
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 500 500] /Resources << /Font << /F1 5 0 R >> >> /Contents {stream} 0 R >>".encode())
    objects.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    for text in texts:
        content = f"BT /F1 12 Tf 40 450 Td ({text}) Tj ET".encode()
        objects.append(b"<< /Length %d >>\nstream\n" % len(content) + content + b"\nendstream")
    data = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data.extend(f"{index} 0 obj\n".encode() + obj + b"\nendobj\n")
    start = len(data)
    data.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode())
    for off in offsets[1:]:
        data.extend(f"{off:010} 00000 n \n".encode())
    data.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{start}\n%%EOF".encode())
    return bytes(data)


class DocumentTests(unittest.TestCase):
    def test_legacy_citation_requires_unique_matching_page(self):
        from noesis.store import Store
        with tempfile.TemporaryDirectory() as directory:
            store = Store(directory)
            run = store.create("Where is the bicycle?", "local")
            evidence = {"title":"Notes.pdf · page 1", "id":1, "url":"", "quote":"in the garage"}
            store.finish(run, "complete", {"evidence":[evidence]})
            for doc, content, expected in (("a","in the orchard",None),
                                          ("b","Stored in the garage.","b"),
                                          ("c","Also in the garage.",None)):
                with closing(store.connect()) as db, db:
                    db.execute("INSERT INTO documents VALUES(?,?,?,?)",
                               (doc,"Notes.pdf",1,json.dumps([{"label":"page 1","text":content}])))
                actual = store.get(run)["result"]["evidence"][0]
                self.assertEqual(actual.get("document"), expected)

    def test_pdf_import_and_research(self):
        content = base64.b64encode(example_pdf()).decode()
        with tempfile.TemporaryDirectory() as directory, TestClient(create_app(directory), base_url="http://localhost") as client:
            body = {"name": "Transport.pdf", "content": content}
            imported = client.post("/api/library", json=body)
            self.assertEqual(imported.status_code, 200, imported.text)
            key = imported.json()["id"]
            self.assertEqual(imported.json()["page_count"], 2)
            self.assertEqual(client.post("/api/library", json=body).json()["id"], key)
            inquiry = {"documents": [key], "question": "Where was the bicycle stored?"}
            self.assertEqual(client.post("/api/runs", json=dict(inquiry, mode="academic")).status_code, 422)
            run = client.post("/api/runs", json=inquiry).json()["id"]
            for _ in range(100):
                report = client.get("/api/runs/" + run).json()
                if report["status"] != "running":
                    break
                time.sleep(.02)
            self.assertEqual(report["result"]["evidence"][0]["title"], "Transport.pdf · page 2")
            self.assertIn("garage", report["result"]["evidence"][0]["quote"])

    def test_scanned_page_offline(self):
        from PIL import Image, ImageDraw, ImageFont
        image = Image.new("RGB", (800, 420), "white")
        font = ImageFont.load_default(size=38)
        ImageDraw.Draw(image).text((40, 110), "The bicycle is in the garage.", font=font, fill="black")
        stream = BytesIO()
        image.save(stream, format="PDF", resolution=100)
        content = base64.b64encode(stream.getvalue()).decode()
        with tempfile.TemporaryDirectory() as folder, TestClient(create_app(folder), base_url="http://localhost") as client:
            response = client.post("/api/library", json={"name": "Scan.pdf", "content": content})
            self.assertEqual(response.status_code, 200, response.text)
            key = response.json()["id"]
            job = client.post("/api/runs", json={"question":"Where is the bicycle?", "documents":[key]}).json()["id"]
            for _ in range(100):
                run = client.get("/api/runs/" + job).json()
                if run["status"] != "running":
                    break
                time.sleep(.02)
            evidence = run["result"]["evidence"][0]
            self.assertIn("garage", evidence["quote"].casefold())
            self.assertEqual(evidence["title"], "Scan.pdf · page 1 (OCR)")

    def test_word_tables(self):
        doc = Document()
        doc.add_paragraph("Inventory")
        doc.add_table(1, 1).cell(0, 0).text = "Books"
        data = BytesIO()
        doc.save(data)
        result = parse({"suffix": ".docx", "content": base64.b64encode(data.getvalue())})
        self.assertEqual([p["text"] for p in result], ["Inventory", "Books"])

    def test_second_pdf_classification(self):
        from noesis.retrieval import hybrid
        data = example_pdf(("Optical sensors are used in workshops.", "Sensor classification: optical and acoustic."))
        pages = parse({"suffix":".pdf","content":base64.b64encode(data)})
        passages = list(chunks({"id":"sensor","name":"Sensors.pdf","pages":pages}))
        result = hybrid("What types of sensors are there?",passages,[])
        self.assertEqual(result[0]["page"],"page 2")
        self.assertIn("optical and acoustic",result[0]["quote"])

    def test_reimport_backs_up_legacy_transcript_and_preserves_run(self):
        with tempfile.TemporaryDirectory() as directory, TestClient(create_app(directory), base_url="http://localhost") as client:
            body = {"name":"Field.txt","content":base64.b64encode(b"Amber sensors use light.").decode()}
            key = client.post("/api/library",json=body).json()["id"]
            path = Path(directory)/"workspace.db"
            previous = [{"label":"text","text":"Legacy transcript."}]
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("UPDATE documents SET pages=? WHERE id=?",(json.dumps(previous),key))
                db.execute("INSERT INTO runs(id,question,mode,status,result) VALUES(?,?,?,?,?)",
                           ("historical","Original?","local","complete",'{"claims":[]}'))
            self.assertEqual(client.post("/api/library",json=body).json()["id"],key)
            backups = list(path.parent.glob("before-preprocessing-v*.sqlite"))
            self.assertEqual(len(backups),1)
            with closing(sqlite3.connect(backups[0])) as db:
                self.assertEqual(json.loads(db.execute("SELECT pages FROM documents").fetchone()[0]),previous)
            self.assertEqual(client.get(f"/api/library/{key}/page/1").json()["text"],"Amber sensors use light.")
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("SELECT result FROM runs WHERE id='historical'").fetchone()[0],'{"claims":[]}')

    def test_chunk_bounds(self):
        rows = list(chunks({"name":"file", "pages":[{"text":"abc " * 1000, "label":"p1"}]}))
        self.assertGreater(len(rows), 1)
        self.assertTrue(all(0 < len(r["text"]) <= 750 for r in rows))

