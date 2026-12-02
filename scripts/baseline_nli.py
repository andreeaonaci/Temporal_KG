#!/usr/bin/env python3
"""Compare open NLI models as contradiction detectors on the human gold.

Every model scores all 334 within-group comparisons of Corpus A (both directions,
maximum contradiction probability, as in the paper's Eq. 2); scores are cached in
data/evaluation/baselines/. Evaluation:

  dateless  nli_ablation, distinct pairs, reconciled labels: P/R/F1 at 0.5,
            average precision (threshold-free) and ROC AUC
  dated     relation_pool(s): pairs each detector calls contradiction, alone and
            after the Allen gate on publication dates, by gold label

    python scripts/baseline_nli.py            # score (cached) and evaluate
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
D = ROOT / "data" / "evaluation"
CACHE = D / "baselines"
SEQ = {"before", "after", "meets", "met_by"}
MODELS = [
    "cross-encoder/nli-deberta-v3-xsmall",  # the system's model
    "cross-encoder/nli-deberta-v3-base",
    "cross-encoder/nli-deberta-v3-large",
    "MoritzLaurer/DeBERTa-v3-base-mnli-fever-anli",
    "MoritzLaurer/DeBERTa-v3-large-mnli-fever-anli-ling-wanli",
]


def score_model(name: str, pairs: list[dict]) -> dict[str, float]:
    out = CACHE / (name.replace("/", "__") + ".json")
    if out.exists():
        return json.loads(out.read_text())
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    dev = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(name)
    model = AutoModelForSequenceClassification.from_pretrained(name).to(dev).eval()
    ci = next(i for i, l in model.config.id2label.items() if "contra" in l.lower())
    scores = {}
    for i in range(0, len(pairs), 16):
        batch = pairs[i : i + 16]
        a = [p["sentence_a"] for p in batch] + [p["sentence_b"] for p in batch]
        b = [p["sentence_b"] for p in batch] + [p["sentence_a"] for p in batch]
        enc = tok(a, b, padding=True, truncation=True, max_length=256, return_tensors="pt").to(dev)
        with torch.no_grad():
            prob = torch.softmax(model(**enc).logits, dim=-1)[:, int(ci)].tolist()
        n = len(batch)
        for j, p in enumerate(batch):
            scores[p["id"]] = max(prob[j], prob[j + n])
    CACHE.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(scores))
    del model
    if dev == "cuda":
        torch.cuda.empty_cache()
    return scores


def wilson(x: int, n: int, z: float = 1.96) -> str:
    if n == 0:
        return "n/a"
    p = x / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return f"{p:.2f} [{max(0, c - h):.2f},{min(1, c + h):.2f}]"


def average_precision(y: list[bool], s: list[float]) -> float:
    order = sorted(range(len(s)), key=lambda i: -s[i])
    tp, ap, pos = 0, 0.0, sum(y)
    for k, i in enumerate(order, 1):
        if y[i]:
            tp += 1
            ap += tp / k
    return ap / pos if pos else float("nan")


def roc_auc(y: list[bool], s: list[float]) -> float:
    pos = [s[i] for i in range(len(y)) if y[i]]
    neg = [s[i] for i in range(len(y)) if not y[i]]
    wins = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return wins / (len(pos) * len(neg))


def main() -> None:
    from src.temporal.reasoner import compare_ranges

    pairs = json.loads((D / "nli_ablation_pairs_full.json").read_text())
    gold = {i["id"]: i["contradiction"] for i in json.loads((D / "human" / "nli_ablation__adjudicated.json").read_text())["items"]
            if i["contradiction"] is not None}
    byid = {p["id"]: p for p in pairs}
    distinct, seen = [], set()
    for i in gold:
        k = tuple(sorted((byid[i]["sentence_a"].strip(), byid[i]["sentence_b"].strip())))
        if k not in seen:
            seen.add(k)
            distinct.append(i)
    rel = {}
    for pool in ("relation_pool", "relation_pool2"):
        f = D / "human" / f"{pool}__adjudicated.json"
        if f.exists():
            meta = {m["id"]: m for m in json.loads((D / f"{pool}_pairs_full.json").read_text())}
            for it in json.loads(f.read_text())["items"]:
                if it.get("relation"):
                    rel[it["id"]] = (it["relation"], meta[it["id"]])

    print(f"dateless: {len(distinct)} distinct pairs, {sum(gold[i] for i in distinct)} contradictions (reconciled)")
    print(f"dated:    {len(rel)} pairs with a reconciled relation label\n")
    rows = []
    for name in MODELS:
        s = score_model(name, pairs)
        y = [gold[i] for i in distinct]
        sc = [s[i] for i in distinct]
        tp = sum(1 for i in distinct if gold[i] and s[i] >= 0.5)
        fp = sum(1 for i in distinct if not gold[i] and s[i] >= 0.5)
        fn = sum(1 for i in distinct if gold[i] and s[i] < 0.5)
        p = tp / (tp + fp) if tp + fp else 0.0
        r = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * p * r / (p + r) if p + r else 0.0
        by = {}
        for i, (lab, m) in rel.items():
            hit = s[i] >= 0.5
            gate = hit and compare_ranges(m["date_a"], m["date_a"], m["date_b"], m["date_b"]) not in SEQ
            c = by.setdefault(lab, [0, 0, 0])
            c[0] += 1
            c[1] += hit
            c[2] += gate
        rows.append((name, p, r, f1, average_precision(y, sc), roc_auc(y, sc), tp, fp, fn, by))
        short = name.split("/")[-1]
        print(f"{short:42s} P {wilson(tp, tp + fp)}  R {wilson(tp, tp + fn)}  F1 {f1:.2f}  AP {rows[-1][4]:.2f}  AUC {rows[-1][5]:.2f}")
        if by:
            print("    dated, flags alone -> after gate: " + "; ".join(f"{k} {v[1]}->{v[2]} of {v[0]}" for k, v in sorted(by.items())))
    (D / "baselines" / "nli_summary.json").write_text(json.dumps(
        [{"model": r[0], "P": r[1], "R": r[2], "F1": r[3], "AP": r[4], "AUC": r[5], "TP": r[6], "FP": r[7], "FN": r[8],
          "dated": r[9]} for r in rows], indent=1))


if __name__ == "__main__":
    main()
