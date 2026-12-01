# LLM judge prompts

Extracted verbatim from the Claude Code session that produced the judge labels
(session `0e6e6d5f`, 2026-08-31, Claude Code 2.1.247). Each judge ran as a separate subagent
with no shared context; both used the session model, **Claude Sonnet 5** (`claude-sonnet-5`).

| Task | Input file | Output files | Pairs |
|---|---|---|---:|
| Same claim (judge reliability) | `mined_pairs_blind.json` | `mined_pairs_llm_judge_{A,B}.json` | 203 |
| Semantic grouping pool | `semantic_ablation_blind.json` | `semantic_ablation_judge_{A,B}.json` | 134 |
| Contradiction pool | `nli_ablation_blind.json` | `nli_ablation_judge_{A,B}.json` | 142 |

## Blind claim-pair annotation

Judges started 2026-08-31T20:18:23.388Z, 2026-08-31T20:18:38.318Z (UTC). The two prompts are identical except for the rater letter and output file name.

### Blind claim-pair annotation (rater A)

```text
You are doing a standalone text-annotation task. Read the file G:\Temporal_KG\data\exports\mined_pairs_blind.json — it's a JSON array of objects, each with an "id", "sentence_a", and "sentence_b" (both are real sentences/snippets taken from news articles).

For EACH item, judge: do sentence_a and sentence_b describe the SAME underlying real-world event or claim, just reported in different words — as opposed to two different events, or two unrelated pieces of text? Some pairs will be genuinely the same story from different outlets; others will be near-duplicates that are actually about different people/dates/events despite similar wording; others may be unrelated. Judge each pair on its own merits based only on the text given.

Important: do NOT read any other files in this repository, do NOT explore the codebase, and do NOT try to infer what project this is from or what the "correct" or "expected" answer might be. Treat this purely as a blind annotation task using only the two sentences given in each item. There is no prior context you need — the id and the two sentences are everything you need to make the call.

Output: write your judgments to G:\Temporal_KG\data\exports\mined_pairs_llm_judge_A.json as a JSON object: {"annotator": "llm_judge_A", "items": [{"id": "...", "same_claim": true|false}, ...]} — one entry per item in the input file, in the same order. Judge all 203 pairs.

When done, report back a one-line summary: how many you judged true vs false.
```

## Blind semantic-match annotation

Judges started 2026-08-31T21:14:26.349Z, 2026-08-31T21:14:34.103Z (UTC). The two prompts are identical except for the rater letter and output file name.

### Blind semantic-match annotation (rater A)

```text
Standalone text-annotation task. Read G:\Temporal_KG\data\exports\semantic_ablation_blind.json — a JSON array of {"id", "sentence_a", "sentence_b"} objects, real sentences from news articles.

For EACH item, judge: do sentence_a and sentence_b describe the SAME underlying real-world event or claim, just reported in different words? Some pairs are the same story from different outlets; others are superficially similar but actually different events (different people, dates, or specifics); others are clearly unrelated. Judge each pair on the text alone.

Do NOT read any other files in this repository, do NOT explore the codebase, do NOT try to infer expected answers. Use only the two given sentences per item.

Output: write to G:\Temporal_KG\data\exports\semantic_ablation_judge_A.json as {"annotator": "judge_A", "items": [{"id": "...", "same_claim": true|false}, ...]}, one entry per input item, same order. Judge all items (134 total).

Report back one line: how many true vs false.
```

## Blind contradiction annotation

Judges started 2026-08-31T21:14:42.240Z, 2026-08-31T21:14:49.398Z (UTC). The two prompts are identical except for the rater letter and output file name.

### Blind contradiction annotation (rater A)

```text
Standalone text-annotation task. Read G:\Temporal_KG\data\exports\nli_ablation_blind.json — a JSON array of {"id", "sentence_a", "sentence_b"} objects, real sentences from news articles that were already grouped as being about the same underlying event/story.

For EACH item, judge: do sentence_a and sentence_b CONTRADICT each other -- i.e. do they assert incompatible facts about the same event (different casualty counts, "the deal was signed" vs. "the deal collapsed", different people/outcomes)? Answer false if they're simply consistent, complementary, or paraphrases of each other with no factual conflict.

Do NOT read any other files in this repository, do NOT explore the codebase, do NOT try to infer expected answers. Use only the two given sentences per item.

Output: write to G:\Temporal_KG\data\exports\nli_ablation_judge_A.json as {"annotator": "judge_A", "items": [{"id": "...", "contradiction": true|false}, ...]}, one entry per input item, same order. Judge all items (142 total).

Report back one line: how many true vs false.
```
