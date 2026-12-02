#!/usr/bin/env python3
"""Print the prompt for one LLM judge under guidelines v2.

The rules and worked examples are read from data/evaluation/GUIDELINES.md, so
people and models answer exactly the same question. Run two judges (A and B) as
separate sessions with no shared context, e.g. two fresh Claude Code agents:

    python scripts/llm_judge_prompt.py nli_ablation A
    python scripts/llm_judge_prompt.py nli_ablation B

Each judge writes data/evaluation/human/<pool>__llm_<A|B>.json in the format of
scripts/annotate.py, so scripts/score_judge_pools.py --human llm_A llm_B (and
--gold adjudicated) score them like human annotators.

Unlike the August judges, the prompt does not say that the pairs are about the
same event: deciding that is step 1 of the guidelines.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVAL = ROOT / "data" / "evaluation"
POOL_TASK = {"nli_ablation": "contradiction", "semantic_ablation": "same_claim", "mined_pairs": "same_claim"}
QUESTION = {
    "contradiction": "Do A and B contradict each other? Follow the two steps of the 'Contradiction?' section.",
    "same_claim": "Do A and B report the same claim? Follow the 'Same claim?' section.",
}


def guideline_rules() -> str:
    text = (EVAL / "GUIDELINES.md").read_text(encoding="utf-8")
    start = text.index("## The two questions")
    end = text.index("## Procedure")
    return text[start:end].strip()


def build(pool: str, judge: str) -> str:
    task = POOL_TASK[pool]
    blind = EVAL / f"{pool}_blind.json"
    out = EVAL / "human" / f"{pool}__llm_{judge}.json"
    n = len(json.loads(blind.read_text(encoding="utf-8")))
    return f"""Standalone annotation task. Read {blind} -- a JSON array of {{"id", "sentence_a", "sentence_b"}}
objects, real sentences from news articles.

For EACH item: {QUESTION[task]} Use these annotation guidelines exactly:

----- guidelines -----
{guideline_rules()}
----- end of guidelines -----

Answer true, false, or null (null = Unsure, only when the text does not allow a decision).
Do NOT read any other file in this repository, do not explore the codebase, and do not try to
infer expected answers. Judge each item from its two sentences only. Read and decide every
pair yourself: do not write code, keyword rules or heuristics that label pairs automatically
(writing the output file with code is fine).

Write {out} as
{{"annotator": "llm_{judge}", "task": "{task}", "guidelines": "v2", "items": [{{"id": "...", "{task}": true|false|null}}, ...]}}
with one entry per input item ({n} items), in input order.

Report back one line: how many true, false and null."""


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pool", choices=sorted(POOL_TASK))
    ap.add_argument("judge", choices=["A", "B"])
    args = ap.parse_args()
    print(build(args.pool, args.judge))
