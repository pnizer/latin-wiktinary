# Latin Wiktionary Tools

This project works with data extracted by wiktextract:
- Upstream extractor: https://github.com/tatuylonen/wiktextract
- Raw dictionaries: https://kaikki.org/dictionary/rawdata.html

## Get the Data (Latin only)
1) Download and unpack the raw JSONL (example; adjust filename as needed):

```
curl -L -o raw-wiktextract-data.jsonl.gz \
  https://kaikki.org/dictionary/raw-wiktextract-data.jsonl.gz
gunzip -f raw-wiktextract-data.jsonl.gz
```

2) Filter Latin entries into the file used by this repo:

```
jq -c 'select(.lang == "Latin")' raw-wiktextract-data.jsonl \
  > raw-wiktextract-data-latin.jsonl
```

Note: The Latin JSONL can be large; do not open it entirely in editors. All tools here stream it.

## Python CLI: Search + Format
- Prefix search (first 10):
  - `./wf.py roman`
- Prefix search with count:
  - `./wf.py roman -n 50`
- Exact match (case-insensitive) and diacritic-insensitive:
  - `./wf.py Michaēl --exact -i -n 1`
- Format a result (dictionary-like output):
  - `./wf.py romanus -n 1 | ./wikformat.sh -d`

On first run, `wf.py` builds a SQLite index at `index/latin-word-index.sqlite` and reuses it thereafter.

## Ink TUI (Interactive)
- Install deps: `cd ink-cli && npm i`
- Run: `node ink-cli/bin/ink-wikt.js`
- Keys: type to search; Up/Down to navigate; Enter to open; Esc to go back/clear; in the details view use Up/Down/Left/Right to select Links and Enter to open the selected word.

## Validation & Schema
- Validate random sample: `awk 'BEGIN{srand()} rand()<0.001' raw-wiktextract-data-latin.jsonl | python3 scripts/validate_sample.py`
- JSON Schema: `schema/latin-wiktextract.schema.json`

## License
MIT
