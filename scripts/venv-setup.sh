#!/usr/bin/env bash
# Create (or reuse) a Python virtualenv at the repo root and install deps.
# Usage: scripts/venv-setup.sh
set -euo pipefail
cd "$(dirname "$0")/.."

PY="${PYTHON:-python3}"

if [ ! -d .venv ]; then
  "$PY" -m venv .venv
  echo "Created .venv"
fi

# shellcheck disable=SC1091
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

echo
echo "Venv ready. Activate with:  source .venv/bin/activate"
