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
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path

D = Path(__file__).resolve().parent.parent / "data" / "evaluation"
CHECK_POOLS = {"extract_events": "event_type", "extract_times": "kind", "extract_entities": "entity_type"}


def wilson(x: int, n: int, z: float = 1.96) -> str:
    if n == 0:
        return "n/a"
    p = x / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return f"{p:.2f} [{c - h:.2f}, {c + h:.2f}]"


def kappa(a: list, b: list) -> float:
    n = len(a)
    if n == 0:
        return float("nan")
    po = sum(x == y for x, y in zip(a, b)) / n
    cats = set(a) | set(b)
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in cats)
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def labels(pool: str, name: str, key: str) -> dict:
    f = D / "human" / f"{pool}__{name}.json"
    return {i["id"]: i.get(key) for i in json.loads(f.read_text())["items"]} if f.exists() else {}


def gold(pool: str, names: list[str], key: str) -> tuple[dict, str]:
    adj = labels(pool, "adjudicated", key)
    if adj:
        return {i: v for i, v in adj.items() if v is not None}, "reconciled"
    sets = [labels(pool, n, key) for n in names]
    if len(sets) == 1:
        return {i: v for i, v in sets[0].items() if v is not None}, names[0]
    a, b = sets
    return {i: a[i] for i in a if a[i] is not None and a[i] == b.get(i)}, "agreed items"


def main(names: list[str]) -> None:
    for pool, by in CHECK_POOLS.items():
        meta = {m["id"]: m for m in json.loads((D / f"{pool}_pairs_full.json").read_text())}
        if len(names) == 2:
            a, b = labels(pool, names[0], "verdict"), labels(pool, names[1], "verdict")
            both = [i for i in a if a[i] is not None and b.get(i) is not None]
            print(f"{pool}: kappa {kappa([a[i] for i in both], [b[i] for i in both]):.2f} on {len(both)} items")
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
    if len(names) == 2:
        a, b = labels("lifecycle_states", names[0], "state"), labels("lifecycle_states", names[1], "state")
        both = [i for i in a if a[i] is not None and b.get(i) is not None]
        print(f"lifecycle_states: kappa {kappa([a[i] for i in both], [b[i] for i in both]):.2f} on {len(both)} items")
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
