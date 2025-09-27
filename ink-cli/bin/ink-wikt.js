#!/usr/bin/env node
import React, {useEffect, useState} from 'react';
import {render, Box, Text, useInput, useApp} from 'ink';
import {spawn} from 'node:child_process';
import {createInterface} from 'node:readline';
import path from 'node:path';
import fs from 'node:fs';

const ROOT = path.resolve(path.join(process.cwd()));
const WF = path.join(ROOT, 'wf.py');
// No external formatter; we'll format JSON directly in this CLI

function runCommand(cmd, args, opts={}) {
  return new Promise((resolve, reject) => {
    const child = spawn(cmd, args, {cwd: ROOT, ...opts});
    let stdout = '';
    let stderr = '';
    child.stdout.on('data', d => { stdout += d.toString(); });
    child.stderr.on('data', d => { stderr += d.toString(); });
    child.on('error', reject);
    child.on('close', code => {
      if (code === 0) resolve({stdout, stderr});
      else reject(new Error(`Command failed: ${cmd} ${args.join(' ')}\n${stderr}`));
    });
  });
}

function streamJSONL(prefix, limit) {
  const args = [WF, prefix, '-n', String(limit)];
  const child = spawn('python3', args, {cwd: ROOT});
  const rl = createInterface({input: child.stdout});
  const out = [];
  return {rl, child, out};
}

function useLiveSearch(query, limit) {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(false);
  useEffect(() => {
    if (!query) {
      setItems([]);
      return;
    }
    setLoading(true);
    const {rl, child} = streamJSONL(query, limit);
    const rows = [];
    rl.on('line', line => {
      try {
        const obj = JSON.parse(line);
        rows.push(obj);
      } catch {}
    });
    const done = () => {
      setItems(rows);
      setLoading(false);
    };
    child.on('close', done);
    child.on('error', done);
    return () => {
      try { child.kill(); } catch {}
    };
  }, [query, limit]);
  return {items, loading};
}

function uniqPreserve(arr) {
  const seen = new Set();
  const out = [];
  for (const v of arr) { if (!seen.has(v)) { seen.add(v); out.push(v); } }
  return out;
}

// --- Formatting helpers (port of wikformat.py) ---
const CASES = [
  'nominative','genitive','dative','accusative','ablative','vocative'
];
const GENDERS = ['masculine','feminine','neuter'];

function fmtPronunciations(sounds) {
  const out = [];
  if (!Array.isArray(sounds)) return out;
  for (const s of sounds) {
    if (!s || typeof s !== 'object') continue;
    const ipa = s.ipa;
    if (!ipa) continue;
    let label = null;
    if (Array.isArray(s.tags) && s.tags.length) label = s.tags.join(',');
    else if (s.note) label = s.note;
    out.push(label ? `Pronunciation: IPA ${label}: ${ipa}` : `Pronunciation: IPA: ${ipa}`);
  }
  return out;
}

function collectGlosses(senses) {
  const gls = [];
  if (!Array.isArray(senses)) return gls;
  let n = 1;
  for (const se of senses) {
    if (!se || typeof se !== 'object') continue;
    const g = Array.isArray(se.glosses) && se.glosses[0];
    if (g) gls.push([n, g]);
    n++;
  }
  return gls;
}

function collectTranslations(obj) {
  const out = [];
  const senses = Array.isArray(obj?.senses) ? obj.senses : [];
  for (let i=0;i<senses.length;i++) {
    const se = senses[i];
    const trs = Array.isArray(se?.translations) ? se.translations : [];
    const row = [];
    for (const t of trs.slice(0,8)) {
      if (!t || typeof t !== 'object') continue;
      const code = t.code || t.lang || '?';
      const w = t.word || t.alt;
      if (!w) continue;
      const eng = t.english;
      row.push(eng ? `${code}:${w} (${eng})` : `${code}:${w}`);
    }
    if (row.length) out.push([i+1, row]);
  }
  if (!out.length && Array.isArray(obj?.translations)) {
    const row = [];
    for (const t of obj.translations.slice(0,12)) {
      if (!t || typeof t !== 'object') continue;
      const code = t.code || t.lang || '?';
      const w = t.word || t.alt;
      if (!w) continue;
      const eng = t.english;
      row.push(eng ? `${code}:${w} (${eng})` : `${code}:${w}`);
    }
    if (row.length) out.push([null, row]);
  }
  return out;
}

function buildNounDeclension(forms) {
  const table = {singular: {}, plural: {}};
  for (const c of CASES) { table.singular[c] = []; table.plural[c] = []; }
  if (!Array.isArray(forms)) return table;
  for (const f of forms) {
    if (!f || typeof f !== 'object') continue;
    const form = f.form;
    const tags = Array.isArray(f.tags) ? f.tags.map(t=>String(t).toLowerCase()) : [];
    if (!form || !tags.length) continue;
    const num = tags.includes('singular') ? 'singular' : (tags.includes('plural') ? 'plural' : null);
    const kase = CASES.find(c => tags.includes(c));
    if (num && kase) table[num][kase].push(form);
  }
  return table;
}

function nounDeclensionHasValues(table) {
  for (const num of ['singular','plural']) {
    for (const c of CASES) { if (table?.[num]?.[c]?.length) return true; }
  }
  return false;
}

function renderNounDeclension(table) {
  const header = ['Case','Singular','Plural'];
  const widthCase = Math.max(...[header[0], ...CASES].map(s=>s.length));
  const fmtCell = vals => (vals && vals.length) ? Array.from(new Set(vals)).join(', ') : '—';
  const lines = [];
  lines.push(`${header[0].padEnd(widthCase)}  ${header[1].padEnd(20)}  ${header[2].padEnd(20)}`);
  lines.push('-'.repeat(widthCase + 2 + 20 + 2 + 20));
  for (const c of CASES) {
    const sg = fmtCell(table.singular[c]);
    const pl = fmtCell(table.plural[c]);
    lines.push(`${c.charAt(0).toUpperCase()+c.slice(1).padEnd(widthCase)}  ${sg.padEnd(20)}  ${pl.padEnd(20)}`);
  }
  return lines;
}

function buildAdjDeclension(forms) {
  const table = {singular: {}, plural: {}};
  for (const g of GENDERS) { table.singular[g] = {}; table.plural[g] = {}; for (const c of CASES) { table.singular[g][c]=[]; table.plural[g][c]=[]; } }
  if (!Array.isArray(forms)) return table;
  for (const f of forms) {
    if (!f || typeof f !== 'object') continue;
    const form = f.form;
    const tags = Array.isArray(f.tags) ? f.tags.map(t=>String(t).toLowerCase()) : [];
    if (!form || !tags.length) continue;
    const num = tags.includes('singular') ? 'singular' : (tags.includes('plural') ? 'plural' : null);
    const gen = GENDERS.find(g => tags.includes(g));
    const kase = CASES.find(c => tags.includes(c));
    if (num && gen && kase) table[num][gen][kase].push(form);
  }
  return table;
}

function adjDeclensionHasValues(table) {
  for (const num of ['singular','plural']) {
    for (const g of GENDERS) {
      for (const c of CASES) { if (table?.[num]?.[g]?.[c]?.length) return true; }
    }
  }
  return false;
}

function renderAdjDeclension(table) {
  const lines = [];
  const widthCase = Math.max('Case'.length, ...CASES.map(c=>c.length));
  const fmtCell = vals => (vals && vals.length) ? Array.from(new Set(vals)).join(', ') : '—';
  const header = ['Case','Masc.','Fem.','Neut.'];
  // Singular
  lines.push('Singular:');
  lines.push(`${header[0].padEnd(widthCase)}  ${header[1].padEnd(16)}  ${header[2].padEnd(16)}  ${header[3].padEnd(16)}`);
  lines.push('-'.repeat(widthCase + 2 + 16 + 2 + 16 + 2 + 16));
  for (const c of CASES) {
    const row = [
      fmtCell(table.singular.masculine[c]),
      fmtCell(table.singular.feminine[c]),
      fmtCell(table.singular.neuter[c])
    ];
    lines.push(`${c.charAt(0).toUpperCase()+c.slice(1).padEnd(widthCase)}  ${row[0].padEnd(16)}  ${row[1].padEnd(16)}  ${row[2].padEnd(16)}`);
  }
  lines.push('');
  // Plural
  lines.push('Plural:');
  lines.push(`${header[0].padEnd(widthCase)}  ${header[1].padEnd(16)}  ${header[2].padEnd(16)}  ${header[3].padEnd(16)}`);
  lines.push('-'.repeat(widthCase + 2 + 16 + 2 + 16 + 2 + 16));
  for (const c of CASES) {
    const row = [
      fmtCell(table.plural.masculine[c]),
      fmtCell(table.plural.feminine[c]),
      fmtCell(table.plural.neuter[c])
    ];
    lines.push(`${c.charAt(0).toUpperCase()+c.slice(1).padEnd(widthCase)}  ${row[0].padEnd(16)}  ${row[1].padEnd(16)}  ${row[2].padEnd(16)}`);
  }
  return lines;
}

function isNounLike(pos) {
  if (!pos) return false;
  const p = String(pos).toLowerCase();
  return p === 'noun' || p === 'name' || p === 'proper noun' || p === 'proper-noun' || p === 'proper_noun' || p === 'propn';
}

function formatEntry(obj, withDeclension=true) {
  const lines = [];
  const heads = Array.isArray(obj?.head_templates) ? obj.head_templates
    .map(ht => (ht && ht.expansion) ? String(ht.expansion) : '')
    .filter(Boolean) : [];
  const headsUniq = uniqPreserve(heads);
  if (headsUniq.length) lines.push(headsUniq.join('; '));
  else lines.push(`${obj?.word || ''} — ${obj?.lang || ''}${obj?.pos? ` [${obj.pos}]`: ''}`);

  for (const p of fmtPronunciations(obj?.sounds)) lines.push(p);

  const defs = collectGlosses(obj?.senses);
  if (defs.length) {
    lines.push('Definitions:');
    for (const [i, g] of defs) lines.push(`  ${i}. ${g}`);
  }

  const trs = collectTranslations(obj);
  if (trs.length) {
    lines.push('Translations (sample):');
    for (const [i, row] of trs.slice(0,3)) {
      const prefix = (i != null) ? `  sense ${i}:` : '  :';
      lines.push(`${prefix} ${row.join('; ')}`);
    }
  }

  if (withDeclension && obj?.pos) {
    if (isNounLike(obj.pos)) {
      const tbl = buildNounDeclension(obj?.forms);
      if (nounDeclensionHasValues(tbl)) {
        lines.push('', 'Declension:');
        for (const r of renderNounDeclension(tbl)) lines.push(`  ${r}`);
      }
    } else if (String(obj.pos).toLowerCase() === 'adj' || String(obj.pos).toLowerCase() === 'adjective') {
      const tbl = buildAdjDeclension(obj?.forms);
      if (adjDeclensionHasValues(tbl)) {
        lines.push('', 'Declension:');
        for (const r of renderAdjDeclension(tbl)) if (r) lines.push(`  ${r}`);
      }
    }
  }
  lines.push('');
  return lines.join('\n');
}

function collectLinkGroups(obj) {
  const groups = [];
  const senses = Array.isArray(obj?.senses) ? obj.senses : [];
  const top = obj || {};
  const pickWordExtra = (x) => {
    if (!x || typeof x !== 'object') return null;
    const w = x.word || x.alt;
    if (!w) return null;
    const extra = x.extra || x.english || x.sense || null;
    return {word: String(w), text: extra ? `${w} (${extra})` : `${w}`};
  };
  const gatherFromSenses = (key) => {
    const acc = [];
    for (const se of senses) {
      const lst = Array.isArray(se?.[key]) ? se[key] : [];
      for (const x of lst) {
        const s = pickWordExtra(x);
        if (s) acc.push(s);
      }
    }
    // Dedup by text while preserving order
    const uniq = [];
    const seen = new Set();
    for (const it of acc) { if (!seen.has(it.text)) { seen.add(it.text); uniq.push(it); } }
    return uniq;
  };
  const gatherTop = (key) => {
    const lst = Array.isArray(top?.[key]) ? top[key] : [];
    const acc = [];
    for (const x of lst) { const s = pickWordExtra(x); if (s) acc.push(s); }
    const uniq = [];
    const seen = new Set();
    for (const it of acc) { if (!seen.has(it.text)) { seen.add(it.text); uniq.push(it); } }
    return uniq;
  };

  const formOf = gatherFromSenses('form_of');
  const altOf = gatherFromSenses('alt_of');
  if (formOf.length) groups.push({label: 'Form of', items: formOf.slice(0, 50)});
  if (altOf.length) groups.push({label: 'Alt of', items: altOf.slice(0, 50)});

  const linkTypes = [
    ['synonyms','Synonyms'],
    ['antonyms','Antonyms'],
    ['hypernyms','Hypernyms'],
    ['holonyms','Holonyms'],
    ['meronyms','Meronyms'],
    ['derived','Derived'],
    ['related','Related'],
    ['coordinate_terms','Coordinate terms']
  ];
  for (const [key, label] of linkTypes) {
    const viaSense = gatherFromSenses(key);
    const viaTop = gatherTop(key);
    // merge and dedup by text
    const merged = [...viaSense, ...viaTop];
    const uniq = [];
    const seen = new Set();
    for (const it of merged) { if (!seen.has(it.text)) { seen.add(it.text); uniq.push(it); } }
    if (uniq.length) groups.push({label, items: uniq.slice(0, 50)});
  }
  return groups;
}

function useEntryDetails(word) {
  const [text, setText] = useState('');
  const [links, setLinks] = useState([]); // flat list of {word, text, group}
  const [loading, setLoading] = useState(false);
  useEffect(() => {
    if (!word) { setText(''); setLinks([]); return; }
    setLoading(true);
    let killed = false;
    // First, fetch raw JSON for links
    const jChild = spawn('python3', [WF, word, '--exact', '-i', '-n', '1'], {cwd: ROOT});
    let obj = null;
    let jsonBuf = '';
    jChild.stdout.on('data', d => { jsonBuf += d.toString(); });
    const onJsonDone = () => {
      try {
        const line = jsonBuf.split('\n').find(Boolean);
        if (line) obj = JSON.parse(line);
        if (!killed) {
          const groups = obj ? collectLinkGroups(obj) : [];
          const flat = [];
          for (const g of groups) { for (const it of g.items) flat.push({word: it.word, text: it.text, group: g.label}); }
          setLinks(flat);
          setText(formatEntry(obj, true));
          setLoading(false);
        }
      } catch {}
    };
    jChild.on('close', onJsonDone);
    jChild.on('error', onJsonDone);
    return () => { killed = true; try { jChild.kill(); } catch {}; };
  }, [word]);
  return {text, links, loading};
}

const Help = () => React.createElement(Text, {dimColor: true},
  'Type to search • Up/Down to navigate • Enter to open • Esc to clear • Ctrl+C to exit'
);

function App() {
  const [query, setQuery] = useState('');
  const [cursor, setCursor] = useState(0);
  const [openWord, setOpenWord] = useState(null);
  const {items, loading} = useLiveSearch(query, 20);
  const sel = items[cursor] || null;
  const opened = openWord ? openWord : null;
  const {text: details, links: linkItems, loading: loadingDetails} = useEntryDetails(opened);
  const [linkCursor, setLinkCursor] = useState(0);
  useEffect(() => { setLinkCursor(0); }, [opened]);
  const {exit} = useApp();

  useInput((input, key) => {
    if (key.ctrl && input === 'c') { exit(); return; }
    if (key.escape) {
      if (openWord) {
        // Close details view but keep current query/results and selection
        setOpenWord(null);
      } else {
        setQuery('');
        setCursor(0);
      }
      return;
    }
    if (key.return) {
      if (opened) {
        if (linkItems && linkItems.length > 0) {
          const target = linkItems[Math.max(0, Math.min(linkCursor, linkItems.length-1))];
          if (target && target.word) {
            setQuery(target.word);
            setOpenWord(target.word);
          }
        }
      } else {
        if (sel) setOpenWord(sel.word);
      }
      return;
    }
    if (opened) {
      if (key.upArrow || key.leftArrow) { setLinkCursor(c => Math.max(0, c - 1)); return; }
      if (key.downArrow || key.rightArrow) { setLinkCursor(c => Math.min(Math.max(0, (linkItems?.length||1) - 1), c + 1)); return; }
    } else {
      if (key.upArrow) { setCursor(c => Math.max(0, c - 1)); return; }
      if (key.downArrow) { setCursor(c => Math.min(Math.max(0, items.length - 1), c + 1)); return; }
    }
    if (key.backspace || key.delete) {
      setQuery(q => q.slice(0, -1)); setCursor(0); setOpenWord(null); return;
    }
    if (input) {
      setQuery(q => q + input); setCursor(0); setOpenWord(null);
    }
  });

  const listChildren = [];
  if (opened) {
    listChildren.push(
      React.createElement(Text, {key: 'details'}, loadingDetails ? 'Loading…' : (details || 'No details.'))
    );
    if (!loadingDetails && linkItems && linkItems.length) {
      listChildren.push(React.createElement(Text, {key: 'linksHeader'}, '\nLinks:'));
      for (let i=0;i<linkItems.length;i++) {
        const it = linkItems[i];
        const color = (i===linkCursor)? 'green':'white';
        const label = `[${it.group}] ${it.text}`;
        listChildren.push(React.createElement(Text, {key: `link-${i}-${it.text}`, color}, `${i===linkCursor?'› ':'  '}${label}`));
      }
    }
  } else {
    listChildren.push(
      React.createElement(Text, {key: 'count'}, `Results (${loading ? 'searching…' : items.length}):`)
    );
    for (let i=0;i<items.length;i++) {
      const it = items[i];
      const color = (i===cursor)? 'green' : 'white';
      const heads = Array.isArray(it.head_templates) ? it.head_templates
        .map(ht => (ht && ht.expansion) ? String(ht.expansion) : '')
        .filter(Boolean) : [];
      // Deduplicate while preserving order
      const seen = new Set();
      const headsUniq = heads.filter(h => (seen.has(h) ? false : (seen.add(h), true)));
      const headStr = headsUniq.join('; ');
      const base = `${i===cursor? '› ' : '  '}${it.word}${it.pos ? ` (${it.pos})` : ''}`;
      const label = headStr ? `${base} - ${headStr}` : base;
      listChildren.push(React.createElement(Text, {key: `${it.word}-${i}-${headsUniq.length}`, color}, label));
    }
    if (!items.length && query && !loading) {
      listChildren.push(React.createElement(Text, {key: 'nomatch', dimColor: true}, 'No matches'));
    }
  }

  return React.createElement(
    Box,
    {flexDirection: 'column', height: process.stdout.rows || 24},
    // Help text on the first line, outside input box
    React.createElement(Help, {key: 'help-top'}),
    // Input box at the top
    React.createElement(
      Box,
      {borderStyle: 'round', borderColor: 'gray', paddingX: 1},
      React.createElement(Text, null, '❯ ', query),
      // Solid caret aligned to next cell using background color on a space
      React.createElement(Text, {backgroundColor: 'green'}, ' ')
    ),
    // Content below
    React.createElement(
      Box,
      {paddingX: 1, paddingY: 1, flexDirection: 'column', borderStyle: 'round', borderColor: 'cyan'},
      ...listChildren
    )
  );
}

// Sanity checks for required scripts
if (!fs.existsSync(WF)) {
  console.error(`wf.py not found at ${WF}`);
  process.exit(2);
}

render(React.createElement(App));
