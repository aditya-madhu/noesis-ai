"""Run-scoped, opt-in private diagnostic events."""
import json
import os
from contextvars import ContextVar

destination = ContextVar("research_trace", default=None)


def start(folder, key):
    if os.getenv("NOESIS_DEBUG") == "1":
        folder = folder / "diagnostics"
        folder.mkdir(mode=0o700, exist_ok=True)
        destination.set(folder / (key + ".jsonl"))


def event(stage, **data):
    path = destination.get()
    if path:
        with path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(dict(stage=stage, **data), ensure_ascii=False) + "\n")
