#!/usr/bin/env python3
import argparse
import json
import os
import sqlite3
import sys
import time
import unicodedata
from typing import Iterable, List, Tuple


DEFAULT_DATA = "raw-wiktextract-data-latin.jsonl"
DEFAULT_INDEX = os.path.join("index", "latin-word-index.sqlite")


def eprint(*args, **kwargs):
    print(*args, file=sys.stderr, **kwargs)


def get_file_sig(path: str) -> Tuple[int, int]:
    st = os.stat(path)
    return (st.st_size, int(st.st_mtime))


def ensure_dir(path: str):
    d = os.path.dirname(path)
    if d and not os.path.isdir(d):
        os.makedirs(d, exist_ok=True)


def open_db(db_path: str) -> sqlite3.Connection:
    ensure_dir(db_path)
    # Use autocommit (isolation_level=None) so we can manage explicit BEGIN/COMMIT
    conn = sqlite3.connect(db_path, isolation_level=None)
    conn.execute("PRAGMA journal_mode = DELETE")
    conn.execute("PRAGMA synchronous = NORMAL")
    conn.execute("PRAGMA temp_store = MEMORY")
    return conn


def strip_diacritics(s: str) -> str:
    # NFKD decompose and drop combining marks
    return "".join(ch for ch in unicodedata.normalize("NFKD", s) if not unicodedata.combining(ch))


def init_schema(conn: sqlite3.Connection):
    conn.execute("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT)")
    conn.execute(
        "CREATE TABLE IF NOT EXISTS entries (word TEXT NOT NULL, norm TEXT NOT NULL, offset INTEGER NOT NULL)"
    )
    # Index will be created or recreated after bulk insert for speed


def clear_db(conn: sqlite3.Connection):
    conn.execute("DROP INDEX IF EXISTS entries_word_idx")
    conn.execute("DROP INDEX IF EXISTS entries_norm_idx")
    # Drop entries table to allow schema changes between versions
    conn.execute("DROP TABLE IF EXISTS entries")
    conn.execute("DELETE FROM meta")


def write_meta(conn: sqlite3.Connection, data_path: str, size: int, mtime: int, count: int):
    kv = {
        "data_path": os.path.abspath(data_path),
        "size": str(size),
        "mtime": str(mtime),
        "entries": str(count),
        "schema": "2",  # bump if layout changes
    }
    conn.executemany(
        "INSERT OR REPLACE INTO meta(key, value) VALUES(?, ?)", kv.items()
    )


def read_meta(conn: sqlite3.Connection):
    cur = conn.execute("SELECT key, value FROM meta")
    return {k: v for k, v in cur.fetchall()}


def build_index_sqlite(data_path: str, db_path: str):
    size, mtime = get_file_sig(data_path)
    eprint(f"[index] building sqlite from {data_path} (size={size}) …")
    t0 = time.time()
    conn = open_db(db_path)
    try:
        init_schema(conn)
        clear_db(conn)
        # Recreate tables after drop
        init_schema(conn)
        # Bulk insert in a single explicit transaction
        cur = conn.cursor()
        conn.execute("BEGIN")
        batch: List[Tuple[str, int]] = []
        total = 0
        with open(data_path, "rb") as f:
            while True:
                off = f.tell()
                line = f.readline()
                if not line:
                    break
                if not line.strip():
                    continue
                try:
                    obj = json.loads(line)
                except Exception:
                    continue
                w = obj.get("word")
                if isinstance(w, str) and w:
                    wcf = w.casefold()
                    norm = strip_diacritics(wcf)
                    batch.append((wcf, norm, off))
                    total += 1
                    if len(batch) >= 50000:
                        cur.executemany("INSERT INTO entries(word, norm, offset) VALUES (?,?,?)", batch)
                        batch.clear()
                        eprint(f"[index] inserted {total} …")
        if batch:
            cur.executemany("INSERT INTO entries(word, norm, offset) VALUES (?,?,?)", batch)
            batch.clear()
        conn.execute("COMMIT")
        # Create index after inserts for speed
        conn.execute("CREATE INDEX IF NOT EXISTS entries_word_idx ON entries(word)")
        conn.execute("CREATE INDEX IF NOT EXISTS entries_norm_idx ON entries(norm)")
        write_meta(conn, data_path, size, mtime, total)
        conn.commit()
        eprint(f"[index] wrote {db_path} with {total} entries in {time.time()-t0:.1f}s")
    finally:
        conn.close()


def is_index_stale(db_path: str, data_path: str) -> bool:
    if not os.path.exists(db_path):
        return True
    try:
        conn = open_db(db_path)
        init_schema(conn)
        meta = read_meta(conn)
    except Exception:
        try:
            conn.close()
        except Exception:
            pass
        return True
    finally:
        try:
            conn.close()
        except Exception:
            pass
    if not meta:
        return True
    try:
        cur_size, cur_mtime = get_file_sig(data_path)
    except FileNotFoundError:
        return True
    return (
        meta.get("schema") != "2"
        or os.path.abspath(data_path) != meta.get("data_path")
        or int(meta.get("size", -1)) != cur_size
        or int(meta.get("mtime", -1)) != cur_mtime
    )


def query_offsets(db_path: str, prefix: str, limit: int, exact: bool = False, use_norm: bool = False) -> List[int]:
    pfx = prefix.casefold()
    conn = open_db(db_path)
    try:
        if exact:
            if use_norm:
                key = strip_diacritics(pfx)
                cur = conn.execute(
                    "SELECT offset FROM entries WHERE norm = ? ORDER BY rowid LIMIT ?",
                    (key, limit),
                )
            else:
                cur = conn.execute(
                    "SELECT offset FROM entries WHERE word = ? ORDER BY rowid LIMIT ?",
                    (pfx, limit),
                )
        else:
            pfx_hi = pfx + "\uffff"
            cur = conn.execute(
                "SELECT offset FROM entries WHERE word >= ? AND word < ? ORDER BY word LIMIT ?",
                (pfx, pfx_hi, limit),
            )
        return [row[0] for row in cur.fetchall()]
    finally:
        conn.close()


def emit_entries(data_path: str, offsets: Iterable[int]):
    with open(data_path, "rb") as f:
        for off in offsets:
            f.seek(off)
            line = f.readline()
            if not line:
                continue
            try:
                sys.stdout.buffer.write(line)
            except Exception:
                sys.stdout.write(line.decode("utf-8", errors="replace"))


def main():
    ap = argparse.ArgumentParser(description="Prefix search on Wiktionary Latin JSONL using a SQLite index")
    ap.add_argument("prefix", help="word prefix to match (case-insensitive)")
    ap.add_argument("-n", "--num", type=int, default=10, help="number of entries to output (default: 10)")
    ap.add_argument("--data", default=DEFAULT_DATA, help=f"path to JSONL data file (default: {DEFAULT_DATA})")
    ap.add_argument("--index", default=DEFAULT_INDEX, help=f"path to SQLite index file (default: {DEFAULT_INDEX})")
    ap.add_argument("--rebuild", action="store_true", help="force index rebuild")
    ap.add_argument("-x", "--exact", action="store_true", help="exact match on word (case-insensitive)")
    ap.add_argument("-i", "--insensitive", action="store_true", help="diacritic-insensitive (uses normalized key)")
    args = ap.parse_args()

    data_path = args.data
    db_path = args.index

    if not os.path.exists(data_path):
        eprint(f"data file not found: {data_path}")
        return 2

    if args.rebuild or is_index_stale(db_path, data_path):
        build_index_sqlite(data_path, db_path)

    offsets = query_offsets(db_path, args.prefix, args.num, exact=args.exact, use_norm=args.insensitive)
    if not offsets:
        return 0
    emit_entries(data_path, offsets)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
