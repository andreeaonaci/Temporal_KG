# Night plan, 3–4 December 2026

Goal: address the reviewer-level weaknesses of the paper, in order of severity, and compare
every component with what is established or state of the art in open source. Everything is
committed locally (not pushed). Status is updated as each step finishes.

Legend: ✅ done · 🔄 in progress · ⏳ needs you (human annotation) · ⛔ blocked

## 0. Ground rules for tonight

- No result is reported unless it was computed from files in the repo; numbers go into
  `docs/NIGHT_RESULTS.md` with the command that produced them.
- Human labels are never changed. LLMs are used only as baselines or for comparison.
- Every citation added to the paper is checked against a real source (DOI/arXiv/ACL Anthology).
- Tests must still pass after every code change.

## 1. Small real-data evidence for the temporal gate (severity 1)

The dated pool has 35 pairs (2 contradictions, 8 evolutions).

- ✅ 1a. Build a second dated pool from the **remaining** within-group pairs of Corpus A
      (334 comparisons exist; only 142 were sampled and only the incompatible ones dated).
      → `relation_pool2`: 158 distinct pairs (85 same day, 73 different days). All have NLI < 0.5
      (the first pool had taken every NLI-flagged pair), so this pool measures what NLI **misses**.
- ✅ 1b. Write `scripts/mine_dated_pairs.py` so the same pool can be mined from the
      rebuilt corpus as soon as the server finishes (one command).
- ⛔ 1c. Pool from the rebuilt 18k corpus: needs the server run to finish.

## 2. Extraction quality never measured (severity 2)

- ✅ 2a. Seeded samples built: 100 events, 80 time expressions, 100 entity mentions
      (`scripts/build_extraction_pools.py`).
- ✅ 2b. Annotation tool supports these tasks.
- ✅ 2c. Scoring script `scripts/score_extraction.py` (precision per type, κ, CIs).
- ⏳ 2d. You label them (≈1 h each person, or one person + 20% overlap).

## 3. Lifecycle verification never evaluated (severity 3)

- ✅ 3a. 60 process-type sentences with the zero-shot classifier's prediction.
- ✅ 3b. Scoring in `scripts/score_extraction.py` (state accuracy, coverage).
- ⏳ 3c. You label them.

## 4. Annotators are the authors (severity 4)

- Cannot be fixed tonight; already disclosed. Option for later: one external annotator on a
  20% subset.

## 5. No modern baselines (severity 5) — the main work tonight

For each component, compare with what is established in open source, on the **human gold**:

- ✅ 5a. Contradiction (dateless pool, 127 pairs): current `nli-deberta-v3-xsmall` vs
      larger open NLI models (e.g. `cross-encoder/nli-deberta-v3-base`/`-large`, and a
      DeBERTa-v3 model trained on MNLI+FEVER+ANLI+LingNLI+WANLI).
- ✅ 5b. Temporal gate on the dated pool with each NLI model, and an LLM detector
      (Claude Sonnet 5.5 given the dates) as the strong baseline.
- ✅ 5c. Semantic grouping (134 pairs): MiniLM vs established sentence encoders
      (`all-mpnet-base-v2`, `bge`, `e5`, …), each with its best threshold reported and the
      threshold-free AUC.
- ✅ 5d. Literature check: what is state of the art / standard for (i) temporal
      knowledge graphs from news, (ii) contradiction detection and claim evolution in
      news / fact-checking, (iii) LLM-as-judge reliability. Short notes with verified refs.

## 6. Paper focus and positioning (severity 6)

- ✅ 6a. Title and introduction centred on contradiction vs. evolution and on
      time-aware evaluation.
- ✅ 6b. Related work updated with the verified references from 5d.
- ✅ 6c. (baselines table in; extraction/lifecycle paragraph commented out until labels exist) Results: baselines table, extraction/lifecycle sections ready with placeholders
      (`\pending{}`) until your labels exist.

## 7. Partial results (severity 7)

- ⛔ Corpus B numbers wait for the server rebuild.

## 8. Wrap-up

- ✅ 8a. (compiled, 10 pages; full test suite not re-run after the new scripts) Tests, compile, commit (local).
- ✅ 8b. `docs/NIGHT_RESULTS.md`: what was done, numbers, commands, what you need to do.

---

# Part 2 (same night): reviewer bottlenecks, novelty, paper split, cleanup

## Bottleneck tracker (from the reviewer-style critique, in order of severity)

| # | Bottleneck | Status | What was done / what remains |
|---|---|---|---|
| B1 | Tiny real-data evidence for the gate (35 pairs, 2 contradictions, 8 evolutions) | 📝 | `relation_pool2` (158 pairs, recall side) ready for labels; `relation_poolB` (150, Corpus B) ready too; rebuild pool after the server run |
| B2 | Extraction quality never measured | ⏳ | pools + scorer ready (`extract_events/times/entities`); needs your labels |
| B3 | Lifecycle verification never evaluated | ⏳ | pool + scorer ready (`lifecycle_states`); if results are weak, move it to "proposed mechanism" |
| B4 | Annotators are the authors; κ 0.27–0.47 | 📝 | disclosed; LLM judges as an external check; plan an external annotator on a 20% subset |
| B5 | No modern baselines | ✅ | NLI models, encoders, LLM detector (Table V) |
| B6 | Paper does too much; title misses the main result | 🔄 | title/intro refocused; **split into two papers** (see `docs/PAPER_SPLIT.md`) |
| B7 | Partial results (old Corpus B build, small Corpus A) | ⛔ | waits for the server rebuild |
| B8 | The gate is a simple rule | 🔄 | position the contribution as evaluation + task framing; novelty check below |

## Part 2 steps

- ✅ P1. (198 passed) Full test suite after tonight's scripts.
- ✅ P2. (see docs/PAPER_SPLIT.md §1: FactTrack/Tsytsarau/ConflictBank/PaTeCon already have the gate idea) Novelty check: search for prior work on contradiction vs. update/evolution between
      news reports, temporal knowledge conflicts, and time-aware contradiction annotation.
- ✅ P3. `docs/PAPER_SPLIT.md`: two papers (conference + workshop), what goes where, the
      novelty claim of each, and the venue fit.
- [x] P4. B1: `relation_poolB` (150 dated pairs from Corpus B, stratified, ready to label). See NIGHT_RESULTS.
- [x] P5. Code cleanup: 4 review passes (reuse, simplification, efficiency, altitude), then:
  - new `scripts/eval_common.py`: one label loader (first-pass answer, Unsure dropped, guideline examples
    excluded for every `llm_*` judge), one gold rule (reconciled, else agreed), one kappa / P-R-F1 / Wilson;
    used by score_judge_pools, score_relation_pool, score_extraction, baseline_nli, baseline_embeddings,
    evaluate_argument_check, annotate (adjudication), mine_dated_pairs.
  - `src/temporal/reasoner.py`: `SEQUENTIAL_RELATIONS` + `is_sequential()` — the gate's rule now lives in one
    place (was copied in 4 scripts + corroboration).
  - `argument_check.contradicts`: mode `nli` (the default) skips argument analysis; month-prefix set built once.
  - annotate: agreed pairs written once at reconciliation start (was one rewrite per pair); dates shown when
    the units carry dates (not by task name); llm_judge_prompt derives its pools from annotate.POOL_TASK.
  - Verified: every scorer's output byte-identical before/after (8 commands), reconciliation file and server
    state identical, judge prompts identical, 198 tests pass.
  - Skipped (would change outputs or files): renaming the August judge files, embedding de-duplication in
    the (cached) baseline scripts, storing the task inside pool files.
- [ ] P6. Wrap-up: tests, compile, commit, results file.

### ⚠️ Scaling problems found on Corpus B (2,010 articles) — matter for the server rebuild

| | Problem | Status |
|---|---|---|
| S1 | `embed_many` embedded a whole event-type bucket in one forward pass → **killed, out of memory** (7 GB) | ✅ fixed (`e551100`): batches of 64, identical embeddings |
| S2 | semantic merge compared pairs in a pure-Python loop (~45M pairs for PolicyStatement alone) | ✅ fixed (`e551100`): block matrix products, identical pairs |
| S3 | **event-level** contradiction check: every pair inside an event group goes through NLI one at a time on CPU. Corpus B has event groups of 1,235 / 516 / 337 sentences → **1.1M pairs, days**. Claim groups are small (largest 16, 2,886 pairs in total). | ⛔ open. Corpus B was run claims-only (the dated pools use claims). For the server: batch NLI on GPU and/or skip the event-level check (the paper reports claims). Decide in the morning — capping changes output. |
