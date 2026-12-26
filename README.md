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

**v0.4.1** improves keyword search in scanned PDFs when OCR joins adjacent words. To upgrade, stop NOESIS, back up your workspace data directory, update the code, then run the installation and startup scripts below. Docker is optional. [Scan verification](PROJECT_PLAN.md#degraded-scan-regression) · [Stable v0.4.1 release](https://github.com/aditya-madhu/noesis-ai/releases/tag/v0.4.1)

**Requirements:** Windows, Git, Python 3.14, Node.js 24, and pnpm 11.25. Installation downloads the pinned project dependencies. Offline document research and extractive briefs work after that with no account, API key, or model download.

~~~powershell
git clone https://github.com/aditya-madhu/noesis-ai.git
cd noesis-ai
.\scripts\install.ps1
.\scripts\start.ps1
~~~

Open [http://127.0.0.1:8765](http://127.0.0.1:8765). Choose **Local documents**, paste a passage or import a file, then enter a question and select **Start research**. The default **Extractive brief** keeps the original wording and cites its source.

Later launches only need `.\scripts\start.ps1`. Press <kbd>Ctrl</kbd> + <kbd>C</kbd> to stop the server.

### If startup asks you to run install.ps1 again

The launcher checks for both the Python interpreter and the built web interface. From the repository root, run these PowerShell checks.

~~~powershell
Test-Path .\.venv\Scripts\python.exe
Test-Path .\dist\index.html
Get-Command python, node, pnpm.cmd
~~~

If the first check returns `False`, check the Python environment creation step. If only the second returns `False`, look for a failed pnpm install or frontend build. If a command is missing, install the prerequisite listed above and reopen PowerShell.

Run `.\scripts\install.ps1` again and check the first failure it reports. Once the installation succeeds, run `.\scripts\start.ps1` and keep that window open while using the app.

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

### Answering questions about a PDF

Choose **Local documents**, import the PDF, enable **Semantic search** if MiniLM is installed, and select a model under **Synthesis**. **Quick Answer** gives a direct response. **Detailed Explanation** asks for a second pass with examples or limitations. Select an inline citation to jump to its evidence, then **Read source page** to inspect the extracted page.

**Partial answer** means that some material was omitted or the reviewer identified a gap. **Insufficient evidence** means no answer passed verification. **Model failure** identifies interrupted or malformed generation or review. **Extractive Evidence** returns source passages.

Existing documents gain the updated search index on their next search. Reimport the same PDF to recover layout from its original bytes. NOESIS saves a SQLite backup before replacing a legacy transcript. Historical run results retain their original passages.

<details>
<summary><strong>Private diagnostics and evaluation</strong></summary>

Start the app with `$env:NOESIS_DEBUG='1'` to write one JSONL trace per run in the workspace's `diagnostics` directory. Traces include full questions, passages and model responses. Remove the variable and restart to disable recording. Use an isolated `NOESIS_DATA` directory for benchmarks.

Local controls include `NOESIS_CONTEXT` (default 4096), `NOESIS_OUTPUT_TOKENS` (default 1200), `NOESIS_TEMPERATURE` (default 0) and `NOESIS_REASONING=1` for a compatible thinking model. The writer's context is capped using installed model metadata. On the tested 4 GiB RTX 3050 Laptop, 4,096 tokens allowed the 4B model to share execution between CPU and GPU. Choosing an answer format prefers the installed 4B instruct model. You can select the smaller 1.7B model under **Synthesis**. `NOESIS_REVIEW_MODEL` selects a separately installed local Ollama reviewer. `NOESIS_CROSS_ENCODER` points to a trusted local single-score Sentence Transformers cross-encoder directory with safetensors weights. The reranker runs offline.

To repeat the browser check, run `python scripts/check_document_answers.py manual.pdf questions.txt --model qwen3:4b-instruct` against an isolated local workspace. Supply one question per line. The command imports the document in Edge, starts each inquiry and opens its source page when an answer is available.

For labeled evaluation, run `python -m noesis.document_benchmark workspace.db labels.json`. Supply an array of records such as `{"run_id":"...","pages":["page 2"],"concepts":[["optical","light-based"],["acoustic"]]}`. Page recall and concept coverage use those labels. Citation span accuracy checks provenance. Assess entailment separately by reading the referenced page or running the labeled reviewer benchmark.

</details>

## Research flow

~~~mermaid
flowchart TD
    Start(["Question + research scope"]) --> Plan["Plan the inquiry"]
    Plan --> Retrieve["Fuse keyword, semantic and section ranks"]
    Retrieve -- "Low academic evidence" --> Expand["Broaden the search once"]
    Expand --> Retrieve
    Retrieve --> Brief["Build the evidence brief"]
    Brief -- "Extractive mode or no matches" --> Save["Save citations, evidence, and gaps"]
    Brief -- "Local model selected with evidence" --> Verify["Draft answer and validate citations and support"]
    Verify -- "Missing evidence or unsupported detail" --> Correct["Retrieve again and revise once"]
    Correct --> Verify
    Verify --> Save
    Save --> Use(["Inspect · Follow up · Edit · Export"])

    classDef primary fill:#d5f5e5,stroke:#3d8069,color:#123829;
    classDef optional fill:#f7eddc,stroke:#9a7847,color:#49331c;
    class Start,Save,Use primary;
    class Expand,Verify optional;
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

Stop the service with `docker compose down`. The Compose file follows the upstream image tag. The studio shows **SearXNG offline** until it detects a running instance. A GitHub-hosted Linux check starts the bundled service, sends a public search through the NOESIS web reader and requires a nonempty extracted page. You can rerun it from the Actions tab. Docker is optional on the Windows PC. [SearXNG integration check](https://github.com/aditya-madhu/noesis-ai/actions/workflows/web-search.yml)

</details>

## Data and limits

- **Local workspace.** NOESIS listens on loopback and stores plaintext workspace data under `~/.noesis` by default. Set `NOESIS_DATA` before startup to change the location. To back up, stop NOESIS and copy the entire data directory. Use one backend process per data directory.
- **Internet research.** Academic and web providers receive public search queries. Imported documents are processed locally. Queries, selected evidence, revisions, and indexed library text can persist on disk. Treat the data directory as private.
- **Document and CSV limits.** Imports allow up to 8 MiB per file, 100 PDF pages, and 20 pages that require OCR. OCR works best with clean printed text. The data lab accepts up to 10,000 CSV rows and 40 columns. PDF export uses local Microsoft Edge on Windows.
- **Retrieval and deployment limits.** Public page retrieval checks DNS and restricts requests to public HTTPS addresses on port 443. Redirects and compressed responses are declined. The local API completed a five-minute concurrent read/write test. Independent security review and longer-duration load evaluation remain open. [Project plan](PROJECT_PLAN.md)

## Development

The FastAPI backend lives in [`noesis/`](noesis/), the React frontend in [`src/`](src/), and the Windows scripts in [`scripts/`](scripts/). For frontend development, run `pnpm run dev` alongside the local backend.

~~~powershell
.\.venv\Scripts\python -m unittest discover -s tests -v
pnpm run build
.\.venv\Scripts\python -m noesis.benchmark
.\.venv\Scripts\python -m noesis.benchmark --review-model qwen3:1.7b
.\.venv\Scripts\python scripts/check_local_load.py --seconds 300
~~~

[Releases](https://github.com/aditya-madhu/noesis-ai/releases) · [Windows CI](https://github.com/aditya-madhu/noesis-ai/actions/workflows/check.yml) · [Roadmap and verification](PROJECT_PLAN.md) · [MIT license](LICENSE)
