# Splitting the work into two papers, and what is actually new

Written 4 December 2026 (night), after a literature check. All references below were checked
against ACL Anthology / arXiv / publisher pages.

## 1. Novelty check: what is not new, and what is

### Not new (must be cited, not claimed)

| Idea in our paper | Prior work that already has it |
|---|---|
| A disagreement between statements valid at different times is a change, not a contradiction | **FactTrack** (Lyu, Yang, Kong, Klein, NAACL 2025): tracks a validity interval per fact in story outlines; a conflict is a contradiction only if the intervals overlap. **Tsytsarau, Palpanas, Denecke** (WWW 2010): separate simultaneous contradictions from changes of opinion over time. |
| Temporal conflicts as a category of knowledge conflicts | **ConflictBank** (NeurIPS 2024 Datasets & Benchmarks): temporal conflicts = knowledge that changed over time, 1.65M Wikidata-derived pairs. |
| Interval relations to detect conflicts in a temporal KG | **PaTeCon** (Chen et al., AAAI 2023): mines temporal constraints, relating intervals in Allen terms, to flag conflicting facts in Wikidata/Freebase. |
| Time-aware evidence for fact-checking | Allein et al. (Findings EACL 2023, already cited); TACV (Barik, Hsu, Lee, EMNLP 2024 Industry). |
| LLMs as judges/annotators agree well with people | Zheng et al. (NeurIPS 2023 D&B); Gilardi et al. (PNAS 2023). |

So the **Allen gate is not a novelty claim on its own**. It is an established idea, applied here
with the full 13 relations and lifecycle models to cross-outlet news.

### New (what we can defend)

1. **Task framing changes the labels.** In our annotation study, people labelled 34 report
   pairs "incompatible" without dates; shown the publication dates, they kept 2 as
   contradictions (8 evolution, 19 consistent, 6 unrelated). We found no study that measures how
   much contradiction annotation without time context overcounts contradictions in news.
2. **LLM judges and people diverge for a reason.** Without dates, LLM and human contradiction
   labels are near chance (κ ≈ 0.05); with dates, the LLM is the most accurate detector we tested
   (0 false alarms on the dated pool). This qualifies the general "LLMs agree with people"
   result: agreement depends on the time context given to both.
3. **A dated benchmark of news report pairs** labelled contradiction / evolution / consistent /
   unrelated, reconciled, with the guideline. The searches found no validated benchmark for this
   distinction in news (ChronoClaims and COVID-TAD are the nearest, and they target claim
   verification and misinformation classification).
4. **Where the error actually is.** After the gate, the remaining errors are compatible
   same-day reports (statement vs. action): an event-identity (cross-document event coreference)
   and stance problem, not a temporal one. A robust NLI model removes most of them.
5. A bilateral, multilingual news TKG with provenance and an at-scale relevance audit (8%
   precision of country co-occurrence) — new as a resource, not as a method.

## 2. Proposed split

### Paper A — conference: "Contradiction or Evolution? Time Context in Adjudicating News Reports"

- **Claim:** whether two news reports contradict each other cannot be judged without their
  times; we show how much this matters for people, NLI models and LLM judges, and evaluate a
  time-aware adjudication (Allen gate + lifecycle) on human-labelled news.
- **Content from the current paper:** problem definition, claim adjudication (Sec. VII),
  annotation protocol, results IX-B (gold sets, real pairs, dated pool, LLM judges vs. people,
  Table V baselines), discussion of errors, threats. Pipeline reduced to one paragraph + Fig. 1.
- **Still needed:** `relation_pool2` labels (recall side, 158 pairs) → B1; lifecycle results
  (B3) or move lifecycle to future work; ideally the dated pool from the rebuilt corpus.
- **Venues:** ESWC 2027 research track (17 Dec 2026; tight), otherwise a strong workshop with
  proceedings before June (Text2Story @ ECIR, late January; ESWC workshops, March) or an NLP
  venue later in 2027 (e.g. the FEVER workshop series).

### Paper B — workshop: "A Temporal Knowledge Graph of China–Romania News: Construction, Relevance at Scale, and Lessons"

- **Claim:** a reproducible pipeline and resource for a bilateral, multilingual news TKG, with
  measured extraction quality and an honest account of what fails at scale.
- **Content:** acquisition and preprocessing (Sec. IV), extraction (V), ontology and graph (VI),
  Corpus B build and relevance audit (IX-A, Fig. 3–5), extraction quality (B2, after your
  labels), competency questions (IX-C), lessons for pipeline builders, data release.
- **Venues:** KGCW (Knowledge Graph Construction Workshop) at ESWC — 7th edition in 2026,
  deadline early March, CEUR proceedings; or Text2Story.

### Overlap rules (to avoid duplicate-publication problems)

- Each result appears in one paper only. Paper B cites Paper A for adjudication, Paper A cites
  Paper B (or a preprint) for the pipeline.
- Shared text limited to the corpus description.
- Submit A first; B can reference it as "under review" if needed.

## 3. Decision you need to make in the morning

1. Is Paper A aimed at ESWC (17 Dec, needs B1/B3 done this week) or at a later venue?
2. Paper B at KGCW 2027 (expected early March) or Text2Story (expected late January)?
