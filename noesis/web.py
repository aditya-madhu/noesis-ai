"""Read at most three public HTTPS pages through addresses checked before connection."""
import asyncio
import ipaddress
import socket
import json

import httpx
from trafilatura import extract

from .providers import fetch


def public_address(address):
    ip = ipaddress.ip_address(address)
    # Restrict the transport to public IPv4, including on dual-stack systems.
    return ip.version == 4 and ip.is_global and not ip.is_multicast and not ip.is_reserved


async def read_page(hit):
    url = httpx.URL(hit["url"])
    if url.scheme != "https" or url.userinfo or url.port not in (None, 443) or not url.host:
        raise ValueError("Public HTTPS on port 443 required")
    async with asyncio.timeout(12):
        records = await asyncio.get_running_loop().getaddrinfo(
            url.host, 443, family=socket.AF_INET, type=socket.SOCK_STREAM)
        addresses = [r[4][0] for r in records]
        if not addresses or not all(public_address(ip) for ip in addresses):
            raise ValueError("Non-public address")
        async with httpx.AsyncClient(trust_env=False, follow_redirects=False, timeout=8) as client:
            async with client.stream("GET", url.copy_with(host=addresses[0]),
                    headers={"Host": url.raw_host.decode(), "Accept-Encoding": "identity"},
                    extensions={"sni_hostname": url.raw_host.decode()}) as response:
                response.raise_for_status()
                if response.headers.get("content-type", "").split(";")[0].strip() != "text/html":
                    raise ValueError("HTML required")
                if response.headers.get("content-encoding", "identity") != "identity":
                    raise ValueError("Compressed responses unsupported")
                data = bytearray()
                async for chunk in response.aiter_raw(8192):
                    data.extend(chunk)
                    if len(data) > 500000:
                        raise ValueError("Page exceeds size limit")
    body = await asyncio.to_thread(extract, bytes(data), include_tables=False, include_comments=False)
    if not body:
        from .render import snapshot_text
        body = await snapshot_text(bytes(data).decode("utf-8", errors="replace"))
        if not body:
            raise ValueError("No readable text in the page snapshot")
    return {"title": str(hit.get("title") or url.host)[:300], "url": str(url), "text": body[:12000]}


async def search(question):
    raw = await fetch("http://127.0.0.1:8080/search", {"q": question, "format": "json"})
    hits = json.loads(raw)["results"][:3]
    results = await asyncio.gather(*(read_page(hit) for hit in hits), return_exceptions=True)
    pages = [r for r in results if isinstance(r, dict)]
    return pages, len(hits) - len(pages)

