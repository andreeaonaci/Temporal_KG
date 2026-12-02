#!/usr/bin/env python3
"""Sample Corpus A extraction output for manual checking (seeded, reproducible).

Writes four pools to data/evaluation/, each as <pool>_blind.json (what the
annotator sees, via scripts/annotate.py --pool <pool>) and <pool>_pairs_full.json
(the system output behind each item):

  extract_events     100 events, stratified by type     -> event precision
  extract_times       80 TIMEX3 expressions              -> normalisation accuracy
  extract_entities   100 entity mentions, by type        -> entity precision
  lifecycle_states    60 process-type event sentences    -> lifecycle state accuracy

    python scripts/build_extraction_pools.py
"""

from __future__ import annotations

import glob
import json
import random
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
EXPORTS = ROOT / "data" / "exports"
OUT = ROOT / "data" / "evaluation"
SEED = 20261203
LIFECYCLE_TYPES = ("TradeAgreement", "InvestmentProject", "DiplomaticMeeting", "InfrastructureProject", "SanctionOrRestriction")


def load(kind: str) -> list[dict]:
    return [json.loads(Path(f).read_text(encoding="utf-8")) for f in sorted(glob.glob(str(EXPORTS / kind / "*.json")))]


def stratified(items: list[dict], key, n: int, floor: int, rng: random.Random) -> list[dict]:
    groups = defaultdict(list)
    for it in items:
        groups[key(it)].append(it)
    picked = []
    for g in groups.values():
        rng.shuffle(g)
        picked += g[:floor]
    rest = [it for g in groups.values() for it in g[floor:]]
    rng.shuffle(rest)
    picked += rest[: max(0, n - len(picked))]
    rng.shuffle(picked)
    return picked[:n]


def write(pool: str, blind: list[dict], full: list[dict]) -> None:
    (OUT / f"{pool}_blind.json").write_text(json.dumps(blind, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / f"{pool}_pairs_full.json").write_text(json.dumps(full, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{pool}: {len(blind)} items")


def main() -> None:
    rng = random.Random(SEED)
    ent_files, tmp_files, ev_files = load("entities"), load("temporals"), load("events")
    names = {e["entity_id"]: (e["canonical_name"], e["entity_type"]) for f in ent_files for e in f["entities"]}
    times = {t["temporal_id"]: t for f in tmp_files for t in f["temporal_expressions"]}
    published = {f["article_id"]: ((f.get("source_article") or {}).get("published_at") or "")[:10] for f in ev_files}

    # events
    events = [e for f in ev_files for e in f["events"]]
    sample = stratified(events, lambda e: e["event_type"], 100, 5, rng)
    blind, full = [], []
    for e in sample:
        parts = [f"{names[i][0]} ({names[i][1].lower()})" for i in e.get("participant_entity_ids", []) if i in names]
        desc = f"{e['event_type']} · trigger: “{e['trigger']}” · participants: {', '.join(parts) or 'none'}"
        blind.append({"id": e["event_id"], "sentence_a": e["sentence"], "sentence_b": desc})
        full.append({"id": e["event_id"], "event_type": e["event_type"], "trigger": e["trigger"], "participants": parts,
                     "article_id": e["article_id"]})
    write("extract_events", blind, full)

    # time expressions
    exprs = [t for f in tmp_files for t in f["temporal_expressions"]]
    sample = stratified(exprs, lambda t: t.get("kind"), 80, 5, rng)
    blind, full = [], []
    for t in sample:
        value = t.get("normalized") if t.get("normalized") not in (None, "None", "") else "unresolved"
        desc = (f"“{t['text']}” → {value}" + (f" ({t['granularity']})" if t.get("granularity") not in (None, "None") else "")
                + f" · article published {t.get('anchor_date') or published.get(t['article_id'], '?')}")
        blind.append({"id": t["temporal_id"], "sentence_a": t["sentence"], "sentence_b": desc})
        full.append({"id": t["temporal_id"], "text": t["text"], "normalized": value, "kind": t.get("kind"),
                     "resolved": t.get("resolved"), "anchor_date": t.get("anchor_date")})
    write("extract_times", blind, full)

    # entity mentions
    mentions = [m for f in ent_files for m in f["mentions"]]
    sample = stratified(mentions, lambda m: m["entity_type"], 100, 15, rng)
    blind, full = [], []
    for m in sample:
        desc = f"“{m['text']}” → {m['entity_type'].lower()}" + (
            f" (normalised: {m['normalized_name']})" if m.get("normalized_name") and m["normalized_name"] != m["text"] else "")
        blind.append({"id": m["mention_id"], "sentence_a": m["sentence"], "sentence_b": desc})
        full.append({"id": m["mention_id"], "text": m["text"], "entity_type": m["entity_type"]})
    write("extract_entities", blind, full)

    # lifecycle states, with the classifier's prediction
    from src.temporal.lifecycle import EVENT_LIFECYCLES, LifecycleStateClassifier

    clf = LifecycleStateClassifier()
    pool = [e for e in events if e["event_type"] in LIFECYCLE_TYPES]
    sample = stratified(pool, lambda e: e["event_type"], 60, 8, rng)
    blind, full = [], []
    for e in sample:
        states = list(EVENT_LIFECYCLES[e["event_type"]].states)
        pred = clf.classify(e["sentence"], e["event_type"]) if clf.available() else None
        blind.append({"id": e["event_id"], "sentence_a": e["sentence"], "sentence_b": e["event_type"], "choices": states})
        full.append({"id": e["event_id"], "event_type": e["event_type"], "predicted_state": pred or "none"})
    write("lifecycle_states", blind, full)


if __name__ == "__main__":
    main()
