from io import BytesIO
from docx import Document
import tempfile
import time
import unittest
from fastapi.testclient import TestClient
from noesis.api import create_app


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.client = TestClient(create_app(self.folder.name), base_url="http://localhost")
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.folder.cleanup()

    def test_offline_export(self):
        response = self.client.post("/api/runs", json={"question":"How does heat move?",
            "sources":[{"title":"Thermal notes","text":"Heat moves by conduction."}]})
        self.assertEqual(response.status_code, 202, response.text)
        path = "/api/runs/" + response.json()["id"]
        for _ in range(100):
            record = self.client.get(path).json()
            if record["status"] != "running":
                break
            time.sleep(.01)
        self.assertEqual(record["status"], "complete")
        self.assertIn("[S1] Thermal notes", self.client.get(path + "/markdown").text)

        draft = self.client.get(path + "/draft").json()
        draft["blocks"] = [{"level": 1, "spans":[{"text":"Updated <heading>", "bold":True}]}]
        self.assertEqual(self.client.post(path + "/draft", json=draft).json()["version"], 1)
        self.assertEqual(self.client.post(path + "/draft", json=draft).status_code, 409)
        self.assertIn("Updated &lt;heading&gt;", self.client.get(path + "/draft/html").text)
        draft["version"] = 1
        draft["blocks"] = [{"level": 1, "spans": [{"text": "Second revision"}]}]
        self.assertEqual(self.client.post(path + "/draft", json=draft).json()["version"], 2)
        self.assertEqual(self.client.get(path + "/draft/history").json(), [1])
        self.assertEqual(self.client.get(path + "/draft/history/1").json()["blocks"][0]["spans"][0]["text"],
                         "Updated <heading>")
        document = Document(BytesIO(self.client.get(path + "/export/docx").content))
        self.assertIn("Heat moves by conduction.", [p.text for p in document.paragraphs])
        self.assertIn("<blockquote>Heat moves by conduction.</blockquote>",
                      self.client.get(path + "/export/html").text)

        response = self.client.post("/api/runs", json={"parent_id": record["id"], "question":"Explain that."})
        self.assertEqual(response.status_code, 202)
        path = "/api/runs/" + response.json()["id"]
        for _ in range(100):
            followup = self.client.get(path).json()
            if followup["status"] != "running":
                break
            time.sleep(.01)
        self.assertEqual(followup["result"]["parent_id"], record["id"])
        self.assertEqual(followup["result"]["evidence"], record["result"]["evidence"])

    def test_named_workspace_isolation(self):
        response = self.client.post("/api/workspaces", json={"name": "Field notes"})
        self.assertEqual(response.status_code, 201)
        scope = {"workspace": response.json()["id"]}
        response = self.client.post("/api/runs", params=scope, json={
            "question": "What moves heat?", "sources": [{"title": "Notes", "text": "A pump moves heat."}]})
        self.assertEqual(response.status_code, 202)
        key = response.json()["id"]
        self.assertEqual(self.client.get("/api/runs/" + key).status_code, 404)
        self.assertEqual(self.client.get("/api/runs").json(), [])
        self.assertEqual(self.client.get("/api/runs", params=scope).json()[0]["id"], key)

    def test_boundaries(self):
        self.assertEqual(self.client.post("/api/runs", json={"question":"empty"}).status_code, 422)
        self.assertEqual(self.client.post("/api/runs", json={}, headers={"origin":"https://outside.invalid"}).status_code, 403)
        self.assertEqual(self.client.get("/api/runs", headers={"host":"outside.invalid"}).status_code, 400)

