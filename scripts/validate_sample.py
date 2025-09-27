#!/usr/bin/env python3
import sys, json

MAX_CHECK = 1000

def is_str_list(x):
    return isinstance(x, list) and all(isinstance(i, str) for i in x)

def is_int_pair_list(x):
    return (
        isinstance(x, list)
        and all(isinstance(p, list) and len(p) == 2 and all(isinstance(k, int) for k in p) for p in x)
    )

def check_template(t, path, errs):
    if not isinstance(t, dict):
        errs.append(f"{path}: not an object")
        return
    if 'name' in t and not isinstance(t['name'], str):
        errs.append(f"{path}.name: not string")
    if 'expansion' in t and not isinstance(t['expansion'], str):
        errs.append(f"{path}.expansion: not string")
    if 'args' in t:
        if not isinstance(t['args'], dict):
            errs.append(f"{path}.args: not object")
        else:
            for k, v in t['args'].items():
                if not isinstance(k, str):
                    errs.append(f"{path}.args key: not string")
                if not (isinstance(v, (str, int, float, bool)) or v is None):
                    errs.append(f"{path}.args['{k}']: invalid type {type(v).__name__}")

def check_wordref(w, path, errs):
    if not isinstance(w, dict):
        errs.append(f"{path}: not an object")
        return
    if 'word' not in w or not isinstance(w['word'], str):
        errs.append(f"{path}.word: required string missing/invalid")
    for f in ('extra','roman'):
        if f in w and not isinstance(w[f], str):
            errs.append(f"{path}.{f}: not string")

def check_linkage(l, path, errs):
    if not isinstance(l, dict):
        errs.append(f"{path}: not an object")
        return
    for f in ('alt','english','roman','sense','taxonomic','word'):
        if f in l and not isinstance(l[f], str):
            errs.append(f"{path}.{f}: not string")
    for f in ('tags','topics'):
        if f in l and not is_str_list(l[f]):
            errs.append(f"{path}.{f}: not string[]")

def check_translation(tr, path, errs):
    if not isinstance(tr, dict):
        errs.append(f"{path}: not an object")
        return
    for f in ('alt','code','english','lang','note','roman','sense','taxonomic','word'):
        if f in tr and not isinstance(tr[f], str):
            errs.append(f"{path}.{f}: not string")
    if 'tags' in tr and not is_str_list(tr['tags']):
        errs.append(f"{path}.tags: not string[]")

def check_example(ex, path, errs):
    if not isinstance(ex, dict):
        errs.append(f"{path}: not an object")
        return
    for f in ('text','ref','english','type','roman','note','translation'):
        if f in ex and not isinstance(ex[f], str):
            errs.append(f"{path}.{f}: not string")
    if 'bold_text_offsets' in ex and not is_int_pair_list(ex['bold_text_offsets']):
        errs.append(f"{path}.bold_text_offsets: not [int,int][]")
    if 'bold_translation_offsets' in ex and not is_int_pair_list(ex['bold_translation_offsets']):
        errs.append(f"{path}.bold_translation_offsets: not [int,int][]")

def check_sound(s, path, errs):
    if not isinstance(s, dict):
        errs.append(f"{path}: not an object")
        return
    for f in ('ipa','enpr','audio','audio-ipa','text','note'):
        if f in s and not isinstance(s[f], str):
            errs.append(f"{path}.{f}: not string")
    for f in ('ogg_url','mp3_url'):
        if f in s and not isinstance(s[f], str):
            errs.append(f"{path}.{f}: not string (uri)")
    if 'homophones' in s and not is_str_list(s['homophones']):
        errs.append(f"{path}.homophones: not string[]")
    if 'hyphenation' in s and not is_str_list(s['hyphenation']):
        errs.append(f"{path}.hyphenation: not string[]")
    if 'tags' in s and not is_str_list(s['tags']):
        errs.append(f"{path}.tags: not string[]")

def check_form(fm, path, errs):
    if not isinstance(fm, dict):
        errs.append(f"{path}: not an object")
        return
    if 'form' in fm and not isinstance(fm['form'], str):
        errs.append(f"{path}.form: not string")
    if 'tags' in fm and not is_str_list(fm['tags']):
        errs.append(f"{path}.tags: not string[]")
    for f in ('ipa','roman'):
        if f in fm and not isinstance(fm[f], str):
            errs.append(f"{path}.{f}: not string")
    if 'source' in fm and not (isinstance(fm['source'], str) or is_str_list(fm['source'])):
        errs.append(f"{path}.source: not string|string[]")

def check_sense(se, path, errs):
    if not isinstance(se, dict):
        errs.append(f"{path}: not an object")
        return
    for f in ('glosses','raw_glosses','tags','categories','topics','senseid','wikidata','wikipedia'):
        if f in se and not is_str_list(se[f]):
            errs.append(f"{path}.{f}: not string[]")
    if 'alt_of' in se:
        if not isinstance(se['alt_of'], list):
            errs.append(f"{path}.alt_of: not array")
        else:
            for i, w in enumerate(se['alt_of']):
                check_wordref(w, f"{path}.alt_of[{i}]", errs)
    if 'form_of' in se:
        if not isinstance(se['form_of'], list):
            errs.append(f"{path}.form_of: not array")
        else:
            for i, w in enumerate(se['form_of']):
                check_wordref(w, f"{path}.form_of[{i}]", errs)
    if 'translations' in se:
        if not isinstance(se['translations'], list):
            errs.append(f"{path}.translations: not array")
        else:
            for i, tr in enumerate(se['translations']):
                check_translation(tr, f"{path}.translations[{i}]", errs)
    # Linkage families
    for lf in ('synonyms','antonyms','hypernyms','holonyms','meronyms','derived','related','coordinate_terms'):
        if lf in se:
            if not isinstance(se[lf], list):
                errs.append(f"{path}.{lf}: not array")
            else:
                for i, l in enumerate(se[lf]):
                    check_linkage(l, f"{path}.{lf}[{i}]", errs)
    if 'examples' in se:
        if not isinstance(se['examples'], list):
            errs.append(f"{path}.examples: not array")
        else:
            for i, ex in enumerate(se['examples']):
                check_example(ex, f"{path}.examples[{i}]", errs)
    if 'english' in se and not isinstance(se['english'], str):
        errs.append(f"{path}.english: not string")
    if 'links' in se and isinstance(se['links'], list):
        for i, it in enumerate(se['links']):
            if isinstance(it, str):
                continue
            if not (isinstance(it, list) and len(it) == 2 and all(isinstance(s, str) for s in it)):
                errs.append(f"{path}.links[{i}]: not string or [string,string]")

def check_descendant_item(d, path, errs):
    if not isinstance(d, dict):
        errs.append(f"{path}: not an object")
        return
    # Either a line object with depth/text or a language node with lang/lang_code/word
    is_line = 'depth' in d or 'text' in d
    is_lang = 'lang' in d or 'lang_code' in d or 'descendants' in d
    if is_line:
        if 'depth' in d and not isinstance(d['depth'], int):
            errs.append(f"{path}.depth: not integer")
        if 'text' in d and not isinstance(d['text'], str):
            errs.append(f"{path}.text: not string")
        if 'templates' in d:
            if not isinstance(d['templates'], list):
                errs.append(f"{path}.templates: not array")
            else:
                for i, t in enumerate(d['templates']):
                    check_template(t, f"{path}.templates[{i}]", errs)
    if is_lang:
        for f in ('lang','lang_code','word'):
            if f in d and not isinstance(d[f], str):
                errs.append(f"{path}.{f}: not string")
        if 'raw_tags' in d and not is_str_list(d['raw_tags']):
            errs.append(f"{path}.raw_tags: not string[]")
        if 'descendants' in d:
            if not isinstance(d['descendants'], list):
                errs.append(f"{path}.descendants: not array")
            else:
                for i, ch in enumerate(d['descendants']):
                    if not isinstance(ch, dict):
                        errs.append(f"{path}.descendants[{i}]: not object")
                    else:
                        for f in ('lang','lang_code','word'):
                            if f in ch and not isinstance(ch[f], str):
                                errs.append(f"{path}.descendants[{i}].{f}: not string")
                        if 'raw_tags' in ch and not is_str_list(ch['raw_tags']):
                            errs.append(f"{path}.descendants[{i}].raw_tags: not string[]")

def check_entry(o):
    errs = []
    # required
    for f in ('word','lang','lang_code'):
        if f not in o or not isinstance(o.get(f), str):
            errs.append(f"$.{f}: required string missing/invalid")
    if 'pos' in o and not isinstance(o['pos'], str):
        errs.append("$.pos: not string")
    # arrays of strings
    for f in ('categories','topics'):
        if f in o and not is_str_list(o[f]):
            errs.append(f"$.{f}: not string[]")
    # senses
    if 'senses' in o:
        if not isinstance(o['senses'], list):
            errs.append("$.senses: not array")
        else:
            for i, se in enumerate(o['senses']):
                check_sense(se, f"$.senses[{i}]", errs)
    # forms
    if 'forms' in o:
        if not isinstance(o['forms'], list):
            errs.append("$.forms: not array")
        else:
            for i, fm in enumerate(o['forms']):
                check_form(fm, f"$.forms[{i}]", errs)
    # sounds
    if 'sounds' in o:
        if not isinstance(o['sounds'], list):
            errs.append("$.sounds: not array")
        else:
            for i, s in enumerate(o['sounds']):
                check_sound(s, f"$.sounds[{i}]", errs)
    # translations (top-level)
    if 'translations' in o:
        if not isinstance(o['translations'], list):
            errs.append("$.translations: not array")
        else:
            for i, tr in enumerate(o['translations']):
                check_translation(tr, f"$.translations[{i}]", errs)
    # etymology
    if 'etymology_text' in o and not isinstance(o['etymology_text'], str):
        errs.append("$.etymology_text: not string")
    if 'etymology_number' in o and not isinstance(o['etymology_number'], int):
        errs.append("$.etymology_number: not integer")
    if 'etymology_templates' in o:
        if not isinstance(o['etymology_templates'], list):
            errs.append("$.etymology_templates: not array")
        else:
            for i, t in enumerate(o['etymology_templates']):
                check_template(t, f"$.etymology_templates[{i}]", errs)
    # descendants
    if 'descendants' in o:
        if not isinstance(o['descendants'], list):
            errs.append("$.descendants: not array")
        else:
            for i, d in enumerate(o['descendants']):
                check_descendant_item(d, f"$.descendants[{i}]", errs)
    # linkages top-level
    for lf in ('synonyms','antonyms','hypernyms','holonyms','meronyms','derived','related','coordinate_terms'):
        if lf in o:
            if not isinstance(o[lf], list):
                errs.append(f"$.{lf}: not array")
            else:
                for i, l in enumerate(o[lf]):
                    check_linkage(l, f"$.{lf}[{i}]", errs)
    # wikidata
    if 'wikidata' in o and not (
        isinstance(o['wikidata'], str) or
        (isinstance(o['wikidata'], list) and all(isinstance(x, str) for x in o['wikidata'])) or
        o['wikidata'] is None
    ):
        errs.append("$.wikidata: not string|string[]|null")
    if 'wiktionary' in o and not isinstance(o['wiktionary'], str):
        errs.append("$.wiktionary: not string")
    # templates
    for tf in ('head_templates','inflection_templates'):
        if tf in o:
            if not isinstance(o[tf], list):
                errs.append(f"$.{tf}: not array")
            else:
                for i, t in enumerate(o[tf]):
                    check_template(t, f"$.{tf}[{i}]", errs)
    return errs

def main():
    total = 0
    ok = 0
    failed = 0
    samples = 0
    for line in sys.stdin:
        if not line.strip():
            continue
        try:
            obj = json.loads(line)
        except Exception as e:
            print(f"! JSON parse error: {e}")
            failed += 1
            continue
        total += 1
        errs = check_entry(obj)
        if errs:
            failed += 1
            word = obj.get('word')
            pos = obj.get('pos')
            print(f"- FAIL word={word!r} pos={pos!r} issues={len(errs)}")
            for e in errs[:20]:
                print(f"  * {e}")
            if len(errs) > 20:
                print(f"  * ... {len(errs)-20} more")
        else:
            ok += 1
        if total >= MAX_CHECK:
            break
    print(f"\nChecked={total} OK={ok} FAIL={failed}")

if __name__ == '__main__':
    main()

