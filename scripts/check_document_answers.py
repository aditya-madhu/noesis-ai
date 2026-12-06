"""Check a private PDF end to end in the local Edge browser. Prints run IDs, not document text."""
import argparse
import json
from pathlib import Path
from time import monotonic

from playwright.sync_api import expect, sync_playwright


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("document", type=Path)
    parser.add_argument("questions", type=Path, help="One UTF-8 question per line")
    parser.add_argument("--model", required=True)
    parser.add_argument("--port", type=int, default=8765)
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("Port must be between 1 and 65535.")
    origin = f"http://127.0.0.1:{args.port}"
    document = args.document.resolve(strict=True)
    questions = args.questions.read_text(encoding="utf-8-sig").splitlines()
    with sync_playwright() as driver:
        browser = driver.chromium.launch(channel="msedge", headless=True)
        page = browser.new_page()
        for question in filter(str.strip, questions):
            with page.expect_response(lambda r: r.url == origin + "/api/library"):
                page.goto(origin)
            with page.expect_response(lambda r: r.url == origin + "/api/library" and r.request.method == "POST") as imported:
                page.locator('input[accept=".pdf,.docx,.txt,.md"]').set_input_files(str(document))
            if not imported.value.ok:
                raise RuntimeError("Document import failed.")
            expect(page.get_by_role("checkbox",name=document.name)).to_be_checked(timeout=90000)
            page.get_by_role("checkbox",name="Semantic search").check()
            page.get_by_placeholder("What would you like to understand?").fill(question)
            page.get_by_label("Synthesis").select_option(args.model)
            start = monotonic()
            with page.expect_response(lambda r:r.url == origin+"/api/runs" and r.request.method=="POST") as run:
                page.get_by_role("button",name="Start research").click()
            key = run.value.json()["id"]
            while True:
                record = page.request.get(origin+"/api/runs/"+key).json()
                if record["status"] != "running":
                    break
                if monotonic()-start >= 820:
                    raise TimeoutError("Research run exceeded its acceptance deadline.")
                page.wait_for_timeout(1000)
            if record["result"].get("claims"):
                page.get_by_role("heading",name="Answer",exact=True).wait_for()
                page.get_by_role("button",name="Read source page").first.click()
                page.get_by_role("button",name="Close page").wait_for()
            print(json.dumps({"run_id":key,"status":record["status"],"outcome":record["result"].get("outcome"),
                              "seconds":round(monotonic()-start,1)}),flush=True)
        browser.close()


if __name__ == "__main__":
    main()
