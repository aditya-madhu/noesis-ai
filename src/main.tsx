import { AnswerParagraph } from "./AnswerParagraph";
import { ModelManager } from "./ModelManager";
import {WorkspacePicker} from "./WorkspacePicker";
import {apiURL} from "./workspace";
import { DocumentLibrary } from "./DocumentLibrary";
import {lazy,Suspense} from "react";
import { EvidenceGraph } from "./EvidenceGraph";
import { DataLab } from "./DataLab";
import React, { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import { Field } from "./Field";
import "./style.css";

type Source = { title: string; text: string };
type Run = {
  id: string;
  question: string;
  created: string;
  status: string;
  outcome?: string;
  mode: string;
};
type Report = Run & {
  events: string[];
  result: {
    outcome?: string;
    claims?: { claim: string; id: number; also?: {id:number}[] }[];
    evidence?: { title: string; url: string; id: number; quote: string; document?: string; page_index?: number }[];
    papers?: ({id:number,title:string,coverage?:string,full_text_url?:string} & Partial<Record<"method"|"finding"|"limitation"|"method_section"|"finding_section"|"limitation_section",string>>)[];
    gaps?: string[];
    parent_id?: string;
    model?: string;
  };
};
type View = "Studio" | "Run history" | "Local models" | "Data lab";
async function api(path: string, body?: unknown) {
  const r = await fetch(
    apiURL("/api/" + path),
    body === undefined
      ? {}
      : {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body),
        },
  );
  if (!r.ok) {
    const e = await r.json();
    throw Error(
      typeof e.detail === "string"
        ? e.detail
        : "Review the question and source limits.",
    );
  }
  return r.json();
}
const ReportEditor=lazy(()=>import("./ReportEditor").then(m=>({default:m.ReportEditor})));
function App() {
  const [webAvailable,setWebAvailable] = useState(false);
  useEffect(()=>{api("search-service").then(s=>setWebAvailable(s.available)).catch(()=>setWebAvailable(false))},[]);
  const [documents,setDocuments] = useState<string[]>([]);
  const [style,setStyle] = useState("Extractive Evidence");
  const [semantic,setSemantic] = useState(false);
  const [preview,setPreview] = useState<{id:number,text:string}|null>(null);
  const [editing,setEditing]=useState(false);
  const [followup, ask] = useState("");
  const [view, go] = useState<View>("Studio"),
    [theme, setTheme] = useState(
      localStorage.getItem("noesis-theme") || "dark",
    );
  const [mode, setMode] = useState("local"),
    [question, setQuestion] = useState(""),
    [notes, setNotes] = useState(""),
    [files, setFiles] = useState<Source[]>([]);
  const [models, setModels] = useState<{
      models: string[];
      available: boolean;
    }>({ models: [], available: false }),
    [model, setModel] = useState("");
  const [runs, setRuns] = useState<Run[]>([]),
    [id, select] = useState(""),
    [report, setReport] = useState<Report | null>(null),
    [busy, setBusy] = useState(false),
    [error, fail] = useState("");
  const refresh = () => api("runs").then(setRuns);
  const inventory = () =>
    api("models")
      .then(setModels)
      .catch((e) => fail(e.message));
  useEffect(() => {
    document.documentElement.dataset.theme = theme;
    localStorage.setItem("noesis-theme", theme);
  }, [theme]);
  useEffect(() => {
    refresh().catch((e) => fail(e.message));
    inventory();
  }, []);
  useEffect(() => {
    if (!id) return;
    let active = true,
      timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try {
        const r = await api("runs/" + id);
        if (!active) return;
        setReport(r);
        if (r.status === "running") timer = setTimeout(poll, 600);
        else await refresh();
      } catch (e) {
        if (active) fail(String(e));
      }
    }
    poll();
    return () => {
      active = false;
      clearTimeout(timer);
    };
  }, [id]);
  function nav(v: View) {
    go(v);
    select("");
    setReport(null);
    fail("");
    if (v === "Run history") refresh().catch((e) => fail(e.message));
  }
  function open(key: string) {
    setPreview(null);
    setEditing(false);
    setReport(null);
    select(key);
    go("Studio");
    fail("");
  }
  async function start(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    fail("");
    try {
      const sources = [...files];
      if (notes.trim()) sources.push({ title: "Workspace notes", text: notes });
      const r = await api("runs", {
        question,
        mode,
        model: style === "Extractive Evidence" ? "" : model,
        style,
        documents: mode === "local" ? documents : [],
        semantic: mode === "local" && documents.length > 0 && semantic,
        sources: mode === "local" ? sources : [],
      });
      open(r.id);
    } catch (e) {
      fail(String(e));
    } finally {
      setBusy(false);
    }
  }
  async function attach(list: FileList | null) {
    try {
      const chosen = Array.from(list || []);
      if (files.length + chosen.length > 9)
        throw Error("Attach up to nine files.");
      const incoming = await Promise.all(
        chosen.map(async (f) => {
          if (f.size > 120000 || !/(\.txt|\.md)$/i.test(f.name))
            throw Error(
              "Choose text or Markdown files up to 30,000 characters.",
            );
          const text = await f.text();
          if (!text.trim() || text.length > 30000)
            throw Error("Each document needs 1–30,000 characters.");
          return { title: f.name, text };
        }),
      );
      setFiles([...files, ...incoming]);
      fail("");
    } catch (e) {
      fail(String(e));
    }
  }
  const history = (limit: number) => (
    <section className="panel">
      <header>
        <h2>Research runs</h2>
        <span className="meta">{runs.length} saved</span>
      </header>
      {runs.length ? (
        runs.slice(0, limit).map((r) => (
          <button className="runrow" key={r.id} onClick={() => open(r.id)}>
            <span>{r.question}</span>
            <small>
              {r.outcome ?? r.status} · {r.created.slice(0, 10)}
            </small>
          </button>
        ))
      ) : (
        <p className="muted">
          Completed research and agent activity will appear here.
        </p>
      )}
    </section>
  );
  return (
    <div className="shell">
      <aside>
        <div className="brand">
          <i aria-hidden="true">N</i> NOESIS
        </div>
        <WorkspacePicker/>
        <nav>
          {(
            ["Studio", "Run history", "Local models", "Data lab"] as View[]
          ).map((v, i) => (
            <button
              className={v === view ? "active" : ""}
              onClick={() => nav(v)}
              key={v}
            >
              <b aria-hidden="true">{["◈", "◷", "▦", "∿"][i]}</b>
              {v === "Studio" ? "Research studio" : v}
            </button>
          ))}
        </nav>
        <footer>
          <span className="dot" /> Local workspace<small>NOESIS / v0.4 RC2</small>
        </footer>
      </aside>
      <main>
        <div className="top">
          <span>
            Workspace <em>/</em>{" "}
            <strong>{view === "Studio" ? "Research studio" : view}</strong>
          </span>
          <button onClick={() => setTheme(theme === "dark" ? "light" : "dark")}>
            {theme === "dark" ? "☼  Light" : "☾  Dark"}
          </button>
        </div>
        <div className="content">
          {error && (
            <p className="alert" role="alert">
              {error}
            </p>
          )}
          {view === "Studio" && !id && (
            <>
              <div className="hero">
                <div>
                  <span className="kicker">
                    <i /> RESEARCH WORKSPACE
                  </span>
                  <h1>Research studio</h1>
                  <p>Beyond Search. Into Understanding.</p>
                </div>
                <Field />
              </div>
              <div className="columns">
                <form className="panel" onSubmit={start}>
                  <header>
                    <h2>New inquiry</h2>
                    <span className="meta">Research brief</span>
                  </header>
                  <label htmlFor="question">Research question</label>
                  <textarea
                    id="question"
                    required
                    minLength={3}
                    maxLength={600}
                    value={question}
                    onChange={(e) => setQuestion(e.target.value)}
                    placeholder="What would you like to understand?"
                    rows={3}
                  />
                  <fieldset>
                    <legend>Research scope</legend>
                    <div className="scopes">
                      {[
                        ["local", "Local documents", "Private · offline"],
                        ["academic", "Academic search", "Three public indexes"],
                        ["web", "Web search", webAvailable ? "Local SearXNG" : "SearXNG offline"],
                      ].map(([k, t, s]) => (
                        <label
                          key={k}
                          className={mode === k ? "choice selected" : "choice"}
                        >
                          <input
                            type="radio"
                            disabled={k==="web" && !webAvailable}
                            name="scope"
                            checked={mode === k}
                            onChange={() => {setMode(k);setStyle(model ? (k==="academic" ? "Academic Research" : k==="web" ? "Deep Research" : "Quick Answer") : "Extractive Evidence")}}
                          />
                          <span>
                            {t}
                            <small>{s}</small>
                          </span>
                        </label>
                      ))}
                    </div>
                  </fieldset>
                  {mode === "local" ? (
                    <>
                      <DocumentLibrary selected={documents} select={setDocuments} semantic={semantic} setSemantic={setSemantic}/>
                      <label htmlFor="notes">Source material</label>
                      <textarea
                        id="notes"
                        required={!files.length && !documents.length}
                        rows={3}
                        maxLength={30000}
                        placeholder="Paste a passage or attach a document below…"
                        value={notes}
                        onChange={(e) => setNotes(e.target.value)}
                      />
                      <label className="upload">
                        ＋ Attach TXT or Markdown
                        <input
                          type="file"
                          multiple
                          accept=".txt,.md"
                          onChange={(e) => {
                            attach(e.target.files);
                            e.target.value = "";
                          }}
                        />
                      </label>
                      {files.map((f, i) => (
                        <button
                          type="button"
                          key={i}
                          onClick={() =>
                            setFiles(files.filter((_, j) => i !== j))
                          }
                        >
                          Remove {f.title}
                        </button>
                      ))}
                    </>
                  ) : (
                    <p className="muted">
                      {mode === "academic"
                        ? "Only your question is sent to Crossref, arXiv and Europe PMC."
                        : "Your local SearXNG instance sends the question to its search engines. Up to three public pages are read."}
                    </p>
                  )}
                  <div className="actions">
                    <label>Answer format<select value={style} onChange={e=>{setStyle(e.target.value);if(e.target.value==="Extractive Evidence") setModel("");else if(!model) setModel(models.models.includes("qwen3:4b-instruct") ? "qwen3:4b-instruct" : models.models[0] ?? "")}}>
                      {["Quick Answer","Detailed Explanation","Document Chat","Deep Research","Academic Research","Extractive Evidence"].filter(v=>(v!=="Academic Research" || mode==="academic") && (v!=="Document Chat" || mode==="local")).map(v=><option key={v} disabled={v!=="Extractive Evidence" && !models.models.length}>{v}</option>)}
                    </select></label>
                    <label>
                      Synthesis
                      <select
                        value={model}
                        onChange={(e) => {setModel(e.target.value);if(!e.target.value)setStyle("Extractive Evidence");else if(style==="Extractive Evidence")setStyle(mode==="academic" ? "Academic Research" : "Quick Answer")}}
                      >
                        <option value="">Extractive brief</option>
                        {models.models.map((m) => (
                          <option key={m}>{m}</option>
                        ))}
                      </select>
                    </label>
                    <button className="primary" disabled={busy}>
                      {busy ? "Starting…" : "Start research"}
                    </button>
                  </div>
                </form>
                <div className="side">
                  <section className="panel">
                    <header>
                      <h2>Research pipeline</h2>
                    </header>
                    {[
                      ["Plan", "Select sources for the inquiry"],
                      ["Retrieve", "Rank matching passages"],
                      ["Verify", "Check quotes and citations"],
                    ].map(([t, s], i) => (
                      <div className="stage" key={t}>
                        <i>{["◇", "⌕", "✓"][i]}</i>
                        <div>
                          {t}
                          <small>{s}</small>
                        </div>
                      </div>
                    ))}
                  </section>
                  {history(3)}
                </div>
              </div>
            </>
          )}
          {view === "Data lab" && <DataLab theme={theme} />}
          {view === "Run history" && (
            <>
              <h1>Run history</h1>
              {history(100)}
            </>
          )}
          {view === "Local models" && (
            <>
              <h1>Local models</h1>
              <ModelManager inventory={models} refresh={inventory}/>
            </>
          )}
          {view === "Studio" && id && (
            <>
              <button onClick={() => nav("Studio")}>‹ Research studio</button>
              {report ? (
                <>
                  <h1 className="reporttitle">{report.question}</h1>
                  {report.status==="complete" && <button className="editbutton" onClick={()=>setEditing(true)} disabled={editing}>Edit report draft</button>}
                  {editing && <Suspense fallback={<p>Opening editor…</p>}><ReportEditor key={id} id={id}/></Suspense>}
                  <div className="columns">
                    <section className="panel">
                      <header>
                        <h2>{report.result.claims?.length ? "Answer" : "Evidence brief"}</h2>
                        <span className="meta">{report.result.outcome ?? report.status}</span>
                      </header>
                      {report.result.parent_id && <button onClick={()=>open(report.result.parent_id!)}>Open parent inquiry</button>}
                      {report.result.claims?.map((claim,i) => <AnswerParagraph key={i} claim={claim}/>)}
                      {!!report.result.gaps?.length && <aside><h3>Verification notes</h3>{report.result.gaps.map(g=><p key={g}>{g}</p>)}</aside>}
                      {!!report.result.evidence?.length && <h3>Supporting evidence</h3>}
                      {!!report.result.papers?.length && <details><summary>Compare academic papers</summary><div className="tablewrap"><table>
                        <thead><tr>{["Paper","Method","Finding","Limitation"].map(t=><th key={t}>{t}</th>)}</tr></thead>
                        <tbody>{report.result.papers.map(p=><tr key={p.id}><th>[S{p.id}] {p.title}<small>{p.coverage ?? "Abstract only"}</small>{p.full_text_url && <a href={p.full_text_url} target="_blank" rel="noreferrer">Full text</a>}</th>{(["method","finding","limitation"] as const).map(field=><td key={field}>{p[field] || "No matching passage"}{p[field] && <small>{p[`${field}_section` as const] ?? "Abstract"}</small>}</td>)}</tr>)}</tbody></table></div></details>}
                      {report.result.evidence?.map((e) => (
                        <article key={e.id} id={`source-${e.id}`}>
                          <small>SOURCE {e.id}</small>
                          <h3>{e.title}</h3>
                          <blockquote>{e.quote}</blockquote>
                          {e.document && e.page_index && <button type="button" onClick={async()=>{
                            if(preview?.id===e.id){setPreview(null);return}
                            try{const page=await api(`library/${e.document}/page/${e.page_index}`);setPreview({id:e.id,text:page.text})}
                            catch(err){fail(String(err))}
                          }}>{preview?.id===e.id ? "Close page" : "Read source page"}</button>}
                          {preview?.id===e.id && <pre style={{whiteSpace:"pre-wrap"}}>{preview.text}</pre>}
                          {/^https?:\/\//i.test(e.url) && (
                            <a href={e.url} target="_blank" rel="noreferrer">
                              Open publication
                            </a>
                          )}
                        </article>
                      ))}

                      {report.status==="complete" && !!report.result.evidence?.length && <form className="followup" onSubmit={async e=>{
                        e.preventDefault();setBusy(true);fail("");
                        try{const next=await api("runs",{question:followup,parent_id:id,model:report.result.model||""});ask("");open(next.id)}
                        catch(e){fail(String(e))}finally{setBusy(false)}
                      }}><label htmlFor="followup">Follow up on this evidence</label>
                      <textarea id="followup" rows={2} required minLength={3} maxLength={600} value={followup} onChange={e=>ask(e.target.value)} />
                      <button disabled={busy}>Research follow-up</button></form>}
                      {report.status === "complete" && (
                        <div className="exports">
                          <a
                            className="download"
                            href={apiURL("/api/runs/" + id + "/markdown")}
                          >
                            Download Markdown
                          </a>
                          {["pdf", "html", "docx"].map((fmt) => (
                            <a
                              key={fmt}
                              href={apiURL("/api/runs/" + id + "/export/" + fmt)}
                            >
                              {fmt.toUpperCase()}
                            </a>
                          ))}
                          <button onClick={() => window.print()}>
                            Print
                          </button>
                        </div>
                      )}
                    </section>
                    <div>
                      <section className="panel">
                        <header>
                          <h2>Agent activity</h2>
                        </header>
                        {report.events.map((s, i) => (
                          <p key={i} className="event">
                            {s}
                          </p>
                        ))}
                        {report.status === "running" && (
                          <button
                            onClick={() =>
                              api("runs/" + id + "/cancel", {})
                                .then(setReport)
                                .catch((e) => fail(e.message))
                            }
                          >
                            Cancel research
                          </button>
                        )}
                      </section>
                      {report.status === "complete" &&
                        !!report.result.evidence?.length && (
                          <EvidenceGraph
                            question={report.question}
                            evidence={report.result.evidence}
                            claims={report.result.claims ?? []}
                            theme={theme}
                          />
                        )}
                    </div>
                  </div>
                </>
              ) : (
                <p>Loading research…</p>
              )}
            </>
          )}
        </div>
      </main>
    </div>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
