"""Shared helpers for the evaluation scripts, so every table is computed one way.

Label files are the ones scripts/annotate.py writes (``{"items": [{"id", <key>, ...}]}``).
Rules applied everywhere:

- an annotator's **first, independent** answer is used (``first_label`` when a later
  one-sided re-check exists);
- ``null`` (Unsure) answers are dropped;
- LLM judges (names starting with ``llm_``) are not scored on the pairs shown to them
  as worked examples in the guideline (data/evaluation/guideline_example_ids.json);
- the gold standard is the reconciled file when it exists, otherwise the items both
  annotators agree on.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

D = Path(__file__).resolve().parent.parent / "data" / "evaluation"


def pair_key(sentence_a: str, sentence_b: str) -> tuple[str, str]:
    """Order-independent key under which identical pairs are shown once."""
    return tuple(sorted((sentence_a.strip(), sentence_b.strip())))


def example_ids() -> set[str]:
    f = D / "guideline_example_ids.json"
    return set().union(*map(set, json.loads(f.read_text())["ids"].values())) if f.exists() else set()


def load_file(path: Path, key: str, *, drop_examples: bool = False) -> dict:
    """{id: first-pass label}, Unsure dropped; empty if the file does not exist."""
    if not path.exists():
        return {}
    items = json.loads(path.read_text(encoding="utf-8"))["items"]
    out = {i["id"]: i.get("first_label", i.get(key)) for i in items}
    skip = example_ids() if drop_examples else set()
    return {i: v for i, v in out.items() if v is not None and i not in skip}


def labels(pool: str, name: str, key: str) -> dict:
    """Labels of annotator ``name`` for ``pool`` (human/<pool>__<name>.json)."""
    return load_file(D / "human" / f"{pool}__{name}.json", key, drop_examples=name.startswith("llm_"))


def consensus(a: dict, b: dict) -> dict:
    """Items both annotators labelled the same way."""
    return {i: v for i, v in a.items() if i in b and b[i] == v}


def gold(pool: str, names: list[str], key: str) -> tuple[dict, str]:
    """Reconciled labels if they exist, else one annotator's, else the agreed items."""
    adj = load_file(D / "human" / f"{pool}__adjudicated.json", key)
    if adj:
        return adj, "reconciled"
    sets = [labels(pool, n, key) for n in names]
    if len(sets) == 1:
        return sets[0], names[0]
    return consensus(*sets), "agreed items"


def kappa(a: list, b: list) -> float:
    """Cohen's kappa for any categorical labels (booleans included)."""
    n = len(a)
    if n == 0:
        return float("nan")
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in set(a) | set(b))
    return (po - pe) / (1 - pe) if pe < 1 else 1.0


def prf(tp: int, fp: int, fn: int) -> tuple[float, float, float]:
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return p, r, (2 * p * r / (p + r) if p + r else 0.0)


def wilson(x: int, n: int, z: float = 1.96) -> str:
    """Proportion with its 95% Wilson interval, clamped to [0, 1]."""
    if n == 0:
        return "n/a"
    p = x / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return f"{p:.2f} [{max(0, c - h):.2f},{min(1, c + h):.2f}]"
