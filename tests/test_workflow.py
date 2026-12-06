import asyncio
import unittest
from unittest.mock import AsyncMock, patch

from noesis.engine import workflow

SOURCE = {"title": "Exhibit", "text": "Batteries store energy.", "url": ""}


class WorkflowTests(unittest.IsolatedAsyncioTestCase):
    async def test_requirement_answer_when_ranker_misses_clause(self):
        passage = "Casting may require polishing, while forging requires trimming."
        source = dict(SOURCE, text=passage, document="sample", page="page 3", page_index=3)
        with (patch("noesis.review.plan", AsyncMock(return_value={"search":"polishing"})),
              patch("noesis.retrieval.retrieve", AsyncMock(return_value=[])),
              patch("noesis.review.ask", AsyncMock(side_effect=[
                  {"verdict":"supported"}, {"verdict":"complete","missing":""}])),
              patch("noesis.providers.synthesis", AsyncMock(return_value=[]))):
            result = await workflow(lambda _: None).ainvoke(dict(question="Does casting always need polishing?",
                mode="local", sources=[source], model="local-test"))
        self.assertEqual(result["outcome"], "Answer generated")
        claim, = result["claims"]
        self.assertEqual(claim["claim"], "Casting may require polishing.")
        self.assertEqual(claim["quote"], passage)
        self.assertEqual(result["evidence"][0]["page"], "page 3")

    async def test_bounded_gap_search(self):
        crossref = AsyncMock(side_effect=[[], [SOURCE]])
        with patch("noesis.providers.crossref", crossref), patch("noesis.providers.europe", AsyncMock(return_value=[])), patch("noesis.providers.arxiv", AsyncMock(return_value=[])):
            result = await workflow(lambda _: None).ainvoke(dict(
                question="How do batteries store energy?", mode="academic", sources=[], model=""))
        self.assertEqual(crossref.await_count, 2)
        self.assertEqual(result["rounds"], 2)
        self.assertEqual(len(result["evidence"]), 1)

    async def test_revision_requires_valid_quote(self):
        bad = [{"id": 5, "quote": "invention", "claim": "Unsupported"}]
        good = [{"id": 1, "quote": "Batteries store energy.", "claim": "Batteries store energy."}]
        writer = AsyncMock(side_effect=[bad, good])
        with patch("noesis.providers.synthesis", writer):
            result = await workflow(lambda _: None).ainvoke(dict(question="batteries", mode="local",
                sources=[SOURCE], model="local-test"))
        self.assertEqual(result["claims"], good)
        self.assertEqual(writer.await_count, 2)

    async def test_inflight_cancellation(self):
        started = asyncio.Event()
        async def slow(_):
            started.set()
            await asyncio.Event().wait()
        with patch("noesis.web.search", slow):
            task = asyncio.create_task(workflow(lambda _: None).ainvoke(dict(question="batteries",
                mode="web", sources=[], model="")))
            await asyncio.wait_for(started.wait(), 3)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await asyncio.wait_for(task, 3)

