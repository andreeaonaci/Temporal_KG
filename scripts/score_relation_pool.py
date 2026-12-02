"""Evaluate the temporal gate on real news (data/evaluation/relation_pool_*).

Every pair was judged incompatible by both annotators. Gold: the reconciled
relation label (human/relation_pool__adjudicated.json, or --labels FILE). The
system calls a pair a contradiction when NLI >= tau_n and the Allen relation of
the two publication dates is not sequential, and evolution when it is
sequential (Eq. 3 of the paper; publication dates stand in for event dates).

    python scripts/score_relation_pool.py
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from src.temporal.reasoner import compare_ranges  # noqa: E402

SEQ = {"before", "after", "meets", "met_by"}
D = ROOT / "data" / "evaluation"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pool", default="relation_pool")
    ap.add_argument("--labels", type=Path, help="default: human/<pool>__adjudicated.json")
    ap.add_argument("--tau", type=float, default=0.5)
    args = ap.parse_args()
    args.labels = args.labels or D / "human" / f"{args.pool}__adjudicated.json"
    meta = {m["id"]: m for m in json.loads((D / f"{args.pool}_pairs_full.json").read_text())}
    gold = {i["id"]: i["relation"] for i in json.loads(args.labels.read_text())["items"] if i.get("relation")}
    rows = []
    for pid, rel in gold.items():
        m = meta[pid]
        allen = compare_ranges(m["date_a"], m["date_a"], m["date_b"], m["date_b"])
        if m["nli_score"] < args.tau:
            pred = "consistent"
        else:
            pred = "evolution" if allen in SEQ else "contradiction"
        rows.append((rel, pred, allen))
    print(f"{len(rows)} labelled pairs; gold: " + ", ".join(f"{k} {sum(r[0] == k for r in rows)}" for k in ("contradiction", "evolution", "consistent", "unrelated")))
    for name, fn in [("NLI only (every NLI hit = contradiction)", lambda r: r[1] != "consistent"),
                     ("NLI + Allen gate", lambda r: r[1] == "contradiction")]:
        tp = sum(1 for r in rows if r[0] == "contradiction" and fn(r))
        fp = sum(1 for r in rows if r[0] != "contradiction" and fn(r))
        fn_ = sum(1 for r in rows if r[0] == "contradiction" and not fn(r))
        p = tp / (tp + fp) if tp + fp else 0.0
        rc = tp / (tp + fn_) if tp + fn_ else 0.0
        print(f"  {name:42s} TP {tp:2d} FP {fp:2d} FN {fn_:2d}  P {p:.2f}  R {rc:.2f}")
    evo = [r for r in rows if r[0] == "evolution"]
    print(f"  gold evolution pairs the gate recognises as evolution: {sum(r[1] == 'evolution' for r in evo)} of {len(evo)}")

    # LLM detectors given the dates (human/<pool>__llm_{A,B}.json), worked-example pairs excluded
    seen = set()
    ex = D / "guideline_example_ids.json"
    if ex.exists():
        for ids in json.loads(ex.read_text())["ids"].values():
            seen |= set(ids)
    labs = ("contradiction", "evolution", "consistent", "unrelated")
    for judge in ("llm_A", "llm_B"):
        f = D / "human" / f"{args.pool}__{judge}.json"
        if not f.exists():
            continue
        pred = {i["id"]: i.get("relation") for i in json.loads(f.read_text())["items"]}
        ids = [i for i in gold if i in pred and pred[i] and i not in seen]
        acc = sum(pred[i] == gold[i] for i in ids) / len(ids)
        n = len(ids)
        pe = sum((sum(gold[i] == l for i in ids) / n) * (sum(pred[i] == l for i in ids) / n) for l in labs)
        tp = sum(1 for i in ids if gold[i] == "contradiction" and pred[i] == "contradiction")
        fp = sum(1 for i in ids if gold[i] != "contradiction" and pred[i] == "contradiction")
        fn = sum(1 for i in ids if gold[i] == "contradiction" and pred[i] != "contradiction")
        conf = {g: {p: sum(1 for i in ids if gold[i] == g and pred[i] == p) for p in labs} for g in labs}
        print(f"  {judge} (n={n}, example pairs excluded): accuracy {acc:.2f}, kappa {(acc - pe) / (1 - pe):.2f}; "
              f"contradiction TP {tp} FP {fp} FN {fn}")
        print("    gold -> predicted: " + "; ".join(f"{g}: " + ", ".join(f"{p[:4]} {c}" for p, c in conf[g].items() if c) for g in labs))


if __name__ == "__main__":
    main()
