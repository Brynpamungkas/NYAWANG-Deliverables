#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PYTHON="${NYAWANG_PYTHON:-.venv/bin/python}"
if [[ ! -x "$PYTHON" ]]; then
  echo "Virtual environment belum tersedia. Buat .venv dan instal requirements.txt; lihat README.md." >&2
  exit 1
fi
export HF_HUB_OFFLINE=1
export TRANSFORMERS_OFFLINE=1
export STREAMLIT_BROWSER_GATHER_USAGE_STATS=false
exec "$PYTHON" -m streamlit run app.py \
  --server.address "${NYAWANG_HOST:-127.0.0.1}" \
  --server.port "${PORT:-8501}" \
  --server.headless true \
  --browser.gatherUsageStats false
