# NOESIS release plan
## 0.1 — A reproducible evidence workspace
Build the SQLite research engine first. Accept user-supplied passages, rank relevant excerpts, preserve exact quotations and source identifiers, and export a portable evidence brief. Expose progress, failure and cancellation through a loopback FastAPI service. Add bounded LangGraph orchestration, optional local Ollama synthesis and opt-in parallel academic discovery. Finish with a responsive React workspace, tests and Windows bootstrap.
## 0.2 — Retrieval and verification
Add SearXNG and public-site extraction with connection-time IP validation, redirect checks and bounded Trafilatura/BeautifulSoup processing. Isolate Playwright in a restricted network worker. Evaluate citation entailment, contradictory evidence, academic paper comparisons and one-round gap-driven retrieval on a labeled corpus.
## 0.3 — Document and data labs
Run Docling in an isolated process with time, memory and page limits. Preserve page provenance. Index chunks with local Sentence Transformers and Qdrant, scope retrieval to a workspace and evaluate recall. Analyze uploaded CSV with Pandas, NumPy, SciPy and Scikit-learn. Add Plotly exploration and Cytoscape.js evidence graphs.
## 0.4 — Authoring and conversations
Add TipTap editing, report revision history, claim-level critic/reviser, context-aware follow-ups, and verified HTML, DOCX and PDF export. Compare exports against canonical report snapshots.
## 1.0 — Operational validation
Add model inventory, explicit local download management, benchmark datasets, migration/restore tests, installer tests, dependency updates and threat review. Validate Windows hardware inference and failure recovery before production designation.


## First release status — 4 December 2026

| Requested capability | Delivered in 0.1 | Remaining acceptance work |
|---|---|---|
| 1–3. Autonomous research, planning and parallelism | LangGraph routes a selected scope through discovery, ranking and verification. Three academic connectors run concurrently. | Model-generated subquestions, provider rate scheduling and broader planning evaluation. |
| 4. Content extraction | SearXNG JSON integration and bounded, IP-pinned HTTPS retrieval with Trafilatura. BeautifulSoup cleans academic abstracts. | Live SearXNG deployment, supported redirect handling and isolated Playwright rendering. |
| 5. Academic discovery and comparison | Crossref and arXiv returned real abstracts. Europe PMC connector is implemented. | Live Europe PMC request timed out on this host. Structured paper comparison and deduplication by publication identity are pending. |
| 6–7. Verification and gaps | Exact excerpt provenance, source-ID checks and one academic expansion when fewer than two matching sources are found. | Semantic entailment, contradiction checks and evaluation of gap coverage. |
| 8–9. RAG and document intelligence | Local lexical passage ranking over pasted text, TXT and Markdown. | Sentence Transformers, local Qdrant indexes, Docling PDF ingestion, OCR and page-level citations. |
| 10–12. Graphs, reporting and revision | Cytoscape.js links the inquiry, sources and cited claims. Reports include evidence, citations and gaps. One local model revision is permitted after invalid citations. | Entity relations, systematic criticism and long-form multi-section synthesis. |
| 13. Follow-up conversations | Linked follow-ups reuse the parent question, model and saved source passages locally. The original brief stays accessible. | Multi-turn context beyond the immediate parent. |
| 14–15. Statistics and visualization | Local CSV summary, pairwise linear fit, Spearman correlation and Plotly scatter exploration. | Wider statistical workflows and user-selected model fitting. |
| 16–17. Workspaces and editor | One persistent workspace, latest-100 history, TipTap rich-text drafts with optimistic concurrency and separate draft downloads. | Multiple named workspaces, retention controls and revision history. |
| 18. Exports | Direct Markdown, HTML and DOCX downloads. Browser print stylesheet for Save as PDF. | Print-to-PDF pagination and visual export regression coverage. |
| 19–20. Models and benchmarking | Local Ollama inventory and selection. CLI benchmark measures top-1 accuracy and mean reciprocal rank on six hand-labeled retrieval cases. | In-app downloads, model lifecycle controls, held-out datasets and generation quality scoring. |
| 21–22. Monitoring and offline research | Pollable live events, terminal states, cancellation, restart recovery, offline local document briefs. | Streaming tokens, finer timing metrics and large collections. |

### Verification record
- Thirteen automated tests passed on Windows, covering the local graph and HTTP API, validation, cancellation, bounded recursion, model-output revision using a test double, retrieval policy, CSV statistics, SQLite persistence and export contents.
- TypeScript checks and the production Vite build passed. Windows setup and startup scripts were exercised. GitHub Actions is configured and awaits its first remote run.
- Browser checks covered a completed offline inquiry, exact citation text, persisted history, theme switching, live academic discovery and the Plotly data lab. The academic check returned five Crossref and five arXiv abstracts and exposed the Europe PMC timeout.
- A direct safe HTTPS extraction against example.org succeeded. Docker was unavailable for a full SearXNG deployment check.
- The six-case lexical regression benchmark yielded top-1 accuracy 1.0 and mean reciprocal rank 1.0. These simple cases do not estimate broad research accuracy.
- Single-process, loopback deployment is the supported operating mode. Data is plaintext under the user's OS account. A production audit, independent privacy review and load test remain pending.

### Windows GPU acceptance — 5 December 2026
Ollama 0.40.21 and qwen3:1.7b were installed with user approval. Initial model requests exceeded the original read timeout. The released connector requests schema-constrained claims and permits up to 240 seconds per local generation. The entire model-backed run is bounded at 540 seconds. The final browser inquiry completed with the correct latitude range, a source identifier and the exact supporting quotation. Ollama reported 100% GPU placement and 4,096 context tokens on the RTX 3050 Laptop GPU.

The browser also verified that a saved TipTap edit persisted after reopening and that a subsequent edit exposed the saved status and draft download links. These are acceptance checks using a dedicated local test database.
