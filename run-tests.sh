#!/usr/bin/env sh
# Run every offline test suite. Usage: ./run-tests.sh [python]
# Defaults to .starter-venv/bin/python, creating it from requirements/lite.txt if missing.
# Use Python 3.12 when the system default is newer than the pinned wheels support.
set -eu
cd "$(dirname "$0")"

PY="${1:-.starter-venv/bin/python}"
if [ "$PY" = ".starter-venv/bin/python" ] && [ ! -x "$PY" ]; then
  python3 -m venv .starter-venv
  "$PY" -m pip install -q -r requirements/lite.txt
fi

"$PY" -B -m unittest -q
"$PY" -B -m unittest discover -s ref01 -q
"$PY" -B -m unittest discover -s ref01/engine -q
echo "all suites passed"
