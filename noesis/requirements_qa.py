"""Locate explicit answers to universal requirement questions in local documents."""
import re


def direct_answer(question, sources):
    phrase = r"[\w-]+(?: [\w-]+){0,7}"
    query = re.fullmatch(rf"does ({phrase}) always (?:require|need) ({phrase})\??",
                         " ".join(question.split()), re.I)
    if not query:
        return None
    subject, operation = (r"\s+".join(map(re.escape, part.split())) for part in query.groups())
    # Require a sentence boundary and an exact object. A qualifier on a different
    # subject, or an object such as "support removal training", cannot answer this.
    rule = re.compile(rf"(?:^|(?<=[.!?])\s+)(?P<clause>{subject}\s+"
                      rf"(?P<scope>may|might|sometimes|always)\s+(?:requires?|needs?)\s+{operation})"
                      rf"(?P<ending>[.]|,\s+while\s+[^.!?]{{1,180}}[.])", re.I)
    matches = {}
    for source in sources:
        if not source.get("document"):
            continue
        for match in rule.finditer(source["text"]):
            universal = match["scope"].lower() == "always"
            quote = match["clause"] + match["ending"]
            evidence = {key: source.get(key) for key in ("title", "document", "page", "page_index")}
            evidence.update(url=source.get("url", ""), quote=quote)
            statement = " ".join(match["clause"].split()) + "."
            matches.setdefault(universal, (evidence, statement))
            if len(matches) > 1:
                return None
    return next(iter(matches.values()), None)
