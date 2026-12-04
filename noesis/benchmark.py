"""Offline retrieval regression benchmark. Run with python -m noesis.benchmark."""
import json

from .engine import rank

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


if __name__ == "__main__":
    print(json.dumps(evaluate(), indent=2))

