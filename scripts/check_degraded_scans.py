"""Generate a reproducible degraded scan and check its imported page transcripts."""
import argparse
import base64
from io import BytesIO
from pathlib import Path
import sys
import tempfile

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from noesis.api import create_app
from noesis.retrieval import chunks, hybrid


CASES = (
    ("skew and blur", "The juniper crate contains 37 tiles."),
    ("faded noisy photocopy", "The cobalt reel measures 82 meters."),
    ("inverted orientation", "The amber shelf holds 46 boxes."),
)


def fixture():
    font = ImageFont.load_default(size=30)
    images = []
    for i, (name, sentence) in enumerate(CASES):
        page = Image.new("L", (850, 1100), 232)
        draw = ImageDraw.Draw(page)
        draw.text((55, 180), "Warehouse survey", fill=85, font=font)
        draw.text((55, 270), sentence, fill=85, font=font)
        if i == 0:
            page = page.rotate(3, resample=Image.Resampling.BICUBIC, fillcolor=232)
            page = page.filter(ImageFilter.GaussianBlur(1.1))
        elif i == 1:
            faded = np.asarray(page).astype(float) * .25 + 155
            noise = np.random.default_rng(42).normal(0, 5, faded.shape)
            page = Image.fromarray(np.clip(faded + noise, 0, 255).astype("uint8"))
        else:
            page = page.transpose(Image.Transpose.ROTATE_180)
        images.append(page.convert("RGB"))
    output = BytesIO()
    images[0].save(output, format="PDF", save_all=True, append_images=images[1:], resolution=110, quality=37)
    return output.getvalue()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--save", type=Path)
    args = parser.parse_args()
    raw = fixture()
    if args.save:
        args.save.write_bytes(raw)
    with tempfile.TemporaryDirectory() as folder, TestClient(create_app(folder),base_url="http://localhost") as client:
        response = client.post("/api/library", json={"name":"Warehouse.pdf","content":base64.b64encode(raw).decode()})
        response.raise_for_status()
        doc = response.json()
        pages = {}
        for index in range(1, doc["page_count"] + 1):
            page = client.get(f"/api/library/{doc['id']}/page/{index}").json()
            pages[page["label"]] = page["text"]
        failures = []
        for index, (name, sentence) in enumerate(CASES, 1):
            actual = pages.get(f"page {index} (OCR)", "")
            normalize = lambda s: "".join(c for c in s.casefold() if c.isalnum())
            passed = normalize(sentence) in normalize(actual)
            print(name, "PASS" if passed else "FAIL", ascii(actual))
            if not passed:
                failures.append(name)
        sources = list(chunks({"id":doc["id"], "name":"Warehouse.pdf",
                               "pages":[{"label":k,"text":v} for k,v in pages.items()]}))
        for index, question in enumerate(("How many juniper crate tiles?", "How long is the cobalt reel?",
                                          "How many boxes are on the amber shelf?"), 1):
            hits = hybrid(question, sources, [])
            if not hits or hits[0]["page"] != f"page {index} (OCR)":
                print("Wrong or missing first page for", question)
                failures.append(question)
        if failures:
            raise SystemExit(1)
