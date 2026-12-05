"""Retrieve a bounded set of open-access article sections from Europe PMC."""
import asyncio
import re

from defusedxml.ElementTree import fromstring

from .providers import fetch

PMC_ROOT = "https://www.ebi.ac.uk/europepmc/webservices/rest/"


def deduplicate(sources):
    unique = {}
    for item in sources:
        doi = item.get("doi", "").strip().casefold()
        key = ("doi", doi) if doi else ("source", item["title"].casefold(), item.get("url", ""))
        previous = unique.get(key)
        if previous is None or (item.get("pmcid") and not previous.get("pmcid")):
            unique[key] = item
    return list(unique.values())


def article_sections(raw):
    article = fromstring(raw)
    body = article.find(".//body")
    if body is None:
        return []
    sections = []

    def walk(node, heading, depth=0):
        if depth > 20:
            return
        for child in node:
            tag = child.tag
            if tag == "sec":
                title = child.find("title")
                name = " ".join("".join(title.itertext()).split())[:160] if title is not None else heading
                walk(child, name or heading, depth + 1)
            elif tag == "p":
                text = " ".join("".join(child.itertext()).split())[:2400]
                if text:
                    sections.append((heading, text))
            if len(sections) >= 150:
                break

    walk(body, "Article body")
    return sections


async def get_article(pmcid):
    if not re.fullmatch(r"PMC[0-9]{1,12}", pmcid):
        raise ValueError("Invalid PMCID")
    raw = await fetch(PMC_ROOT + pmcid + "/fullTextXML", cap=3_000_000)
    return article_sections(raw)


async def enrich(sources, evidence):
    by_reference = {(item["title"], item.get("url", "")): item for item in sources}
    selected = []
    for ref in evidence:
        item = by_reference[(ref["title"], ref["url"])]
        if item.get("pmcid"):
            selected.append(item)
        if len(selected) == 3:
            break
    results = await asyncio.gather(*(get_article(item["pmcid"]) for item in selected),
                                   return_exceptions=True)
    available = 0
    for item, result in zip(selected, results):
        if isinstance(result, list) and result:
            item["sections"] = result
            available += 1
    return available, len(selected)
