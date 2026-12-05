import json
import unittest
from unittest.mock import patch

import httpx

from noesis.models import Download, model_router


class Progress(httpx.AsyncByteStream):
    closed = False

    async def __aiter__(self):
        yield b'{"status":"pulling test layer","completed":2,"total":4}\n'
        yield b'{"status":"success"}\n'

    async def aclose(self):
        self.closed = True


class ModelTransferTests(unittest.IsolatedAsyncioTestCase):
    async def test_stream_progress_and_disconnect_release_download_slot(self):
        streams = []

        def transport(request):
            self.assertEqual(str(request.url), "http://127.0.0.1:11434/api/pull")
            self.assertEqual(json.loads(request.content)["model"], "qwen3:1.7b")
            stream = Progress()
            streams.append(stream)
            return httpx.Response(200, stream=stream)

        client = httpx.AsyncClient
        route = next(route for route in model_router().routes if route.path.endswith("/download"))
        request = Download(model="qwen3:1.7b")
        with patch("noesis.models.httpx.AsyncClient",
                   side_effect=lambda **opts: client(transport=httpx.MockTransport(transport), **opts)):
            interrupted = (await route.endpoint(request)).body_iterator
            self.assertEqual(json.loads(await anext(interrupted))["completed"], 2)
            await interrupted.aclose()
            self.assertTrue(streams[0].closed)
            retry = (await route.endpoint(request)).body_iterator
            records = [json.loads(event) async for event in retry]
            self.assertEqual(records[-1]["status"], "success")
            self.assertTrue(streams[1].closed)
