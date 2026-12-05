"""Select verbatim method, result and limitation statements from retrieved abstracts."""
import re

PATTERNS = {
    "method": re.compile(r"\b(methods?|measured|evaluated|analysed|analyzed|experiment|randomized|simulation|surveyed|sampled|we (?:used|tested|compared))\b", re.I),
    "finding": re.compile(r"\b(results?|findings?|found|observed|showed|demonstrated|increased|decreased|outperformed)\b", re.I),
    "limitation": re.compile(r"\b(limitations?|limited|uncertain|caution|small sample|future work|further research)\b", re.I),
}


def compare(sources, evidence):
    lookup = {(s["title"], s.get("url", "")):s for s in sources}
    papers = []
    for ref in evidence:
        item = lookup.get((ref["title"], ref["url"]))
        if not item:
            continue
        sentences = re.split(r"(?<=[.!?])\s+|\n+", item["text"])
        row = {"id":ref["id"], "title":ref["title"], "url":ref["url"]}
        for key, pattern in PATTERNS.items():
            row[key] = next((s.strip() for s in sentences if len(s) <= 900 and pattern.search(s)), "")
        papers.append(row)
    return papers

