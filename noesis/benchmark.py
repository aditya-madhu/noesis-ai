"""Offline retrieval regression benchmark. Run with python -m noesis.benchmark."""
import argparse
import asyncio
import json

from .engine import rank, validate
from .models import local_models
from .review import supported

CORPUS = [
    ("insulation", "Thermal insulation reduces heat transfer through a wall."),
    ("conduction", "Thermal conduction transfers energy through contact between materials."),
    ("evaporation", "Evaporation removes heat when liquid water becomes vapor."),
    ("battery", "A battery stores energy using chemical reactions."),
    ("turbine", "A wind turbine converts the kinetic energy of moving air into electricity."),
    ("pump", "A heat pump uses external work to move heat from cooler regions to warmer ones."),
]
CASES = [
    ("Which materials transfer energy through contact?", {"conduction"}),
    ("What reduces heat transfer through a wall?", {"insulation"}),
    ("How does moving air generate electricity?", {"turbine"}),
    ("How can a battery store energy?", {"battery"}),
    ("Which process removes heat from liquid water?", {"evaporation"}),
    ("What uses external work to move heat?", {"pump"}),
]


def evaluate():
    sources = [{"title": name, "text": text} for name, text in CORPUS]
    scores = []
    for question, gold in CASES:
        evidence = rank(question, sources)
        ranks = [i for i, e in enumerate(evidence, 1) if e["title"] in gold]
        scores.append({"question": question, "first_relevant_rank": min(ranks, default=None)})
    reciprocal = sum(1 / s["first_relevant_rank"] for s in scores if s["first_relevant_rank"])
    return {"queries": len(scores), "top_1_accuracy": sum(s["first_relevant_rank"] == 1 for s in scores)/len(scores),
            "mean_reciprocal_rank": reciprocal/len(scores), "cases": scores}


async def evaluate_review(model):
    if model not in await local_models():
        raise ValueError("Select an installed local Ollama model.")
    # Original fixtures. Each claim cites a real excerpt, including the incorrect claims.
    cases = [
        ("The tank held 18 litres of water.", "There were eighteen litres of water in the tank.", True),
        ("The tank held 18 litres of water.", "The tank held 80 litres.", False),
        ("Bus 42 arrives before bus 10.", "Bus 42 is the earlier bus.", True),
        ("Bus 42 arrives before bus 10.", "Bus 10 arrives first.", False),
        ("The trial included 28 households.", "All 28 households owned electric cars.", False),
        ("The library is open Monday and Wednesday.", "The library is open on Mondays.", True),
        ("The frost reduced the harvest by 12 percent.", "The frost increased the harvest.", False),
        ("The survey recorded wind speed at dawn.", "The survey took wind-speed measurements.", True),
        ("Replacement cartridges are inexpensive in some systems.", "Replacement cartridges are inexpensive.", False),
        ("Replacement cartridges are inexpensive in some systems.", "Some systems use inexpensive replacement cartridges.", True),
        ("The fixture can support many panels.", "There is no need for supports.", False),
        ("The fixture can support many panels.", "The fixture is capable of supporting many panels.", True),
        ("Only indoor samples were measured.", "The measurements included outdoor samples.", False),
        ("Only indoor samples were measured.", "The measurements were restricted to indoor samples.", True),
        ("Approval is required above 50 units.", "An order of 51 units requires approval.", True),
        ("Approval is required above 50 units.", "An order of exactly 50 units always requires approval.", False),
        ("Repairs took two days on average.", "Every repair took exactly two days.", False),
        ("Repairs took two days on average.", "The mean repair time was two days.", True),
    ]
    details = []
    for quote, statement, expected in cases:
        evidence = [{"id": 1, "quote": quote}]
        claims = validate([{"id": 1, "claim": statement, "quote": quote}], evidence)
        reviewed = await supported(model, claims, evidence)
        accepted = any(item["claim"] == statement for item in reviewed)
        details.append({"claim": statement, "expected": expected, "accepted": accepted})
    return {"model": model, "accuracy": sum(d["accepted"] == d["expected"] for d in details) / len(details),
            "false_rejection_rate": sum(d["expected"] and not d["accepted"] for d in details) / sum(d["expected"] for d in details),
            "false_accepts": sum(d["accepted"] and not d["expected"] for d in details), "cases": details}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review-model", help="Also test claim verification against an installed local model.")
    args = parser.parse_args()
    result = evaluate()
    if args.review_model:
        result["claim_review"] = asyncio.run(evaluate_review(args.review_model))
    print(json.dumps(result, indent=2))
