"""Recompute the mined-pool results reported in the paper (Table V, bottom rows).

For each pool: keep pairs on which both annotators agree (consensus), compare the
system's prediction with that consensus, and print TP/FP/FN/TN, P, R and the
annotators' Cohen's kappa over the pairs both labelled. "Unsure" answers (null)
are left out of both. Inputs: data/evaluation/.

    python scripts/score_judge_pools.py                    # the two LLM judges (paper)
    python scripts/score_judge_pools.py --human ana mihai  # files written by scripts/annotate.py
    python scripts/score_judge_pools.py --human andreea petrut --gold adjudicated
    python scripts/score_judge_pools.py --human llm_A llm_B --gold adjudicated

Each annotator's first, independent answer is used (``first_label`` when a later
one-sided re-check exists). With --gold, the system and both annotators are scored
against that file instead of the annotators' consensus; LLM judges (names starting
with llm_) are not scored on the pairs they saw as worked examples.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

D = Path(__file__).resolve().parent.parent / "data" / "evaluation"

POOLS = [  # name, file prefix, label key, prediction key (None: agreement only)
    ("semantic grouping", "semantic_ablation", "same_claim", "predicted_merge"),
    ("NLI contradiction", "nli_ablation", "contradiction", "predicted_contradiction"),
    ("same claim (203)", "mined_pairs", "same_claim", None),
]


def kappa(a: list[bool], b: list[bool]) -> float:
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    pa, pb = sum(a) / n, sum(b) / n
    pe = pa * pb + (1 - pa) * (1 - pb)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def label_files(prefix: str, human: list[str] | None) -> tuple[Path, Path]:
    if human:
        return tuple(D / "human" / f"{prefix}__{name}.json" for name in human)
    if prefix == "mined_pairs":
        return D / "mined_pairs_llm_judge_A.json", D / "mined_pairs_llm_judge_B.json"
    return D / f"{prefix}_judge_A.json", D / f"{prefix}_judge_B.json"


def score(prefix: str, key: str, pred: str | None, human: list[str] | None = None, gold: str | None = None) -> dict | None:
    fa, fb = label_files(prefix, human)
    if not (fa.exists() and fb.exists()):
        return None
    load = lambda f: {i["id"]: i.get("first_label", i.get(key)) for i in json.loads(f.read_text())["items"]}  # noqa: E731
    ja, jb = load(fa), load(fb)
    if human and any(n.startswith("llm_") for n in human):
        seen = set(json.loads((D / "guideline_example_ids.json").read_text())["ids"].get(prefix, []))
        ja, jb = ({i: v for i, v in j.items() if i not in seen} for j in (ja, jb))
    both = sorted(i for i in set(ja) & set(jb) if ja[i] is not None and jb[i] is not None)
    out = {"labelled_by_both": len(both), "agreement": round(sum(ja[i] == jb[i] for i in both) / len(both), 3) if both else None,
           "kappa": round(kappa([ja[i] for i in both], [jb[i] for i in both]), 3) if both else None}
    ref = None
    if gold:
        fg = D / "human" / f"{prefix}__{gold}.json"
        if not fg.exists():
            return {**out, "gold": "(no gold file yet)"}
        ref = {i["id"]: i.get(key) for i in json.loads(fg.read_text())["items"] if i.get(key) is not None}
        for name, j in zip(human or ["A", "B"], (ja, jb)):
            ids = [i for i in ref if i in j and j[i] is not None]
            if ids:
                out[f"{name}_vs_gold"] = {"n": len(ids), "agreement": round(sum(j[i] == ref[i] for i in ids) / len(ids), 3),
                                          "kappa": round(kappa([j[i] for i in ids], [ref[i] for i in ids]), 3)}
    if pred is None:
        return out
    preds = {p["id"]: p[pred] for p in json.loads((D / f"{prefix}_pairs_full.json").read_text())}
    c = {"TP": 0, "FP": 0, "FN": 0, "TN": 0}
    pairs = ((i, ref[i]) for i in ref if i in preds) if ref is not None else ((i, ja[i]) for i in both if ja[i] == jb[i])
    for i, g in pairs:
        p = preds[i]
        c["TP" if g and p else "FP" if p else "FN" if g else "TN"] += 1
    P = c["TP"] / (c["TP"] + c["FP"]) if c["TP"] + c["FP"] else 0.0
    R = c["TP"] / (c["TP"] + c["FN"]) if c["TP"] + c["FN"] else 0.0
    return {**out, **c, "consensus": sum(c.values()), "P": round(P, 3), "R": round(R, 3)}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--human", nargs=2, metavar=("A", "B"), help="annotator names used with scripts/annotate.py")
    ap.add_argument("--gold", metavar="NAME", help="score against human/<pool>__NAME.json, e.g. adjudicated")
    args = ap.parse_args()
    results = {name: score(prefix, key, pred, args.human, args.gold) for name, prefix, key, pred in POOLS}
    for name, r in results.items():
        print(f"{name:18s} {r if r is not None else '(no label files yet)'}")
    if not args.human and not args.gold:  # self-check against the values printed in the paper
        assert (results["semantic grouping"]["TP"], results["semantic grouping"]["FN"]) == (29, 13)
        assert (results["NLI contradiction"]["TP"], results["NLI contradiction"]["FP"]) == (0, 81)
        assert results["same claim (203)"]["agreement"] == 0.887
