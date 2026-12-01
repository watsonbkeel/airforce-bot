#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
PYTHON="${PYTHON:-python3}"
"$PYTHON" -c 'import sys; assert sys.version_info >= (3, 11)'
command -v node >/dev/null
command -v ffmpeg >/dev/null
command -v ffprobe >/dev/null
"$PYTHON" -m compileall -q server pi scripts tests
"$PYTHON" -m pytest -q
node --test tests_js/*.test.js
find miniprogram -name '*.js' -print0 | xargs -0 -n1 node --check
for script in scripts/*.sh; do bash -n "$script"; done
