"""Select verbatim method, result and limitation statements from open-access text and abstracts."""
import re

PATTERNS = {
    "method": re.compile(r"\b(methods?|measured|evaluated|analysed|analyzed|experiment|randomized|simulation|surveyed|sampled|we (?:used|tested|compared))\b", re.I),
    "finding": re.compile(r"\b(results?|findings?|found|observed|showed|demonstrated|increased|decreased|outperformed)\b", re.I),
    "limitation": re.compile(r"\b(limitations?|limited|uncertain|caution|small sample|future work|further research)\b", re.I),
}


SECTION = {
    "method": re.compile(r"\b(methods?|materials|study design)\b", re.I),
    "finding": re.compile(r"\b(results?|findings?)\b", re.I),
    "limitation": re.compile(r"\b(limitations?)\b", re.I),
}


def compare(sources, evidence, question=""):
    query_words = set(re.findall(r"\w{4,}", question.casefold()))

    lookup = {(s["title"], s.get("url", "")):s for s in sources}
    papers = []
    for ref in evidence:
        item = lookup.get((ref["title"], ref["url"]))
        if not item:
            continue
        full_text = item.get("sections", [])
        paragraphs = full_text + [("Abstract", item["text"])]
        row = {"id": ref["id"], "title": ref["title"], "url": ref["url"],
               "coverage": "Full text available" if full_text else "Abstract only",
               "full_text_url": "https://europepmc.org/articles/" + item["pmcid"] if full_text else ""}
        for key, pattern in PATTERNS.items():
            candidates = []
            for heading, paragraph in paragraphs:
                for sentence in re.split(r"(?<=[.!?])\s+|\n+", paragraph):
                    text = sentence.strip()
                    from_section = bool(SECTION[key].search(heading))
                    if not 30 <= len(text) <= 850 or not (from_section or pattern.search(text)):
                        continue
                    overlap = len(query_words & set(re.findall(r"\w{4,}", text.casefold())))
                    score = (heading != "Abstract", from_section, overlap, bool(pattern.search(text)))
                    candidates.append((score, text, heading))
            row[key], row[key + "_section"] = max(candidates, default=((), "", ""), key=lambda c: c[0])[1:]
        papers.append(row)
    return papers

