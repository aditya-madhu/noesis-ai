"""Run real local NOESIS inquiries for eight hours. Write one JSONL row per inquiry."""
import argparse
import json
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time
from urllib.request import urlopen

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from noesis.api import create_app


def run(model, hours, output):
    started = time.monotonic()
    previous = started
    failures = 0
    with output.open("x", encoding="utf8", buffering=1) as log, tempfile.TemporaryDirectory() as folder:
        with TestClient(create_app(folder), base_url="http://localhost") as client:
            while time.monotonic() - started < hours * 3600:
                begin = time.monotonic()
                if begin - previous > 480:
                    raise RuntimeError("Sampling interrupted; overnight continuity was lost")
                previous = begin
                count = 10 + int(begin) % 80
                source = f"The survey counted {count} cedar trees in the grove."
                response = client.post("/api/runs", json={
                    "question":"How many cedar trees did the survey count?", "model":model,
                    "sources":[{"title":"Field survey","text":source}]})
                response.raise_for_status()
                path = "/api/runs/" + response.json()["id"]
                samples = []
                while True:
                    record = client.get(path)
                    record.raise_for_status()
                    record = record.json()
                    if record["status"] != "running":
                        break
                    if time.monotonic() - begin > 480:
                        raise TimeoutError("Inquiry exceeded eight minutes")
                    telemetry = subprocess.check_output(["nvidia-smi","--id=0",
                        "--query-gpu=utilization.gpu,memory.used,temperature.gpu","--format=csv,noheader,nounits"],
                        text=True,timeout=10)
                    samples.append([float(x) for x in telemetry.strip().split(",")])
                    time.sleep(2)
                with urlopen("http://127.0.0.1:11434/api/ps", timeout=10) as response:
                    loaded = json.load(response)["models"]
                vram = max((m["size_vram"] for m in loaded if m["name"] == model), default=0)
                result = record["result"]
                claims = result.get("claims", [])
                ok = record["status"] == "complete" and any(
                    str(count) in c["claim"] and c["quote"] in source for c in claims)
                row = dict(timestamp=time.time(), elapsed=time.monotonic()-started,
                           seconds=time.monotonic()-begin, status=record["status"], outcome=result.get("outcome"),
                           correct=ok, model_vram=vram, gpu_samples=samples)
                print(json.dumps(row), file=log)
                failures = failures + 1 if not (ok and vram) else 0
                if failures >= 3:
                    raise RuntimeError("Three consecutive incorrect answers or missing GPU allocations")


def summarize(output, hours):
    rows = [json.loads(line) for line in output.read_text(encoding="utf8").splitlines()]
    if not rows:
        raise ValueError("No completed inquiries in log")
    samples = [sample for row in rows for sample in row["gpu_samples"]]
    intervals = [b["timestamp"]-a["timestamp"] for a,b in zip(rows,rows[1:])]
    report = dict(hours=round(rows[-1]["elapsed"]/3600,4), inquiries=len(rows),
                  correct=sum(row["correct"] for row in rows),
                  gpu_resident=sum(row["model_vram"] > 0 for row in rows),
                  utilization_peak_percent=max(s[0] for s in samples),
                  device_memory_peak_mib=max(s[1] for s in samples),
                  device_temperature_peak_c=max(s[2] for s in samples),
                  duration_median_seconds=round(statistics.median(row["seconds"] for row in rows),2),
                  longest_interval_seconds=round(max(intervals, default=rows[0]["seconds"]),2))
    print(json.dumps(report, indent=2))
    return (rows[-1]["elapsed"] >= hours*3600 and report["correct"] == report["gpu_resident"] == len(rows)
            and report["utilization_peak_percent"] > 0 and report["longest_interval_seconds"] <= 480)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--hours", type=float, default=8)
    parser.add_argument("--model", default="qwen3:4b-instruct")
    parser.add_argument("--summary", action="store_true", help="Score an existing run without starting inference")
    args = parser.parse_args()
    if not 0 < args.hours <= 24:
        parser.error("Duration must be between zero and 24 hours")
    if not args.summary:
        run(args.model, args.hours, args.output)
    sys.exit(0 if summarize(args.output,args.hours) else 1)
