"""Read explicit, counted classifications from the highest-ranked source passage."""
import re

from .retrieval import GROUPS, words

COUNTS = {word:i for i,word in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())}
CARDINAL = re.compile(r"\b(" + "|".join(COUNTS) + r"|\d{1,2})\b", re.I)
INITIALISM = re.compile(r"\([A-Z][A-Z0-9/-]{1,9}\)$")


def classification(question, evidence):
    if not evidence or not set(words(question)) & GROUPS[0]:
        return None
    source = evidence[0]
    lines = source["quote"].splitlines()
    for index,heading in enumerate(lines[:-2]):
        count = CARDINAL.search(heading)
        if not count or len(heading)>100 or not set(words(heading)) & GROUPS[0]:
            continue
        if not re.match(r"^(category|type|class|method|process|group)\b",lines[index+1],re.I):
            continue
        number = int(count[1]) if count[1].isdigit() else COUNTS[count[1].lower()]
        if not 2 <= number <= 12:
            continue
        labels = []
        previous = ""
        for line in lines[index+2:]:
            if "|" in line:
                label = line.split("|",1)[0].strip()
                if label and len(label)<=75 and label[0].isupper() and not label.endswith((".",":")):
                    labels.append(label)
            elif INITIALISM.search(line):
                # Flattened legacy transcripts sometimes wrap the abbreviation onto its own line.
                label = previous + " " + line if INITIALISM.fullmatch(line) else line
                if label and label[0].isupper() and len(label)<=75:
                    labels.append(label)
            previous = line.strip()
        labels = list(dict.fromkeys(labels))
        if len(labels) == number:
            statement = heading.strip()+": "+", ".join(labels)+"."
            start = index
            if not CARDINAL.search(question) and not (set(words(heading)) & set(words(question)) - GROUPS[0]):
                for n, line in enumerate(lines[:index]):
                    if not re.match(r"(?i)^classification (?:according to|by|based on) ",line):
                        continue
                    forms = list(dict.fromkeys(re.findall(r"(?i)\b[\w-]+-based\b","\n".join(lines[n+1:index]))))
                    if 2 <= len(forms) <= 12:
                        statement = line.strip()+": "+", ".join(forms)+". "+statement
                        start = n
                        break
            return {"id":source["id"],"claim":statement,"quote":"\n".join(lines[start:])}
    return None

def comparison_subjects(question):
    if not re.search(r"\b(?:compare|versus|vs\.?|difference between)\b",question,re.I):
        return []
    terms = re.findall(r"\b[A-Z][A-Z0-9-]{1,15}\b",question)
    return list(dict.fromkeys(terms))[:4]


def definitions(question,sources):
    """Find an explicitly labeled definition for each side of a comparison."""
    subjects = comparison_subjects(question)
    if len(subjects) < 2:
        return []
    selected = []
    for subject in subjects:
        pattern = re.compile(r"\b"+re.escape(subject)+r"\b",re.I)
        for item in sources:
            if not pattern.search(item.get("section","")):
                continue
            match = re.search(r"(?ims)^definition\s*:\s*(.+?)(?=\n[A-Z][\w /-]{1,36}\s*:|\Z)",item["text"])
            if match:
                quote = match[1].strip()
                if len(quote) <= 800 and pattern.search(quote):
                    selected.append(dict(title=item["title"],url=item.get("url",""),quote=quote,
                                         page=item.get("page"),page_index=item.get("page_index"),
                                         document=item.get("document")))
                    break
    return selected if len(selected)==len(subjects) else []
