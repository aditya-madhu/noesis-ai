# NOESIS
**Beyond Search. Into Understanding.**

NOESIS 0.3 is a single-user research workspace for Windows. Give it a question and supporting documents, or choose a public search scope. It saves a brief with source passages you can inspect and export. Extractive research works without an account, an API key, a model download or a network connection after installation.

## Start on Windows
Use Python 3.14, Node.js 24 and pnpm 11.25. The installer creates a repository-local virtual environment, installs locked project dependencies and builds the frontend. It requires internet access during setup. From the repository root run:

~~~powershell
.\scripts\install.ps1
.\scripts\start.ps1
~~~

Open [the research studio](http://127.0.0.1:8765). On an already built checkout, only the startup command is necessary. Ctrl+C stops the server. Use one backend process per data folder.

## Run an inquiry
1. In **Local documents**, paste a source passage or attach TXT/Markdown files. Write a question using terms relevant to the material.
2. Select **Extractive brief** for exact matching excerpts. If Ollama has a local model installed, select it to request a synthesis with citations.
3. Start research. Open **Run history** to revisit a brief, inspect stage events or download PDF, Markdown, standalone HTML or DOCX. PDF downloads use the local Edge browser in headless mode on Windows. Select a source or claim in the interactive evidence graph to inspect it. A zero-match result records the evidence gap.
4. Choose **Academic search** to send the question to Crossref, arXiv and Europe PMC in parallel. Discovery uses up to five abstracts per index, merges duplicates by DOI, and compares up to three open-access papers using their Europe PMC full text. The comparison labels each excerpt with its original section. Papers with unavailable full text are labeled Abstract only. A low-evidence run can make one additional Crossref query.
5. Choose **Web search** to use a local SearXNG service and extract up to three public HTTPS pages with Trafilatura. The local instance forwards the question to its configured search engines.

## Use private workspaces and the document library

Use the workspace picker to create a named workspace and switch between projects. Each workspace has its own history, documents, drafts and vector index. All workspaces are available to the same local OS user.

In Local documents, import a text-based PDF, DOCX, Markdown or UTF-8 text file into the document library and select it for the inquiry. PDF citations include the original page number. Imports are limited to 8 MiB per file and 100 PDF pages. Pages without embedded text go through local OCR and carry an OCR label in citations. Split scans into files with at most 20 pages that need OCR. OCR is intended for printed text. Scan quality affects recognition. Library text and generated embeddings persist in the local data folder. The original uploaded file is processed in memory.

For semantic search, download and verify the pinned MiniLM model once and refresh the studio:

~~~powershell
.\.venv\Scripts\python scripts/setup_embeddings.py
~~~

Choose Semantic search alongside the selected documents. Sentence Transformers runs on the CPU and Qdrant stores embeddings locally. The first semantic run indexes the selected files. Subsequent runs reuse the index. Lexical document research requires no model download.

## Follow up and edit
From a completed brief, submit a follow-up to reuse the questions and saved passages from up to four previous inquiries in the same chain. A linked run records the result. Follow-ups stay local, including when the parent came from internet search.

Choose **Edit report draft** to open a TipTap copy of the brief. Edit the text, apply headings, bold or italics, then **Save draft** before navigating. Saved drafts have their own Markdown, HTML and Word downloads. The original evidence and citations remain available for review. Use Draft history to reopen an earlier save as an editable draft. Concurrent saves check a version counter and report a conflict if another tab saved first. User edits are not automatically verified against sources.

## Analyze a CSV
Open **Data lab**, paste a CSV with a header or attach a file, and choose **Analyze CSV**. The local analysis accepts up to 10,000 rows and 40 columns. Empty cells count as missing. The table shows the mean, median and sample standard deviation for each fully numeric column. For the first two nonconstant numeric columns with at least three paired values it also reports the fitted linear slope and Spearman rank correlation. Plotly displays up to 500 evenly spaced rows. CSV contents are processed in memory.

## Optional local services
**Ollama.** Install Ollama separately with your approval. For stricter operational isolation, set `OLLAMA_NO_CLOUD=1` in the Ollama service environment and restart Ollama. The application uses the loopback service on port 11434 and checks model metadata before sending evidence. Open **Local models** to download a supported model or check one already installed. Downloads contact Ollama's public registry and display progress. Choose **Unload** to release a resident model from memory while keeping its installed weights. The model receives evidence as untrusted data and has no tools. A failed quotation check can trigger one revision.

The development machine has a Ryzen 7 6800H, 15.19 GiB usable RAM and an RTX 3050 Laptop GPU with 4 GiB VRAM. Start with qwen3:1.7b (1.4 GB weights) and the configured 4,096-token context. qwen3:4b-instruct (2.5 GB weights) is an alternative to benchmark once the smaller model runs. Context, buffers and the display consume additional VRAM. The 1.7B model completed a cited browser inquiry at this context size. Ollama reported 100% GPU placement. The 4B model is a capacity estimate and has not been benchmarked here. [Ollama model catalog](https://ollama.com/library/qwen3/tags)

**SearXNG.** Docker is optional and only used by the bundled general web search setup. Offline documents, local AI and public academic search work without it. If a compatible SearXNG instance is already listening on port 8080 with JSON enabled, NOESIS can use it directly. With Docker Compose already installed, run these commands in the repository root. Docker pulls the SearXNG image on first use. Port 8080 is bound to loopback. The environment variable holds a server signing secret generated on this device.

~~~powershell
$env:SEARXNG_SECRET = [guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N')
docker compose up -d
~~~

Use `docker compose down` to stop it. The image currently follows the upstream latest tag. Pin a tested digest before distributing a deployment.

## Data and security
SQLite stores questions, selected evidence, source URLs, events, status and report claims in `~/.noesis/workspace.db`. Set `NOESIS_DATA` to another private folder before startup. To back up or restore, stop NOESIS and copy the whole data folder. The database and document index are plaintext and inherits the user's Windows profile permissions. For sensitive material use an encrypted volume. Text imported through the document library persists until the workspace data is removed. Text attached directly to an inquiry stays in memory unless selected for evidence or report output.

The API binds to loopback, checks Host and browser Origin, requires JSON for writes and limits body sizes. Local programs running as the user can access it. Public page retrieval accepts public IPv4 HTTPS destinations, checks DNS results and connects to a checked address with hostname validation. It declines redirects, compressed pages, custom ports and non-HTML content. Research is limited to three concurrent runs with a 160-second deadline for extractive runs and a 540-second deadline for runs that use local synthesis. The verifier checks known source IDs and contiguous quotations. A valid quotation can still accompany an incorrect interpretation.

## Development and verification
The backend is in `noesis/`. LangGraph orchestrates discovery, ranking, gap detection, synthesis and citation checks. SQLite keeps terminal results stable across cancellation and restart. React, TypeScript, Vite and Tailwind implement the interface in `src/`. All browser assets are served locally. The production build is served by FastAPI. For development use `pnpm run dev` alongside the backend.

~~~powershell
.\.venv\Scripts\python -m unittest discover -s tests -v
pnpm run build
.\.venv\Scripts\python -m noesis.benchmark
.\.venv\Scripts\python -m noesis.benchmark --review-model qwen3:1.7b
~~~

GitHub Actions is configured to install, build and test on Windows for pushes and pull requests. The local Git repository is ready for an owner-selected GitHub remote. No remote is required to run NOESIS. See [the roadmap and release evidence](PROJECT_PLAN.md) for verification and unfinished modules. MIT licensed.
