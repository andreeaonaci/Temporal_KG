# Evaluation data

Released with the paper. Everything here is small and safe to commit.

| File | What it is |
|---|---|
| `*_blind.json` | The pairs exactly as annotators see them: id and two sentences, nothing else |
| `*_pairs_full.json` | The same pairs with the system's score and prediction |
| `*_selection_full.json` | How the pairs were stratified when they were mined |
| `*_judge_{A,B}.json`, `mined_pairs_llm_judge_{A,B}.json` | Labels from the two LLM judges (Claude Sonnet 5) |
| `LLM_JUDGE_PROMPTS.md` | The judges' prompts, verbatim |
| `human/<pool>__<name>.json` | Human labels written by `scripts/annotate.py` |

Pools: `semantic_ablation` (134 pairs, same claim?), `nli_ablation` (142 pairs, 127 distinct,
contradiction?), `mined_pairs` (203 pairs, same claim?).

## Human annotation

Two people, working **independently**: do not discuss pairs until both are finished.

```bash
python scripts/annotate.py --pool nli_ablation --annotator ana        # then open http://127.0.0.1:8765
python scripts/annotate.py --pool semantic_ablation --annotator ana
python scripts/annotate.py --pool mined_pairs --annotator ana
```

- Keys `1` `2` `3` answer, `Backspace` goes back. Every answer is saved at once; rerun the
  same command to continue.
- Read the guidelines on the page before starting, and use *Unsure* rarely (it is left out of
  the results).
- Answers faster than 3 s are kept but marked `"fast": true`, so rushed passes are visible.
- Each person gets the pairs in a different order; identical pairs are shown only once.

About 470 pairs in total, roughly 3–4 hours per person.

## Reconciliation and LLM judges (guidelines v2)

See `GUIDELINES.md`: the rules both people and LLM judges follow, the worked examples, and the
procedure (reconcile disagreements with `annotate.py --adjudicate`, re-run the LLM judges with
`llm_judge_prompt.py`). Pairs used as worked examples are listed in `guideline_example_ids.json`.

## Scoring

```bash
python scripts/score_judge_pools.py --human ana mihai          # agreement (kappa) + system vs. consensus
python scripts/evaluate_argument_check.py --labels \
    data/evaluation/human/nli_ablation__ana.json data/evaluation/human/nli_ablation__mihai.json
```

Without `--human`/`--labels`, both scripts use the LLM judges and reproduce the paper's numbers.
