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


INTERNAL_REFS = r"(?:excerpts?|ex\.?)\s+\d+(?:(?:\s*[,]\s*(?:and\s+)?|\s+and\s+|\s*[-–]\s*)\d+)*"


def visible_statement(text):
    # Generated excerpt ordinals are private writer inputs. Only persisted source IDs are navigable.
    text = re.sub(r"\s*\("+INTERNAL_REFS+r"\)", "", text, flags=re.I)
    text = re.sub(r"(?:^|(?<=[.!?]))\s*"+INTERNAL_REFS+
                  r"\s+(?:support|detail|provide|illustrate|document|describe)[^.?!]*[.?!]?$", "", text, flags=re.I)
    return text.strip()


def verify(claims, evidence):
    sources = {e["id"]:e["quote"] for e in evidence}
    pages = {e["id"]:e.get("page") for e in evidence}
    accepted, rejected = [], []
    for claim in claims[:12]:
        refs = []
        reason = ""
        if not isinstance(claim, dict) or not isinstance(claim.get("claim"), str) or not claim["claim"].strip():
            rejected.append({"reason":"empty or malformed claim"})
            continue
        statement = visible_statement(claim["claim"])
        if not statement or re.search(INTERNAL_REFS,statement,re.I) or statement.endswith((",",":")):
            rejected.append({"claim":claim["claim"],"reason":"Use a complete sentence without internal excerpt numbers"})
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
            if normalized(raw[start:end])[0] != needle:
                reason = "quotation mismatch"
                break
            refs.append({"id":ref["id"],"quote":raw[start:end]})
        if not reason and any(pages.get(ref["id"]) for ref in refs):
            labels = {int(number) for ref in refs for number in
                      re.findall(r"page (\d+)",pages.get(ref["id"]) or "")}
            for location in re.finditer(r"\b(?:p{1,2}\.|pages?)\s*(\d+)(?:\s*[-–]\s*(\d+))?",
                                        claim["claim"],re.I):
                endpoints = [int(x) for x in location.groups() if x]
                if not set(endpoints).issubset(labels):
                    reason = "page reference does not match the cited document location"
                    break
        if reason:
            rejected.append({"claim":claim,"reason":reason})
        else:
            item = dict(refs[0], claim=statement[:2000])
            if len(refs)>1:
                item["also"] = refs[1:]
            accepted.append(item)
    return accepted,rejected
