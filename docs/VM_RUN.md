# Full rerun on a VM: re-scrape and re-translate everything

This rebuilds the article corpus from scratch on a clean Linux machine. Every
article we ever ingested (18,212 URLs in `data/seed/all_articles.csv`) is
scraped again, translated to English with the local NLLB-200 model
(`facebook/nllb-200-distilled-600M`, downloaded from Hugging Face by
`vm_setup.sh`; no token needed), filtered for relevance, and stored. Google
Translate is not used by default: it blocks server IPs. This time the
original-language text is kept in `content_raw`.

The pages must be downloaded again because the old database never stored the
original text: earlier translations were done with the local NLLB model and the
source text was discarded.

## Requirements

- Linux with Python ≥ 3.10 and `python3-venv`.
- An NVIDIA GPU is strongly recommended. On CPU the model works but is many times slower.
- About 10 GB of free disk space (torch ~3–5 GB, model ~2.5 GB, results ~1 GB).
- **Open outbound internet access.** The run downloads pages from thousands of
  news sites and calls `translate.google.com`.
  - In a Claude Code cloud environment, set the environment's network access to
    **Full**. A restricted or "trusted sites" setting blocks the news sites and
    Google.
  - `vm_setup.sh` ends with a connectivity check that tells you whether access
    works.
- **A machine that stays up for the whole run.** Expect roughly 8–15 hours: about
  1.5–3 s per article, mostly scraping and Google's rate limit.
  - The run is resumable, so a restart costs at most one batch (200 articles).
  - A session that is suspended when you close the browser will pause the
    run. Check `status` and run `start` again when you come back.

## Setup (once)

```bash
git clone -b gdelt-bigquery-ingest https://github.com/andreeaonaci/Temporal_KG.git
cd Temporal_KG
bash scripts/vm_setup.sh        # venv + deps + empty database + connectivity check
bash scripts/vm_run.sh test     # scrape + translate 10 articles, print status
```

If you already have the repository, run `git pull origin gdelt-bigquery-ingest`
instead of `git clone`.

## Run

```bash
bash scripts/vm_run.sh start    # background, survives logout, auto-restarts on crash
bash scripts/vm_run.sh status   # stored / relevant / failures / ETA of last batch
bash scripts/vm_run.sh log      # follow output (Ctrl-C stops following, not the run)
bash scripts/vm_run.sh stop     # stop; `start` resumes where it left off
```

When all URLs are done, `start` automatically runs one more pass that retries
the translation failures, and then prints `FINISHED` in the log.

| Setting (env var, exported before `start`) | Default | Meaning |
|---|---|---|
| `TEMPORAL_KG_INGESTION_TRANSLATION_BACKEND` | `local` | `local` (NLLB) or `google`. Export it before `vm_setup.sh` too, so setup installs the right things |
| `TEMPORAL_KG_INGESTION_TRANSLATION_GOOGLE_FALLBACK` | `false` | `true` sends languages the local model doesn't cover to Google; `false` marks them failed instead |
| `TEMPORAL_KG_INGESTION_MIN_BODY_CHARS` | `1000` | A scraped page shorter than this (Chinese/Japanese/Korean characters count 3×) is treated as junk and the article is stored title-only |
| `TEMPORAL_KG_INGESTION_TRANSLATION_RATE_LIMIT_DELAY` | `0.3` | Seconds between Google requests (about 3.3/s; Google's hard limit is 5/s and 200k/day). Raise it if the log shows pauses |
| `TEMPORAL_KG_INGESTION_TRANSLATION_MAX_RETRIES` | `4` | Attempts per chunk, with exponential backoff (2 s, 4 s, 8 s) |
| `TEMPORAL_KG_INGESTION_TRANSLATION_BREAKER_PAUSE` | `600` | After 3 chunks in a row fail, the whole run pauses this many seconds (doubling to 1 h) instead of failing articles |
| `TEMPORAL_KG_INGESTION_SCRAPE_WORKERS` | `8` | Parallel page downloads |

## Outputs

These are all gitignored and stay on the VM until you copy them:

| Path | Content |
|---|---|
| `db/temporal_kg.sqlite` | The new article database. `content_clean` holds the English text, `content_raw` the original |
| `data/processed/<date>/*.json` | One JSON file per article |
| `logs/full_rerun_progress.jsonl` | One line per batch: counts, seconds per article, ETA |
| `logs/full_rerun.out`, `logs/temporal_kg.log` | Run output and detailed log |

To bring the results home:

```bash
tar czf rerun_results.tgz db/temporal_kg.sqlite data/processed logs/full_rerun_progress.jsonl
# then download it, e.g.: scp vm:Temporal_KG/rerun_results.tgz .
```

Do not commit the database to git. It is about 100+ MB, and it holds full
article texts.

## Notes

- **Language detection uses the domain.** On a country domain (`.cn`, `.ro`,
  `.de`, …), a detected language the domain doesn't allow, or "unknown", is
  replaced by the domain's language. English always wins, since many national
  sites have English editions. The map is `_TLD_LANGS` in
  `src/ingestion/language_detector.py`.

- **Translation failures.** Google's free endpoint has no quota guarantee. When
  it throttles, requests back off and retry. An article whose translation still
  fails is stored with status `error` and retried by `--retry-failed`, which
  `start` runs automatically at the end, or which you can run with
  `.venv/bin/python scripts/full_rerun.py --retry-failed`.
- **Scrape failures.** About half of the 2023 GDELT URLs returned HTTP 403, 404 or
  timeouts last time. Those articles are stored title-only, exactly as before.
  This is expected and is not retried.
- **Rebuilding the seed.** The seed is built from the local database by
  `scripts/build_seed_urls.py`. Rebuild and recommit it only if you ingest new
  sources locally.
