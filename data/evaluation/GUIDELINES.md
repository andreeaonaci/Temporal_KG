# Annotation guidelines, version 2

Used for the reconciliation round and for re-running the LLM judges, so that people and
models answer exactly the same question. Version 1 was the one-line guide on the
annotation page; its labels are kept unchanged in `human/*.json`.

**Status: draft.** The answers marked *proposed* below need the annotators' agreement before
the reconciliation round starts. Change them here, not in your head, so the LLM judges get the
same rules.

## The two questions

### Same claim? (`semantic_ablation`, `mined_pairs`)

**Yes** if A and B report the same real-world event or statement: the same people or
organisations, doing the same thing, at the same time. Wording, outlet, language of the
original, extra details on one side, or a different site name appended to a headline do not
matter.

**No** if they report different events, even when the wording is almost the same: another
meeting, another date, another delegation, another company, or unrelated text.

### Contradiction? (`nli_ablation`)

Answer in two steps.

1. **Is it the same event?** Same participants, same occasion, same time window. If **no**,
   the answer is **No contradiction**, however different the details are. Two different
   meetings, two companies, or two stages of a process (proposed, then signed) are not
   contradictions.
2. **If it is the same event: can both statements be true at once?** If **no** (different
   number for the same quantity, different place for the same occasion, signed vs.
   collapsed, confirmed vs. denied), the answer is **Contradiction**. Otherwise (paraphrase,
   one side has more detail, duplicate headline), **No contradiction**.

**Unsure** only when the text does not let you decide step 1 or step 2, for instance a link or
a site name with no content. Not when the case is merely hard.

### Contradiction or evolution? (`relation_pool`)

The pairs you both called incompatible in `nli_ablation`, now shown with the publication dates
of the two articles. Pick one:

- **Contradiction**: the same story at the same time, and both statements cannot be true.
- **Evolution**: the same story at different times, where the later statement updates the
  earlier one (Huawei had a role, later Romania excluded it; a deal proposed, later signed).
- **Consistent**: on reflection, both can be true together.
- **Unrelated**: on reflection, different stories.

**Rule added after the first reconciliation** (applied to every pair then labelled Unrelated):
if both texts are about the same story and both can be true, for instance one reports a
statement and the other an action, the label is **Consistent**. **Unrelated** is only for
genuinely different stories.

Publication dates are a proxy for when the reported facts hold; use the text when it states a
different time ("last year", "in 2019").

## Worked examples (from the pools)

| # | A | B | Answer | Why |
|---|---|---|---|---|
| 1 | Liu Yunshan pays official goodwill visit to Romania _ Current Affairs Channel _ Guangming.com | Liu Yunshan pays official goodwill visit to Romania _ News Center _ Tianjian.com | Same claim; no contradiction | Only the appended site name differs |
| 2 | Sun Haiyan … met here today with Adrian Nastase (Beijing, September 2nd) | Sun Haiyan … met here today with a delegation of the Bulgarian Socialist Party (Beijing, September 3rd) | Different; no contradiction | Two different meetings on different days (step 1: not the same event) |
| 3 | Sun Haiyan … met with Adrian Nastase (September 2nd) | From November 25th to 26th, Sun Haiyan … led an IDCPC delegation to visit Romania | Different; no contradiction | Different occasions |
| 4 | Sales activity is carried out through the company Makita Romania, which last year had a turnover of almost RON 200 million | The company … with a large factory (Makita EU) in Brănești … achieved a turnover of almost RON 3 billion | *Proposed:* no contradiction | Two different companies (sales arm vs. factory), so not the same quantity |
| 5 | Photo exhibition of Romanian doctors … opens in Romania | Photo exhibition of Romanian doctors … will be held in Brest | *Proposed:* no contradiction | A touring exhibition at two venues (Brest is in Belarus); not the same showing. It would be a contradiction only if both clearly describe the same opening |
| 6 | Huawei's 5G technology initiatives have also played a significant role in advancing Romania's telecommunications infrastructure | Romania Rejects Partnering With China's Huawei On 5G, Prime Minister Says | Contradiction | Same subject and period; both cannot be true |
| 7 | China - Romania banned Huawei's 5G network | Romania's new law prohibits Huawei from participating in 5G construction | Same claim; no contradiction | Same fact, different words |
| 8 | Twelve people were injured in the June 1 drone strike | Only two people were injured in the June 1 drone strike | Contradiction | Same event, incompatible numbers |

## Procedure

Relation pool (the temporal gate on real news): label `relation_pool` independently, then
reconcile it the same way, then run `python scripts/score_relation_pool.py`.


1. **Independent labels** (done, version 1): kept as they are and reported with Cohen's κ.
2. **Agree on this file** (examples 4 and 5 especially).
3. **Reconciliation:** both annotators together, only the pairs where their first-pass
   labels differ, guidelines open:

   ```bash
   python scripts/annotate.py --adjudicate nli_ablation --annotators andreea petrut
   ```

   The page shows both earlier answers; you choose the final label. Agreed pairs are kept as
   they are. Result: `human/nli_ablation__adjudicated.json`.
4. **LLM judges with these guidelines:** `python scripts/llm_judge_prompt.py nli_ablation A`
   prints the exact prompt for one judge; run two judges independently.
5. **Score:**

   ```bash
   python scripts/score_judge_pools.py --human andreea petrut --gold adjudicated
   ```
