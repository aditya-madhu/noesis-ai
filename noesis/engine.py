import asyncio
import re
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from . import providers, review, web, full_text
from .comparison import compare

STOP = set("a an the of in for how what why which is are and do does to on with from can about".split())


def terms(text):
    return set(re.findall(r"[^\W_]+", text.casefold())) - STOP


def rank(question, sources):
    query = terms(question)
    candidates = []
    seen = set()
    for item in sources:
        passages = re.split(r"(?<=[.!?])\s+|[\r\n]+", item["text"])
        best = None
        for passage in passages:
            excerpt = passage.strip()[:850]
            tokens = terms(excerpt)
            overlap = len(tokens & query)
            score = overlap / max(1, len(tokens) ** 0.3)
            if overlap and (best is None or score > best[0]):
                best = score, excerpt
        if best and best[1] not in seen:
            seen.add(best[1])
            candidates.append((best[0], {"title": item["title"], "url": item.get("url", ""),
                                          "quote": best[1]}))
    ordered = sorted(candidates, key=lambda pair: -pair[0])[:8]
    return [dict(item, id=n) for n, (_, item) in enumerate(ordered, 1)]


def validate(claims, evidence):
    quotes = {item["id"]: item["quote"] for item in evidence}
    valid = []
    for claim in claims[:12] if isinstance(claims, list) else []:
        if not isinstance(claim, dict):
            continue
        key, excerpt, statement = (claim.get(k) for k in ("id", "quote", "claim"))
        if (type(key) is int and key in quotes and isinstance(excerpt, str) and excerpt.strip()
                and excerpt in quotes[key] and isinstance(statement, str) and statement.strip()):
            valid.append({"id": key, "claim": statement[:1200], "quote": excerpt})
    return valid


class State(TypedDict, total=False):
    question: str
    plan: dict
    papers: list
    semantic_hits: list
    context: str
    mode: str
    model: str
    sources: list
    evidence: list
    claims: list
    rounds: int
    gaps: list


def workflow(log):
    async def plan(s):
        queries = {}
        if s["mode"] in ("academic", "web") and s["model"]:
            try:
                queries = await review.plan(s["model"], s["question"])
                log("Search plan: " + queries["search"])
            except Exception:
                log("Planner unavailable. Using the original research question.")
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
        evidence = rank(s["question"], s["sources"])
        if s.get("semantic_hits"):
            hits = [dict(title=h["title"], quote=h["text"], url="") for h in s["semantic_hits"]]
            combined = hits[:4] + evidence + hits[4:]
            unique = {}
            for hit in combined:
                unique.setdefault((hit["title"], hit["quote"]), hit)
            evidence = [dict(hit, id=n) for n, hit in enumerate(list(unique.values())[:8], 1)]
        if not evidence and s.get("context"):
            evidence = rank(s["context"], s["sources"])
        log(f"Retriever selected {len(evidence)} matching excerpts")
        gaps = list(s["gaps"])
        if not evidence:
            gaps.append("No passage matched the question. Add evidence or change the search terms.")
        return {"evidence": evidence, "gaps": gaps}

    def next_stage(s):
        if s["mode"] == "academic" and len(s["evidence"]) < 2 and s["rounds"] == 1:
            return "expand"
        return "write"

    async def expand(s):
        keywords = sorted(terms(s["question"]), key=lambda word: (-len(word), word))[:3]
        gaps = [g for g in s["gaps"] if not g.startswith("No passage matched")]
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
        if s["model"] and s["evidence"]:
            log("Writer requested local Ollama synthesis")
            prompt = s["question"]
            if s.get("context"):
                prompt = "Prior question: " + s["context"] + "\nFollow-up: " + prompt
            try:
                for attempt in range(2):
                    proposed = await providers.synthesis(prompt, s["evidence"], s["model"], revision=bool(attempt))
                    cited = validate(proposed, s["evidence"])
                    reviewed = await review.supported(s["model"], cited, s["evidence"])
                    if len(reviewed) > len(claims):
                        claims = reviewed
                    if not proposed or len(reviewed) == len(proposed):
                        break
                    if attempt == 0:
                        log("Critic requested revision after checking citation and meaning")
                if not claims:
                    gaps.append("No generated claim passed the citation and support checks.")
                elif len(reviewed) < len(proposed):
                    gaps.append("The verifier removed unsupported claims.")
            except Exception as exc:
                gaps.append("Local model review was interrupted (" + type(exc).__name__ + "). See original evidence.")
        log("Verifier checked source identifiers and quotations")
        return {"claims": claims, "gaps": gaps, "papers": papers}

    graph = StateGraph(State)
    for name, fn in (("plan", plan), ("discover", discover), ("retrieve", retrieve), ("expand", expand), ("write", write)):
        graph.add_node(name, fn)
    for left, right in ((START, "plan"), ("plan", "discover"), ("discover", "retrieve"), ("expand", "retrieve"), ("write", END)):
        graph.add_edge(left, right)
    graph.add_conditional_edges("retrieve", next_stage, {"expand": "expand", "write": "write"})
    return graph.compile()

