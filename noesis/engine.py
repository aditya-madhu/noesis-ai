import asyncio
import re
import json
from . import retrieval, citations, diagnostics, tables
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from . import providers, review, web, full_text
from .comparison import compare
from .requirements_qa import direct_answer

STOP = set("a an the of in for how what why which is are and do does to on with from can about".split())


def terms(text):
    return set(re.findall(r"[^\W_]+", text.casefold())) - STOP


def rank(question, sources):
    passages = []
    for source in sources:
        for fragment in re.split(r"(?<=[.!?])\s+|[\r\n]+",source["text"]):
            for start in range(0,len(fragment),850):
                text = fragment[start:start+850].strip()
                if text:
                    passages.append(dict(source,text=text))
    return retrieval.hybrid(question,passages,[],limit=8)


def validate(claims, evidence):
    return citations.verify(claims if isinstance(claims,list) else [], evidence)[0]


class State(TypedDict, total=False):
    style: str
    outcome: str
    question: str
    plan: dict
    papers: list
    semantic_hits: list
    context: str
    mode: str
    reviewer: str
    model: str
    sources: list
    evidence: list
    claims: list
    rounds: int
    gaps: list
    direct: tuple[dict, str] | None


def workflow(log):
    async def plan(s):
        queries = {}
        if s["model"] and (s["mode"] != "local" or any(i.get("document") for i in s["sources"])):
            try:
                queries = await review.plan(s["model"], s["question"])
                log("Search plan: " + queries["search"])
            except Exception:
                log("Planner unavailable. Using the original research question.")
        diagnostics.event("plan",question=s["question"],intent="classification" if retrieval.GROUPS[0] & set(retrieval.words(s["question"])) else s.get("style","question"),queries=queries,expanded=sorted(retrieval.expansion(s["question"])))
        return {"plan": queries}

    async def discover(s):
        query = s["plan"].get("search", s["question"])
        sources = list(s["sources"])
        gaps = []
        plans = {"academic": "three academic indexes", "local": "local documents", "web": "local SearXNG search"}
        log("Planner selected " + plans[s["mode"]])
        if s["mode"] == "web":
            pages, skipped = await web.search(query)
            sources.extend(pages)
            log(f"Web reader extracted {len(pages)} pages")
            if skipped:
                gaps.append(f"{skipped} search results could not be safely retrieved or extracted.")
        if s["mode"] == "academic":
            results = await asyncio.gather(*(p(query) for p in
                (providers.crossref, providers.arxiv, providers.europe)), return_exceptions=True)
            for name, result in zip(("Crossref", "arXiv", "Europe PMC"), results):
                if isinstance(result, Exception):
                    gaps.append(name + " unavailable (" + type(result).__name__ + ")")
                else:
                    sources.extend(result)
                    log(f"{name} returned {len(result)} abstracts")
            if all(isinstance(r, Exception) for r in results):
                raise RuntimeError("All academic providers failed. Check network connectivity.")
        return {"sources": full_text.deduplicate(sources) if s["mode"] == "academic" else sources,
                "gaps": gaps, "rounds": 1}

    async def retrieve(s):
        direct = direct_answer(s["question"], s["sources"]) if s["mode"] == "local" else None
        if any(i.get("document") for i in s["sources"]) or s.get("semantic_hits"):
            evidence = await retrieval.retrieve(s["question"], s["sources"], s.get("semantic_hits", []),
                budget=min(11000, (providers.context_size()-1600)*2) - (len(direct[0]["quote"]) if direct else 0),
                extra=s["plan"].get("search",""))
        else:
            evidence = rank(s["question"], s["sources"])
        comparisons = tables.definitions(s["question"],s["sources"])
        if comparisons:
            evidence = [dict(item,id=i) for i,item in enumerate(comparisons+evidence,1)][:12]
        if direct:
            evidence = prioritize(direct, evidence)
        diagnostics.event("retrieval", evidence=evidence)
        if not evidence and s.get("context"):
            evidence = rank(s["context"], s["sources"])
        log(f"Retriever selected {len(evidence)} matching excerpts")
        gaps = list(s["gaps"])
        if not evidence:
            gaps.append("No passage matched the question. Add evidence or change the search terms.")
        return {"evidence": evidence, "gaps": gaps, "direct": direct}

    def prioritize(direct, evidence):
        source, _ = direct
        others = [e for e in evidence if (e["quote"], e.get("document"), e.get("page")) !=
                  (source["quote"], source["document"], source["page"])]
        return [dict(e, id=i) for i, e in enumerate([source, *others[:11]], 1)]

    def next_stage(s):
        if (s["mode"] == "local" and not s["evidence"] and s["rounds"] == 1
                and any(i.get("document") for i in s["sources"]) and s["plan"].get("gap_search")):
            return "expand"
        if s["mode"] == "academic" and len(s["evidence"]) < 2 and s["rounds"] == 1:
            return "expand"
        return "write"

    async def expand(s):
        keywords = sorted(terms(s["question"]), key=lambda word: (-len(word), word))[:3]
        gaps = [g for g in s["gaps"] if not g.startswith("No passage matched")]
        if s["mode"] == "local":
            log("Gap detector requested one broader search of the selected documents")
            return {"rounds":2,"plan":dict(s["plan"],search=s["plan"]["gap_search"]),"gaps":gaps}
        log("Gap detector requested one broader academic search")
        extra = []
        if keywords:
            try:
                extra = await providers.crossref(s["plan"].get("gap_search", " ".join(keywords)))
            except Exception as exc:
                gaps.append("Additional Crossref search unavailable (" + type(exc).__name__ + ")")
        return {"rounds": 2, "sources": full_text.deduplicate(s["sources"] + extra), "gaps": gaps}

    async def write(s):
        claims = []
        gaps = list(s["gaps"])
        papers = []
        if s["mode"] == "academic":
            sources = [dict(item) for item in s["sources"]]
            available, requested = await full_text.enrich(sources, s["evidence"])
            log(f"Academic reader retrieved full text for {available} of {requested} open-access candidates")
            papers = compare(sources, s["evidence"], s["question"])
        evidence = s["evidence"]
        outcome = "Extractive evidence" if evidence else "Insufficient evidence"
        if s["model"] and evidence and s.get("style") != "Extractive Evidence":
            log("Writer selected a source clause for local verification" if s.get("direct")
                else "Writer requested local Ollama synthesis")
            prompt = s["question"]
            if s.get("context"):
                prompt = "Prior question: " + s["context"] + "\nFollow-up: " + prompt
            style = s.get("style","Quick Answer")
            directions = {"Quick Answer":"Be concise and answer every part.",
                          "Detailed Explanation":"Explain the principles and cite examples when available.",
                          "Document Chat":"Resolve references to the preceding inquiry using the document.",
                          "Deep Research":"Synthesize the findings, disagreements and limitations.",
                          "Academic Research":"Compare the research methods, findings and limitations."}
            prompt += "\n" + directions.get(style,"")

            feedback = []
            best_evidence = evidence
            best_gaps = []
            best_complete = False
            try:
                for attempt in range(2):
                    try:
                        if s.get("direct") and not attempt:
                            source, statement = s["direct"]
                            proposed = [{"id":evidence[0]["id"], "quote":source["quote"], "claim":statement}]
                        else:
                            proposed = await providers.synthesis(prompt, evidence, s["model"], revision=feedback)
                    except json.JSONDecodeError:
                        if attempt:
                            raise
                        feedback = [{"reason":"Invalid JSON. Return one complete short paragraph with its supporting references."}]
                        diagnostics.event("generation_retry", feedback=feedback)
                        log("Writer retried an incomplete structured response")
                        continue
                    if style in {"Deep Research","Detailed Explanation","Academic Research"} and proposed and not attempt:
                        details = await providers.synthesis(prompt+"\nAdd a separate explanation with concrete examples "
                            "or limitations from the evidence. Avoid repeating the direct answer.",evidence,s["model"])
                        seen = {r.get("claim") for r in proposed if isinstance(r,dict)}
                        proposed.extend(r for r in details if isinstance(r,dict) and r.get("claim") not in seen)
                    table = tables.classification(s["question"], evidence)
                    if table:
                        proposed = [table, *proposed]
                    if not proposed:
                        definitions = tables.definitions(s["question"],s["sources"])
                        for item in evidence:
                            if any(d["quote"] == item["quote"] and d["title"] == item["title"] for d in definitions):
                                proposed.append({"id":item["id"],"quote":item["quote"],
                                                 "claim":" ".join(item["quote"].split())})
                    cited, feedback = citations.verify(proposed, evidence)
                    diagnostics.event("citation_validation",accepted=cited,rejected=feedback)
                    reviewed = await review.supported(s.get("reviewer") or s["model"], cited, evidence, feedback)
                    if not proposed:
                        feedback.append({"code":"empty_answer", "reason":"Revision supplied no additional verified detail." if claims else "No answer generated from the retrieved evidence."})
                    coverage_checked = False
                    coverage_complete = False
                    if reviewed and any(i.get("document") for i in evidence):
                        judgment = await review.coverage(s.get("reviewer") or s["model"],s["question"],reviewed)
                        coverage_checked = True
                        coverage_complete = judgment["verdict"] == "complete"
                        if judgment["verdict"] != "complete":
                            feedback.append({"reason":judgment["verdict"],"missing":judgment.get("missing","")[:320]})
                        if judgment["verdict"] == "irrelevant":
                            reviewed = []
                    complete = coverage_complete if coverage_checked else not feedback
                    if reviewed and (complete or not claims or (not best_complete and len(reviewed) >= len(claims))):
                        claims, best_evidence = reviewed, evidence
                        best_complete = complete
                        best_gaps = [] if complete else list(feedback)
                    diagnostics.event("revision_decision",attempt=attempt+1,feedback=feedback)
                    if not feedback:
                        break
                    if attempt == 0:
                        log("Critic requested revision after checking citation and meaning")
                        if any(i.get("document") for i in evidence):
                            extra = s["plan"].get("gap_search","") + " " + " ".join(f.get("missing","") for f in feedback)
                            evidence = await retrieval.retrieve(s["question"],s["sources"],s.get("semantic_hits",[]),
                                budget=min(13000,(providers.context_size()-1600)*2)
                                - (len(s["direct"][0]["quote"]) if s.get("direct") else 0),extra=extra)
                            if s.get("direct"):
                                evidence = prioritize(s["direct"], evidence)
                            diagnostics.event("corrective_retrieval", evidence=evidence)
                if claims:
                    feedback = best_gaps
                outcome = ("Answer generated" if best_complete else "Partial answer") if claims else "Insufficient evidence"
                if feedback:
                    gaps.extend(dict.fromkeys(f.get("missing") or f["reason"] for f in feedback))
            except Exception as exc:
                outcome = ("Answer generated" if best_complete else "Partial answer") if claims else "Model failure"
                if claims:
                    gaps.extend(dict.fromkeys(f.get("missing") or f["reason"] for f in best_gaps))
                reason = "Invalid JSON" if isinstance(exc,json.JSONDecodeError) else type(exc).__name__
                diagnostics.event("model_failure",reason=reason)
                gaps.append("Local generation or review failed (" + reason + ").")
            if claims:
                evidence = best_evidence
        log("Verifier checked source identifiers and quotations")
        return {"claims":claims,"evidence":evidence,"outcome":outcome,"gaps":gaps,"papers":papers}

    graph = StateGraph(State)
    for name, fn in (("plan", plan), ("discover", discover), ("retrieve", retrieve), ("expand", expand), ("write", write)):
        graph.add_node(name, fn)
    for left, right in ((START, "plan"), ("plan", "discover"), ("discover", "retrieve"), ("expand", "retrieve"), ("write", END)):
        graph.add_edge(left, right)
    graph.add_conditional_edges("retrieve", next_stage, {"expand": "expand", "write": "write"})
    return graph.compile()

