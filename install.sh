#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

PY="${PYTHON:-}"
if [ -z "$PY" ]; then
  for c in /opt/homebrew/bin/python3.12 /opt/homebrew/bin/python3.13 /opt/homebrew/bin/python3.11 python3.12 python3.11 python3; do
    if command -v "$c" >/dev/null 2>&1; then
      PY="$(command -v "$c")"
      break
    fi
  done
fi

if [ ! -d .venv ]; then
  echo "==> Creating .venv with $PY"
  "$PY" -m venv .venv
fi

echo "==> Installing Python packages"
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt

if ! command -v cua-driver >/dev/null 2>&1 && [ ! -x "$HOME/.local/bin/cua-driver" ]; then
  echo "==> Installing cua-driver"
  CUA_DRIVER_NO_CONNECT=1 CUA_DRIVER_NO_TEST=1 /bin/bash -c "$(curl -fsSL https://cua.ai/driver/install.sh)" -- --no-connect --no-test
fi

echo "==> Installing Electron shell"
(cd src/shell && npm install)
if [ ! -f src/shell/node_modules/electron/dist/Electron.app/Contents/MacOS/Electron ]; then
  (cd src/shell && node node_modules/electron/install.js)
fi

if [ $# -gt 0 ]; then
  .venv/bin/python src/configure.py "$@"
elif [ ! -f data/setup.toml ]; then
  .venv/bin/python src/configure.py
fi

if .venv/bin/python src/configure.py --uses | grep -q "ears"; then
  echo "==> Downloading speech model"
  .venv/bin/python src/configure.py --ears cpu
fi

echo "==> Running health check"
.venv/bin/python src/doctor.py
