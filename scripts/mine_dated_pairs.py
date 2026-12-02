#!/usr/bin/env python3
"""Mine dated report pairs for contradiction/evolution annotation.

Pairs are the within-group comparisons of a corroboration run
(data/evaluation/nli_ablation_pairs_full.json format: id, sentence_a, sentence_b,
nli_score); each sentence is dated with the publication date of its article,
found through the per-article event files (data/exports/events). Pairs already in
an excluded pool are skipped, identical pairs are kept once.

    python scripts/mine_dated_pairs.py --name relation_pool2 --exclude nli_ablation
    # after the corpus rebuild, point --pairs/--events at the new export

Writes data/evaluation/<name>_blind.json (for annotate.py, task "relation") and
<name>_pairs_full.json (NLI score and dates, for score_relation_pool.py).
"""

from __future__ import annotations

import argparse
import glob
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
D = ROOT / "data" / "evaluation"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", required=True)
    ap.add_argument("--pairs", type=Path, default=D / "nli_ablation_pairs_full.json")
    ap.add_argument("--events", default=str(ROOT / "data" / "exports" / "events" / "*.events.json"))
    ap.add_argument("--exclude", nargs="*", default=[], help="pools whose pairs are skipped")
    args = ap.parse_args()

    dates = {}
    for f in glob.glob(args.events):
        d = json.loads(Path(f).read_text(encoding="utf-8"))
        pub = ((d.get("source_article") or {}).get("published_at") or "")[:10]
        for e in d.get("events", []):
            dates.setdefault(e["sentence"].strip(), pub)
    key = lambda a, b: tuple(sorted((a.strip(), b.strip())))  # noqa: E731
    skip = set()
    for pool in args.exclude:
        for p in json.loads((D / f"{pool}_blind.json").read_text(encoding="utf-8")):
            skip.add(p["id"])
            skip.add(key(p["sentence_a"], p["sentence_b"]))
    blind, meta, seen = [], [], set()
    for p in json.loads(args.pairs.read_text(encoding="utf-8")):
        a, b = p["sentence_a"].strip(), p["sentence_b"].strip()
        k = key(a, b)
        if p["id"] in skip or k in skip or k in seen or not dates.get(a) or not dates.get(b):
            continue
        seen.add(k)
        blind.append({"id": p["id"], "sentence_a": a, "sentence_b": b, "date_a": dates[a], "date_b": dates[b]})
        meta.append({"id": p["id"], "nli_score": p["nli_score"], "date_a": dates[a], "date_b": dates[b]})
    (D / f"{args.name}_blind.json").write_text(json.dumps(blind, ensure_ascii=False, indent=1), encoding="utf-8")
    (D / f"{args.name}_pairs_full.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    same = sum(m["date_a"] == m["date_b"] for m in meta)
    print(f"{args.name}: {len(blind)} pairs ({same} same day, {len(blind) - same} different days)")


if __name__ == "__main__":
    main()
