"""Manage approved Ollama weights through the loopback service."""
import asyncio
import json
from typing import Literal

import httpx
from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from .providers import fetch

OLLAMA = "http://127.0.0.1:11434"


class Download(BaseModel):
    model: Literal["qwen3:1.7b", "qwen3:4b-instruct"]


class InstalledModel(BaseModel):
    model: str = Field(min_length=1, max_length=120)


async def local_models():
    data = json.loads(await fetch(OLLAMA + "/api/tags"))
    return [m["name"] for m in data.get("models", []) if m.get("size", 0) > 10_000_000
            and "cloud" not in m.get("name", "").lower() and not m.get("remote_model")]


async def installed_metadata(model):
    if model not in await local_models():
        raise ValueError("Selected local model is unavailable")
    metadata = json.loads(await fetch(OLLAMA+"/api/show",payload={"model":model}))
    if metadata.get("remote_model") or metadata.get("remote_host") or not metadata.get("model_info"):
        raise ValueError("Local model weights could not be verified")
    return metadata


def model_router():
    router = APIRouter(prefix="/api/models")
    slot = asyncio.Lock()

    @router.get("/loaded")
    async def loaded():
        try:
            installed = set(await local_models())
            data = json.loads(await fetch(OLLAMA + "/api/ps"))
        except (httpx.HTTPError, TimeoutError, ValueError) as exc:
            raise HTTPException(503, "Could not reach the local Ollama service.") from exc
        return [{"name": m["name"], "size_vram": m.get("size_vram", 0)}
                for m in data.get("models", []) if m["name"] in installed]

    @router.post("/unload")
    async def unload(request: InstalledModel):
        if request.model not in {m["name"] for m in await loaded()}:
            raise HTTPException(409, "This local model is already unloaded.")
        try:
            await fetch(OLLAMA + "/api/generate", payload={
                "model": request.model, "keep_alive": 0, "stream": False})
        except (httpx.HTTPError, TimeoutError, ValueError) as exc:
            raise HTTPException(503, "Ollama could not unload the model.") from exc
        return {"unloaded": request.model}

    async def transfer(model):
        if slot.locked():
            yield '{"error":"A model download is already active."}\n'
            return
        async with slot:
            try:
                async with asyncio.timeout(3600), httpx.AsyncClient(
                    trust_env=False, timeout=httpx.Timeout(120, connect=5)
                ) as client:
                    async with client.stream("POST", OLLAMA + "/api/pull",
                                             json={"model": model, "stream": True}) as response:
                        response.raise_for_status()
                        async for line in response.aiter_lines():
                            if not line:
                                continue
                            event = json.loads(line)
                            if "error" in event:
                                raise ValueError("Ollama rejected the download.")
                            status = str(event.get("status", ""))[:120]
                            yield json.dumps({"status": status, "completed": event.get("completed", 0),
                                              "total": event.get("total", 0)}) + "\n"
                            if status == "success":
                                return
                raise ValueError("Ollama closed the download before completion.")
            except (httpx.HTTPError, TimeoutError, ValueError):
                yield '{"error":"Download interrupted. Check Ollama and retry."}\n'

    @router.post("/download")
    async def download(request: Download):
        return StreamingResponse(transfer(request.model), media_type="application/x-ndjson")

    return router
