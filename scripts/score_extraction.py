#!/usr/bin/env python3
"""Score the manual checks of extraction output and lifecycle states.

Reads human/<pool>__<name>.json written by scripts/annotate.py for the pools built
by scripts/build_extraction_pools.py. With one annotator name it reports that
person's verdicts; with two it adds Cohen's kappa and uses the agreed items (or
human/<pool>__adjudicated.json when it exists).

    python scripts/score_extraction.py andreea
    python scripts/score_extraction.py andreea petrut
"""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from scripts.eval_common import D, gold, kappa, labels, wilson  # noqa: E402

CHECK_POOLS = {"extract_events": "event_type", "extract_times": "kind", "extract_entities": "entity_type"}


def report_kappa(pool: str, key: str, names: list[str]) -> None:
    if len(names) == 2:
        a, b = labels(pool, names[0], key), labels(pool, names[1], key)
        both = [i for i in a if i in b]
        print(f"{pool}: kappa {kappa([a[i] for i in both], [b[i] for i in both]):.2f} on {len(both)} items")


def main(names: list[str]) -> None:
    for pool, by in CHECK_POOLS.items():
        meta = {m["id"]: m for m in json.loads((D / f"{pool}_pairs_full.json").read_text())}
        report_kappa(pool, "verdict", names)
        g, src = gold(pool, names, "verdict")
        if not g:
            print(f"{pool}: no labels yet")
            continue
        correct = sum(v == "correct" for v in g.values())
        print(f"{pool} ({src}, n={len(g)}): precision {wilson(correct, len(g))}; errors {dict(Counter(v for v in g.values() if v != 'correct'))}")
        per = defaultdict(list)
        for i, v in g.items():
            per[meta[i].get(by)].append(v == "correct")
        for k, vs in sorted(per.items(), key=lambda kv: -len(kv[1])):
            print(f"    {str(k):24s} {sum(vs):3d}/{len(vs):<3d} {wilson(sum(vs), len(vs))}")

    meta = {m["id"]: m for m in json.loads((D / "lifecycle_states_pairs_full.json").read_text())}
    report_kappa("lifecycle_states", "state", names)
    g, src = gold("lifecycle_states", names, "state")
    if not g:
        print("lifecycle_states: no labels yet")
        return
    pred = {i: meta[i]["predicted_state"] for i in g}
    acc = sum(pred[i] == g[i] for i in g)
    stated = [i for i in g if g[i] != "none"]
    predicted = [i for i in g if pred[i] != "none"]
    print(f"lifecycle_states ({src}, n={len(g)}): accuracy {wilson(acc, len(g))}")
    print(f"    sentences reporting a stage: {len(stated)}; classifier assigns one to {sum(pred[i] != 'none' for i in stated)} (coverage)")
    print(f"    precision of assigned stages: {wilson(sum(pred[i] == g[i] for i in predicted), len(predicted))}")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    main(sys.argv[1:])
