#!/bin/bash
set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"
if [ -x "$SCRIPT_DIR/.venv/bin/python3" ]; then
  "$SCRIPT_DIR/.venv/bin/python3" "$SCRIPT_DIR/daily_cron_runner.py" "$@"
else
  python3 "$SCRIPT_DIR/daily_cron_runner.py" "$@"
fi
