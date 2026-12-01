# Novelty Roadmap: Research Contributions and Paper Plan

Snapshot: 2026-11-29, branch `gdelt-bigquery-ingest`. Companion: `CODEBASE_ROADMAP.md`.

**Basis.** This analysis is based on:
- reading the code (file and line references below);
- re-running the evaluation scripts (`scripts/evaluate_*.py`) and the test suite;
- computing statistics on the production exports (`data/exports/`) and the SQLite corpus;
- reading the paper draft (`paper/paper.tex`, `paper/novelty.tex`, `paper/results_gdelt_bq_2023.md`).

**Literature.** The external literature lookup service was rate-limited during this pass,
so no reference below has been checked online. Prior work named here is marked
*(to verify)*; treat it as a reading list, not as citations.

---

## 0. Short verdict

1. **The one idea worth building the paper around:** resolving NLI disagreements between
   reports of the same event by asking whether the story *moved on* or the sources
   *conflict*. The current mechanism has two parts: an Allen-relation gate and a per-type
   claim-lifecycle state machine. This is the only part of the project that is a method,
   not an application of existing tools.
2. **That contribution is not yet defensible:**
   - **It has never run on real data.** In the production output, 0 of 898 claim groups
     were classified as evolution and 0 had a lifecycle check that changed anything. Only
     3.8% of extracted events carry a resolved date (36 points and 9 intervals out of 1,194
     events). The gate falls back to "contradiction" whenever a date is missing, so it is
     effectively switched off.
   - **Its only evidence is 12 hand-built pairs.** The win over the time-bucket baseline
     comes from one pair (`interval_001`), and the baseline loses that pair because it
     only looks at start dates.
   - **The lifecycle verifier has no evaluation at all.**
3. **The fix that unlocks the contribution is also a better research idea:** model each
   claim with two times, the event time and the report time (*bitemporal*), and represent
   imprecise dates as *uncertain* intervals rather than as validity intervals. The gate
   then returns the set of Allen relations that are *possible*, and decides only when
   every possibility agrees (otherwise it answers "undetermined"). This turns a brittle
   rule into a principled one and solves the coverage problem: when the event time is
   unknown, the report time still gives an upper bound.
4. **Everything else is engineering, or weak secondary novelty:**
   - Ingestion, translation, NER, HeidelTime, Neo4j and competency questions are
     engineering.
   - Publisher-network diversity has clear prior art in source-dependence research.
   - The TCVS score is a weighted sum.
   - The failure analyses (NLI on formulaic diplomatic text, 8% relevance precision at
     scale, MT hallucination) are a real *empirical* contribution and should be presented
     as one.
5. **The paper currently reads as a system paper with six contributions**, several of
   which are not supported by the code (DeepKE, stored Allen relations, graph schema
   names, source-score adjustments, original-text preservation). It should become a
   method paper with one main contribution, one secondary contribution and one empirical
   contribution, with the China–Romania system as the testbed.

---

## 1. Evidence base (what was measured in this pass)

| Measurement | Value | Source |
|---|---|---|
| Events in production exports | 1,194 (from 322 articles, older corpus) | `data/exports/events` |
| Events with resolved date | 45 (3.8%): 36 points, 9 intervals | via `KnowledgeGraphLoader._temporal_record` |
| Events with no temporal link | 1,027 (86%) | `event_extractor.py` links only a same-sentence TIMEX |
| Claim groups | 898; 117 formed by semantic merge | `corroboration.claims.json` |
| Verdicts | 851 unresolved, 23 weakly supported, 16 contradictory, 8 corroborated | same |
| `claim_evolution_flag` / `lifecycle_violation_flag` / `structural_contradiction_flag` | **0 / 0 / 0** | same |
| Groups with ≥ 2 time windows | 1 | same |
| Temporal ablation (n=12) | NLI-only F1 0.667; point time-bucket 0.889; Allen 1.000 | re-run of `evaluate_temporal_contradiction.py` |
| Semantic merge (n=10) | MiniLM F1 1.000; **Jaccard baseline F1 0.750** (not in paper) | `evaluate_corroboration.py [--baseline lexical]` |
| NLI contradiction (n=10 constructed / 141 real) | F1 0.909 / **P=R=0** | script and paper |
| Extraction (n=25) | Entities: hybrid F1 0.869 vs 0.769; events: 0.746 vs 0.742 | `evaluate_extraction.py` |
| 2023 GKG corpus | 2,010 relevant of 18,002 stored; ~8% topical precision (40-article audit) | `paper/results_gdelt_bq_2023.md` |

---

## 2. A: Research novelty candidates

Each candidate below uses the requested 11-point template.

### N-1. Temporally gated contradiction resolution: separating *claim evolution* from *contradiction*

1. **Name.** Allen-relation gating of NLI disagreement.
2. **Problem addressed.**
   - Two reports of the same event that disagree ("the deal was proposed" vs "the deal was
     signed") are scored as contradictory by any sentence-level NLI model, because NLI has
     no notion of time.
   - In news streams, most disagreement between reports of an ongoing story is *evolution*
     (the world changed), not *conflict* (one source is wrong).
   - Flagging evolution as contradiction inflates "contested" verdicts and penalizes
     sources that report updates.
3. **Proposed idea.**
   - Compute the exact qualitative relation between the two claims' time intervals and
     use it as a hard gate on the NLI verdict.
   - Disagreement about non-coincident times is evolution.
   - Disagreement about coinciding times is contradiction.
4. **Technical explanation.**
   - **Claims and groups.** A claim is $c=(s,\tau,I,d)$: sentence $s$, event type $\tau$,
     interval $I=[t^-,t^+]$ (possibly unknown), source domain $d$. A claim group $G$ is the
     union-find component of exact-signature groups whose MiniLM cosine is at least 0.75,
     computed within one event type (`corroboration.py::_merge_semantic_groups`).
   - **Candidate pairs.** For distinct sentences $a,b \in G$ with
     $\cos(e_a,e_b)\ge 0.15$ (the relevance floor),
     $d(a,b)=\max(P_{con}(a\Rightarrow b), P_{con}(b\Rightarrow a))$; the pair is a
     candidate if $d\ge 0.5$ (`contradiction_nli.py::contradiction_score`).
   - **Gate.** For each candidate, $R=\text{allen}(I_a,I_b)$ (`reasoner.py::allen_relation`,
     13 relations; ties for degenerate intervals are resolved in the order
     equals → meets/met_by → starts → finishes → overlaps/contains/during).
     - If $R\in\{<,>,m,mi\}$: **evolution**.
     - If $R$ is any other relation, or either interval is unknown: **contradiction**
       (`corroboration.py::_detect_semantic_contradiction`, `_TEMPORALLY_SEQUENTIAL_RELATIONS`).
   - **Group aggregation.** The group is a contradiction if *any* pair is; it is evolution
     only if some pair is evolution *and no pair* is a contradiction.
5. **Implementation location.**
   - `src/temporal/reasoner.py`: `allen_relation`, `compare_ranges`.
   - `src/credibility/corroboration.py`: `_detect_semantic_contradiction`; the gate logic
     sits inside the pair loop.
   - Ablation: `scripts/evaluate_temporal_contradiction.py`; baseline in
     `src/temporal/time_bucket_gate.py`.
   - Fixture: `tests/fixtures/gold_temporal_contradiction_pairs.json`.
   - Tests: `tests/unit/test_temporal_contradiction_gate.py`, `tests/unit/test_reasoner.py`.
6. **Difference from conventional approaches.**
   - Standard contradiction detection (NLI, or the RTE-style contradiction work of de
     Marneffe et al. 2008 *(to verify)*) is time-agnostic or treats a date mismatch as
     *evidence for* contradiction.
   - Temporal fact-checking (Allein et al. 2023, cited in the paper) feeds a learned
     time-distance embedding to a neural verifier.
   - Here, time is an explicit symbolic precondition that can *veto* an NLI verdict.
7. **Why it may be novel.**
   - The combination is not obviously in the literature: a qualitative interval algebra
     used as an interpretable post-hoc gate on a neural contradiction signal, *inside
     claim groups of a news TKG*, with the specific semantic "disagreement between
     non-coincident states is evolution".
   - The building blocks are old (Allen 1983, NLI).
   - Novelty therefore depends on (a) showing no prior system does this gating for
     claim-group verification, and (b) showing it beats strong temporal baselines on real
     data.
   - **Literature still to check:**
     - temporal claim verification and time-aware fact-checking;
     - "update vs. contradiction" in knowledge base maintenance (belief revision, temporal
       KB update);
     - event coreference with temporal constraints;
     - news story evolution and storyline tracking.
8. **Expected benefits.**
   - Higher precision of "contested" verdicts on multi-report stories with dated
     milestones (contracts, construction, sanctions).
   - No change when dates are missing.
   - The benefit appears only where (i) the same story is reported repeatedly over time
     and (ii) dates are extracted.
   - Measure it as contradiction-class precision and recall and as the rate of evolution
     pairs wrongly flagged.
9. **Required validation.**
   - **(a) Real-data benchmark** of dated claim pairs labeled
     contradiction / evolution / compatible (target ≥ 300 pairs, two human annotators,
     κ reported).
   - **(b) Baselines:**
     1. no gate;
     2. date mismatch;
     3. point time-bucket (current);
     4. **interval-aware time-bucket**, where distance is 0 if the intervals overlap;
        this is needed for fairness;
     5. **dates-in-text NLI**: prepend "On <date>," to each sentence and let NLI decide;
     6. a zero-shot LLM given both dated claims;
     7. optionally, a small fine-tuned cross-encoder taking date features.
   - **(c) Metrics:**
     - per-class P/R/F1 and macro-F1;
     - **coverage**, the share of candidate pairs where the gate has temporal evidence;
     - for an abstaining variant, risk–coverage curves.
   - **(d) Error analysis by Allen relation and by date granularity.**
10. **Current status.**
    - **Implemented. Validated only on 12 constructed pairs. Never triggered in
      production.**
    - The "Allen beats buckets" result rests on 1 pair (`interval_001`), which the bucket
      baseline loses because it compares start dates only (`_score_time_bucket_gate` passes
      `date_a`/`date_b`, never `end_a`/`end_b`).
11. **Remaining work.**
    - The bitemporal and uncertainty extension (N-5), which fixes coverage.
    - The real benchmark.
    - The fair baselines.
    - **Pair-level reason logging:** the output currently stores only group flags, not
      which pair and which Allen relation decided the verdict, so the "auditable" claim in
      `novelty.tex` is only partly true.
    - Re-running on the 2023 corpus once relevance is fixed.

### N-2. Lifecycle-constrained sequence verification of evolving claims

1. **Name.** Per-event-type claim-lifecycle state machines with zero-shot state assignment.
2. **Problem addressed.** The pairwise gate accepts *any* time-ordered disagreement as
   evolution, including impossible orders ("ratified" reported before "signed"). Pairwise
   reasoning cannot check that a whole sequence is plausible.
3. **Proposed idea.**
   - Give each event type a finite-state process model (states plus legal transitions).
   - Map each claim to a state by zero-shot NLI entailment against state templates.
   - Accept "evolution" only if the date-ordered state sequence is a legal path.
4. **Technical explanation.**
   - **Process model.** $L_\tau=(S_\tau,E_\tau)$ in `lifecycle.py::EVENT_LIFECYCLES`
     (11 types, 3–5 states each).
   - **State assignment.**
     $\hat q(s)=\arg\max_{q\in S_\tau}P_{ent}(s \Rightarrow h_q)$ if the maximum is at least
     0.5, otherwise unassigned (`LifecycleStateClassifier.classify`; this uses one NLI call
     per state).
   - **Verification.** `verify_sequence` sorts the (state, date) pairs, drops unassigned
     or undated ones, and flags consecutive $(q_i,q_{i+1})\notin E_\tau$ with
     $q_i\ne q_{i+1}$.
   - **Integration.** In `corroboration.py::_summarize`, the check is applied **only when
     the group was already labeled evolution**, and a violation turns the group into a
     contradiction.
5. **Implementation location.**
   - `src/temporal/lifecycle.py`.
   - `src/credibility/corroboration.py` (the block after `_detect_semantic_contradiction`).
   - Tests: **none**. No test references `verify_sequence` or `LifecycleStateClassifier`.
6. **Difference from conventional approaches.**
   - Event factuality and status annotation (FactBank, Saurí & Pustejovsky 2009
     *(to verify)*; work on past/ongoing/future event status) classifies one mention at a
     time.
   - Script and process knowledge (narrative schemas) is usually used for prediction, not
     for verifying the consistency of *reported* sequences.
   - Here the process model is a consistency constraint over a multi-source report
     sequence.
7. **Why it may be novel.** Using process models as a verification constraint for
   multi-source claim streams (a mild form of temporal integrity constraint from temporal
   databases, applied to NLI-labeled text) is a plausible, under-explored angle. Novelty
   **cannot be established** without a literature check on:
   - process mining and conformance checking applied to text;
   - script-based consistency checking;
   - temporal integrity constraints in knowledge bases.
8. **Expected benefits.**
   - Catches order inversions that the pairwise gate passes.
   - Gives a human-readable reason ("ratified → signed is not allowed").
   - Useful mainly for event types with clear institutional processes (agreements,
     sanctions, infrastructure). It is weak for PolicyStatement and CulturalExchange,
     whose lifecycles are close to arbitrary.
9. **Required validation.**
   - **(a) State-classification accuracy** on ~200 real claim sentences with gold states,
     per type, compared with keyword rules and an LLM.
   - **(b) Violation detection.** Take real legal sequences, inject controlled corruptions
     (swaps, impossible jumps), and measure detection recall and the false-violation rate
     on unmodified real sequences.
   - **(c) Ablation:** adjacency vs reachability; with and without the lifecycle stage on
     the N-1 benchmark.
   - **(d) Template sensitivity:** 3 paraphrase sets per state.
10. **Current status.**
    - **Implemented; zero evaluation; never ran productively.** It requires
      `claim_evolution == True`, which never happened.
    - **Design flaw:** adjacency instead of reachability. News reports skip states (no
      outlet reports "negotiating"), so a legal proposed → ratified path is flagged
      because `ratified ∉ transitions['proposed']`.
    - Same-date ordering is arbitrary (stable sort on input order).
    - The paper's table includes a `resumed` state that the code does not have.
11. **Remaining work.**
    - Switch to reachability in $E_\tau^{+}$ (transitive closure).
    - Use lifecycle states *inside* the pairwise decision, not only as a post-hoc
      override. Two same-day claims mapped to a legal transition (proposed → signed on the
      same day) should become evolution; today they become a contradiction.
    - Evaluations (a)–(d).
    - Ground the FSMs in sources (treaty procedure, project-finance stages) or derive them
      from data.

### N-3. Dependence-aware source diversity (publisher networks)

1. **Name.** Publisher-network-aware corroboration counting.
2. **Problem addressed.** Counting distinct domains overstates independent corroboration
   when one wire organization publishes a story under many domains (the paper's example:
   8 domains, 2 institutions).
3. **Proposed idea.** Collapse domains into publisher networks with a configured suffix
   map $\nu$ before counting: $\text{div}(G)=|\{\nu(\text{dom}(c))\}|$.
4. **Technical explanation.**
   - `publisher_networks.py::resolve_publisher`: suffix match (exact or `.suffix`); unmapped
     domains map to themselves.
   - $\nu$ is a function, so diversity can never increase.
   - Used for `source_diversity`, the corroborated threshold (≥ 2) and the diversity
     bonus.
5. **Implementation location.**
   - `src/credibility/publisher_networks.py`.
   - `config/settings.yaml` (`credibility.publisher_networks`).
   - `corroboration.py::_summarize`.
6. **Difference from conventional approaches.** Plain domain counting is the naive
   baseline. The established alternative is **source-dependence and copy detection in
   truth discovery** (Dong, Berti-Equille & Srivastava, VLDB 2009; Li et al., "Truth
   finding on the deep web", VLDB 2012; both *(to verify)*). That work estimates copying
   from data rather than from a hand-written map. Journalistic text reuse is studied in
   the METER corpus (Clough et al. 2002, *(to verify)*).
7. **Why it may be novel.**
   - **As a mechanism it is not novel:** a hand-written equivalence map is weaker than
     prior copy-detection methods.
   - A defensible contribution would be *empirical*: quantifying how state-media
     multi-domain republication inflates corroboration in a dyad dominated by state
     outlets.
   - A stronger version would learn the networks from near-duplicate content
     (MinHash/embedding clusters plus WHOIS/ownership) and compare that with the map.
8. **Expected benefits.** Fewer false "corroborated" verdicts for wire-heavy stories.
   Today the effect is tiny (2 of 898 groups changed) because 95% of groups are
   single-source.
9. **Required validation.**
   - Effect size on a wire-heavy corpus (the 2023 GKG set after the relevance fix).
   - Precision of the network assignment.
   - Comparison of the hand map with a data-driven copy detector and with no correction,
     measured against human judgments of "independent report".
10. **Current status.**
    - Implemented.
    - **Bug:** `corroboration.py::_source_domain` and `graph_loader.py::_source_domain` use
      `.lstrip("www.")`, which strips any leading `w` and `.` characters
      (`www.wenxuecity.com` → `enxuecity.com`). The suffix match can then fail for affected
      domains.
11. **Remaining work.** Fix the bug. Then either downgrade this to an engineering detail
    or develop the learned-dependence version.

### N-4. Empirical failure analysis of off-the-shelf components on bilateral news

1. **Name.** Measured failure modes of pretrained NLI, co-occurrence relevance and NMT on a
   state-media-heavy bilateral news stream.
2. **Problem addressed.** Pipelines like this one assume off-the-shelf components transfer
   to the domain. Several do not, and the failures are silent.
3. **Proposed idea.** A systematic, quantified analysis of when and why each component
   fails, with the mechanism identified.
4. **Technical explanation and findings already in hand:**
   - **NLI on formulaic text.** DeBERTa-v3-xsmall NLI flags *template-identical sentences
     with different facts* (repeated diplomatic press releases) and near-identical
     headlines that differ only in the site suffix as contradictions with
     probability > 0.99. On 141 consensus pairs: P = R = 0 (`paper.tex` §Ablations at
     scale). The relevance floor cannot catch this, because these pairs are highly similar.
   - **Relevance by co-occurrence.**
     - At scale (2023 GKG), topical precision is about 8% on a 40-article audit.
     - Only 34% of relevant articles name both countries in one sentence.
     - The `"ro"` alias is the only Romania match in 9% of relevant articles.
   - **Article-level vs event-level gating.** Article-level co-occurrence overcounts the
     CQ answers by 4.0×, 3.9× and 9.3× compared with per-event participant joins
     (`paper.tex` §CQ method).
   - **NMT hallucination.** NLLB-200-600M produces fluent, unrelated English for Chinese
     news (examples in `results_gdelt_bq_2023.md`). 18% of scraped no-match articles show
     degenerate repetition, against 1% of relevant ones.
   - **GKG geotag false positives.** Scraped `#RO#`-tagged pages that are domestic Chinese
     news.
5. **Implementation location.**
   - `scripts/mine_nli_ablation_pairs.py`, `scripts/mine_semantic_ablation_pairs.py`.
   - LLM-judge files in `data/exports/*judge*.json`.
   - The analysis code from this session (not committed; re-implement as
     `scripts/analyze_corpus_quality.py`).
6. **Difference from conventional approaches.** System papers usually report component
   scores on standard benchmarks. Here the failures are measured *in domain*, with
   mechanisms.
7. **Why it may be novel.** As an empirical contribution, not a method. "Template
   sensitivity of NLI on formulaic diplomatic text" is a specific, checkable claim of
   interest to the fact-checking community. It needs a literature check on known NLI
   artifacts (lexical overlap and hypothesis-only biases) to position it as a new failure
   mode or a new instance of a known one.
8. **Expected benefits.** It guides practitioners, and it motivates N-1 and N-2 (time and
   process knowledge as safeguards).
9. **Required validation.**
   - Repeat the NLI analysis with 3–4 models (DeBERTa-v3-base/large-MNLI, RoBERTa-large-MNLI,
     an LLM) to show the failure is not one small model's quirk.
   - Build a "template cluster" diagnostic: group sentences by their masked-entity
     template and measure the false-contradiction rate within and across clusters.
   - Relevance audit with ≥ 150 articles and 2 annotators.
   - MT: back-translation or COMET-QE scores for zh vs ru vs ro samples.
10. **Current status.** Partially measured (small samples, a single annotator or LLM
    judges).
11. **Remaining work.** Scale the samples, add a human annotator, compare models, and
    write it as one coherent "lessons" section rather than scattered paragraphs.

### N-5 (proposed). Bitemporal, uncertainty-aware temporal gating

1. **Name.** Possibilistic Allen gate over event time and report time.
2. **Problem addressed.** Three issues make N-1 inert or unsound:
   - **(i) Coverage.** 86% of events have no event date, so the gate almost never has
     evidence.
   - **(ii) Granularity conflation.** `graph_loader._expand_date` turns "June 2025" into
     the interval [2025-06-01, 2025-06-30]. A day-level claim in June then stands in the
     relation `during`, which the gate reads as "coincident", so the pair becomes a
     contradiction. But a month-precision date is an *imprecise point*, not a validity
     span; the true relation could be before, equals or after.
   - **(iii) Event time vs report time are conflated.** "Signed" reported on 3 June about a
     signing on 1 June is a statement about 1 June. Ordering claims for evolution needs
     the event time; when that is missing, the publication date bounds it from above.
3. **Proposed idea.**
   - Represent each claim with an event-time interval that is either known, imprecise
     (granularity bounds) or bounded only by the report time ($t \le t_{pub}$).
   - Compute the **set of Allen relations consistent with the uncertainty**.
   - Gate:
     - **evolution** if every possible relation is sequential;
     - **contradiction** if every possible relation is coincident;
     - **undetermined** otherwise, to be resolved by the lifecycle model (N-2) or
       abstained on.
4. **Technical explanation.**
   - Represent an uncertain interval by endpoint ranges
     $t^-\in[\ell^-,u^-]$, $t^+\in[\ell^+,u^+]$ (indeterminate valid time, Dyreson &
     Snodgrass 1998 *(to verify)*).
   - Every Allen relation is a conjunction of endpoint comparisons (Freksa's semi-interval
     formulation, 1992 *(to verify)*). For each comparison, endpoint ranges give *certainly
     <*, *certainly =*, *certainly >* or *possibly several*. The possible-relation set is
     the set of relations whose endpoint constraints are all satisfiable. This is a
     constant-time computation per pair, with no constraint propagation needed.
   - Report-time fallback: $t^-=t^+\in(-\infty, t_{pub}]$.
   - Two report-bounded claims are always "possibly coincident", so they stay
     *undetermined* (the conservative behavior is preserved, but now labeled honestly).
   - The lifecycle order (N-2) can then use report-time order as a weak ordering signal.
5. **Implementation location (to write).**
   - `src/temporal/reasoner.py`: new `possible_allen_relations(a, b)` working on interval
     objects that carry endpoint ranges.
   - `graph_loader._time_bounds` / `_expand_date`: return uncertainty bounds plus a
     granularity flag instead of a validity interval.
   - `event_extractor.py`: attach `event_time` (TIMEX in the same or neighbouring sentence)
     and `report_time` (`published_at`).
   - `corroboration.py::_detect_semantic_contradiction`: three-way verdict.
   - Output: a per-pair reason record `(a, b, nli_score, possible_relations, verdict)`.
6. **Difference from conventional approaches.** N-1 and typical TKG systems treat every
   date as a crisp validity interval. Temporal databases have indeterminacy models but do
   not use them to adjudicate NLI disagreements.
7. **Why it may be novel.** Using *indeterminate* qualitative temporal relations as a
   three-way gate for claim adjudication, with report time as a principled fallback
   bound, makes N-1 sound on realistic, mostly undated news data. This is probably the
   most defensible methodological core. A literature check is needed on:
   - fuzzy and indeterminate Allen relations (a known area);
   - uncertainty-aware temporal fact-checking.
   The novelty is in the *application and the gate semantics*, not in indeterminate
   intervals themselves.
8. **Expected benefits.**
   - Coverage rises from about 4% of pairs to most pairs: everything has a report time.
   - Fewer false contradictions caused by granularity mismatches.
   - An explicit "undetermined" class instead of silent conservative contradiction.
   - Measure it as risk–coverage on the N-1 benchmark and as the change in the verdict
     distribution on the 2023 corpus.
9. **Required validation.**
   - Same benchmark as N-1, adding granularity-mismatch and report-time-only strata.
   - Compare crisp Allen (current), possibilistic Allen, and possibilistic plus lifecycle.
   - Unit tests for every relation under every uncertainty pattern (property-based tests
     against brute-force enumeration over sampled endpoints).
10. **Current status.** **Not implemented (conceptual).**
11. **Remaining work.** Everything above. Estimate: a few days for the code, and most of
    the effort for the benchmark.

### N-6 (not a research contribution as is). Composite veracity score (TCVS)

- **What it is.**
  - A normalized weighted sum: credibility, corroboration (saturating support and
    diversity) and temporal consistency.
  - Plus a hard override to "contested" and a multi-source gate for "corroborated".
  - Leave-one-out ablation (`veracity_score.py`).
- **Assessment.** Standard score engineering with hand-set weights; not novel. It is also
  **broken**:
  - The temporal component is constant 1.0, because `fake_news.py` runs
    `detect_temporal_inconsistencies` on summarized group rows that have no
    `start_date`/`end_date`/`event_id`.
  - Its "ablation" (`evaluate_veracity.py`) runs over 5 hand-written profiles, not data.
  - It is absent from the paper, and it competes with
    `corroboration._verification_status` (a different 4-label scheme).
- **Recommendation.** Fix the bug and keep **one** label scheme. Mention it only as the
  aggregation step. If weights are kept, learn or calibrate them on labeled claim groups;
  otherwise drop the "ablation" framing.

### N-7 (potential resource contribution). China–Romania bilateral news TKG and corpus

- **What it is.**
  - 18k articles (2023 GKG) plus the older RSS/GDELT corpus.
  - Extraction outputs and a Neo4j graph.
  - The first dyad-specific TKG, as the paper argues.
- **Novelty type.** Resource, not method. A resource is only valuable with
  **annotations**:
  - relevance labels;
  - gold events;
  - claim groups with verdicts;
  - the evolution/contradiction benchmark from N-1.
- **Constraint.** Article text cannot be redistributed. Release URLs, offsets and
  annotations.
- **Status.**
  - Raw corpus exists; precision is low (about 8%).
  - Extraction has not been run on the 2023 set.
- **Remaining work.** Relevance v2, annotation, a datasheet and license notes.

---

## 3. B: Engineering and implementation work (not research contributions)

| Component | Files | Purpose | Status |
|---|---|---|---|
| Multi-source discovery | `src/ingestion/gdelt_fetcher.py`, `gdelt_pipeline.py`, `rss_*`, `feed_parser.py`, `google_news_resolver.py`, `scripts/gdelt_bigquery.sql`, `scripts/ingest_gdelt_csv.py` | Find candidate articles | Implemented |
| Full-text scraping | `article_scraper.py` (trafilatura), parallel workers in `pipeline.py` | Body text instead of headlines | Implemented; 53% failure on 2023 GKG (403s) |
| Translation | `translator.py` (NLLB local, Google with rate limiting and an error-page guard) | English for the downstream models | Implemented; hallucination unguarded; 9 failing tests |
| Dedup and storage | `deduplicator.py`, `article_store.py`, `src/utils/db.py`, migrations | URL and content hash; SQLite plus JSON | Implemented |
| Keyword relevance filter | `relevance_filter.py` | Dyad scoping | Implemented; low precision |
| NER, events, relations | `entity_extractor.py`, `event_extractor.py`, `relation_extractor.py`, `entity_normalizer.py` | Rule plus spaCy extraction | Implemented; modest F1 on 25 items |
| "DeepKE" | `deepke_client.py`, `deepke_adapter.py`, `scripts/deepke_runner.py` | Supposed to be learned RE | **A regex stand-in, not DeepKE** |
| Temporal tagging | `heideltime_client.py`, `date_normaliser.py`, `temporal_extractor.py` | TIMEX3 normalization with the DCT anchor | Implemented; low yield |
| Ontology table | `src/ontology/taxonomy.py` | Type → CAMEO/GDELT/IPTC labels | Lookup table; no OWL artifact |
| Domain credibility | `src/credibility/scorer.py` | Three-tier domain prior | Implemented (paper overstates it) |
| Graph store and CQs | `src/graph/*`, `scripts/load_graph.py`, `run_competency_queries*.py` | Neo4j persistence and queries | Implemented; schema differs from the paper |
| Config, logging, orchestration | `src/utils/*`, `scripts/run_full_pipeline.py`, `*.sh` | Reproducibility | Implemented |
| Visualization and reporting | `src/reporting/*`, `scripts/run_*viz*.py`, `generate_*` | Figures | Implemented |

These belong in a short "System" section and an appendix, not in the contributions list.

## 4. C: Engineering work that supports research contributions

| Task | Supports | Status |
|---|---|---|
| Event dating v2 (neighbouring-sentence TIMEX, report-time field) in `event_extractor.py` | N-1, N-2, N-5: without it the gate has no input | Not started |
| Granularity-aware time bounds in `graph_loader._time_bounds` | N-5 | Not started |
| Pair-level reason logging in `corroboration.py` | N-1, N-2 (auditability claim) | Not started |
| Interval-aware time-bucket baseline in `time_bucket_gate.py` and the evaluation script | N-1 (fair baseline) | Not started |
| Dates-in-text NLI baseline and LLM-judge baseline scripts | N-1, N-5 | Not started |
| Evolving-story benchmark builder (mine multi-date claim groups from GKG 2015–2024; annotation tool `scripts/label_pairs.py` with three-way labels) | N-1, N-2, N-5 | Labeling tool exists (binary); mining not started |
| Lifecycle state gold set and corruption injector | N-2 | Not started |
| Pair mining and stratification (`mine_*_pairs.py`), LLM judges, `compute_iaa.py` | N-4, and N-1 evaluation | Implemented |
| Lexical baseline (`lexical_similarity.py`) | Semantic-merge evaluation (supporting result) | Implemented; unreported |
| Relevance v2 and `recompute_relevance.py` | N-7, N-4, and everything that needs a clean corpus | Partially available |
| Translation quality guard and original-text storage | N-4 (MT failure measurement), N-7 | Not started |
| Content-reuse clustering (MinHash) | N-3 (learned dependence) | Not started |
| Loading claim groups, verdicts and reasons into Neo4j | CQ4 and the case-study section | Not started |

---

## 5. Novelty assessment and paper alignment

### 5.1 Ranking

| Rank | Contribution | Type | Strength today | Potential |
|---|---|---|---|---|
| 1 | **Process-aware contradiction resolution** = N-1 + N-2 + N-5, consolidated | Method | Weak (12 constructed pairs; inert in production) | **High**, if the benchmark and fair baselines are added |
| 2 | Empirical failure analysis (N-4) | Empirical | Medium (real data, small samples) | Medium–high; cheap to strengthen |
| 3 | Dyad TKG and benchmark resource (N-7, plus the N-1 benchmark) | Resource | Low (not annotated) | Medium |
| 4 | Dependence-aware diversity (N-3) | Method (as is: engineering) | Low (prior art; 2/898 effect) | Low–medium |
| — | Semantic merge (MiniLM plus union-find per type) | Engineering | Standard technique | Report as a component with its numbers |
| — | TCVS (N-6) | Engineering | Broken; unreported | Fold into aggregation |
| — | Pipeline, NER, HeidelTime, Neo4j, CQs | Engineering | Implemented | System section |

**Consolidation.**
- The paper lists "Allen algebra" (contribution 2), "credibility module gated by Allen and
  lifecycle" (contribution 4) and "time-bucket ablation" (contribution 5) as separate
  items. They are one contribution plus its evaluation.
- Merge them into: **"A process-aware adjudication of disagreeing news reports that
  separates claim evolution from contradiction using (uncertain) interval relations and
  per-event-type lifecycle constraints."**

**Methodological vs application-specific.**
- Methodological: N-1, N-2, N-5.
- Application and empirical: N-4, N-7, and the competency questions.
- Engineering: the rest.

**Sounds good but lacks evidence.**
- "Allen beats time buckets": 1 decisive pair; the baseline was handicapped.
- "Lifecycle verification catches inconsistent sequences": never evaluated and never fired.
- "Publisher networks matter": 2/898 groups.
- "Auditable by construction": pair reasons are not recorded.
- "MT failures are detected": only HTML error pages are detected, not hallucinations.

### 5.2 Weaknesses a reviewer will raise

1. **The core mechanism is never exercised on real data.** 0 evolution and 0 lifecycle
   flags in production; 96% of events undated. This is the most damaging point, and the
   paper does not state it.
2. **Evidence is constructed, tiny and single-annotator.** The headline Allen > bucket
   result is n=12, with 1 differentiating pair, and that pair was designed by the authors.
3. **Strawman baseline.** The time-bucket stand-in uses start dates only and the
   `same_day` threshold. An interval-aware bucket would tie on `interval_001`.
4. **The NLI backbone fails on real data** (P=R=0 at scale), so the gate sits downstream of
   a signal that is mostly noise. The reviewer's question: "what does gating a broken
   detector buy?" An answer requires either a better NLI or showing that the gate
   specifically removes the false positives.
5. **Corpus quality.** About 8% topical precision at scale. Different sections use
   different corpora (RSS-era for CQs and ablations; 2023 GKG for the corpus section).
6. **Overclaims and mismatches with the code** (§5.3).
7. **The LLM judges replace human annotation.** The paper discloses this well, but it
   weakens every scaled result. Note also that the code for this project was largely
   produced with an LLM assistant, so the "independent LLM judge" may share biases with
   the design process. Get at least one human annotator.
8. **Hand-written lifecycles and CAMEO mappings** with no grounding. Some CAMEO codes look
   wrong (TradeAgreement → "07 Provide Aid").
9. **No standard-benchmark positioning.** No evaluation on any public dataset (temporal
   relation datasets such as TimeBank-Dense or MATRES for the reasoner; a contradiction or
   fact-checking set for the NLI stage).

### 5.3 Paper vs code: claim-by-claim

| Paper claim (location) | Code reality | Action |
|---|---|---|
| Entity and relation extraction "via spaCy and DeepKE" (abstract; contribution 3; §Extraction) | `scripts/deepke_runner.py` is a regex wrapper; no DeepKE import; no `tools/deepke` | Remove DeepKE claims, or integrate a real RE model |
| "We compute the exact qualitative relation between every pair of event intervals" (§Allen reasoning) | `build_temporal_relations` is never called; Allen is used only inside the gate; no relation edges in Neo4j | Persist event–event or claim–claim relations, or reword |
| Neo4j relationships `PARTICIPATED_IN`, `OCCURRED_AT`, `VALID_DURING`, `CORROBORATES`; indexes on `canonical_name`, `url_hash` (§Graph) | Code: `MENTIONS`, `REPORTED_IN`, `INVOLVES`, `HAS_TIME`, `RELATED_TO`; no `CORROBORATES` edge; different indexes | Rewrite §Graph from `src/graph/cypher.py` |
| Source score adjusted for named author (+0.05), recency (+0.03), hyperlinks (§Source-domain scoring) | `scorer.py` uses three static tiers only | Delete the adjustments, or implement them |
| Translation via Google, original kept in `content_raw` (§Pipeline steps) | Default is local NLLB; `content_raw = ""` (`pipeline.py:238`) | Update the text and store the original |
| Three verification statuses (lists four) (§Claim verification labels) | Four labels in `corroboration.py`; a different four in TCVS | Fix the count; pick one scheme |
| Lifecycle table: InvestmentProject "resumed" | No `resumed` state in `lifecycle.py` | Align |
| Temporal gate presented as operative | 0 evolution flags in production; the 16 contradictory groups were never touched by the gate | State the coverage explicitly; fix (N-5) |
| Ablation table: time-bucket baseline (§Ablations) | Baseline ignores end dates; lexical baseline omitted | Add an interval-aware bucket; add the Jaccard row |
| "Integration of DCT anchor improves relative-date resolution significantly" (§Discussion) | No measurement | Measure or remove |
| `novelty.tex`: "every demotion has a named cause" | Only group flags plus lifecycle states are stored | Add pair-level reasons |
| `novelty.tex`: "machine-translation failures are detected" | Only HTML error pages; NLLB hallucinations pass | Add a guard or reword |
| Bilateral ontology "grounded in OWL-Time" | Property names only; no OWL artifact | Reword as "aligned with", or publish the TTL |
| `novelty.tex` | Not `\input`; `\abel` typo; `algorithm` closed by `\end{figure}` | Fix before including |

**Implemented but missing from the paper:**
- the TCVS score and its ablation (after the bug fix, describe it briefly or drop it);
- the lexical Jaccard baseline (F1 0.75 vs 1.00 on n=10);
- the extraction evaluation (entity F1 0.869, event F1 0.746 on n=25);
- the relevant-only iteration fix and its contamination finding (`pipeline_utils.iter_cleaned_articles` docstring);
- the semantic merge's effect at scale (117 merged groups).

**Structure.** The current paper has 11 sections and reads as a system description, with
the method spread across §Ontology (Allen) and §Credibility (gate, lifecycle). The
contributions list mixes engineering (pipeline, HeidelTime/DeepKE integration) with
method. It does not reflect that the strongest idea is the adjudication method.

### 5.4 Proposed paper structure

1. **Introduction.** Problem: disagreeing reports in news streams are often evolution, not
   contradiction; existing TKG and credibility pipelines conflate the two.
   **Contributions (three):**
   - (C1) process-aware adjudication: an uncertainty-aware Allen gate plus lifecycle
     constraints;
   - (C2) an evolving-story benchmark and a fair evaluation against temporal baselines;
   - (C3) an empirical analysis of off-the-shelf component failures on a bilateral news
     stream, with the China–Romania TKG as testbed.
2. **Related work.**
   - temporal KGs;
   - contradiction detection and NLI;
   - temporal fact-checking (Allein et al.);
   - truth discovery and source dependence;
   - event factuality and status, scripts and processes;
   - indeterminate temporal reasoning.
3. **Problem formulation.**
   - Claims with event time and report time; claim groups.
   - The verdict space {corroborated, contradiction, evolution, undetermined, unresolved}.
4. **Method.**
   - 4.1 Claim grouping: semantic merge, exact signatures.
   - 4.2 Disagreement candidates: NLI with a relevance floor.
   - 4.3 Uncertainty-aware Allen gate (N-5 over N-1).
   - 4.4 Lifecycle-constrained sequence verification (N-2, reachability).
   - 4.5 Dependence-aware support aggregation (N-3, brief).
   - 4.6 Auditable output: pair-level reasons.
5. **System instantiation.** The China–Romania pipeline in one or two pages: ingestion,
   translation, extraction, Neo4j. Everything in §3 (B) goes here or to an appendix.
6. **Data.**
   - the 2023 GKG corpus after relevance v2;
   - the RSS corpus;
   - the evolving-story benchmark (construction, annotation, κ);
   - the constructed unit sets (marked as sanity checks).
7. **Experiments.**
   - RQ1: gate vs six baselines (macro-F1, coverage, risk–coverage).
   - RQ2: the lifecycle stage (state accuracy, violation detection, reachability ablation).
   - RQ3: the grouping component (MiniLM vs Jaccard vs exact; real pool).
   - RQ4: failure analysis (NLI across models, relevance, MT).
   - RQ5: case study (CQ1–CQ5, verdict distribution on the 2023 corpus).
8. **Discussion and limitations.** Hand-written lifecycles, LLM judges, a single dyad,
   translation dependence.
9. **Conclusion.**

---

## 6. Prioritized research roadmap

Task ids are reused in the dependency column.

### 6.1 Essential research work (needed to establish the main contribution)

| Id | What | Why | Supports | Depends on | Success looks like |
|---|---|---|---|---|---|
| R-1 | **Event dating v2 and bitemporal claims**: link a TIMEX from the same or neighbouring sentences; always attach `report_time = published_at`; keep the date source | Without dates the gate is inert (3.8% coverage) | N-1, N-5, N-2 | Engineering E4 | ≥ 70% of events have at least a report-time bound; event-time coverage measured and reported |
| R-2 | **Relevance v2** on the 2023 corpus: drop `"ro"`, sentence-level co-mention, sports list, optionally a small classifier; re-score with `scripts/recompute_relevance.py`; audit 150 articles with 2 annotators | The method needs on-topic evolving stories; the current corpus is about 92% off-topic | N-7, all experiments | — | Topical precision ≥ 60% with recall estimated on the audit |
| R-3 | **Possibilistic Allen gate** (`possible_allen_relations`, granularity-aware bounds, three-way verdict, pair-reason logging) | Fixes the soundness and coverage problems; becomes the methodological core | N-5, N-1 | R-1 | Property-based tests against brute force; verdict distribution on the corpus includes evolution and undetermined |
| R-4 | **Evolving-story benchmark**: mine multi-date claim groups from GKG over 2015–2024 for China–Romania stories with known milestones; label pairs contradiction / evolution / compatible; ≥ 300 pairs, 2 humans | The only way to make a defensible claim | N-1, N-2, N-5, N-7 | R-1, R-2 | Released benchmark with κ ≥ 0.6 and class balance reported |
| R-5 | **Fair baselines**: interval-aware bucket; dates-in-text NLI; LLM zero-shot; no gate; date mismatch | Reviewers will ask; the current baseline is weak | N-1, N-5 | R-4 | Table with all baselines; the gate's advantage (or lack of it) with confidence intervals (bootstrap) |
| R-6 | **Lifecycle v2 and its evaluation**: reachability; lifecycle used inside the pairwise decision; a 200-sentence state gold set; a corruption-injection test | The second half of the main contribution has no evidence today | N-2 | R-3, R-4 | State accuracy per type; violation recall ≥ X with false-violation rate ≤ Y; ablation shows a measurable gain over the gate alone |

### 6.2 Secondary research work (strengthens the paper)

| Id | What | Why | Supports | Depends on | Success looks like |
|---|---|---|---|---|---|
| S-1 | NLI backbone comparison (xsmall vs base/large MNLI vs LLM) on the 141-pair pool and the R-4 benchmark | Shows whether the gate's value depends on NLI quality; strengthens N-4 | N-4, N-1 | R-4 (partly) | Table: per-model P/R; template-cluster false-positive analysis |
| S-2 | Template-cluster diagnostic for NLI false contradictions (mask entities, numbers and dates; cluster) | Turns an anecdote into a measured failure mode | N-4 | — | Rate of false contradictions within vs across template clusters |
| S-3 | MT quality study: zh/ru/ro samples, back-translation or QE scores; hallucination detector precision | Quantifies a silent corruption | N-4 | E2 (store originals) | Per-language QE distributions; detector P/R on 100 labeled translations |
| S-4 | Learned source dependence (near-duplicate clustering) vs the hand map vs no correction | Upgrades N-3 from a config map to a method, or retires it | N-3 | R-2 | Agreement with human independence labels; effect on verdicts |
| S-5 | Report the semantic-merge baseline (Jaccard) and the real-pool results with a human annotator | A cheap, solid supporting result | Grouping (§4.1) | — | Table row added; κ with a human |
| S-6 | Allen reasoner check on a public temporal-relation set (e.g., TimeBank-Dense or MATRES, *to verify*) using gold intervals | Shows the reasoner is correct; cheap credibility | N-1 | — | Agreement with gold relations derivable from interval annotations |

### 6.3 Engineering work (reliability and reproducibility)

| Id | What | Why | Depends on | Success looks like |
|---|---|---|---|---|
| E1 | Fix `lstrip("www.")` (`corroboration.py:548`, `graph_loader.py:249`); fix the TCVS temporal mapping (`fake_news.py`); fix the translator tests | Correctness of the reported numbers | — | Tests green; regression tests added |
| E2 | Store the original-language text | Auditability; S-3 | — | Non-empty originals |
| E3 | One label scheme; remove the dead structural-contradiction branch or document it | Clarity | — | One status field in the outputs |
| E4 | Run extraction, corroboration and graph loading on the 2023 relevant set; refresh the CQs; unify the corpus across paper sections | Consistent numbers | R-1, R-2 | All paper numbers from one corpus snapshot |
| E5 | Load claim groups, verdicts, pair reasons and Allen edges into Neo4j; align the schema with the paper | CQ4 in-graph; paper accuracy | R-3 | Paper §Graph matches `cypher.py` |
| E6 | Remove DeepKE or integrate a real RE model | Honest claims | — | Paper and code agree |
| E7 | Reproducibility: pin model revisions (HF commit hashes), `.gitattributes`, ignore LaTeX artifacts, a single `make paper-numbers` script | Reviewers and artifact evaluation | E4 | One command regenerates every number in the paper |

### 6.4 Optional extensions

| Id | What | Why | Depends on |
|---|---|---|---|
| O-1 | Learned lifecycles: induce state machines from dated claim sequences (process mining) instead of writing them by hand | Removes the "hand-authored" criticism | R-6 |
| O-2 | Multilingual NER and NLI on original text (no translation) | Removes the MT failure mode | E2 |
| O-3 | Second dyad (e.g., China–Hungary or China–Serbia) to test generality | External validity | R-1 to R-5 |
| O-4 | Temporal link prediction or forecasting on the TKG | A different paper; not needed here | E4 |
| O-5 | Archive fallback (Wayback or Common Crawl) for 403 pages | Coverage | — |

### 6.5 Suggested order

```
E1, E2, E3 ─┐
            ├─► R-1 ─► R-3 ─┐
R-2 ────────┘               ├─► R-4 ─► R-5 ─► R-6 ─► E4 ─► E5 ─► paper rewrite (§5.4)
S-2, S-5, S-6 (any time)    │
S-1, S-3 ───────────────────┘
```

**Minimum viable paper:** E1–E3, R-1 to R-5, S-5, and the rewrite. R-6 and S-1/S-3 turn it
from "promising" into "convincing".

---

## 7. Literature to check before claiming novelty (none verified in this pass)

- **Contradiction detection and NLI:** de Marneffe, Rafferty & Manning 2008 ("Finding
  contradictions in text"); NLI annotation artifacts (Gururangan et al. 2018; McCoy et al.
  2019 HANS).
- **Temporal fact-checking:** Allein et al. 2021 and 2023 (already cited); time-aware claim
  verification datasets.
- **Truth discovery and source dependence:** Dong, Berti-Equille & Srivastava 2009; Li et al.
  2012 and the 2016 survey; Knowledge-Based Trust (Dong et al. 2015).
- **Text reuse in news:** the METER corpus (Clough et al. 2002).
- **Event factuality and status:** FactBank (Saurí & Pustejovsky 2009).
- **Indeterminate and semi-interval temporal reasoning:** Dyreson & Snodgrass 1998; Freksa
  1992; fuzzy Allen relations (Schockaert et al.).
- **Temporal KB update vs contradiction:** temporal belief revision; KB maintenance with
  validity time.
- **Story evolution and storylines; cross-document event coreference with time** (ECB+).
- **Process mining and conformance checking applied to text** (for N-2 and O-1).
