# Codebase Roadmap: Temporal KG for China–Romania News

Snapshot date: 2026-11-29, branch `gdelt-bigquery-ingest`, HEAD `84f2175`.
Everything below was checked against the code, the config (`config/settings.yaml`), the
SQLite database (`db/temporal_kg.sqlite`), the JSON exports (`data/exports/`), and by running
the test suite and the evaluation scripts. Where the paper draft (`paper/paper.tex`) says
something different from the code, this document follows the code and points out the gap.

Companion document: `NOVELTY_ROADMAP.md` (research contributions and paper plan).

---

## 1. What the project does, in one paragraph

The system collects news articles that mention both China and Romania, from GDELT (API and
BigQuery) and RSS feeds. It scrapes the full text, translates it to English, and keeps the
articles that pass a keyword relevance filter. It then extracts entities, temporal
expressions, events (11 bilateral event types) and relations. Event mentions are grouped
into **claim groups** (same event reported by several articles), and each group gets a
credibility verdict: corroborated, weakly supported, contradictory or unresolved. The
verdict comes from source diversity (counted per publisher network), semantic merging of
paraphrases, NLI contradiction detection, an Allen-interval temporal gate, and a
claim-lifecycle state machine. The results are loaded into Neo4j and queried through five
competency questions.

## 2. Current state at a glance

| Area | State | Evidence |
|---|---|---|
| Article store | 18,136 articles in SQLite, 2,109 marked relevant | `db/temporal_kg.sqlite` |
| 2023 BigQuery corpus | 18,002 stored, 2,010 relevant; precision about 8% on a 40-article audit | `paper/results_gdelt_bq_2023.md` |
| Extraction outputs | From an **older 322-article corpus**; not re-run on the new 2,010 relevant articles | `data/exports/{entities,temporals,events,relations}` (322 files each) |
| Events | 1,194 events; **only 45 (3.8%) have a resolved date** (36 points, 9 intervals); 1,027 have no linked temporal expression | computed from exports |
| Claim groups | 898 groups: 851 unresolved, 23 weakly supported, 16 contradictory, 8 corroborated; 117 created by semantic merge | `data/exports/credibility/corroboration.claims.json` |
| Temporal gate / lifecycle in production | **0** groups flagged as claim evolution, **0** lifecycle violations | same file |
| Tests | 179 tests: 170 pass, **9 fail** (all in `tests/unit/test_translator.py`) | `pytest -q` |
| Neo4j | Loader and queries implemented; CQ numbers in the paper come from the older corpus | `src/graph/` |

## 3. Architecture and data flow

```
            ┌───────────── Discovery ─────────────┐
GDELT DOC API (gdelt_fetcher) ─┐
BigQuery GKG CSV (ingest_gdelt_csv) ─┼─► ArticleRecord stubs
RSS / Google News (rss_fetcher) ─┘
                 │
                 ▼  src/ingestion/pipeline.py :: IngestionPipeline.run_feed
   URL dedup ─► parallel scrape (trafilatura) ─► language detect ─► translate (NLLB local / Google)
   ─► content-hash dedup ─► RelevanceFilter (China term AND Romania term, sports exclusion)
   ─► ArticleStore: SQLite `articles` + data/processed/<date>/<hash>.json
                 │
                 ▼  scripts/run_*_extraction.py  (iterate relevant JSON via iter_cleaned_articles)
   EntityExtractor ─► data/exports/entities      (gazetteer + regex + spaCy NER)
   TemporalExtractor ─► data/exports/temporals   (py-heideltime, regex fallback, DCT = published_at)
   EventExtractor ─► data/exports/events         (verb-lemma triggers + regex fallback; same-sentence TIMEX link)
   RelationExtractor ─► data/exports/relations   (participated_in, located_in, syntactic:<verb>, ...)
   (optional) deepke_runner.py ─► regex "DeepKE-style" wrapper, not the DeepKE library
                 │
                 ▼  scripts/run_corroboration_analysis.py → CorroborationAnalyzer
   exact signature groups ─► semantic merge (MiniLM, τ=0.75, union-find per event type)
   ─► NLI contradiction (DeBERTa-v3-xsmall, both directions, relevance floor 0.15)
   ─► Allen gate (before/after/meets/met_by → evolution) ─► lifecycle FSM check
   ─► publisher-network diversity ─► credibility score + verification status
   ─► data/exports/credibility/corroboration.{claims,events}.{json,csv}
                 │
                 ├─► scripts/run_fake_news_analysis.py → ClaimVerifier + VeracityScorer (TCVS)
                 ▼
   scripts/load_graph.py → KnowledgeGraphLoader → Neo4j (Article, Entity, Event, TemporalExpression, Claim)
   scripts/run_competency_queries.py → CompetencyQueries (CQ1–CQ5)
```

Orchestrators: `scripts/run_full_pipeline.py` (all steps, with skip flags),
`scripts/run_big_experiment.sh` (RSS once plus GDELT quarterly from 2017),
`scripts/run_full_pipeline.sh`.

Storage contract: each stage reads the previous stage's per-article JSON files, keyed by
`article_id`, through `pipeline_utils.load_json_by_article`. Every stage can be re-run on
its own. Neo4j is only a sink; no stage reads back from it except the query scripts.

---

## 4. Module-by-module reference

Status legend:
- **Implemented**: works and is exercised.
- **Partial**: works, but parts are missing or dead.
- **Experimental**: works only for evaluation.
- **Unused**: not called by any pipeline.
- **Broken**: fails or is misleading.

### 4.1 Configuration and utilities (`src/utils/`, `config/`, `db/`)

| File | Purpose and implementation | Depends on | Status | Next steps |
|---|---|---|---|---|
| `config/settings.yaml` | Single source of configuration: paths, feeds, relevance terms, translation backend (`local`), extraction switches, credibility thresholds, publisher networks, domain lists | — | Implemented | Remove the `"ro"` Romania alias (§6, P1). Split the Romania geography aliases (Black Sea, Danube, Moldova) into a "weak" list. |
| `src/utils/config.py` | `_Settings`: loads the YAML, overlays `TEMPORAL_KG_<SECTION>_<KEY>` environment variables and `.env`; `settings(key, default)`, `settings.abs_path()` | PyYAML | Implemented | — |
| `src/utils/db.py` | `DatabaseManager`: WAL-mode SQLite, query and execute helpers, numbered migration runner; `get_db()` | `db/migrations/*.sql` | Implemented | The `entities`, `relations` and `temporal_expressions` tables are never written (0 rows); either write them or drop them. |
| `src/utils/logger.py` | `get_logger()` configured once from settings | — | Implemented | — |
| `db/migrations/001_core_schema.sql`, `002_ingestion_layer.sql` | Schema for `articles`, `sources`, `feeds`, `ingestion_runs`, plus NLP tables | — | Implemented | Add a column for the original-language text (see `content_raw`, §4.2). |

### 4.2 Ingestion (`src/ingestion/`)

| File | Purpose and implementation | Depends on | Status | Next steps |
|---|---|---|---|---|
| `models.py` | Dataclasses `ArticleRecord`, `FeedConfig`, `IngestionRunStats`, `ArticleStatus` | — | Implemented | — |
| `gdelt_fetcher.py` | `GdeltFetcher`: GDELT 2.0 DOC API query `"China" AND "Romania"`, 250 stubs per call, date windows, `_parse_seendate` | requests | Implemented; the API was unreliable during the project | — |
| `gdelt_pipeline.py` | `GdeltIngestionPipeline`: fetch, then `IngestionPipeline` | fetcher, pipeline | Implemented | — |
| `feed_parser.py`, `rss_fetcher.py`, `rss_pipeline.py` | RSS/Atom parsing into stubs (`load_configured_feeds`) and an RSS orchestrator | feedparser | Implemented | — |
| `google_news_resolver.py` | Resolves `news.google.com/rss/articles/...` wrappers to the publisher URL | requests | Implemented | — |
| `article_scraper.py` | `ArticleScraper.fetch()`: download plus trafilatura body extraction; returns `ScrapedArticle(ok, text, error)` | trafilatura | Implemented | 53% of 2023 GKG URLs fail (5,104 are HTTP 403). Add an archive fallback (Wayback or Common Crawl) if coverage matters. |
| `language_detector.py` | Seeded `langdetect` | langdetect | Implemented | Mislabels Chinese pages as `sv`/`ko`; consider fastText LID. |
| `translator.py` | `Translator`: local NLLB-200-distilled-600M (batched, GPU) or Google through deep-translator, with rate limiting and HTML-error-page detection (`_looks_like_error_page`); chunking | transformers, deep-translator | Partial | **NLLB-600M hallucinates on Chinese** (fluent, unrelated output). 9 unit tests fail because they assume the Google backend while the config selects `local`. Next: fix the tests (pin the backend inside the tests), add a hallucination check (length ratio, repetition, back-translation), consider a larger model for `zh`. |
| `relevance_filter.py` | `RelevanceFilter.check()`: case-insensitive whole-word alias regex; modes `strict`/`feed_aware`/`either`; sports-marker exclusion; sets `relevance_reason` | settings | Partial | Article-level co-occurrence gives about 8% topical precision at scale. Next: a sentence-level co-mention requirement, removing `"ro"`, and a learned relevance classifier (see NOVELTY_ROADMAP R-2). |
| `deduplicator.py` | URL SHA-256 plus content SHA-256 sets loaded from SQLite | db | Implemented | Near-duplicate (MinHash) dedup is missing; wire copies with small edits survive. |
| `pipeline.py` | `IngestionPipeline.run_feed()`: dedup, then parallel scrape (`scrape_workers: 16`), then translate, hash, relevance and store | all of the above | Implemented | Sets `content_raw = ""` (`pipeline.py:238`), so **the original-language text is discarded**; the paper says it is kept. Store it. The module docstring still describes the old title-only flow. |
| `article_store.py` | `ArticleStore`: writes SQLite rows and `data/processed/<date>/<url_hash>.json` | db | Implemented | — |

Ingestion scripts:

- `scripts/run_ingestion.py`: CLI for GDELT and RSS ingestion.
- `scripts/ingest_gdelt_csv.py`: BigQuery CSV into the pipeline, with `--skip` and `--limit`.
- `scripts/gdelt_bigquery.sql`: GKG query with the `#RO#`/`#CH#` ≥ 2 filter.
- `scripts/backfill_translation.py`, `scripts/recompute_relevance.py`,
  `scripts/normalize_translated_language.py`, `scripts/reset_google_news_articles.py`:
  maintenance.
- `scripts/retry_gdelt_backfill.sh`, `scripts/run_big_experiment.sh`: batch drivers.

Status: implemented. `recompute_relevance.py` is the tool for re-scoring the 18k stored
articles after relevance changes.

### 4.3 Extraction (`src/extraction/`)

| File | Purpose and implementation | Depends on | Status | Next steps |
|---|---|---|---|---|
| `pipeline_utils.py` | `iter_cleaned_articles` (relevant-only by default), `stable_id`, `build_event_signature` (type + trigger + participants + date), `build_claim_signature` (type + event signature + normalized sentence), `dependency_argument_mentions`, JSON I/O | settings | Implemented | Because the claim signature contains the exact sentence, exact grouping only merges identical sentences; the semantic merge does all real cross-outlet grouping. |
| `entity_extractor.py` | `EntityExtractor`: four rule passes (country aliases, city gazetteer, title-anchored persons, organization keywords), then spaCy `en_core_web_sm` NER ensemble, with span dedup by `(start, end, type)` | spaCy | Implemented | Measured on 25 gold sentences: hybrid F1 0.869 (P 0.791, R 0.964) vs gazetteer F1 0.769. No entity linking to Wikidata. |
| `entity_normalizer.py` | `EntityNormaliser`: alias to canonical name | — | Implemented | Small alias table; no cross-lingual linking. |
| `event_extractor.py` | `EventExtractor`: (1) a dependency layer that fires on verb lemmas and uses syntactic arguments as participants; (2) a regex fallback (`EVENT_RULES`, 11 types). Links an event to the **first TIMEX in the same sentence only**. Confidence is heuristic (0.66 + …) | spaCy, taxonomy | Partial | Event-type F1 0.746 (dependency) vs 0.742 (regex): the dependency layer adds recall but costs precision. **86% of events have no temporal link**, because there is no fallback to the publication date or to neighbouring sentences. That one fact disables the temporal gate in production (see NOVELTY_ROADMAP). |
| `relation_extractor.py` | `RelationExtractor`: pattern relations (`participated_in`, `located_in`, `announced_by`, `invested_in`) plus open `syntactic:<lemma>` relations from dependency arcs | spaCy, events | Implemented | 10,320 relations, 47% of them `participated_in`. No gold evaluation for relations. |
| `deepke_client.py`, `deepke_adapter.py`, `scripts/deepke_runner.py`, `scripts/run_deepke_extraction.py` | Runs a command template in a separate conda env and normalizes the output | subprocess | **Misleading** | `deepke_runner.py` imports only `re`/`json`/`hashlib`: it is a regex "DeepKE-style" wrapper, **not the DeepKE library**. `tools/deepke` does not exist. Either integrate real DeepKE (or a modern RE model) or remove the DeepKE claims from the paper. |

Extraction scripts: `scripts/run_entity_extraction.py`, `scripts/run_temporal_extraction.py`,
`scripts/run_event_extraction.py`, `scripts/run_relation_extraction.py`,
`scripts/run_entity_analysis.py`. These are thin CLIs; implemented.

### 4.4 Temporal (`src/temporal/`)

| File | Purpose and implementation | Depends on | Status | Next steps |
|---|---|---|---|---|
| `heideltime_client.py` | `HeidelTimeClient.extract_timex3()`: py-heideltime with the DCT set to `published_at`; parses TIMEX3; falls back to regex if Java/Perl/TreeTagger is missing | py-heideltime | Implemented | Only 268 TIMEX over 322 articles, 177 of them unresolved. Check whether HeidelTime actually ran or the regex fallback was used. |
| `date_normaliser.py` | `DateNormaliser.normalise()`: absolute, relative, interval, deadline and duration patterns, plus Romanian month names | — | Implemented | — |
| `temporal_extractor.py` | `TemporalExtractor`: picks HeidelTime or regex (`temporal.engine`) | the two above | Implemented | — |
| `reasoner.py` | `allen_relation()`: full 13 Allen relations with deterministic tie-breaking for degenerate intervals; `compare_ranges()` (missing end means a point; missing start means `unknown`); `coarsen_relation()`; `build_temporal_relations()`; `detect_temporal_inconsistencies()` | — | Partial | `build_temporal_relations()` is **never called**: event–event Allen relations are not written to the graph, although the paper says they are computed for every event pair. |
| `time_bucket_gate.py` | Rule-based stand-in for Allein et al.: `bucket_distance` (same day/week/month/quarter/beyond), `is_temporally_close` | reasoner | Experimental (baseline) | Uses **start dates only**, so it cannot see interval overlap by construction. This is the only reason it loses to Allen in the ablation (`interval_001`). Add an interval-aware variant to make the baseline fair. |
| `lifecycle.py` | `EVENT_LIFECYCLES` (11 hand-written FSMs with 3–5 states and NLI hypothesis templates); `LifecycleStateClassifier.classify()` (zero-shot argmax entailment, threshold 0.5); `verify_sequence()` (sort by date, check **adjacent** transitions, skip repeats and undated states) | contradiction_nli | Partial | Has never fired on real data and has **no unit tests**. The adjacency check flags legal paths with an unreported middle state (proposed → ratified) as violations; use reachability (transitive closure). Same-date ordering is arbitrary. The paper's table lists a `resumed` state that the code does not have. |

### 4.5 Ontology (`src/ontology/`)

| File | Purpose and implementation | Depends on | Status | Next steps |
|---|---|---|---|---|
| `taxonomy.py` | `EVENT_TAXONOMY`: 11 event types mapped to CAMEO, GDELT and IPTC labels; `annotate_event()` attaches them | — | Implemented (lookup table) | No OWL/RDF serialization exists, and OWL-Time is used only as naming (`start_date`/`end_date`). Some CAMEO mappings are questionable (TradeAgreement as "07 Provide Aid", InvestmentProject as "08 Yield"). Review them, or describe them as "loosely aligned". |

### 4.6 Credibility (`src/credibility/`)

| File | Purpose and implementation | Depends on | Status | Next steps |
|---|---|---|---|---|
| `scorer.py` | `CredibilityScorer.score_url()`: three tiers (reliable 1.0, state-affiliated 0.65, default 0.5) from config lists; uses `removeprefix("www.")` correctly | settings | Implemented | The paper's "+0.05 named author, +0.03 recency, hyperlink count" adjustments **do not exist in code**. |
| `publisher_networks.py` | `resolve_publisher()`: domain-suffix map to a network id (Xinhua, People's Daily, CGTN, …); unmapped domains map to themselves | settings | Implemented | Hand-written map. Ownership-based or copy-detection-based clustering would generalize it (NOVELTY C-3). |
| `semantic_similarity.py` | `SemanticSimilarityScorer`: MiniLM-L6 mean-pooled, L2-normalized embeddings (max 128 tokens), cosine, threshold 0.75 | transformers | Implemented | — |
| `lexical_similarity.py` | `LexicalOverlapScorer`: Jaccard baseline with the same interface | — | Experimental (baseline) | Its result (F1 0.75 vs 1.00 on n=10) is **not reported in the paper**. |
| `contradiction_nli.py` | `ContradictionDetector`: DeBERTa-v3-xsmall cross-encoder; `contradiction_score` = max over both directions; `entailment_score` for zero-shot use | transformers | Implemented | P = R = 0 on 141 real pairs: fails on formulaic press-release text (template-identical sentences with different facts). Needs a stronger or adapted NLI model, or a numeric/entity-aware check. |
| `corroboration.py` | `CorroborationAnalyzer`: builds `EvidenceRecord`s; `_summarize` runs exact grouping, then `_merge_semantic_groups` (union-find, per event type), `_detect_semantic_contradiction` (relevance floor, then NLI, then Allen gate), lifecycle verification, publisher-network diversity, `_credibility_score` (domain mean + support bonus + diversity bonus − 0.35 contradiction penalty), `_verification_status` | most of the above | Partial | **Bug**: `_source_domain()` uses `.lstrip("www.")`, which strips any leading `w` and `.` characters (`www.wenxuecity.com` → `enxuecity.com`); the same bug is in `graph_loader.py:249`. The structural contradiction (`len(event_types) > 1`) can never fire for claim groups (the signature and the merge are both per type). The lifecycle check runs only when `claim_evolution` is true, which never happened on real data. The O(n²) pair loops are fine at the current scale. |
| `veracity_score.py` | `VeracityScorer` (TCVS): weighted blend of credibility, corroboration (saturating support and diversity) and temporal consistency; hard override to "contested"; leave-one-out `ablation_report` | settings | Implemented | **Absent from the paper.** Its temporal component is always 1.0 because of the bug in `fake_news.py`. |
| `fake_news.py` | `ClaimVerifier.assess()`: runs corroboration, then TCVS labels | corroboration, veracity, reasoner | **Partial / buggy** | `detect_temporal_inconsistencies()` is applied to summarized group rows, which have no `start_date`, `end_date` or `event_id`. The issue map is keyed by `None` and never matches, so `temporal_issue_count` is always 0. There are two competing label schemes: `corroboration._verification_status` (4 labels) and TCVS (4 different labels). |

Credibility scripts:

- `scripts/run_corroboration_analysis.py`, `scripts/run_fake_news_analysis.py`,
  `scripts/export_contradictions_fake_news.py`: production runs.
- `scripts/evaluate_corroboration.py` (`--baseline lexical`, `--sweep`),
  `scripts/evaluate_contradiction.py`, `scripts/evaluate_temporal_contradiction.py`,
  `scripts/evaluate_veracity.py`: ablations.
- `scripts/mine_real_candidate_pairs.py`, `scripts/mine_semantic_ablation_pairs.py`,
  `scripts/mine_nli_ablation_pairs.py`: mine real pair pools.
- `scripts/label_pairs.py`, `scripts/compute_iaa.py`: blind labeling and Cohen's κ.
- `scripts/generate_experiment_report.py`: summary report.

Status: implemented. The LLM-judge label files are in `data/exports/*judge*.json`.

### 4.7 Graph (`src/graph/`)

| File | Purpose and implementation | Depends on | Status | Next steps |
|---|---|---|---|---|
| `neo4j_connector.py` | Thin driver wrapper with a guarded import | neo4j | Implemented | — |
| `cypher.py` | Constraints (id uniqueness on Article, Entity, Event, TemporalExpression, Claim), indexes, and `MERGE` statements: `MENTIONS`, `REPORTED_IN`, `INVOLVES`, `HAS_TIME`, `RELATED_TO` | — | Implemented | The paper names `PARTICIPATED_IN`, `OCCURRED_AT`, `VALID_DURING`, `CORROBORATES` and indexes on `canonical_name` and `url_hash`; **none of these exist**. There are no Allen-relation edges and no claim-group or verdict nodes. |
| `graph_loader.py` | `GraphSchemaInitializer`; `KnowledgeGraphLoader.load()`: batched MERGE from the JSON exports; `_temporal_record`/`_time_bounds`/`_expand_date` expand month/year granularity into intervals | cypher, pipeline_utils | Partial | Has the `lstrip` bug. Granularity expansion turns *imprecise* dates into *validity* intervals (see NOVELTY C-1). The credibility enrichment (merge, NLI, gate, lifecycle) is **not loaded**; `Claim` nodes use exact signatures only. |
| `competency_queries.py` | `CompetencyQueries`: Cypher for CQ1–CQ5 with a strict per-event `INVOLVES` join on the China and Romania entities | connector | Implemented | CQ4 needs the enriched claim groups in the graph. |
| `query_layer.py` | `TemporalGraphQueries`: reusable timeline and range queries | connector | Implemented | — |

Graph scripts:

- `scripts/init_graph_schema.py`, `scripts/load_graph.py`, `scripts/check_neo4j.py`: setup
  and loading.
- `scripts/run_competency_queries.py`, `scripts/run_competency_queries_direct.py` (without
  Neo4j), `scripts/run_query_examples.py`, `scripts/run_event_timelines.py`: queries.
- `scripts/run_graph_visualization.py`, `scripts/run_neo4j_viz.py`,
  `scripts/generate_timeline.py.py` (note the double extension): visualization.

Status: implemented.

### 4.8 Evaluation and reporting (`src/evaluation/`, `src/reporting/`)

| File | Purpose and implementation | Status | Next steps |
|---|---|---|---|
| `src/evaluation/gold_loader.py`, `metrics.py`, `pipeline.py`, `report_generator.py` | Gold loading, P/R/F1 and temporal accuracy, an end-to-end evaluation driver (`scripts/run_evaluation.py`, `scripts/evaluate_extraction.py`) | Implemented | Gold sets are tiny (10–25 items) and single-annotator. |
| `src/reporting/helpers.py`, `plotly_viz.py` | Notebook helpers and Plotly charts | Implemented | — |
| `tests/fixtures/gold_*.json` | Corroboration (10), contradiction (10), temporal contradiction (12, of which 2 are intervals), extraction (25) | Implemented | All hand-constructed by the authors. |
| `tests/unit/*`, `tests/integration/*` | 179 tests | 9 failing | Fix `test_translator.py` (backend assumption). |

### 4.9 Paper assets (`paper/`)

| File | Status | Note |
|---|---|---|
| `paper.tex` | Draft, compiled PDF committed | Several claims don't match the code (see NOVELTY_ROADMAP §5). |
| `novelty.tex` | Not `\input` | Has a typo (`\abel`), and an `algorithm` environment closed with `\end{figure}`, which would break compilation if included. |
| `results_gdelt_bq_2023.md` | Current | 2023 corpus analysis. |
| `system_diagram.py` | Implemented | Generates `system_diagram.{pdf,png}`. |
| `paper.aux`, `.fls`, `.fdb_latexmk`, `.synctex.gz`, `.pdf` | Committed build artifacts | Add them to `.gitignore`. |

---

## 5. Implemented vs planned

**Implemented and exercised on real data:**
- multi-source ingestion with full-text scraping, translation and relevance filtering;
- the 18k-article 2023 corpus;
- rule and spaCy entity and event extraction;
- HeidelTime temporal extraction;
- the semantic merge (117 merged groups);
- NLI contradiction (16 contradictory groups);
- publisher-network diversity;
- Neo4j loading and CQ1–CQ5 (on the older corpus).

**Implemented but never triggered on real data:**
- the Allen temporal gate (0 evolution flags);
- lifecycle verification (0 runs that changed anything);
- the TCVS temporal-consistency component (always 1.0 because of a bug);
- structural contradiction for claims (impossible by construction).

**Claimed in the paper but not implemented:**
- real DeepKE integration;
- event–event Allen relations stored in the graph;
- the paper's Neo4j relationship names and indexes;
- source-score adjustments for author, recency and links;
- original-text preservation in `content_raw`;
- an OWL ontology artifact.

**Planned or not started:**
- extraction on the 2023 corpus;
- a learned relevance classifier;
- multilingual NER without translation;
- a validated lifecycle ontology;
- human second-annotator labels;
- a real-data evolution benchmark.

## 6. Known issues (ranked)

| # | Issue | Where | Impact |
|---|---|---|---|
| P1 | 86% of events have no date, so the temporal gate and lifecycle check never fire | `event_extractor.py` (same-sentence TIMEX link only) | Disables the paper's main contribution in production |
| P1 | Relevance precision is about 8% at scale; `"ro"` alias; sports leakage | `relevance_filter.py`, `settings.yaml` | Corpus is mostly off-topic |
| P1 | TCVS temporal signal is dead | `fake_news.py` (`detect_temporal_inconsistencies` on group rows) | Wrong veracity ablation |
| P1 | `lstrip("www.")` domain bug | `corroboration.py:548`, `graph_loader.py:249` | Corrupts domains starting with `w`, and therefore publisher resolution |
| P2 | NLLB-600M hallucinates on Chinese; original text discarded | `translator.py`, `pipeline.py:238` | Silent corruption; cannot be audited |
| P2 | NLI precision collapse on formulaic text | `contradiction_nli.py` | Contradiction flags are unreliable |
| P2 | Lifecycle check uses adjacency, not reachability | `lifecycle.py::verify_sequence` | False violations once it fires |
| P2 | Time-bucket baseline ignores end dates | `time_bucket_gate.py`, `evaluate_temporal_contradiction.py` | Allen-vs-bucket comparison is not fair |
| P3 | DeepKE is a regex stand-in | `scripts/deepke_runner.py` | Misleading claim |
| P3 | 9 failing translator tests | `tests/unit/test_translator.py` | CI noise |
| P3 | Two label schemes; structural contradiction is dead code for claims | `corroboration.py`, `veracity_score.py` | Confusing outputs |
| P3 | About 130 files show line-ending-only modifications in the working tree | repo | Noisy diffs; add `.gitattributes` |

## 7. Prioritized implementation roadmap

Dependencies are shown as `← task`.

| Order | Task | Depends on | Done when |
|---|---|---|---|
| E1 | Fix the `lstrip` bug (2 sites); fix TCVS temporal issue mapping (map by member `event_ids`); fix the translator tests | — | Unit tests green; a test with domain `www.wsj.com` resolves to `wsj.com` |
| E2 | Store the original-language text (`content_raw` or a new column) | — | Non-empty for translated rows |
| E3 | Relevance v2: drop `"ro"`, sentence-level co-mention option, extended sports markers; re-score with `recompute_relevance.py` | — | Precision measured on a 100–200 article audit |
| E4 | Event dating v2: fall back to (a) the nearest TIMEX within ±1 sentence, then (b) the publication date as **report time**, and keep the two times in separate fields (`event_time`, `report_time`) | — | ≥ 70% of events have at least a report time; source of each date recorded |
| E5 | Run extraction, corroboration and graph loading on the 2023 relevant corpus | E3, E4 | New exports and graph; CQ numbers refreshed |
| E6 | Interval-aware time-bucket baseline; reachability-based lifecycle check; stable tie-break for same-day states | — | Unit tests for both |
| E7 | Load the credibility enrichment into Neo4j (ClaimGroup nodes, verdict, reasons, Allen edges between claims) | E5 | CQ4 runs natively in Cypher |
| E8 | Replace or relabel DeepKE; align the paper with the real graph schema | — | Paper and code agree |
| E9 | Translation quality guard (repetition, length ratio, back-translation score) and flagging | E2 | Suspect translations flagged and excluded from extraction |
| E10 | `.gitattributes` for line endings; ignore LaTeX build files | — | Clean `git status` |

Research-facing tasks (benchmarks, baselines, evaluation design) are in `NOVELTY_ROADMAP.md` §6.

## 8. How to run (reference)

```bash
conda activate myenv                       # project env (python 3.11)
python scripts/init_project.py             # folders, .env, SQLite migrations
python scripts/ingest_gdelt_csv.py data/raw/gdelt_bq_2023.csv --skip N
python scripts/run_entity_extraction.py && python scripts/run_temporal_extraction.py \
  && python scripts/run_event_extraction.py && python scripts/run_relation_extraction.py
python scripts/run_corroboration_analysis.py && python scripts/run_fake_news_analysis.py
python scripts/init_graph_schema.py && python scripts/load_graph.py
python scripts/run_competency_queries.py
python scripts/evaluate_temporal_contradiction.py   # and the other evaluate_*.py
python -m pytest -q
```
