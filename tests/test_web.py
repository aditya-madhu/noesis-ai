import unittest
from unittest.mock import AsyncMock, patch
from noesis.web import public_address, read_page, search


class RetrievalTests(unittest.IsolatedAsyncioTestCase):
    def test_public_addresses(self):
        for address in ("127.0.0.1","10.1.2.3","169.254.169.254","224.1.2.3","::1","100.64.0.1"):
            self.assertFalse(public_address(address))
        self.assertTrue(public_address("8.8.8.8"))

    async def test_page_policy(self):
        for url in ("file:///notes","http://example.org","https://127.0.0.1/",
                    "https://user@example.org","https://example.org:8443"):
            with self.assertRaises(ValueError):
                await read_page({"url":url})

    async def test_search_failures(self):
        with patch("noesis.web.fetch", new=AsyncMock(return_value=b'{"results":[{"url":"http://localhost"}]}')):
            self.assertEqual(await search("test"), ([], 1))

