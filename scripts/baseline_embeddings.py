#!/usr/bin/env python3
"""Compare open sentence encoders for semantic grouping on the human gold.

The 134 pairs of semantic_ablation, reconciled labels (same claim or not). Each
encoder is used as its authors recommend (pooling, prefixes, L2 normalisation);
embeddings use transformers directly, as src/credibility/semantic_similarity.py
does. Reported: P/R/F1 at the system threshold 0.75 (meaningful for MiniLM only;
cosine scales differ by model), the best-F1 threshold (optimistic: chosen on the
evaluation data), and threshold-free average precision and ROC AUC.

    python scripts/baseline_embeddings.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from scripts.baseline_nli import average_precision, roc_auc, wilson  # noqa: E402

D = ROOT / "data" / "evaluation"
CACHE = D / "baselines"
# name, pooling, text prefix
MODELS = [
    ("sentence-transformers/all-MiniLM-L6-v2", "mean", ""),  # the system's encoder
    ("sentence-transformers/all-mpnet-base-v2", "mean", ""),
    ("BAAI/bge-large-en-v1.5", "cls", ""),
    ("intfloat/e5-large-v2", "mean", "query: "),
    ("BAAI/bge-m3", "cls", ""),
]


def cosines(name: str, pooling: str, prefix: str, pairs: list[dict]) -> dict[str, float]:
    out = CACHE / ("emb__" + name.replace("/", "__") + ".json")
    if out.exists():
        return json.loads(out.read_text())
    import torch
    from transformers import AutoModel, AutoTokenizer

    dev = "cuda" if torch.cuda.is_available() else "cpu"
    tok = AutoTokenizer.from_pretrained(name)
    model = AutoModel.from_pretrained(name).to(dev).eval()

    def embed(texts: list[str]) -> torch.Tensor:
        vecs = []
        for i in range(0, len(texts), 32):
            enc = tok([prefix + t for t in texts[i : i + 32]], padding=True, truncation=True, max_length=256,
                      return_tensors="pt").to(dev)
            with torch.no_grad():
                h = model(**enc).last_hidden_state
            if pooling == "cls":
                v = h[:, 0]
            else:
                m = enc["attention_mask"].unsqueeze(-1).float()
                v = (h * m).sum(1) / m.sum(1)
            vecs.append(torch.nn.functional.normalize(v, dim=-1).cpu())
        return torch.cat(vecs)

    a = embed([p["sentence_a"] for p in pairs])
    b = embed([p["sentence_b"] for p in pairs])
    sims = {p["id"]: float((a[i] * b[i]).sum()) for i, p in enumerate(pairs)}
    CACHE.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(sims))
    del model
    if dev == "cuda":
        torch.cuda.empty_cache()
    return sims


def prf(y: list[bool], s: list[float], t: float) -> tuple[int, int, int, float]:
    tp = sum(1 for g, v in zip(y, s) if g and v >= t)
    fp = sum(1 for g, v in zip(y, s) if not g and v >= t)
    fn = sum(1 for g, v in zip(y, s) if g and v < t)
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return tp, fp, fn, (2 * p * r / (p + r) if p + r else 0.0)


def main() -> None:
    pairs = json.loads((D / "semantic_ablation_pairs_full.json").read_text())
    gold = {i["id"]: i["same_claim"] for i in json.loads((D / "human" / "semantic_ablation__adjudicated.json").read_text())["items"]
            if i["same_claim"] is not None}
    ids = [p["id"] for p in pairs if p["id"] in gold]
    y = [gold[i] for i in ids]
    print(f"semantic_ablation: {len(ids)} pairs, {sum(y)} same claim (reconciled)\n")
    summary = []
    for name, pooling, prefix in MODELS:
        sims = cosines(name, pooling, prefix, pairs)
        s = [sims[i] for i in ids]
        tp, fp, fn, f1 = prf(y, s, 0.75)
        best = max((prf(y, s, t / 100)[3], t / 100) for t in range(30, 100))
        ap, auc = average_precision(y, s), roc_auc(y, s)
        summary.append({"model": name, "AP": ap, "AUC": auc, "F1@0.75": f1, "best_F1": best[0], "best_t": best[1]})
        print(f"{name.split('/')[-1]:22s} @0.75: P {wilson(tp, tp + fp)} R {wilson(tp, tp + fn)} F1 {f1:.2f} | "
              f"best F1 {best[0]:.2f} at {best[1]:.2f} | AP {ap:.2f} AUC {auc:.2f}")
    (CACHE / "embedding_summary.json").write_text(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
