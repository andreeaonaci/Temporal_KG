#!/usr/bin/env python3
# Copyright (c) 2026 Macarie Mihaela-Ancau, Onaci Andreea-Maria, Paul Petrut-Betuel.
# Provided as-is, without warranty.
# If this code contributes to a paper or publication, please credit the authors above.

"""Collect every article URL this project has ever seen into one seed CSV.

The article database, scraped JSON and BigQuery exports are gitignored, and the
original-language text was never stored, so a fresh machine can only rebuild
the corpus by scraping the URLs again. This writes data/seed/all_articles.csv
(committed) for scripts/full_rerun.py.

The seed is every article that was actually ingested (data/processed JSON,
i.e. the ~18k rows of the database), minus test fixtures. The BigQuery CSVs
in data/raw/ only enrich those rows with the original-language PAGE_TITLE
(stored titles were machine-translated); CSV URLs that were never ingested
(e.g. the unused looser export job_InBZDq...csv) are NOT added.

    python scripts/build_seed_urls.py
"""

from __future__ import annotations

import csv
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "seed" / "all_articles.csv"
FIELDS = ["url", "title", "published_at", "source_name", "feed_url", "country", "origin"]


def _gkg_date(raw: str) -> str:
    raw = (raw or "").strip()
    return f"{raw[:4]}-{raw[4:6]}-{raw[6:8]}T00:00:00+00:00" if len(raw) >= 8 and raw[:8].isdigit() else ""


def main() -> None:
    rows: dict[str, dict] = {}

    for path in sorted((ROOT / "data" / "processed").rglob("*.json")):
        a = json.loads(path.read_text(encoding="utf-8"))
        url = (a.get("url") or "").strip()
        if not url.startswith("http") or "example.com" in url or "example.org" in url:
            continue
        rows[url] = {
            "url": url,
            "title": a.get("title") or "",
            "published_at": a.get("published_at") or "",
            "source_name": a.get("source_name") or "",
            "feed_url": a.get("feed_url") or "",
            "country": a.get("country") or "unknown",
            "origin": "processed_json",
        }

    csvs = [p for p in sorted((ROOT / "data" / "raw").glob("*.csv"))]
    for path in csvs:
        with path.open(encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                url = (r.get("url") or "").strip()
                if not url.startswith("http"):
                    continue
                row = rows.get(url)
                if row is None:
                    continue
                # The CSV title is the original-language page title; stored
                # JSON titles were machine-translated, so prefer the CSV one.
                title = html.unescape(r.get("title") or "").strip()
                if title:
                    row["title"] = title
                if not row.get("published_at"):
                    row["published_at"] = _gkg_date(r.get("date", ""))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        for row in sorted(rows.values(), key=lambda r: (r.get("published_at") or "", r["url"])):
            w.writerow({k: row.get(k, "") for k in FIELDS})
    print(f"{len(rows)} unique URLs -> {OUT.relative_to(ROOT)}", file=sys.stderr)


if __name__ == "__main__":
    main()
