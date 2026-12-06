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

## 0.2 — Offline library and retrieval

- Added named workspaces with scoped history, documents, drafts and Qdrant indexes. Workspace names and IDs route requests to distinct local databases under the data directory.
- Added bounded Docling Parse PDF text extraction, basic DOCX paragraph and table extraction, and durable text imports. The Windows parser worker has a process memory limit, deadline and document size limits. Verified real two-page PDF import and a page 2 citation in the browser. OCR and advanced layout reconstruction remain open.
- Added optional MiniLM Sentence Transformers retrieval and persistent Qdrant collections scoped to selected documents. A Windows browser test resolved a paraphrased query about a bike to the bicycle passage on page 2.
- Added model-assisted public query planning and individual claim review after quotation checks. In a local smoke check, the model accepted a supported quantity and rejected a contradictory color. This check does not establish general verifier accuracy.
- Added side-by-side academic comparison using verbatim method, finding and limitation cues. Europe PMC returned five abstracts in a live connector retry. Full-text comparison, duplicate detection and held-out evaluation remain open.
- Added a Playwright fallback that renders one previously retrieved HTML snapshot in a fresh offline context and blocks external resource requests. A local fixture verified rendering of inline script content. Sites that require remote JavaScript or additional network requests may yield limited evidence.
- Added direct PDF downloads of reports and drafts using the installed browser. The application reports when SearXNG is offline. Docker is optional and was left out of this Windows setup at the user's request.
- Remaining production work includes multi-turn context beyond the parent inquiry, model lifecycle controls, OCR, broader benchmark coverage, and independent security and load testing. GitHub publication and live Docker-backed SearXNG verification remain pending.

### Verification on Windows — 5 December 2026
Seventeen automated tests and the production frontend build passed. The browser created a named workspace and completed a local inquiry. An automated isolation check confirmed the default workspace could not list or open that inquiry. Both live PDF download endpoints returned a valid PDF, and Docling Parse recovered the expected cited text from each file. The browser showed the web search scope disabled while SearXNG was offline.

## Follow-up — OCR and model controls

- PDF pages without embedded text are rasterized at a bounded resolution and recognized on the CPU with packaged OCR weights. The existing Windows process limit and import deadline apply. OCR citations preserve page numbers. Clean printed scans are the current acceptance case. Mixed pages with an existing text layer use that layer, and handwriting and complex layout have not been evaluated.
- The Ollama panel shows installed and loaded models, GPU memory use, two downloadable local model choices, progress, cancellation and unload. The download endpoint accepts only the listed models. The app does not delete model files.
- The automated suite passed 18 tests. Browser testing verified import and a page-level citation from an image-only PDF, then checked the already-installed Qwen3 model against the registry. A live API check verified unloading it from memory while its weights remained installed. Fresh multi-gigabyte downloads and cancellation during transfer were not exercised in this pass.
- Deeper full-text academic comparison, broader accuracy evaluation and production security review remain open. General web search continues to require a separate SearXNG service.

## 0.3 — Public Windows release

- Academic comparison now merges duplicate DOIs and requests up to three open-access Europe PMC articles selected from relevant results. Comparison excerpts show their source sections and full-text links. A live connector check read sections from a public article, a second article timed out, and a browser run verified comparison with labeled abstract fallback. Full text across other providers and paywalled papers are outside the current retrieval path.
- Follow-ups use up to four previous completed questions and their cited passages within the current workspace. Draft history retains previous saves and opens a selected revision as an unsaved draft. Saving it creates another revision.
- Twenty-one automated tests and the Windows production build passed. New coverage includes XML entity rejection, full-text source provenance, saved draft revisions, and progress and cancellation handling against an Ollama test stream. Previously verified live Ollama checks covered model inventory, registry check of installed weights and memory unload. An isolated Ollama service cancelled a fresh 1.4 GB model transfer after observing progress, then completed a retry and reported the installed weights.
- The local review benchmark uses eight labeled cases with supported, contradicted and insufficient claims. The released Qwen3 1.7B run accepted all four supported cases and rejected all four unsupported cases. This small authored test suite does not estimate performance on arbitrary research.
- Docker remains optional and absent from the verified Windows setup. End-to-end general web discovery depends on a compatible SearXNG service. Independent security, long-running load and multilingual OCR evaluations remain open. The supported deployment is single-user on loopback.

### Public release acceptance
The browser recovered an earlier draft revision and verified a chained follow-up with evidence from two earlier inquiries. A concurrency smoke check admitted three of twelve concurrent research submissions, returned 429 for the remainder, cancelled the three admitted jobs, and served 100 concurrent history reads. This was a bounded local check.

The first Windows CI run passed from a clean checkout. The Python advisory scan identified issues in the original Starlette pin. After updating FastAPI and Starlette, all 21 tests passed and the Python advisory scan reported no known issues. The production npm audit also reported no known issues.

The public GitHub history uses the GitHub no-reply email. The local development history remains available. No research data, generated documents, model files or application credentials are in the published tree.


## 0.4 document research repair

The reported failure was present in the saved local history. The model-backed run returned eight passages and zero accepted claims. Page 7 was absent. Semantic mode had bypassed the library's lexical retrieval path. The guide also used an abbreviation in the classification heading and contained a reference to a different handout's page numbering.

- Preserve old runs and document keys. Rebuild derived indexes by version. Reimporting identical bytes into a legacy record first backs up the workspace database. Page views retain text for source verification.
- Fuse BM25 with MiniLM rankings, account for section headings, expand query terms and abbreviations grounded in the document, and use contents entries to find their target pages. Retain adjacent children when a relevant page spans chunks. A separately installed offline cross-encoder is optional.
- Generate direct answer paragraphs, resolve quoted spans, review entailment, check relevance, and allow one corrective pass. Counted classification tables and labeled definitions supply verifiable facts. Store the answer outcome separately from job completion.
- Keep diagnostic traces opt-in and private. They record the retrieval pool selected for the writer, model inputs and outputs, citation checks, semantic verdicts, gaps, timing and token counts. The normal server leaves tracing disabled.
- Test old and fresh transcripts, table provenance, irrelevant evidence, malformed output, wrong document locations, history preservation and page preview. Score reference-page recall, expected concepts, and quote resolution using a local labeled manifest.

### Evaluation boundaries

Layout recovery is heuristic. Ragged table continuations, rotated text, unusual columns, poor scans and multilingual layouts need further evaluation. The page preview displays the extracted transcript. Legacy imports need the source file to recover new layout coordinates. The optional cross-encoder interface was exercised with a tiny locally generated test model; ranking quality with independent pretrained rerankers is unmeasured.

Entailment and answer coverage are separate judgments. A verifier can accept a paraphrase that loses a qualification, and a relevance reviewer can request more detail than a question requires. A grounded result can therefore display **Partial answer**. A separate installed Ollama reviewer is configurable. A dedicated NLI checkpoint has not been evaluated. The tests below concern one study guide and independently authored fixtures.


### Windows release-candidate acceptance — 6 December 2026

The final isolated Edge run imported the original 26-page study guide, selected semantic search and Qwen3 4B Instruct, submitted each question through the UI, waited for the saved result, and opened its source-page preview. All five answers retrieved the expected pages and contained the expected core concepts. Each cited span resolved in the stored evidence. These measures test retrieval and quotation provenance. Manual reading also identified overbroad qualifiers.

| Question | Expected pages | Returned answer checked against the guide | UI outcome | Seconds |
| --- | --- | --- | --- | ---: |
| Seven ASTM categories | 7 | Named all seven entries in the classification table | Partial answer | 77.5 |
| Selective laser sintering | 12 | Explained scanning and fusing a powder bed layer by layer | Partial answer | 47.2 |
| SLA compared with FDM | 8, 10 | Distinguished laser-cured resin from heated filament deposited through a nozzle | Partial answer | 83.8 |
| Types of slicing | 5 | Distinguished uniform thickness from geometry-dependent adaptive thickness | Partial answer | 42.9 |
| Laminated object manufacturing | 11 | Covered large parts, sheet cost, material removal, enclosed geometry and bonding | Partial answer | 45.1 |

For the original broad question, a separate Edge run on the existing legacy import returned all three feedstock forms and all seven ASTM categories from page 7. The original failed inquiry remained in history. An independent two-page sensor PDF returned both requested sensor classes and opened the supporting page in 21.5 seconds using Qwen3 1.7B.

The reviewer requested extra examples or comparison dimensions for all five study-guide answers. Manual review found that the SLS answer dropped a qualification about supports and the LOM answer generalized inexpensive sheet stock beyond the guide's wording (“in some systems”). A citation match alone cannot detect either change.

Both installed models were exercised on three matched questions during development. In that comparison the 4B model listed the seven ASTM classes directly; the 1.7B response mixed feedstock and process terminology and added an unsupported binder-jetting detail. Both reviewers passed four positive and four negative authored entailment cases, including zero false rejections. These eight cases did not expose the errors seen on the real PDF.

The initial 6,144-token 4B trial sometimes exhausted its output budget. The accepted local configuration uses 4,096 context tokens and a configurable 1,200-token generation ceiling. Ollama reported 34% CPU / 66% GPU placement for the 4B model. Peak device-wide memory in 100 samples across development runs was 2,364 MiB on the 4,096 MiB RTX 3050 Laptop. End-to-end timings include local embedding search, model loading, review and retries. The smaller model remains selectable; choosing an answer format prefers the installed 4B instruct model.

All 32 automated tests passed on Windows. The production TypeScript/Vite build passed. The optional Plotly bundle still exceeds Vite's 500 kB chunk warning threshold. Private PDFs, research histories and traces were excluded from commits.

### Follow-up verification repair

Coverage now grades the question as asked and checks a proposed omission before lowering the grade. Requests for both benefits and drawbacks require an answer span for each. A failed revision preserves the grade of the verified answer that is kept.

The verifier checks cited passage context for common scope restrictions. If a generated statement loses one, the verifier can substitute the qualified source wording, validate its citation, and review the result again. The checks target a limited set of wording patterns. Paraphrases can still change scope in ways the verifier misses.

All 37 automated tests passed. The local Qwen3 4B Instruct verifier passed 12 authored cases, including qualified paraphrases and two unsupported generalizations.

In two isolated Edge runs, the five acceptance questions all showed **Answer generated** and opened their source pages. The SLS answer retained “can support many overhangs” and the LOM answer retained “in some systems.” The comparison still contained an overstatement about FDM support removal. The five verdicts measure coverage of requested content and do not establish that the entailment reviewer caught every overstatement.

### RC2 conditional requirements

The verifier matches the process and operation when a cited passage says a step may be needed. Replaying the saved SLA–FDM comparison restored “FDM may require support removal” and bound it to the original page quotation. A regression test also checks a conditional answer and a mandatory step for a different process in the same passage. All 38 Windows tests and the production frontend build passed. The check covers explicit requirement wording and still relies on local semantic review for other paraphrases.

### Direct questions about universal requirements

The saved study-guide run returned **Insufficient evidence** for “Does FDM always require support removal?” A fresh PDF import in Edge with semantic search and local Qwen3 4B Instruct returned **Answer generated**. The displayed answer was “FDM may require support removal.” Its citation opened page 16 and preserved the PDF line break in the quotation.

For questions of the form “Does X always require/need Y?”, the retriever looks for an explicit statement about the same subject and operation in the selected document chunks. A matched clause supplies a candidate even when the writer would otherwise return an empty answer. Citation, entailment and coverage checks still apply. Other phrasings and conflicting matches use the ordinary research workflow. The Windows suite passed all 43 tests, including irrelevant subjects, longer object phrases, conflicting matches and a retrieval miss.

### Web, document and load verification

- A GitHub-hosted Linux runner started the bundled SearXNG Compose service, queried its JSON endpoint through the NOESIS web reader and extracted nonempty text from a public page. Search availability depends on upstream engines. Windows document research continues to run directly on the PC. [Integration run](https://github.com/aditya-madhu/noesis-ai/actions/runs/47636522003)
- On Windows, an English question about an authored French scan initially retrieved the correct OCR text but produced an empty answer. The existing corrective pass now requests one answer with one source and permits abstention. In Edge, Qwen3 4B Instruct answered that the Oriole sensor measures wind speed and opened the scanned page. An unsupported question about its housing color returned **Insufficient evidence**. The manufacturing guide still returned three material forms and all seven process categories.
- The local 4B reviewer classified all 18 labeled statements correctly, including threshold, sample scope and average-versus-universal cases. All 44 backend tests passed. These authored examples cover specific regressions.
- A five-minute Windows loopback run using six readers and one writer completed 8,184 history reads and 137 extractive research inquiries. The 95th-percentile history read took 23.5 ms. This workload measures the local API and storage. GPU saturation and overnight operation remain unmeasured.
- A two-page Spanish scan exposed a second failure. The writer returned a bare number and the reviewer rejected it. The retry now requests a standalone sentence, and the reviewer compares meanings across languages. The rerun answered “The Alba mill wheel has 12 blades” with the OCR transcript on page 2. These clean scans do not establish accuracy on noisy or complex layouts.
- The Python lockfile advisory check and production frontend advisory check reported no known vulnerabilities. Bandit reported no medium- or high-severity findings in the backend. An independent security review requires an external reviewer and remains open.

### Stable upgrade rehearsal

The Windows rehearsal runs the tagged v0.3.0 backend with the installed Python environment, creates a named workspace through its API, imports a two-page PDF, saves a research run and edits the report twice. It closes the old application and starts the candidate against a copy. The first rehearsal found a missing source-page button: old evidence records contained a title and quotation without a document ID.

The reader now resolves an old citation only when its filename, page label and quotation match exactly one page in the same workspace. This leaves the original stored report intact. The rehearsal checks the original run, draft, earlier revision, edited HTML, isolation, repeated document import and pre-reprocessing backup. The optional Edge step opens the old inquiry and reads its cited page. Run `python scripts/check_upgrade.py --browser` from a built checkout with the v0.3.0 Git tag available. Windows CI runs the API rehearsal.

The maintainer waived the external security review for v0.4.0. The release records internal checks, including parameterized workspace-scoped citation resolution, ambiguous-match regression coverage and a Bandit backend scan. Supported deployment is single-user on loopback. Docker remains optional.

### Degraded scan regression

A synthetic three-page PDF covers skew with blur, a faded noisy photocopy, and an upside-down page, all JPEG-compressed. OCR preserved the three quantities but joined words. With semantic search off, lexical search missed the correct first page for all three questions. The retriever now recognizes multiple matching query terms in joined OCR words while preserving the cited source text. All three first-page checks passed after the fix. In Edge with local Qwen3 4B Instruct, the answers were 37 tiles (page 1), 82 meters (page 2), and 46 boxes (page 3). Each source page opened. Run `python scripts/check_degraded_scans.py` to repeat the import and ranking checks. The corpus uses printed English text.

The optional NVIDIA endurance benchmark runs repeated local model-backed inquiries in a temporary workspace. Use `python scripts/check_gpu_soak.py results.jsonl` for eight hours, or append `--summary` to score a saved log. The benchmark uses the NVIDIA driver utility and local Ollama.

On December 6, 2026, the maintainer requested an early stop. Over 32.1 minutes, all 414 completed inquiries returned the expected count with a matching quotation, and Ollama reported GPU memory allocated to Qwen3 4B Instruct for every inquiry. Median inquiry time was 4.53 seconds. On the RTX 3050 Laptop GPU, sampled device-wide peaks were 95% utilization, 2,339 MiB memory and 56.44 °C. Eight-hour endurance remains unverified.
