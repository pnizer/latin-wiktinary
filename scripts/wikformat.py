#!/usr/bin/env python3
import sys, json, argparse, unicodedata, signal

# Avoid BrokenPipe errors when output is piped to commands that close early
signal.signal(signal.SIGPIPE, signal.SIG_DFL)

CASES = [
    "nominative", "genitive", "dative", "accusative", "ablative", "vocative"
]
GENDERS = ["masculine", "feminine", "neuter"]

def norm(s):
    return unicodedata.normalize('NFC', s)

def fmt_pronunciations(sounds):
    out = []
    if not isinstance(sounds, list):
        return out
    for s in sounds:
        if not isinstance(s, dict):
            continue
        ipa = s.get('ipa')
        if not ipa:
            continue
        label = None
        if s.get('tags') and isinstance(s['tags'], list) and s['tags']:
            label = ",".join(s['tags'])
        elif s.get('note'):
            label = s['note']
        if label:
            out.append(f"IPA {label}: {ipa}")
        else:
            out.append(f"IPA: {ipa}")
    return out

def collect_glosses(senses):
    glosses = []
    if not isinstance(senses, list):
        return glosses
    for i, se in enumerate(senses, 1):
        if not isinstance(se, dict):
            continue
        gls = se.get('glosses') or []
        if gls:
            glosses.append((i, gls[0]))
    return glosses

def collect_translations(obj):
    out = []
    senses = obj.get('senses') or []
    for si, se in enumerate(senses, 1):
        trs = se.get('translations') or []
        row = []
        for t in trs[:8]:
            if not isinstance(t, dict):
                continue
            code = t.get('code') or t.get('lang') or "?"
            w = t.get('word') or t.get('alt')
            if not w:
                continue
            eng = t.get('english')
            if eng:
                row.append(f"{code}:{w} ({eng})")
            else:
                row.append(f"{code}:{w}")
        if row:
            out.append((si, row))
    if not out and isinstance(obj.get('translations'), list):
        row = []
        for t in obj['translations'][:12]:
            if not isinstance(t, dict):
                continue
            code = t.get('code') or t.get('lang') or "?"
            w = t.get('word') or t.get('alt')
            if not w:
                continue
            eng = t.get('english')
            if eng:
                row.append(f"{code}:{w} ({eng})")
            else:
                row.append(f"{code}:{w}")
        if row:
            out.append((None, row))
    return out

def build_noun_declension(forms):
    table = { 'singular': {c: [] for c in CASES}, 'plural': {c: [] for c in CASES} }
    if not isinstance(forms, list):
        return table
    for f in forms:
        if not isinstance(f, dict):
            continue
        form = f.get('form')
        tags = f.get('tags') or []
        if not form or not isinstance(tags, list):
            continue
        tset = {t.lower() for t in tags}
        num = 'singular' if 'singular' in tset else ('plural' if 'plural' in tset else None)
        case = next((c for c in CASES if c in tset), None)
        if num and case:
            table[num][case].append(form)
    return table

def render_noun_declension(table):
    lines = []
    header = ["Case", "Singular", "Plural"]
    width_case = max(len(h) for h in [header[0]] + CASES)
    def fmt_cell(vals):
        if not vals:
            return "—"
        return ", ".join(dict.fromkeys(vals))
    lines.append(f"{header[0]:<{width_case}}  {header[1]:<20}  {header[2]:<20}")
    lines.append("-" * (width_case + 2 + 20 + 2 + 20))
    for c in CASES:
        sg = fmt_cell(table['singular'].get(c))
        pl = fmt_cell(table['plural'].get(c))
        lines.append(f"{c.capitalize():<{width_case}}  {sg:<20}  {pl:<20}")
    return lines

def noun_declension_has_values(table) -> bool:
    for num in ("singular", "plural"):
        for c in CASES:
            if table.get(num, {}).get(c):
                return True
    return False

def build_adj_declension(forms):
    table = {num: {g: {c: [] for c in CASES} for g in GENDERS} for num in ("singular","plural")}
    if not isinstance(forms, list):
        return table
    for f in forms:
        if not isinstance(f, dict):
            continue
        form = f.get('form')
        tags = f.get('tags') or []
        if not form or not isinstance(tags, list):
            continue
        tset = {t.lower() for t in tags}
        num = 'singular' if 'singular' in tset else ('plural' if 'plural' in tset else None)
        gen = next((g for g in GENDERS if g in tset), None)
        case = next((c for c in CASES if c in tset), None)
        if num and gen and case:
            table[num][gen][case].append(form)
    return table

def render_adj_declension(table):
    lines = []
    def fmt_cell(vals):
        if not vals:
            return "—"
        return ", ".join(dict.fromkeys(vals))
    width_case = max(len("Case"), *(len(c.capitalize()) for c in CASES))
    lines.append("Singular:")
    header = ["Case", "Masc.", "Fem.", "Neut."]
    lines.append(f"{header[0]:<{width_case}}  {header[1]:<16}  {header[2]:<16}  {header[3]:<16}")
    lines.append("-" * (width_case + 2 + 16 + 2 + 16 + 2 + 16))
    for c in CASES:
        row = [
            fmt_cell(table['singular']['masculine'][c]),
            fmt_cell(table['singular']['feminine'][c]),
            fmt_cell(table['singular']['neuter'][c]),
        ]
        lines.append(f"{c.capitalize():<{width_case}}  {row[0]:<16}  {row[1]:<16}  {row[2]:<16}")
    lines.append(" ")
    lines.append("Plural:")
    lines.append(f"{header[0]:<{width_case}}  {header[1]:<16}  {header[2]:<16}  {header[3]:<16}")
    lines.append("-" * (width_case + 2 + 16 + 2 + 16 + 2 + 16))
    for c in CASES:
        row = [
            fmt_cell(table['plural']['masculine'][c]),
            fmt_cell(table['plural']['feminine'][c]),
            fmt_cell(table['plural']['neuter'][c]),
        ]
        lines.append(f"{c.capitalize():<{width_case}}  {row[0]:<16}  {row[1]:<16}  {row[2]:<16}")
    return lines

def adj_declension_has_values(table) -> bool:
    for num in ("singular", "plural"):
        for g in GENDERS:
            for c in CASES:
                if table.get(num, {}).get(g, {}).get(c):
                    return True
    return False

def is_nounlike(pos: str) -> bool:
    if not pos:
        return False
    p = pos.lower()
    return p in {"noun", "name", "proper noun", "proper-noun", "proper_noun", "propn"}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('-d', '--declension', action='store_true')
    args = ap.parse_args()

    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except Exception:
            continue
        word = obj.get('word') or ''
        lang = obj.get('lang') or ''
        pos = obj.get('pos') or ''
        #print(f"{word} — {lang} [{pos}]")

        heads = []
        for ht in obj.get('head_templates') or []:
            if isinstance(ht, dict) and ht.get('expansion'):
                heads.append(ht['expansion'])
        if heads:
            print(f"{'; '.join(dict.fromkeys(heads))}")

        #prons = fmt_pronunciations(obj.get('sounds'))
        #for p in prons:
        #    print(f"Pronunciation: {p}")

        glosses = collect_glosses(obj.get('senses'))
        if glosses:
            for i, g in glosses:
                print(f"  {i}. {g}")

        trs = collect_translations(obj)
        if trs:
            print("Translations (sample):")
            for i, row in trs[:3]:
                prefix = f"  sense {i}:" if i is not None else "  :"
                print(prefix, "; ".join(row))

        if args.declension and pos:
            if is_nounlike(pos):
                tbl = build_noun_declension(obj.get('forms'))
                if noun_declension_has_values(tbl):
                    rows = render_noun_declension(tbl)
                    print("\nDeclension:")
                    for r in rows:
                        print(f"  {r}")
            elif pos in ('adj', 'adjective'):
                tbl = build_adj_declension(obj.get('forms'))
                if adj_declension_has_values(tbl):
                    rows = render_adj_declension(tbl)
                    print("\nDeclension:")
                    for r in rows:
                        if r:
                            print(f"  {r}")

        print()

if __name__ == '__main__':
    main()
