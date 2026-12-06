"""Citation matching retains the original source span for display and export."""
import re
import unicodedata


def normalized(text):
    chars, positions = [], []
    for match in re.finditer(r"\s+|[^\s][\u0300-\u036f]*", text):
        segment = " " if match[0].isspace() else unicodedata.normalize("NFKC", match[0])
        chars.extend(segment)
        positions.extend([(match.start(), match.end())] * len(segment))
    return "".join(chars), positions


def verify(claims, evidence):
    sources = {e["id"]:e["quote"] for e in evidence}
    accepted, rejected = [], []
    for claim in claims[:12]:
        refs = []
        reason = ""
        if not isinstance(claim, dict) or not isinstance(claim.get("claim"), str) or not claim["claim"].strip():
            rejected.append({"reason":"empty or malformed claim"})
            continue
        extras = claim.get("also", [])
        for ref in [claim, *(extras[:3] if isinstance(extras,list) else [])]:
            if not isinstance(ref,dict) or type(ref.get("id")) is not int or ref["id"] not in sources:
                reason = "incorrect source ID"
                break
            raw = sources[ref["id"]]
            excerpt = ref.get("quote")
            match = -1
            if isinstance(excerpt,str) and excerpt.strip():
                source, positions = normalized(raw)
                needle = normalized(excerpt.strip())[0]
                match = source.find(needle)
            if match < 0:
                reason = "quotation mismatch"
                break
            start, end = positions[match][0], positions[match+len(needle)-1][1]
            refs.append({"id":ref["id"],"quote":raw[start:end]})
        if reason:
            rejected.append({"claim":claim,"reason":reason})
        else:
            item = dict(refs[0], claim=claim["claim"][:2000])
            if len(refs)>1:
                item["also"] = refs[1:]
            accepted.append(item)
    return accepted,rejected
