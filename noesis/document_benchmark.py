"""Score private document runs against a local, human-labeled acceptance manifest."""
import argparse
import json
from pathlib import Path
import sqlite3
from statistics import mean

from .citations import verify


def score(result, case):
    evidence = result.get("evidence", [])
    claims = result.get("claims", [])
    expected = set(case.get("pages", []))
    retrieved = {e.get("page") for e in evidence}
    concepts = case.get("concepts", [])
    answer = " ".join(c["claim"] for c in claims).casefold()
    references = [ref for claim in claims for ref in [claim,*claim.get("also",[])]]
    matching = sum(bool(verify([{"id":ref.get("id"),"quote":ref.get("quote"),"claim":"Span check"}],
                               evidence)[0]) for ref in references)
    return {
        "outcome": result.get("outcome"),
        "page_recall": len(expected & retrieved) / len(expected) if expected else None,
        "concept_coverage": mean(any(term.casefold() in answer for term in group)
                                 for group in concepts) if concepts else None,
        "citation_span_accuracy": matching / len(references) if references else None,
        "claims": len(claims),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("database", type=Path)
    parser.add_argument("manifest", type=Path)
    args = parser.parse_args()
    cases = json.loads(args.manifest.read_text(encoding="utf-8"))
    connection = sqlite3.connect(args.database.resolve().as_uri() + "?mode=ro", uri=True)
    try:
        for case in cases:
            row = connection.execute("SELECT result FROM runs WHERE id=?", (case["run_id"],)).fetchone()
            if row is None:
                parser.error("Run missing from this workspace: " + case["run_id"])
            print(json.dumps({"run":case["run_id"], **score(json.loads(row[0]),case)}))
    finally:
        connection.close()


if __name__ == "__main__":
    main()
