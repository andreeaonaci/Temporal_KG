#!/usr/bin/env bash
# Copyright (c) 2026 Macarie Mihaela-Ancau, Onaci Andreea-Maria, Paul Petrut-Betuel.
# One-time setup of a fresh Linux VM for the full Google-translate rerun.
# Idempotent: safe to run again. See docs/VM_RUN.md.
#
#   bash scripts/vm_setup.sh
set -euo pipefail
cd "$(dirname "$0")/.."

PY="${PYTHON:-python3}"
"$PY" -c 'import sys; assert sys.version_info >= (3, 10), "need Python >= 3.10"' \
  || { echo "Python 3.10+ required (set PYTHON=/path/to/python3)"; exit 1; }

if [[ ! -d .venv ]]; then
  "$PY" -m venv .venv || { echo "venv failed: on Debian/Ubuntu run: sudo apt-get install -y python3-venv"; exit 1; }
fi
.venv/bin/python -m pip install --quiet --upgrade pip
.venv/bin/python -m pip install --quiet -r requirements-vm.txt

# Same default as vm_run.sh: the local NLLB model, so Google is never called.
BACKEND="${TEMPORAL_KG_INGESTION_TRANSLATION_BACKEND:-local}"
if [[ $BACKEND == local ]]; then
  if nvidia-smi -L >/dev/null 2>&1; then TORCH_IDX=cu126; else TORCH_IDX=cpu; fi
  echo "--- installing torch ($TORCH_IDX) + transformers (a few GB, once)"
  .venv/bin/python -m pip install --quiet torch==2.14.1 --index-url "https://download.pytorch.org/whl/$TORCH_IDX"
  .venv/bin/python -m pip install --quiet -r requirements-vm-local.txt
fi

[[ -f config/.env ]] || cp config/.env.example config/.env 2>/dev/null || true
mkdir -p db data/processed logs
# Creates the SQLite schema (numbered migrations) if the DB does not exist yet.
.venv/bin/python - <<'EOF'
import sys
sys.path.insert(0, ".")
from src.utils.db import get_db
with get_db() as db:
    db.run_migrations("db/migrations")
    print("database ready:", db.db_path)
EOF

echo "--- connectivity check"
if [[ $BACKEND == local ]]; then
  echo "(first time: downloads facebook/nllb-200-distilled-600M from Hugging Face, ~2.5 GB)"
  .venv/bin/python - <<'EOF'
import sys
sys.path.insert(0, ".")
import torch
from src.ingestion.translator import _translate_local
out, ok = _translate_local("Bună ziua, prietene.", "ro")
print(f"local NLLB       : {'OK' if ok else 'FAILED'} ({out!r}) on {'GPU' if torch.cuda.is_available() else 'CPU (slow)'}")
EOF
else
  .venv/bin/python - <<'EOF'
from deep_translator import GoogleTranslator
try:
    out = GoogleTranslator(source="ro", target="en").translate("Bună ziua, prietene.")
    print(f"Google Translate : OK ({out!r})")
except Exception as exc:
    print(f"Google Translate : FAILED ({str(exc)[:90]})")
    print("  -> no outbound access, or this IP is rate-limited by Google; the run would pause/retry")
EOF
fi
.venv/bin/python - <<'EOF'
import requests
try:
    code = requests.get("https://www.bbc.com", timeout=15).status_code
    print(f"news sites       : reachable (HTTP {code})")
except Exception as exc:
    print(f"news sites       : FAILED ({type(exc).__name__}) -- the VM needs open outbound internet")
EOF
echo "--- seed: $(($(wc -l < data/seed/all_articles.csv) - 1)) URLs"
echo "Setup done. Smoke test:  bash scripts/vm_run.sh test"
