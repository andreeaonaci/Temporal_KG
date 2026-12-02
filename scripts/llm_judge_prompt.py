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
import sys

sys.path.insert(0, str(ROOT))
from scripts.annotate import POOL_TASK as _ALL_POOLS  # noqa: E402

POOL_TASK = {pool: task for pool, task in _ALL_POOLS.items() if task in ("contradiction", "same_claim", "relation")}
QUESTION = {
    "contradiction": "Do A and B contradict each other? Follow the two steps of the 'Contradiction?' section.",
    "same_claim": "Do A and B report the same claim? Follow the 'Same claim?' section.",
    "relation": "How do A and B relate, given the publication dates date_a and date_b? Follow the "
    "'Contradiction or evolution?' section, including the rule added after the first reconciliation.",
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
    fields = '"id", "sentence_a", "sentence_b", "date_a", "date_b"' if task == "relation" else '"id", "sentence_a", "sentence_b"'
    answer = ('one of "contradiction", "evolution", "consistent", "unrelated", or null (Unsure)' if task == "relation"
              else "true, false, or null (null = Unsure, only when the text does not allow a decision)")
    value = '"contradiction"|"evolution"|"consistent"|"unrelated"|null' if task == "relation" else "true|false|null"
    return f"""Standalone annotation task. Read {blind} -- a JSON array of {{{fields}}}
objects, real sentences from news articles (dates are the publication dates of the two articles).

For EACH item: {QUESTION[task]} Use these annotation guidelines exactly:

----- guidelines -----
{guideline_rules()}
----- end of guidelines -----

Answer {answer}.
Do NOT read any other file in this repository, do not explore the codebase, and do not try to
infer expected answers. Judge each item from its two sentences only. Read and decide every
pair yourself: do not write code, keyword rules or heuristics that label pairs automatically
(writing the output file with code is fine).

Write {out} as
{{"annotator": "llm_{judge}", "task": "{task}", "guidelines": "v2", "items": [{{"id": "...", "{task}": {value}}}, ...]}}
with one entry per input item ({n} items), in input order.

Report back one line with the count of each answer."""


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pool", choices=sorted(POOL_TASK))
    ap.add_argument("judge", choices=["A", "B"])
    args = ap.parse_args()
    print(build(args.pool, args.judge))
