"""Recompute the mined-pool results reported in the paper (Table V, bottom rows).

For each pool: keep pairs on which both LLM judges agree (consensus), compare the
system's prediction with that consensus, and print TP/FP/FN/TN, P, R and the
judges' Cohen's kappa over all pairs both labelled. Inputs: data/evaluation/.

    python scripts/score_judge_pools.py
"""

from __future__ import annotations

import json
from pathlib import Path

D = Path(__file__).resolve().parent.parent / "data" / "evaluation"

POOLS = [  # name, file prefix, judge label key, prediction key
    ("semantic grouping", "semantic_ablation", "same_claim", "predicted_merge"),
    ("NLI contradiction", "nli_ablation", "contradiction", "predicted_contradiction"),
]


def kappa(a: list[bool], b: list[bool]) -> float:
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def score(prefix: str, key: str, pred: str) -> dict:
    load = lambda s: {i["id"]: i[key] for i in json.loads((D / f"{prefix}_judge_{s}.json").read_text())["items"]}
    ja, jb = load("A"), load("B")
    preds = {p["id"]: p[pred] for p in json.loads((D / f"{prefix}_pairs_full.json").read_text())}
    both = sorted(set(ja) & set(jb))
    c = {"TP": 0, "FP": 0, "FN": 0, "TN": 0}
    for i in both:
        if ja[i] != jb[i]:
            continue
        g, p = ja[i], preds[i]
        c["TP" if g and p else "FP" if p else "FN" if g else "TN"] += 1
    n = sum(c.values())
    P = c["TP"] / (c["TP"] + c["FP"]) if c["TP"] + c["FP"] else 0.0
    R = c["TP"] / (c["TP"] + c["FN"]) if c["TP"] + c["FN"] else 0.0
    return {**c, "consensus": n, "pool": len(both), "P": round(P, 3), "R": round(R, 3),
            "kappa": round(kappa([ja[i] for i in both], [jb[i] for i in both]), 3)}


if __name__ == "__main__":
    results = {name: score(prefix, key, pred) for name, prefix, key, pred in POOLS}
    for name, r in results.items():
        print(f"{name:18s} {r}")
    # Self-check against the values printed in the paper.
    assert (results["semantic grouping"]["TP"], results["semantic grouping"]["FN"]) == (29, 13)
    assert (results["NLI contradiction"]["TP"], results["NLI contradiction"]["FP"]) == (0, 81)
