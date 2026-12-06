"""Versioned search views over immutable page transcripts."""
import math
import re
from collections import Counter, defaultdict

VERSION = 5
STOP = set("a an the of in for how what why which is are and do does to on with from can about explain according there please".split())
GROUPS = [
    {"type", "types", "category", "categories", "classification", "classify", "method", "methods", "processes"},
    {"compare", "comparison", "difference", "distinction", "versus"},
    {"advantage","advantages","benefit","benefits","strength","strengths"}, {"limitation","limitations","disadvantage","disadvantages","weaknesses"},
]


def words(text):
    tokens = [t for t in re.findall(r"[^\W_]+", text.casefold()) if t not in STOP]
    # Share a posting between regular singular and plural subject terms.
    return [t[:-1] if len(t)>4 and t.endswith("s") and not t.endswith(("ss","us","ies","ses")) else t for t in tokens]



def expansion(question):
    query = set(words(question))
    return query | set().union(*(group for group in GROUPS if group & query))


def chunks(doc):
    pages = doc["pages"]
    margins = Counter()
    navigation = defaultdict(list)
    def margin_key(line):
        return re.sub(r"(?:^|\s*\|\s*)\d+\s*$", " #", line.rstrip())
    for page in pages:
        lines = page["text"].splitlines()
        margins.update({margin_key(line) for line in lines[:3] + lines[-2:]})
        for match in re.finditer(r"(?m)^\s*\d+[.)]\s+([^\n]{4,130}?)(?:\n|[ \t]*\|[ \t]*|\.{2,})(\d{1,3})(?:[-–](\d{1,3}))?\s*$", page["text"]):
            first = int(match[2])
            last = min(int(match[3] or first), first + 10)
            for number in range(first, last + 1):
                navigation[number].append(match[1])
    for page_index,page in enumerate(pages,1):
        raw = page["text"]
        lines = raw.splitlines(keepends=True)
        first, last = 0, len(lines)
        def margin(line):
            t = line.rstrip("\r\n")
            return t.isdigit() or (len(pages) >= 3 and margins[margin_key(t)] >= max(3, len(pages)*0.6))
        while first < last and margin(lines[first]):
            first += 1
        while last > first and margin(lines[last-1]):
            last -= 1
        text = "".join(lines[first:last]).strip() or raw
        number = re.match(r"page (\d+)", page["label"])
        first_line = text.splitlines()[0]
        section = first_line if len(first_line) <= 160 and not first_line.endswith((".", "!", "?")) else ""
        navigation_text = " ".join(navigation[int(number[1])]) if number else ""
        limit = 1450 if number else 750
        start = 0
        while start < len(text):
            end = min(start + limit, len(text))
            if end < len(text):
                split = text.rfind("\n", start+limit//2, end)
                if split < 0:
                    split = text.rfind(" ", start+limit//2, end)
                if split > start:
                    end = split
            passage = text[start:end].strip()
            if passage:
                yield {"title": doc["name"] + " · " + page["label"], "url": "", "text": passage,
                       "section": section, "navigation": navigation_text, "page": page["label"], "page_index":page_index,
                       "document": doc.get("id"), "offset": raw.find(passage), "toc": bool(re.search(
                           r"(?im)^study section(?:\s*\|.*)?$|^table of contents\s*$", text))}
            start = end


def hybrid(question, sources, hits, budget=9000, extra="", limit=12):
    corpus = {}
    for source in sources or hits:
        corpus.setdefault((source["title"], source["text"]), source)
    if not corpus:
        return []
    query = set(words(question))
    expanded = expansion(question) | set(words(extra))
    frequencies = {}
    df = Counter()
    for key, item in corpus.items():
        tokens = Counter(words(item["text"]))
        if "(OCR)" in (item.get("page") or ""):
            # OCR can join all the words on a printed line. Recover query matches
            # for ranking while keeping the original transcript for quotation.
            joined = [word for word in tokens if len(word) >= 10]
            matches = {word for word in query if len(word) >= 4 and word not in tokens
                       and any(word in line for line in joined)}
            if len(matches | (query & tokens.keys())) >= 2:
                tokens.update(matches)
        frequencies[key] = tokens
        df.update(tokens.keys())
    topic = query - set().union(*GROUPS)
    # Match local abbreviations to their spelled-out names using the document itself.
    for key in corpus:
        for match in re.finditer(r"\(([A-Z]{2,8})\)",key[1]):
            acronym = match[1].lower()
            before = re.findall(r"[a-zA-Z]+",key[1][max(0,match.start()-120):match.start()])[-len(acronym):]
            if "".join(w[0].lower() for w in before) != acronym:
                continue
            full = set(words(" ".join(before)))
            if full and full <= query:
                expanded.add(acronym)
                topic.add(acronym)
    count = len(corpus)
    avg = max(1, sum(t.total() for t in frequencies.values()) / count)
    scores = {}
    for key, tokens in frequencies.items():
        item = corpus[key]
        headings = set(words(item.get("section","")))
        nav = set(words(item.get("navigation","")))
        score = 0
        length_factor = 1.2*(.25+.75*tokens.total()/avg)
        for token in expanded:
            weight = 1 if token in query else 0.55
            freq = tokens[token]
            idf = math.log1p((count - df[token] + .5)/(df[token]+.5))
            score += weight * idf * (freq*2.2/(freq+length_factor)
                                    + 2*(token in headings) + .8*(token in nav))
        if topic and not topic.intersection(tokens.keys() | headings | nav):
            score *= .18
        if GROUPS[0] & query and ({"classification","categories","types"} & headings or
                                    {"classification","categories","types"} & nav):
            score *= 2
        if score:
            scores[key] = score * (.15 if item.get("toc") else 1)
    fused = Counter()
    peak = max(scores.values(),default=1)
    for rank, key in enumerate(sorted(scores,key=scores.get,reverse=True)[:64],1):
        fused[key] += 2/(12+rank) + .16*scores[key]/peak
    semantic = {}
    for rank, hit in enumerate(hits[:40],1):
        key = hit["title"], hit["text"]
        if key not in corpus:
            continue
        semantic[key] = hit.get("score")
        fused[key] += .65/(12+rank)
    # Propagate a limited score to adjacent children of the same page. This keeps
    # the continuation of a table or paragraph eligible without promoting other pages.
    ordered_pages = defaultdict(list)
    for key, item in corpus.items():
        if item.get("document"):
            ordered_pages[(item["document"],item["page"])].append(key)
    for children in ordered_pages.values():
        children.sort(key=lambda key: corpus[key].get("offset",0))
        anchors = [fused[key] for key in children]
        for index,key in enumerate(children):
            nearby = [anchors[i] for i in (index-1,index+1) if 0 <= i < len(children)]
            if nearby and max(nearby):
                fused[key] = max(fused[key], .62*max(nearby))
    result = []
    seen = set()
    for key,_ in fused.most_common():
        item = corpus[key]
        quote = item["text"]
        if quote in seen or budget < 160:
            continue
        seen.add(quote)
        quote = quote[:budget]
        result.append(dict(id=len(result)+1,title=item["title"],url=item.get("url",""),quote=quote,
                           page=item.get("page"),page_index=item.get("page_index"),document=item.get("document"),lexical=scores.get(key,0),
                           semantic=semantic.get(key)))
        budget -= len(quote)
        if len(result) >= limit:
            break
    return result

async def retrieve(question,sources,hits,budget,extra=""):
    import os
    from .library import worker
    path = os.getenv("NOESIS_CROSS_ENCODER")
    if not path:
        return hybrid(question,sources,hits,budget,extra)
    pool = hybrid(question,sources,hits,60000,extra,40)
    if not pool:
        return []
    order = await worker("rerank",{"path":path,"question":question,"items":[e["quote"] for e in pool]},100)
    selected = []
    for index in order:
        if budget < 160 or len(selected) == 12:
            break
        item = dict(pool[index],id=len(selected)+1,quote=pool[index]["quote"][:budget])
        selected.append(item)
        budget -= len(item["quote"])
    return selected
