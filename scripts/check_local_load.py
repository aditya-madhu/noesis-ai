"""Measure concurrent local history reads and extractive inquiries in a temporary workspace."""
import argparse
import asyncio
import os
import socket
import statistics
import subprocess
import sys
import tempfile
import time

import httpx


async def exercise(url, seconds):
    latencies = []
    completed = 0
    async with httpx.AsyncClient(base_url=url, trust_env=False, timeout=10) as client:
        for _ in range(100):
            try:
                (await client.get("/api/runs")).raise_for_status()
                break
            except httpx.ConnectError:
                await asyncio.sleep(.2)
        deadline = time.monotonic() + seconds

        async def reader():
            while time.monotonic() < deadline:
                start = time.monotonic()
                response = await client.get("/api/runs")
                response.raise_for_status()
                assert isinstance(response.json(), list)
                latencies.append(time.monotonic() - start)
                await asyncio.sleep(.2)

        async def writer():
            nonlocal completed
            while time.monotonic() < deadline:
                response = await client.post("/api/runs", json={"question":"How is heat transferred?",
                    "sources":[{"title":"Sample","text":"Heat is transferred by conduction."}]})
                response.raise_for_status()
                path = "/api/runs/" + response.json()["id"]
                async with asyncio.timeout(15):
                    while True:
                        record = await client.get(path)
                        record.raise_for_status()
                        result = record.json()
                        if result["status"] != "running":
                            break
                        await asyncio.sleep(.1)
                assert result["status"] == "complete" and result["result"]["evidence"]
                completed += 1
                await asyncio.sleep(2)

        await asyncio.gather(writer(), *(reader() for _ in range(6)))
    p95 = statistics.quantiles(latencies, n=100)[94]
    print(f"{len(latencies)} history reads, {completed} completed inquiries, read p95 {1000*p95:.1f} ms")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=int, default=180, choices=range(10, 3601), metavar="10..3600")
    seconds = parser.parse_args().seconds
    with tempfile.TemporaryDirectory() as folder:
        with socket.socket() as available:
            available.bind(("127.0.0.1", 0))
            port = available.getsockname()[1]
        server = subprocess.Popen([sys.executable, "-m", "uvicorn", "noesis.api:app",
            "--host", "127.0.0.1", "--port", str(port), "--no-access-log"],
            env=dict(os.environ, NOESIS_DATA=folder))
        try:
            asyncio.run(exercise(f"http://127.0.0.1:{port}", seconds))
        finally:
            server.terminate()
            server.wait(timeout=15)
