# Repository Guidelines

## Project Structure & Module Organization
- Root
  - `wf.py`: Python CLI to search the JSONL using a SQLite index (`index/latin-word-index.sqlite`).
  - `wikformat.sh`, `scripts/wikformat.py`: JSONL formatter (CLI-friendly, used in pipelines).
  - `schema/latin-wiktextract.schema.json`: JSON Schema for entries.
  - `scripts/validate_sample.py`: Lightweight validator for random samples.
  - `ink-cli/`: Ink + React TUI.
  - `raw-wiktextract-data-latin.jsonl`: Large source file (do not open entirely; stream it).
  - `index/`: Auto-generated index files.

## Build, Test, and Development Commands
- Python tools
  - Search (prefix): `./wf.py roman -n 10`
  - Exact (diacritic-insensitive): `./wf.py Michaēl -n 1 --exact -i`
  - Format: `./wf.py romanus -n 1 | ./wikformat.sh -d`
  - Validate sample: `awk 'BEGIN{srand()} rand()<0.001' raw-wiktextract-data-latin.jsonl | python3 scripts/validate_sample.py`
- Ink TUI
  - Install deps: `cd ink-cli && npm i`
  - Run: `node ink-cli/bin/ink-wikt.js` (Node 18+)

## Coding Style & Naming Conventions
- Python
  - 4-space indentation; favor streaming I/O; avoid loading the JSONL into memory.
  - Keep CLIs self-contained; no third-party deps.
- JavaScript (Ink)
  - ESM modules; functional React components; prefer small pure helpers.
  - Use descriptive keys for dynamic lists.
- Files/paths
  - Keep generated artifacts under `index/`. Do not commit the raw JSONL.

## Testing Guidelines
- No formal test suite. Add focused scripts under `scripts/` for validation and smoke tests.
- Prefer sampling strategies for huge files; e.g., `awk` + validators.
- When changing `wf.py` schema/indexing, verify rebuild + search flows.

## Commit & Pull Request Guidelines
- Keep commits small and scoped (one logical change).
- Use clear messages: imperative mood, short subject, optional body explaining rationale.
- PRs should include:
  - What changed and why
  - How to validate (commands)
  - Notes on performance or schema/index migrations

## Security & Configuration Tips
- Never read the entire JSONL at once; always stream (`open(..., 'rb')` + offsets).
- Index migrations: `wf.py` auto-detects schema changes and rebuilds; avoid manual edits to `index/*.sqlite`.
- Avoid heavy temporary file usage; prefer pipelines.

## Agent-Specific Instructions
- Use `apply_patch` for file edits and keep diffs minimal.
- Respect streaming constraints (read max ~250 lines when inspecting files).
- When adding files, keep them small and focused; update this guide if conventions change.
