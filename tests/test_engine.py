import asyncio
import tempfile
import unittest
from noesis.engine import workflow, validate
from noesis.store import Store


class EngineTests(unittest.TestCase):
    def test_local_graph(self):
        events = []
        state = asyncio.run(workflow(events.append).ainvoke(dict(question="Which batteries store energy?",
            mode="local", model="", sources=[dict(title="Notes", text="Batteries store energy. Blades rotate.") ])))
        self.assertEqual(state["evidence"][0]["quote"], "Batteries store energy.")
        self.assertEqual(len(events), 3)

    def test_citation_filter(self):
        evidence = [{"id": 1, "quote": "exact sentence"}]
        claims = [{"id": i, "quote": q, "claim": "summary"} for i,q in
                  [(1,"exact"),(2,"exact"),(1,"invented"),(1,"")]]
        self.assertEqual(validate(claims, evidence), claims[:1])

    def test_terminal_status(self):
        with tempfile.TemporaryDirectory() as path:
            db = Store(path)
            key = db.create("question", "local")
            db.finish(key, "cancelled", {})
            db.finish(key, "complete", {"bad": True})
            self.assertEqual(db.get(key)["status"], "cancelled")
            key = db.create("restart", "local")
            self.assertEqual(Store(path).get(key)["status"], "interrupted")

