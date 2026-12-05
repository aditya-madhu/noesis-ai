"""Download the pinned embedding weights once. Research never downloads models."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import shutil
import tempfile
import urllib.request

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
REVISION = "1110a243fdf4706b3f48f1d95db1a4f5529b4d41"
FILES = ("modules.json", "config.json", "sentence_bert_config.json",
         "config_sentence_transformers.json", "tokenizer.json", "tokenizer_config.json",
         "special_tokens_map.json", "vocab.txt", "1_Pooling/config.json", "model.safetensors")


def install(target):
    if (target / ".revision").is_file() and (target / ".revision").read_text() == REVISION:
        print("Embedding model already installed in", target)
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as staging:
        root = Path(staging) / "model"
        for name in FILES:
            path = root / name
            path.parent.mkdir(exist_ok=True, parents=True)
            url = f"https://huggingface.co/{MODEL}/resolve/{REVISION}/{name}"
            with urllib.request.urlopen(url, timeout=120) as response, path.open("wb") as out:
                shutil.copyfileobj(response, out)
        with urllib.request.urlopen(f"https://huggingface.co/api/models/{MODEL}/tree/{REVISION}", timeout=30) as r:
            expected = next(item["lfs"]["oid"] for item in json.load(r) if item["path"] == "model.safetensors")
        with (root / "model.safetensors").open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != expected:
                raise RuntimeError("Model checksum mismatch")
        (root / ".revision").write_text(REVISION)
        root.rename(target)
    print("Installed embedding model in", target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--directory", type=Path, default=Path(os.environ.get("NOESIS_EMBEDDINGS",
                        Path.home() / ".noesis-models" / "all-MiniLM-L6-v2")))
    install(parser.parse_args().directory)
