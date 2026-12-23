#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

# Ensure CuaDriver daemon is running with proper macOS TCC attribution
if [ -d "/Applications/CuaDriver.app" ]; then
  CUA_BIN="${HOME}/.local/bin/cua-driver"
  if [ -x "$CUA_BIN" ] && ! "$CUA_BIN" status >/dev/null 2>&1; then
    open -n -g -a CuaDriver --args serve
    sleep 1
  fi
fi

exec .venv/bin/python src/app.py "$@"
