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
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.eval_common import D, kappa, labels, load_file, prf  # noqa: E402

POOLS = [  # name, file prefix, label key, prediction key (None: agreement only)
    ("semantic grouping", "semantic_ablation", "same_claim", "predicted_merge"),
    ("NLI contradiction", "nli_ablation", "contradiction", "predicted_contradiction"),
    ("same claim (203)", "mined_pairs", "same_claim", None),
]


def august_judges(prefix: str, key: str) -> tuple[dict, dict]:
    """The two LLM judges of August 2026 (the paper's first version), original file names."""
    stem = "mined_pairs_llm_judge" if prefix == "mined_pairs" else f"{prefix}_judge"
    return tuple(load_file(D / f"{stem}_{x}.json", key) for x in "AB")


def score(prefix: str, key: str, pred: str | None, human: list[str] | None = None, gold: str | None = None) -> dict | None:
    ja, jb = (labels(prefix, n, key) for n in human) if human else august_judges(prefix, key)
    if not (ja and jb):
        return None
    both = sorted(set(ja) & set(jb))
    out = {"labelled_by_both": len(both), "agreement": round(sum(ja[i] == jb[i] for i in both) / len(both), 3) if both else None,
           "kappa": round(kappa([ja[i] for i in both], [jb[i] for i in both]), 3) if both else None}
    ref = None
    if gold:
        ref = load_file(D / "human" / f"{prefix}__{gold}.json", key)
        if not ref:
            return {**out, "gold": "(no gold file yet)"}
        for name, j in zip(human or ["A", "B"], (ja, jb)):
            ids = [i for i in ref if i in j]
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
    P, R, _ = prf(c["TP"], c["FP"], c["FN"])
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
