#!/usr/bin/env bash
# Formatter for Wiktionary JSONL entries from wf.py
# Usage:
#   ./wf.py romanus -n 1 | ./wikformat.sh [-d|--declension]

set -euo pipefail

exec python3 scripts/wikformat.py "$@"
