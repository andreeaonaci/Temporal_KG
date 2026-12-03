# Night results, 3–4 December 2026

Every number below comes from a file in the repo; the command that produced it is given.

## 5a/5b. Contradiction detector: open NLI models on the human gold

`python scripts/baseline_nli.py` (scores cached in `data/evaluation/baselines/`).
Dateless: 127 distinct pairs of `nli_ablation`, 48 contradictions (reconciled). Threshold 0.5,
both directions, max (Eq. 2). Dated: the 35 pairs of `relation_pool` (reconciled).

| Model | P [95% CI] | R [95% CI] | F1 | AP | AUC | dated: flags alone → after Allen gate |
|---|---|---|---|---|---|---|
| nli-deberta-v3-xsmall (system) | 0.51 [0.40,0.63] | 0.77 [0.63,0.87] | 0.62 | 0.51 | 0.67 | 29 → 19 (1 of 2 contradictions kept) |
| nli-deberta-v3-base | 0.56 [0.42,0.69] | 0.58 [0.44,0.71] | 0.57 | 0.66 | 0.74 | 24 → 16 |
| nli-deberta-v3-large | 0.55 [0.41,0.69] | 0.54 [0.40,0.67] | 0.55 | 0.66 | 0.71 | 24 → 17 |
| DeBERTa-v3-base-mnli-fever-anli | 0.58 [0.42,0.73] | 0.44 [0.31,0.58] | 0.50 | 0.58 | 0.68 | 13 → 9 |
| DeBERTa-v3-large-mnli-fever-anli-ling-wanli | 0.54 [0.38,0.69] | 0.42 [0.29,0.56] | 0.47 | 0.52 | 0.64 | 13 → 6 (flags both contradictions; gate drops Huawei) |

Dated pool detail (flags alone → after gate, by gold label):

- xsmall: consistent 17→16, contradiction 1→1, evolution 5→0, unrelated 6→2
- large-mnli-fever-anli-ling-wanli: consistent 5→4, contradiction 2→1, evolution 2→0, unrelated 4→1

Reading:

- Bigger NLI models rank better (AP 0.66 vs 0.51) but none is better at the 0.5 threshold on the
  dateless labels; recall drops as they become more conservative.
- On the dated pool, the robust NLI model (MNLI+FEVER+ANLI+LingNLI+WANLI) removes most of the
  compatible same-day false alarms that the gate cannot touch: 6 pairs survive the gate instead
  of 19. It is the first change that attacks the remaining error type.
- The gate itself drops the Huawei contradiction for that model: the two reports were published
  in 2020 and 2025, so with publication dates as event times they look sequential. This is the
  publication-date proxy failing, not the relation logic.
- The xsmall score recomputed here (max_length 256) differs slightly from the paper's stored
  scores (P 0.52, R 0.81, max_length 128).

## 5c. Semantic grouping: open sentence encoders on the human gold

`python scripts/baseline_embeddings.py`. 134 pairs of `semantic_ablation`, 78 same claim
(reconciled). Each encoder with its recommended pooling/prefix, L2-normalised cosine.

| Encoder | P@0.75 | R@0.75 | F1@0.75 | best F1 (threshold) | AP | AUC |
|---|---|---|---|---|---|---|
| all-MiniLM-L6-v2 (system) | 0.94 | 0.65 | 0.77 | 0.87 (0.65) | **0.93** | **0.92** |
| all-mpnet-base-v2 | 0.92 | 0.74 | 0.82 | 0.88 (0.65) | 0.92 | 0.91 |
| bge-large-en-v1.5 | 0.85 | 0.68 | 0.76 | 0.88 (0.65) | 0.88 | 0.87 |
| e5-large-v2 | 0.72 | 1.00 | 0.84 | 0.90 (0.87) | 0.90 | 0.91 |
| bge-m3 | 0.86 | 0.49 | 0.62 | 0.89 (0.64) | 0.87 | 0.88 |

Reading:

- The system's small encoder ranks pairs at least as well as the larger established ones
  (AP 0.93). Cosine thresholds are model-specific, so the 0.75 column is fair only for MiniLM.
- The useful change is the threshold: 0.65 instead of 0.75 gives F1 0.87. That threshold is
  chosen on the evaluation data, so it is optimistic; it confirms the paper's remark that the
  threshold is conservative.
- Caveat: the pool was stratified on MiniLM scores (near-threshold pairs), which makes it hard
  for MiniLM in particular; the comparison is not biased in MiniLM's favour.

## 5b. LLM detector given the dates (dated pool)

`python scripts/score_relation_pool.py`. Two Claude Sonnet 5.5 judges (Claude Code subagents,
guideline v2, no access to human labels), `relation_pool`, 35 pairs; the 6 pairs that appear as
worked examples in the guideline are excluded for the LLMs (n = 29).

| Detector | contradiction TP / FP / FN | other |
|---|---|---|
| NLI xsmall alone | 1 / 28 / 1 | — |
| NLI xsmall + Allen gate | 1 / 18 / 1 | 5 of 8 evolutions recognised |
| NLI large-wanli + Allen gate | 1 / 5 / 1 | see 5a |
| LLM judge A, with dates | 1 / 0 / 0 | accuracy 0.86, κ 0.72 (4 classes) |
| LLM judge B, with dates | 1 / 0 / 0 | accuracy 0.79, κ 0.55 |

Both LLM judges label 4 of the 7 non-example evolution pairs as consistent (they never call
them contradictions), and make no false contradiction calls.

Reading: given the dates, an LLM is the strongest detector here; the pipeline's NLI + gate
combination is far noisier. This is the baseline the paper was missing. Caveat: n = 29 with one
non-example contradiction.

`relation_pool2` (158 pairs, no human labels yet): both LLM judges returned **identical** labels
(132 consistent, 20 evolution, 4 unrelated, 1 contradiction, 1 unsure); one reported using
"consistent" as the default and listing the other 25 explicitly. Kept as predictions only.

## 5d. Where the paper stands relative to established and state-of-the-art work

Verified sources (venue checked on ACL Anthology / arXiv / publisher):

| Topic | Established / SOTA work | What it means for the paper |
|---|---|---|
| Temporal fact-checking | Allein et al., Findings of EACL 2023 (time-bucket embeddings, already cited); Barik, Hsu, Lee, *Time Matters*, EMNLP 2024 Industry, pp. 657–664 (TACV: extract claim events with time expressions, retrieve time-matched evidence; T-FEVER, T-FEVEROUS) | Closest recent work uses time to **retrieve** evidence; ours uses the exact interval relation to **interpret a disagreement** (contradiction vs. evolution) between reports. Complementary; cite both. |
| "Same event?" (our main remaining error) | Cross-document event coreference; ECB+ (Cybulska & Vossen, LREC 2014) is the standard benchmark | The compatible same-day pairs and the "unrelated" pairs are an event-coreference problem. Name it as such in the discussion; it is the established route to the fix. |
| Contradiction detection | NLI cross-encoders; robust models trained on MNLI+FEVER+ANLI (Nie et al., ACL 2020) +LingNLI+WANLI (Liu et al., Findings EMNLP 2022), released by Laurer et al. (Political Analysis 2024) | Tested tonight (5a): the robust model removes most same-day false alarms. |
| Semantic grouping | Sentence-BERT (Reimers & Gurevych, EMNLP 2019), MPNet (Song et al., NeurIPS 2020), E5 (Wang et al., arXiv 2212.03533), BGE / C-Pack (Xiao et al., SIGIR 2024) | Tested tonight (5c): the system's MiniLM ranks as well as these. |
| LLM judges | Zheng et al., *Judging LLM-as-a-Judge*, NeurIPS 2023 D&B (GPT-4 judges reach ~80% agreement with humans; position/verbosity biases); Gilardi et al., PNAS 2023 (ChatGPT beats crowd workers on annotation) | Our result is a counter-example in a specific setting: without time context, LLM and human "contradiction" labels diverge (κ ≈ 0.05), and the divergence is explained by the task framing, not by LLM quality. |
| TKG construction from news | EventKG (cited); recent LLM-based builders, e.g. Neon (WWW 2025, entity-centric time-stamped graph from news), ATOM (arXiv 2510.22590, 2025) | Our pipeline is conventional; the contribution is in adjudication and evaluation, which the paper should say plainly. |

## Paper changes (6)

Title now "Contradiction or Evolution? Time-Aware Claim Adjudication in a Temporal Knowledge
Graph of China–Romania News"; contributions reordered (adjudication, evaluation, pipeline);
related work adds TACV, ECB+, ANLI/WANLI/Laurer, SBERT/MPNet/E5/BGE, LLM-as-judge (11 verified
references); new Table V (comparison with established models); discussion names event
coreference as the fix for the remaining errors. Compiles without errors, **10 pages** (needs
trimming for an 8-page limit).

## Corpus B dated pool (B1)

- Corpus B (2,010 relevant 2023 articles): extraction run locally (37,659 events), then the claim
  grouping, NLI and dated-pair mining. 14,790 within-group claim pairs; 3,311 flagged by NLI.
- `relation_poolB`: 150 pairs, seeded stratified sample (`mine_dated_pairs.py --sample 150 --min-words 8`):
  60 NLI-flagged on different days (the gate calls these evolution), 52 flagged on the same day
  (the gate keeps them as contradictions), 38 not flagged (recall). At most 2 pairs per group: one
  over-merged group alone held 8,001 of 12,503 candidates. Fragments, links, @handles and broken
  encoding are filtered out.
- Expect some boilerplate (paywall text, "forward-looking statements") → label it **Unrelated**, it
  takes seconds. About half the pairs are real news updates (casualty counts revised, NATO before
  and after Vilnius) — good evolution and contradiction material.
- Scaling problems found on the way (S1–S3 in NIGHT_PLAN.md): two fixed, **S3 open, and it will hit
  the server rebuild** (event-level NLI check, ~1.1M pairs on Corpus B).

## What you need to do

1. Label, each person separately (≈15–40 min each):
   `python scripts/annotate.py --pool extract_events --annotator <name>` (also `extract_times`,
   `extract_entities`, `lifecycle_states`, `relation_pool2`, `relation_poolB`).
2. Reconcile the relation pools (`--adjudicate relation_pool2 --annotators andreea petrut`, same for
   `relation_poolB`).
3. Then: `python scripts/score_extraction.py andreea petrut` and
   `python scripts/score_relation_pool.py --pool relation_pool2` (and `--pool relation_poolB`); fill the
   commented "Extraction and lifecycle accuracy" paragraph in paper.tex.
4. Decide S3 before the server rebuild reaches corroboration (batch NLI on GPU, or skip the
   event-level check — the paper reports claims). The server also needs `git pull` for the S1/S2 fixes.
5. Not done: page trimming; drafting the two papers as separate files (waits for your split decision).
