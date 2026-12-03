#!/usr/bin/env python3
"""Mine dated report pairs for contradiction/evolution annotation.

Pairs are the within-group comparisons of a corroboration run
(data/evaluation/nli_ablation_pairs_full.json format: id, sentence_a, sentence_b,
nli_score); each sentence is dated with the publication date of its article,
found through the per-article event files (data/exports/events). Pairs already in
an excluded pool are skipped, identical pairs are kept once.

    python scripts/mine_dated_pairs.py --name relation_pool2 --exclude nli_ablation
    # after the corpus rebuild, point --pairs/--events at the new export
    # large runs: --sample 150 draws a seeded stratified sample, at most 2 pairs per group

Writes data/evaluation/<name>_blind.json (for annotate.py, task "relation") and
<name>_pairs_full.json (NLI score and dates, for score_relation_pool.py).
"""

from __future__ import annotations

import argparse
import glob
import json
import random
from collections import defaultdict
from pathlib import Path

import sys

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.eval_common import D, pair_key as key  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--name", required=True)
    ap.add_argument("--pairs", type=Path, default=D / "nli_ablation_pairs_full.json")
    ap.add_argument("--events", default=str(ROOT / "data" / "exports" / "events" / "*.events.json"))
    ap.add_argument("--exclude", nargs="*", default=[], help="pools whose pairs are skipped")
    ap.add_argument("--sample", type=int, help="stratified sample size (default: keep every pair)")
    ap.add_argument("--seed", type=int, default=20261203)
    ap.add_argument("--min-words", type=int, default=0,
                    help="drop pairs with a sentence shorter than this, or with a link, @handle or broken encoding")
    args = ap.parse_args()

    dates = {}
    for f in glob.glob(args.events):
        d = json.loads(Path(f).read_text(encoding="utf-8"))
        pub = ((d.get("source_article") or {}).get("published_at") or "")[:10]
        for e in d.get("events", []):
            dates.setdefault(e["sentence"].strip(), pub)
    skip = set()
    for pool in args.exclude:
        for p in json.loads((D / f"{pool}_blind.json").read_text(encoding="utf-8")):
            skip.add(p["id"])
            skip.add(key(p["sentence_a"], p["sentence_b"]))
    blind, meta, seen = [], [], set()
    for p in json.loads(args.pairs.read_text(encoding="utf-8")):
        a, b = p["sentence_a"].strip(), p["sentence_b"].strip()
        k = key(a, b)
        if p["id"] in skip or k in skip or k in seen or not dates.get(a) or not dates.get(b) \
                or (args.min_words and not (usable(a, args.min_words) and usable(b, args.min_words))):
            continue
        seen.add(k)
        blind.append({"id": p["id"], "sentence_a": a, "sentence_b": b, "date_a": dates[a], "date_b": dates[b]})
        meta.append({"id": p["id"], "nli_score": p["nli_score"], "date_a": dates[a], "date_b": dates[b],
                     "group": p.get("record_key")})
    if args.sample:
        keep = sample(meta, args.sample, args.seed)
        blind = [b for b in blind if b["id"] in keep]
        meta = [m for m in meta if m["id"] in keep]
    (D / f"{args.name}_blind.json").write_text(json.dumps(blind, ensure_ascii=False, indent=1), encoding="utf-8")
    (D / f"{args.name}_pairs_full.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    same = sum(m["date_a"] == m["date_b"] for m in meta)
    print(f"{args.name}: {len(blind)} pairs ({same} same day, {len(blind) - same} different days)")
    if args.sample:
        print("  strata: " + ", ".join(f"{k} {sum(stratum(m) == k for m in meta)}" for k in STRATA))


def usable(sentence: str, min_words: int) -> bool:
    """A readable news sentence: long enough, no embed/link residue, no mojibake."""
    return len(sentence.split()) >= min_words and not any(t in sentence for t in ("http", ".com/", "@", "\u00e2", "\u00c3"))


# Share of the sample per stratum: NLI-flagged on different days (where the gate
# turns a contradiction into evolution), flagged on the same day, not flagged.
STRATA = {"flagged_different_days": 0.4, "flagged_same_day": 0.35, "not_flagged": 0.25}


def stratum(m: dict) -> str:
    if m["nli_score"] < 0.5:
        return "not_flagged"
    return "flagged_same_day" if m["date_a"] == m["date_b"] else "flagged_different_days"


def sample(meta: list[dict], n: int, seed: int, per_group: int = 2) -> set[str]:
    """Seeded stratified sample, at most per_group pairs from one group (one huge
    group must not dominate); a stratum short of pairs passes its quota on."""
    rng = random.Random(seed)
    pools = defaultdict(list)
    for m in sorted(meta, key=lambda m: m["id"]):
        pools[stratum(m)].append(m)
    keep, used, carry = set(), defaultdict(int), 0
    for name, share in STRATA.items():
        quota, taken = round(n * share) + carry, 0
        items = pools[name]
        rng.shuffle(items)
        for m in items:
            if taken == quota:
                break
            if used[m["group"]] < per_group:
                used[m["group"]] += 1
                keep.add(m["id"])
                taken += 1
        carry = quota - taken
    return keep


if __name__ == "__main__":
    main()
