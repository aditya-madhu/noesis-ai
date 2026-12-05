<div align="center">

# NOESIS

**Beyond Search. Into Understanding.**

A local-first research studio for Windows. Turn documents and public literature into cited evidence briefs you can inspect, edit, and export.

[![Windows CI](https://github.com/aditya-madhu/noesis-ai/actions/workflows/check.yml/badge.svg)](https://github.com/aditya-madhu/noesis-ai/actions/workflows/check.yml)
[![Latest release](https://img.shields.io/github/v/release/aditya-madhu/noesis-ai)](https://github.com/aditya-madhu/noesis-ai/releases/latest)
[![MIT license](https://img.shields.io/badge/license-MIT-2e8563)](LICENSE)

[Quick start](#quick-start) · [Research modes](#research-modes) · [Architecture](#architecture) · [Research flow](#research-flow) · [Roadmap](PROJECT_PLAN.md)

</div>

![NOESIS research studio in dark mode with an example inquiry, document import, and run history](docs/images/research-studio.jpg)

## Quick start

**Requirements:** Windows, Git, Python 3.14, Node.js 24, and pnpm 11.25. Installation downloads the pinned project dependencies. Offline document research and extractive briefs work after that with no account, API key, or model download.

~~~powershell
git clone https://github.com/aditya-madhu/noesis-ai.git
cd noesis-ai
.\scripts\install.ps1
.\scripts\start.ps1
~~~

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). Choose **Local documents**, paste a passage or import a file, then enter a question and select **Start research**. The default **Extractive brief** keeps the original wording and cites its source.

Later launches only need `.\scripts\start.ps1`. Press <kbd>Ctrl</kbd> + <kbd>C</kbd> to stop the server.

## Research modes

| Mode | What it does | What it needs |
| --- | --- | --- |
| **Local documents** | Search PDF, DOCX, Markdown, and TXT. Scanned PDF pages use local OCR and retain page-level citations. | The base install. MiniLM is optional for semantic search. |
| **Academic search** | Query Crossref, arXiv, and Europe PMC in parallel. Compare methods, findings, and limitations using available Europe PMC full text or labeled abstracts. | Internet access. |
| **Web search** | Discover pages through SearXNG and extract passages from public HTTPS pages. | A local JSON-enabled SearXNG instance. Docker is optional. |

Completed inquiries include source excerpts, agent activity, an interactive evidence graph, and PDF, Markdown, HTML, and DOCX exports. You can add follow-up questions, edit a report in TipTap, and recover earlier saved drafts. Named workspaces keep their libraries, runs, and drafts separate. The **Data lab** visualizes local CSVs and computes descriptive statistics and associations.

<details>
<summary>See a completed evidence brief</summary>

![NOESIS evidence brief with a cited passage, report exports, agent activity, and an evidence graph](docs/images/evidence-brief.jpg)

<sub>Actual screenshots of NOESIS 0.3 using a sample inquiry in an isolated local workspace.</sub>

</details>

## Architecture

The dashed connections show optional internet access. The workspace, document processing, report generation, and model inference run on the local machine.

~~~mermaid
flowchart LR
    subgraph Local["Windows machine"]
        direction TB
        UI["Research studio<br/>React · TypeScript · Vite"]
        API["Loopback API<br/>FastAPI"]
        Engine["Research engine<br/>LangGraph"]
        Library["Document worker<br/>Docling Parse · RapidOCR"]
        Store[("Workspace data<br/>SQLite · Qdrant")]
        Model["Optional synthesis<br/>Local Ollama"]
        Search["Optional web discovery<br/>Local SearXNG"]

        UI --> API
        API --> Engine
        API --> Library
        API --> Store
        Library --> Store
        Engine --> Store
        Engine --> Model
        Engine --> Search
    end

    Papers["Crossref · arXiv · Europe PMC"]
    Web["Search engines and public pages"]
    Engine -. Academic queries .-> Papers
    Search -. Search queries .-> Web
    Engine -. Page retrieval .-> Web

    classDef ui fill:#d5f5e5,stroke:#3d8069,color:#123829;
    classDef local fill:#e5f0f7,stroke:#547990,color:#153049;
    classDef external fill:#f7eddc,stroke:#9a7847,color:#49331c;
    class UI,Engine ui;
    class API,Library,Store,Model,Search local;
    class Papers,Web external;
~~~

## Research flow

~~~mermaid
flowchart TD
    Start(["Question + research scope"]) --> Plan["Plan the inquiry"]
    Plan --> Retrieve["Retrieve and rank source passages"]
    Retrieve --> Gap{"Academic scope with low evidence<br/>and the extra search still available?"}
    Gap -- Yes --> SearchAgain["Run one broader academic search"]
    SearchAgain --> Retrieve
    Gap -- No --> Evidence{"Model selected and evidence found?"}
    Evidence -- No --> Report["Save evidence brief and report gaps"]
    Evidence -- Yes --> Draft["Draft cited claims with local Ollama"]
    Draft --> Verify["Check quotations and review claim support"]
    Verify -- "Revision available" --> Revise["Revise once, then recheck"]
    Revise --> Verify
    Verify -- "Review finished" --> Report
    Report --> Use(["Inspect · Follow up · Edit · Export"])

    classDef primary fill:#d5f5e5,stroke:#3d8069,color:#123829;
    classDef decision fill:#f7eddc,stroke:#9a7847,color:#49331c;
    class Start,Report,Use primary;
    class Gap,Evidence decision;
~~~

Runs show progress and can be cancelled. The verifier checks quotation provenance and optionally uses the local model to assess claim support. Review source passages before relying on conclusions.

## Optional setup

<details>
<summary><strong>Ollama</strong> · Local AI synthesis and claim review</summary>

Install and start [Ollama](https://ollama.com/) separately. Set `OLLAMA_NO_CLOUD=1` in the Ollama service environment and restart it if you want Ollama's cloud features disabled. Open **Local models**, download `qwen3:1.7b`, then select it under **Synthesis** when starting a run. Model downloads contact Ollama's registry. Inference uses the local Ollama service on port 11434.

`qwen3:1.7b` uses a roughly 1.4 GB download and completed a cited inquiry on an RTX 3050 Laptop GPU with 4 GiB VRAM at a 4,096-token context. `qwen3:4b-instruct` is also available in the model panel and downloads roughly 2.5 GB. Context and runtime buffers need additional memory. Use **Unload** to release model memory while keeping its downloaded weights. [Ollama model catalog](https://ollama.com/library/qwen3/tags)

</details>

<details>
<summary><strong>MiniLM</strong> · Offline semantic search</summary>

Run the setup once, then refresh the studio and enable **Semantic search** when selecting library documents. The script verifies the pinned MiniLM weights. Sentence Transformers runs on the CPU and the local Qdrant index is reused on later runs.

~~~powershell
.\.venv\Scripts\python scripts/setup_embeddings.py
~~~

</details>

<details>
<summary><strong>SearXNG</strong> · General web search</summary>

NOESIS uses a JSON-enabled SearXNG instance at `127.0.0.1:8080`. If you use the included Compose configuration, run the following from the repository root with Docker Compose installed.

~~~powershell
$env:SEARXNG_SECRET = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
docker compose up -d
~~~

Stop the service with `docker compose down`. The Compose file follows the upstream image tag. The studio shows **SearXNG offline** until it detects a running instance. The bundled deployment still needs an end-to-end test.

</details>

## Data and limits

- **Local workspace.** NOESIS listens on loopback and stores plaintext workspace data under `~/.noesis` by default. Set `NOESIS_DATA` before startup to change the location. To back up, stop NOESIS and copy the entire data directory. Use one backend process per data directory.
- **Internet research.** Academic and web providers receive public search queries. Imported documents are processed locally. Queries, selected evidence, revisions, and indexed library text can persist on disk. Treat the data directory as private.
- **Document and CSV limits.** Imports allow up to 8 MiB per file, 100 PDF pages, and 20 pages that require OCR. OCR works best with clean printed text. The data lab accepts up to 10,000 CSV rows and 40 columns. PDF export uses local Microsoft Edge on Windows.
- **Retrieval limits.** Public page retrieval checks DNS and restricts requests to public HTTPS addresses on port 443. Redirects and compressed responses are declined. Independent security review and sustained load testing remain open. [Project plan](PROJECT_PLAN.md)

## Development

The FastAPI backend lives in [`noesis/`](noesis/), the React frontend in [`src/`](src/), and the Windows scripts in [`scripts/`](scripts/). For frontend development, run `pnpm run dev` alongside the local backend.

~~~powershell
.\.venv\Scripts\python -m unittest discover -s tests -v
pnpm run build
.\.venv\Scripts\python -m noesis.benchmark
.\.venv\Scripts\python -m noesis.benchmark --review-model qwen3:1.7b
~~~

[Releases](https://github.com/aditya-madhu/noesis-ai/releases) · [Windows CI](https://github.com/aditya-madhu/noesis-ai/actions/workflows/check.yml) · [Roadmap and verification](PROJECT_PLAN.md) · [MIT license](LICENSE)
