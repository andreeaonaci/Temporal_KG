#!/usr/bin/env python3
"""Compare contradiction strategies on every labelled set in the repository.

Strategies (``mode`` in settings ``credibility.contradiction_nli.mode``):
  nli        NLI score >= tau_n (the original detector)
  filtered   NLI, but pairs the argument check calls duplicate/different_event are dropped
  argument   argument check only (src/credibility/argument_check.py)
  hybrid     argument conflict, or NLI on pairs the argument check found nothing about

Sets: the two hand-labelled gold sets (tests/fixtures), the mined NLI pool with
consensus labels, and the same-claim pairs of the semantic pool (every flag
there is a false conflict). The temporal gold set is scored with the Allen gate.

    python scripts/evaluate_argument_check.py
    python scripts/evaluate_argument_check.py --labels data/evaluation/human/contradiction__ana.json \
        data/evaluation/human/contradiction__mihai.json      # human consensus for the NLI pool
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.credibility.argument_check import CONTRADICTION_MODES as MODES, contradicts  # noqa: E402
from src.temporal.reasoner import compare_ranges  # noqa: E402

TAU_N = 0.5
SEQ = frozenset({"before", "after", "meets", "met_by"})
EVAL = ROOT / "data" / "evaluation"


def decide(mode: str, nli: float | None, sa: str, sb: str) -> bool:
    return contradicts(mode, sa, sb, None if nli is None else (lambda _a, _b: nli), TAU_N)


def confusion(rows) -> Counter:
    c = Counter(TP=0, FP=0, FN=0, TN=0)
    for gold, pred in rows:
        c["TP" if gold and pred else "FP" if pred else "FN" if gold else "TN"] += 1
    return c


def fmt(c: Counter) -> str:
    p = c["TP"] / (c["TP"] + c["FP"]) if c["TP"] + c["FP"] else 0.0
    r = c["TP"] / (c["TP"] + c["FN"]) if c["TP"] + c["FN"] else 0.0
    f = 2 * p * r / (p + r) if p + r else 0.0
    return f"TP={c['TP']:3d} FP={c['FP']:3d} FN={c['FN']:3d} TN={c['TN']:3d}  P={p:.2f} R={r:.2f} F1={f:.2f}"


def nli_scorer():
    try:
        from src.credibility.contradiction_nli import ContradictionDetector

        det = ContradictionDetector()
        if det.available():
            return det.contradiction_score
    except Exception:  # pragma: no cover - model not installed
        pass
    print("(NLI model unavailable: nli/filtered/hybrid rows on the gold sets use no NLI)")
    return lambda a, b: None


def load_items(path: Path) -> list[dict]:
    data = json.loads(path.read_text())
    return data if isinstance(data, list) else data.get("pairs") or data.get("items")


def consensus(files: list[Path], key: str) -> dict[str, bool]:
    a, b = ({i["id"]: i.get(key) for i in json.loads(f.read_text())["items"]} for f in files)
    return {i: a[i] for i in a if i in b and a[i] is not None and a[i] == b[i]}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--labels", nargs=2, type=Path, help="two annotators' files for the NLI pool (default: LLM judges)")
    args = ap.parse_args()
    score = nli_scorer()

    gold = load_items(ROOT / "tests/fixtures/gold_contradiction_pairs.json")
    nli_gold = [score(i["sentence_a"], i["sentence_b"]) for i in gold]
    temporal = load_items(ROOT / "tests/fixtures/gold_temporal_contradiction_pairs.json")
    nli_temp = [score(i["sentence_a"], i["sentence_b"]) for i in temporal]

    pool = {p["id"]: p for p in json.loads((EVAL / "nli_ablation_pairs_full.json").read_text())}
    files = args.labels or [EVAL / "nli_ablation_judge_A.json", EVAL / "nli_ablation_judge_B.json"]
    pool_gold = consensus(files, "contradiction")

    sem = {p["id"]: p for p in json.loads((EVAL / "semantic_ablation_pairs_full.json").read_text())}
    same = [i for i, v in consensus([EVAL / "semantic_ablation_judge_A.json", EVAL / "semantic_ablation_judge_B.json"], "same_claim").items() if v]

    for mode in MODES:
        print(f"\n[{mode}]")
        rows = [(i["contradiction"], decide(mode, s, i["sentence_a"], i["sentence_b"])) for i, s in zip(gold, nli_gold)]
        print(f"  gold contradiction (n={len(rows)}):      {fmt(confusion(rows))}")
        rows = []
        for i, s in zip(temporal, nli_temp):
            hit = decide(mode, s, i["sentence_a"], i["sentence_b"])
            relation = compare_ranges(i["date_a"], i.get("end_a", i["date_a"]), i["date_b"], i.get("end_b", i["date_b"]))
            if hit and relation in SEQ:
                hit = False  # Allen gate: sequential dates -> evolution
            rows.append((i["is_true_contradiction"], hit))
        print(f"  gold temporal + Allen (n={len(rows)}):   {fmt(confusion(rows))}")
        rows = [(g, decide(mode, pool[i]["nli_score"], pool[i]["sentence_a"], pool[i]["sentence_b"])) for i, g in pool_gold.items()]
        print(f"  mined NLI pool (n={len(rows)}):        {fmt(confusion(rows))}")
        if mode == "argument":  # NLI scores are not stored for this pool
            flagged = sum(decide(mode, None, sem[i]["sentence_a"], sem[i]["sentence_b"]) for i in same)
            print(f"  same-claim pairs flagged (n={len(same)}): {flagged}  (every flag is a false conflict)")


if __name__ == "__main__":
    main()
