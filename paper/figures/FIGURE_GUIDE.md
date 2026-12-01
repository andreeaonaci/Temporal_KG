# Figure Guide

**Style rule.** Figures carry short labels and notation only. Everything that explains a
figure (what is proposed vs implemented, what an example shows, caveats) goes in the caption.

Each figure has:
- `drawio/<name>.drawio`: editable source;
- `<name>.pdf`: vector, fonts embedded, for LaTeX;
- `<name>.svg`;
- `<name>.png`: 3× preview.

| # | File | Float | Width in PDF |
|---|---|---|---|
| 1 | `fig1_system_architecture` | `figure*` | 540 pt → `\textwidth` |
| 2 | `fig2_process_aware_adjudication` | `figure*` | 540 pt → `\textwidth` |
| 3 | `fig3_bitemporal_uncertainty` | `figure` | 270 pt → `\columnwidth` |
| 4 | `fig4_lifecycle_verification` | `figure` | 270 pt → `\columnwidth` |
| 5 | `fig5_evolution_vs_contradiction` | `figure` | 270 pt → `\columnwidth` |
| 6 | `fig6_reasoning_comparison` | `figure` | 270 pt → `\columnwidth` |

**Printed text size.** About 7 pt for labels in every figure: the scale is 0.955 for the
two-column figures and 0.93 for the single-column ones.

## Producing and editing

The draw.io application is not installed here, and downloading it was blocked. Instead:

- `drawio/build_figures.py` defines the geometry once;
- `drawio/figlib.py` writes both the native `.drawio` file and an SVG with identical
  coordinates;
- `drawio/export.py` makes the PDF and PNG with headless Chrome.

```bash
python paper/figures/drawio/build_figures.py && python paper/figures/drawio/export.py
```

**What was checked:** every `.drawio` file parses with unique cell IDs, every PDF is a single
vector page with embedded fonts, and every PNG was inspected.

**Not checked:** opening the files in the draw.io application. Line breaks are explicit, but
font metrics in draw.io may differ slightly.

**Caution:** after you edit a file in draw.io, keep exporting from draw.io. Re-running
`build_figures.py` would overwrite your edits.

## Visual encoding (all figures)

| Encoding | Meaning |
|---|---|
| Grey | engineering infrastructure |
| Blue | neural (MiniLM grouping, NLI) |
| Purple | temporal reasoning |
| Orange | lifecycle constraints |
| Green | evolution / corroborated |
| Red | contradiction / violation |
| **Dashed** | proposed, not implemented |
| ● | exact event time |
| dashed bar with end ticks | uncertain event time (one unknown day within the bar) |
| ◆ | report (publication) time |
| Thick border (Fig. 4) | terminal state |

**Notation**, consistent with `NOVELTY_ROADMAP.md`:

| Symbol | Meaning |
|---|---|
| c = (s, τ, I, p, d) | sentence, event type, event time, report time, source domain |
| d(a,b) | NLI contradiction score (maximum over both directions) |
| τ<sub>m</sub> | grouping threshold, 0.75 |
| τ<sub>n</sub> | NLI threshold, 0.5 |
| 𝒜 | the 13 Allen relations |
| SEQ | {before, after, meets, met_by} |
| COIN | 𝒜 ∖ SEQ |
| ℛ(a,b) | the set of possible relations |
| E<sub>τ</sub><sup>+</sup> | transitive closure of the lifecycle transitions |

---

## Figure 1: System architecture

> **Superseded (2026-12-01):** the paper now draws Fig. 1 in TikZ directly inside `paper.tex`
> (so it uses the paper's fonts and compiles from any folder). The draw.io version below is no longer used.

- **Section:** §III System Architecture. Already integrated in `paper.tex`: it replaces the
  missing `top_level_pipeline.eps` under the existing label `fig:architecture`.
- **Implemented:** all solid elements.
- **Proposed (dashed):**
  - *uncertain time*;
  - *reachability*;
  - *undetermined*;
  - the arrow from the verdicts to the KG. Verdicts are not loaded into Neo4j today; they
    exist only in `corroboration.claims.json`.
- **Code basis:**
  - `src/ingestion/pipeline.py`;
  - `src/extraction/*`;
  - `src/temporal/heideltime_client.py`;
  - `src/credibility/corroboration.py` (grouping, NLI gate, lifecycle hook, verdicts);
  - `src/temporal/lifecycle.py`;
  - `src/graph/*`.
- **Simplifications:**
  - DeepKE is omitted, because the code has a regex stand-in.
  - *Evolution* is drawn as a verdict. In the code it is `claim_evolution_flag`, stored next
    to the support-based status.

```latex
\begin{figure*}[t]
  \centering
  \includegraphics[width=\textwidth]{figures/fig1_system_architecture.pdf}
  \caption{System overview. The engineering pipeline (grey) scrapes, translates, filters and
  extracts claims $c=(s,\tau,I,p,d)$ from China--Romania news and populates a Neo4j temporal
  KG. The claim-adjudication layer groups claims, detects disagreements with NLI (blue),
  resolves them with temporal reasoning (purple) and lifecycle constraints (orange), and
  assigns a verdict per claim group; groups without a disagreement receive a support-based
  verdict. Dashed elements are proposed and not yet implemented.}
  \label{fig:architecture}
\end{figure*}
```

## Figure 2: Process-aware claim adjudication (main contribution)

- **Section:** Method. In the current draft, §VI Credibility, where it supersedes
  `16_seq_module_credibility.png`.
- **Stages:**
  - A: reports r<sub>i</sub> are grouped into a claim group G when cos ≥ τ<sub>m</sub>;
  - B: NLI scores d(a,b) and tests d ≥ τ<sub>n</sub>;
  - C: two claims on a time axis (●/◆: exact event time / report time; dashed bar:
    uncertain) give ℛ(a,b);
  - D: the three-way test;
  - E: the lifecycle chain and the reachability check.
- **Implemented:** A, B, the crisp form of D (one relation; a missing date counts as
  contradiction), and E with adjacent-transition checking.
- **Proposed (dashed):**
  - ℛ(a,b) as a *set* of possible relations;
  - the *otherwise → undetermined* branch, and its route into E;
  - the reachability test E<sub>τ</sub><sup>+</sup>.
- **Exact values from the code:**
  - τ<sub>m</sub> = 0.75 (`semantic_similarity.py`);
  - τ<sub>n</sub> = 0.5 (`contradiction_nli.py`);
  - relevance floor 0.15 (not drawn; mention it in the text);
  - SEQ = `corroboration.py::_TEMPORALLY_SEQUENTIAL_RELATIONS`;
  - state threshold 0.5 (`lifecycle.py`).

```latex
\begin{figure*}[t]
  \centering
  \includegraphics[width=\textwidth]{figures/fig2_process_aware_adjudication.pdf}
  \caption{Process-aware claim adjudication. (A)~Claims from several reports are grouped by
  embedding similarity ($\cos\ge\tau_m$). (B)~A cross-encoder NLI model scores each pair;
  pairs with $d(a,b)\ge\tau_n$ are candidate disagreements, which an NLI-only detector would
  report as contradictions. (C)~Each claim has an event time (\textbullet; dashed bar when
  imprecise) and a report time ($\blacklozenge$); the pair yields the set
  $\mathcal{R}(a,b)$ of Allen relations consistent with them. (D)~The disagreement is
  evolution if $\mathcal{R}\subseteq\mathrm{SEQ}=\{\text{before, after, meets, met\_by}\}$,
  contradiction if $\mathcal{R}\subseteq\mathrm{COIN}=\mathcal{A}\setminus\mathrm{SEQ}$, and
  undetermined otherwise. (E)~Evolution candidates must follow a legal path of the event
  type's lifecycle ($q_{i+1}\in E_\tau^{+}(q_i)$); otherwise the group is a lifecycle
  violation. Dashed: proposed; the implemented system uses a single crisp relation, treats a
  missing date as a contradiction, and checks adjacent transitions only.}
  \label{fig:adjudication}
\end{figure*}
```

## Figure 3: Bitemporal, uncertainty-aware time (proposed, N-5)

- **Section:** Method, temporal-representation subsection.
- **Content (synthetic claims):**
  - c<sub>1</sub>: exact 5 June;
  - c<sub>4</sub>: exact 12 June;
  - c<sub>2</sub>: "in June", an imprecise point;
  - c<sub>3</sub>: no event date, bounded above by its report time of 20 June.
  The table compares the crisp verdict (implemented) with the possibilistic verdict
  (proposed) for three pairs, assuming NLI flags each pair. ℛ uses < = > for
  before / equals / after.
- **Implemented column from the code:**
  - `graph_loader._expand_date` turns "June" into the interval [1 Jun, 30 Jun], so
    c<sub>1</sub> is `during` c<sub>2</sub>, which yields contradiction;
  - `reasoner.compare_ranges` returns `unknown` for c<sub>3</sub>, which falls back to
    contradiction.
- **Assumption:** the report-time bound applies to past-tense reports only. The rule for
  future-tense claims is not specified yet.

```latex
\begin{figure}[t]
  \centering
  \includegraphics[width=\columnwidth]{figures/fig3_bitemporal_uncertainty.pdf}
  \caption{Proposed bitemporal, uncertainty-aware representation (synthetic claims). Top:
  event time (\textbullet\ exact; dashed bar for an imprecise date such as ``in June'', or
  a date known only to precede the publication date $\blacklozenge$). Bottom: possible Allen
  relations $\mathcal{R}$ for pairs flagged by NLI, and the resulting verdict. The
  implemented crisp reasoner reads ``June'' as a month-long interval and treats an undated
  claim as unknown, so both uncertain pairs become contradictions; the proposed gate
  returns \emph{undetermined}.}
  \label{fig:bitemporal}
\end{figure}
```

## Figure 4: Lifecycle verification (N-2)

- **Section:** Method, lifecycle subsection.
- **Content:**
  - (a) the TradeAgreement machine exactly as in
    `lifecycle.py::EVENT_LIFECYCLES["TradeAgreement"]`, with no invented states;
  - (b) three synthetic date-ordered sequences, each judged by the adjacent-edge check
    (implemented) and by the reachability check (proposed, dashed).
- **Status:** the mechanism is implemented, but there are no tests and no evaluation, and it
  has never fired on real data. The paper's table lists a `resumed` state that the code does
  not define.

```latex
\begin{figure}[t]
  \centering
  \includegraphics[width=\columnwidth]{figures/fig4_lifecycle_verification.pdf}
  \caption{Lifecycle verification. (a)~TradeAgreement lifecycle used by the system (thick
  border: terminal state); claims are mapped to states by zero-shot NLI entailment.
  (b)~Date-ordered state sequences (synthetic): (i)~legal path; (ii)~intermediate state not
  reported, rejected by the implemented adjacent-transition check but accepted by the
  proposed reachability check; (iii)~an order no legal path allows, rejected by both.}
  \label{fig:lifecycle}
\end{figure}
```

## Figure 5: Worked example

- **Section:** Introduction (motivation).
- **Content:**
  - S1, one agreement: "proposed" on 1 Jun and "signed" on 5 Jun;
  - S2, a *different* agreement: "signed" and "not signed", both on 1 Jun.
  The columns show NLI only, then adding the temporal gate, then adding the lifecycle
  check. ✗ marks the NLI false alarm.
- **Why two separate agreements:** with one agreement, "proposed on 1 June" would itself
  conflict with "signed on 1 June", so the example would not be clean.
- **Status:** synthetic. NLI flagging is assumed, and no scores are shown. With exact dates,
  crisp and possibilistic reasoning agree.

```latex
\begin{figure}[t]
  \centering
  \includegraphics[width=\columnwidth]{figures/fig5_evolution_vs_contradiction.pdf}
  \caption{Worked example (synthetic reports, both pairs flagged by NLI). S1:~an agreement
  reported as proposed on 1~June and signed on 5~June is a contradiction for NLI alone, but
  evolution once event times (dots) and the lifecycle are considered. S2:~two reports
  disagreeing about the same day remain a contradiction.}
  \label{fig:worked-example}
\end{figure}
```

## Figure 6: Comparison of decision rules

- **Section:** end of Method, or Experimental setup. **Never Results.**
- **Abbreviations:**
  - *Bucket*: the point time-bucket baseline (`time_bucket_gate.py`, same-day threshold,
    start dates only, unknown treated as "not close");
  - *Allen*: the crisp Allen gate;
  - *LC*: lifecycle;
  - *P-Allen*: the possibilistic Allen gate (proposed).
- **Situations** (spell them out in the text):
  - (i) proposed 1 Jun / signed 5 Jun;
  - (ii) signed vs not signed, both 1 Jun;
  - (iii) in force 1 Mar–30 Jun / suspended 15 Apr;
  - (iv) signed in June / not signed 5 Jun;
  - (v) has been signed (published 20 Jun) / rejected 5 Jun;
  - (vi) ratified 2 Jun / signed 9 Jun;
  - (vii) proposed 1 Mar / ratified 15 Sep.
- **Status:** cells follow from the rule definitions. This is **not** an experimental
  result, and the proposed rules are right on every row *by construction*. Lifecycle rows
  assume correct state assignment.

```latex
\begin{figure}[t]
  \centering
  \includegraphics[width=\columnwidth]{figures/fig6_reasoning_comparison.pdf}
  \caption{Behaviour of the decision rules on seven synthetic situations, derived from each
  rule's definition (not an experimental result; every pair is assumed to be flagged by
  NLI). Bucket: point time-bucket baseline; Allen: crisp Allen gate; P-Allen: proposed
  possibilistic gate; LC: lifecycle check (adjacent for Allen, reachability for P-Allen).
  Dashed headers: proposed. E/C/U: evolution, contradiction, undetermined; \ding{55}:
  differs from the target verdict.}
  \label{fig:rule-comparison}
\end{figure}
```

The Fig. 6 caption uses `\ding{55}`, which needs `\usepackage{pifont}`. If you don't want
that package, write "✗" as `$\times$`.

---

## Recommended order

1. Fig. 5: Introduction.
2. Fig. 1: System overview.
3. Fig. 2: Method; the central figure.
4. Fig. 3: Method, temporal-representation subsection.
5. Fig. 4: Method, lifecycle subsection.
6. Fig. 6: end of Method or Experimental setup.

**Page-limited version:** keep Figs. 1, 2 and 3, plus Fig. 5 or Fig. 6.

## Not drawn

- **An evaluation-workflow figure.** The benchmark and baselines (NOVELTY_ROADMAP R-4,
  R-5) do not exist yet.
- **A KG-schema example.** It would be redundant with Fig. 1, and the verdicts are not in
  the graph yet.

## Inaccuracies in the paper found while drawing (reported, not fixed)

1. **Missing images.** `combined_extraction_sequence.eps` and `property_graph_schema.png`
   do not exist. `top_level_pipeline.eps` was missing too and has been replaced by Fig. 1.
2. **Neo4j edge names.** §Graph uses names that are not in `src/graph/cypher.py`. The code
   uses `MENTIONS`, `REPORTED_IN`, `INVOLVES`, `HAS_TIME` and `RELATED_TO`.
3. **Allen relations.** They are computed only inside the contradiction gate, not "for every
   pair of event intervals". `build_temporal_relations` is unused.
4. **Status count.** "Three verification statuses" lists four. In the code, evolution is a
   flag, not a status.
5. **`resumed` state.** The lifecycle table's `resumed` state is not in `lifecycle.py`.
6. **DeepKE.** The DeepKE claims don't match the code, which has a regex wrapper.
7. **The temporal gate is presented as operative.** It produced 0 evolution and 0
   lifecycle-violation groups on the production data.
