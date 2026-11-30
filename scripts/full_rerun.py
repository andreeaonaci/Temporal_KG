#!/usr/bin/env python3
# Copyright (c) 2026 Macarie Mihaela-Ancau, Onaci Andreea-Maria, Paul Petrut-Betuel.
# Provided as-is, without warranty.
# If this code contributes to a paper or publication, please credit the authors above.

"""Re-scrape and re-translate every known article (data/seed/all_articles.csv).

Built for a long unattended run on a fresh VM (see docs/VM_RUN.md):

  * resumable: URLs already in the database are skipped before scraping, so
    rerunning the same command continues where it stopped;
  * batched: progress is appended to logs/full_rerun_progress.jsonl after
    every batch, so a kill loses at most one batch;
  * translation backend comes from settings / env (vm_run.sh sets Google).

    python scripts/full_rerun.py                      # run / resume
    python scripts/full_rerun.py --limit 20           # smoke test
    python scripts/full_rerun.py --retry-failed       # redo translation failures
    python scripts/full_rerun.py --status             # progress summary only
"""

from __future__ import annotations

import argparse
import csv
import json
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.ingestion.models import ArticleRecord, FeedConfig  # noqa: E402
from src.utils.config import settings  # noqa: E402

SEED = ROOT / "data" / "seed" / "all_articles.csv"
FEED = FeedConfig(name="Full rerun", url="seed:data/seed/all_articles.csv",
                  country="bilateral", credibility=0.7)


def _db_path() -> Path:
    return settings.abs_path("database.sqlite_path")


def _progress_path() -> Path:
    return settings.abs_path("paths.logs") / "full_rerun_progress.jsonl"


def _parse_dt(value: str):
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except (ValueError, AttributeError):
        return None


def load_seed(path: Path) -> list[dict]:
    with path.open(encoding="utf-8", newline="") as f:
        return [r for r in csv.DictReader(f) if (r.get("url") or "").startswith("http")]


def stored_urls(db: Path) -> set[str]:
    if not db.exists():
        return set()
    with sqlite3.connect(db) as con:
        return {u for (u,) in con.execute("SELECT url FROM articles")}


def drop_failed(db: Path) -> int:
    """Delete articles whose translation failed so the next run retries them."""
    with sqlite3.connect(db) as con:
        n = con.execute("DELETE FROM articles WHERE status = 'error'").rowcount
        con.commit()
    return n


def status(seed_rows: list[dict]) -> None:
    db = _db_path()
    print(f"seed URLs        : {len(seed_rows)}")
    if not db.exists():
        print("database         : not created yet (run scripts/vm_setup.sh)")
        return
    with sqlite3.connect(db) as con:
        total, rel, err = con.execute(
            "SELECT count(*), coalesce(sum(is_relevant),0), coalesce(sum(status='error'),0) FROM articles"
        ).fetchone()
        scraped_fail = con.execute(
            "SELECT count(*) FROM articles WHERE coalesce(fetch_error,'') NOT IN ('') "
            "AND fetch_error NOT LIKE 'translation_failed%'"
        ).fetchone()[0]
    print(f"stored articles  : {total} ({total / max(1, len(seed_rows)):.1%} of seed)")
    print(f"relevant         : {rel}")
    print(f"translation fails: {err}  (rerun with --retry-failed)")
    print(f"scrape failures  : {scraped_fail}  (title-only articles)")
    prog = _progress_path()
    if prog.exists():
        lines = prog.read_text(encoding="utf-8").strip().splitlines()
        if lines:
            print(f"last batch       : {lines[-1]}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--seed", type=Path, default=SEED)
    ap.add_argument("--batch-size", type=int, default=200)
    ap.add_argument("--limit", type=int, default=None, help="process at most N pending URLs")
    ap.add_argument("--retry-failed", action="store_true", help="delete translation failures first")
    ap.add_argument("--status", action="store_true")
    args = ap.parse_args()

    seed_rows = load_seed(args.seed)
    if args.status:
        status(seed_rows)
        return

    db = _db_path()
    if not db.exists():
        sys.exit(f"{db} missing: run scripts/vm_setup.sh (or scripts/init_project.py) first")
    if args.retry_failed:
        print(f"removed {drop_failed(db)} failed articles for retry")

    done = stored_urls(db)
    pending = [r for r in seed_rows if r["url"] not in done]
    if args.limit:
        pending = pending[: args.limit]
    backend = settings("ingestion.translation_backend", "google")
    print(f"seed={len(seed_rows)} stored={len(done)} pending={len(pending)} backend={backend}", flush=True)
    if not pending:
        return

    from src.ingestion.pipeline import IngestionPipeline  # heavy imports after arg parsing

    pipeline = IngestionPipeline(show_progress=sys.stdout.isatty())
    prog = _progress_path()
    prog.parent.mkdir(parents=True, exist_ok=True)
    started, processed = time.monotonic(), 0
    for start in range(0, len(pending), args.batch_size):
        batch = pending[start: start + args.batch_size]
        stubs = [
            ArticleRecord(
                url=r["url"],
                title=r.get("title") or "",
                source_name=r.get("source_name") or "",
                feed_url=r.get("feed_url") or "",
                country=r.get("country") or "unknown",
                published_at=_parse_dt(r.get("published_at") or ""),
            )
            for r in batch
        ]
        stats = pipeline.run_feed(FEED, preloaded_stubs=stubs)
        processed += len(batch)
        elapsed = time.monotonic() - started
        eta_h = elapsed / processed * (len(pending) - processed) / 3600
        record = {
            "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "processed": processed, "pending_total": len(pending),
            "new": stats.articles_new, "dup": stats.articles_dup,
            "relevant": stats.articles_relevant, "errors": stats.errors,
            "sec_per_article": round(elapsed / processed, 2), "eta_hours": round(eta_h, 2),
        }
        with prog.open("a", encoding="utf-8") as f:
            f.write(json.dumps(record) + "\n")
        print(json.dumps(record), flush=True)


if __name__ == "__main__":
    main()
