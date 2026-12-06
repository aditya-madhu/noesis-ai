"""Exercise a copied v0.3.0 workspace with the current code and installed dependencies."""
import base64
from contextlib import closing
import json
import os
from pathlib import Path
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import zipfile


def exercise(stage, folder):
    from fastapi.testclient import TestClient
    from noesis.api import create_app

    fixture = folder / "Transport.pdf"
    upload = {"name": fixture.name, "content": base64.b64encode(fixture.read_bytes()).decode()}
    workspace = folder / stage
    manifest = folder / "expected.json"
    with TestClient(create_app(workspace), base_url="http://localhost") as client:
        if stage == "original":
            scope = client.post("/api/workspaces", json={"name":"Transport notes"}).json()["id"]
            client.params = {"workspace":scope}
            doc = client.post("/api/library", json=upload).json()["id"]
            run = client.post("/api/runs", json={"question":"Where was the bicycle stored?",
                                                 "documents":[doc]}).json()["id"]
            path = "/api/runs/" + run
            for _ in range(200):
                record = client.get(path).json()
                if record["status"] != "running":
                    break
                time.sleep(.05)
            assert record["status"] == "complete"
            for version, text in enumerate(("First draft", "Edited report")):
                response = client.post(path+"/draft", json={"version":version,"blocks":[
                    {"level":1,"spans":[{"text":text}]}]})
                response.raise_for_status()
            manifest.write_text(json.dumps([scope,doc,path,record]), encoding="utf8")
            return
        scope, doc, path, original = json.loads(manifest.read_text(encoding="utf8"))
        assert client.get(path).status_code == 404
        assert client.get("/api/workspaces").json()[0]["id"] == scope
        client.params = {"workspace":scope}
        assert client.get("/api/library").json()["documents"][0]["id"] == doc
        for refresh in range(3):
            if refresh:
                assert client.post("/api/library", json=upload).json()["id"] == doc
            record = client.get(path).json()
            for key in ("id","question","status","created","events"):
                assert record[key] == original[key]
            evidence = record["result"]["evidence"][0]
            saved = original["result"]["evidence"][0]
            assert saved.items() <= evidence.items()
            assert evidence["document"] == doc and evidence["page_index"] == 2
            page = client.get(f"/api/library/{doc}/page/2").json()
            assert saved["quote"] in page["text"]
            assert client.get(path+"/draft").json()["blocks"][0]["spans"][0]["text"] == "Edited report"
            assert "First draft" in client.get(path+"/draft/history/1").text
            assert "Edited report" in client.get(path+"/draft/html").text
        backup, = (workspace/"workspaces"/scope).glob("before-preprocessing-*.sqlite")
        with closing(sqlite3.connect(backup)) as db:
            assert json.loads(db.execute("SELECT result FROM runs").fetchone()[0]) == original["result"]

def browser_check(folder, root):
    from playwright.sync_api import sync_playwright, expect

    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "noesis.api:app",
        "--host", "127.0.0.1", "--port", str(port)], cwd=root,
        env=dict(os.environ, NOESIS_DATA=str(folder/"upgrade")))
    try:
        for _ in range(150):
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=1):
                    break
            except OSError:
                if server.poll() is not None:
                    raise RuntimeError("Upgrade server stopped at startup")
                time.sleep(.2)
        with sync_playwright() as driver:
            browser = driver.chromium.launch(channel="msedge")
            page = browser.new_page()
            page.goto(f"http://127.0.0.1:{port}")
            page.locator(".workspace-picker select").select_option(label="Transport notes")
            page.get_by_role("button", name="Where was the bicycle stored?", exact=False).first.click()
            page.get_by_role("button", name="Read source page").first.click()
            expect(page.locator("article pre")).to_contain_text("garage")
            browser.close()
    finally:
        server.terminate()
        server.wait(timeout=15)


if __name__ == "__main__":
    if len(sys.argv) == 3:
        exercise(sys.argv[1], Path(sys.argv[2]))
    else:
        root = Path(__file__).resolve().parents[1]
        sys.path.insert(0, str(root/"tests"))
        sys.path.insert(0, str(root))
        from test_library import example_pdf
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder/"Transport.pdf").write_bytes(example_pdf())
            archive = folder/"old.zip"
            subprocess.run(["git","archive","--format=zip","-o",str(archive),"v0.3.0","noesis"],
                           cwd=root, check=True)
            old = folder/"tag"
            with zipfile.ZipFile(archive) as snapshot:
                snapshot.extractall(old)
            for stage, source in (("original",old), ("upgrade",root)):
                if stage == "upgrade":
                    shutil.copytree(folder/"original", folder/"upgrade")
                subprocess.run([sys.executable, str(Path(__file__).resolve()), stage, str(folder)],
                    cwd=source, env=dict(os.environ, PYTHONPATH=str(source)), check=True)
            if "--browser" in sys.argv:
                browser_check(folder, root)
        print("v0.3.0 workspace, page citation, edited draft, history and backup passed.")
