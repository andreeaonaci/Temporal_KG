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
.venv/bin/python - <<'EOF'
import requests
from deep_translator import GoogleTranslator
try:
    out = GoogleTranslator(source="ro", target="en").translate("Bună ziua, prietene.")
    print(f"Google Translate : OK ({out!r})")
except Exception as exc:
    print(f"Google Translate : FAILED ({str(exc)[:90]})")
    print("  -> no outbound access, or this IP is rate-limited by Google; the run would pause/retry")
try:
    code = requests.get("https://www.bbc.com", timeout=15).status_code
    print(f"news sites       : reachable (HTTP {code})")
except Exception as exc:
    print(f"news sites       : FAILED ({type(exc).__name__}) -- the VM needs open outbound internet")
EOF
echo "--- seed: $(($(wc -l < data/seed/all_articles.csv) - 1)) URLs"
echo "Setup done. Smoke test:  bash scripts/vm_run.sh test"
