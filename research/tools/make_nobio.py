"""Make bio-free copies of the raw literature reports.

Drops every line (markdown paragraph / table row / bullet) that touches
biology, drug discovery, toxicity or hazardous-substance topics, so that
downstream agents work on a chemistry-only corpus. Dropped lines are kept
in <key>.dropped.txt for the record. Also extracts the checker's verified
summary / gaps / competitors for each track into <key>.summary.md.
"""
import json, re, os, sys

ROOT = '/home/dev/workspace/ChemHarness/research'
RAW, OUT = ROOT + '/01_raw', ROOT + '/01_raw_nobio'
PREV = ROOT + '/00_prev_session'

STRICT = re.compile(
    r"docking|admet|toxic|protein|ligand|antibod|peptide|virus|viral|pathogen|enzym|pharma|clinical|"
    r"therapeut|kinase|bioactiv|binding affinit|biosecur|weapon|poison|lethal|hazard|harmful|jailbreak|"
    r"misuse|dual[- ]use|refus|safety|illicit|narcotic|opioid|wmdp|cbrn|medic|patient|disease|cancer|"
    r"tumou?r|genom|cell line|biolog|biomed|biochem|bio-|\bbio\b|\bdna\b|\brna\b|antibiotic|vaccin|"
    r"explosive|nerve agent|controlled substance", re.I)
DRUG = re.compile(r"drug|medchem|medicinal|lead optimi[sz]ation|hit-to-lead|\btdc\b", re.I)
# tracks whose agents were stopped / downgraded last time: filter harder
HARD = {'bench_synthesis', 'bench_design_opt', 'chem_oracles_tools'}


def keep(line, hard):
    if STRICT.search(line):
        return False
    if hard and DRUG.search(line):
        return False
    return True


def filt_text(text, hard):
    kept, dropped = [], []
    for line in text.split('\n'):
        (kept if keep(line, hard) else dropped).append(line)
    return '\n'.join(kept), dropped


def filt_sentences(text, hard):
    parts = re.split(r'(?<=[.!?])\s+|\n', text)
    return '\n'.join(p for p in parts if p.strip() and keep(p, hard))


def as_line(x):
    return x if isinstance(x, str) else json.dumps(x, ensure_ascii=False)


tracks = {}
for fn in ('workflow_batch1_result.json', 'workflow_batch2_result.json'):
    d = json.load(open(os.path.join(PREV, fn)))
    r = d['result']
    if isinstance(r, str):
        r = json.loads(r)
    for t in r['tracks']:
        tracks[t['key']] = t

stats = []
for key in sorted(tracks):
    hard = key in HARD
    src = os.path.join(RAW, key + '.md')
    text = open(src).read()
    kept, dropped = filt_text(text, hard)
    open(os.path.join(OUT, key + '.md'), 'w').write(kept)
    open(os.path.join(OUT, key + '.dropped.txt'), 'w').write('\n'.join(dropped))
    t = tracks[key]
    v = t.get('verified') or {}
    lines = ['# ' + t['title'], '', '> Checker-verified summary of this track (bio/drug/hazard lines removed). Confidence: %s. '
             'Items: %s (corrected %s, removed %s, added %s).' % (v.get('confidence'), v.get('n_items_final'), v.get('n_corrected'), v.get('n_removed'), v.get('n_added')), '',
             '## Summary', '', filt_sentences(v.get('summary') or '', hard), '', '## Gaps', '']
    ng = nc = nk = 0
    for g in v.get('gaps') or []:
        s = as_line(g)
        if keep(s, hard):
            lines.append('- ' + s); ng += 1
    lines += ['', '## Direct competitors', '']
    for g in v.get('direct_competitors') or []:
        s = as_line(g)
        if keep(s, hard):
            lines.append('- ' + s); nc += 1
    lines += ['', '## Corrections made by the checker', '']
    for g in v.get('corrections') or []:
        s = as_line(g)
        if keep(s, hard):
            lines.append('- ' + s)
    lines += ['', '## Key items', '']
    for g in v.get('key_items') or []:
        s = as_line(g)
        if keep(s, hard):
            lines.append('- ' + s); nk += 1
    oq = (t.get('first_pass') or {}).get('open_questions') or []
    lines += ['', '## Open questions from the first pass', '']
    for g in oq:
        s = as_line(g)
        if keep(s, hard):
            lines.append('- ' + s)
    open(os.path.join(OUT, key + '.summary.md'), 'w').write('\n'.join(lines))
    n = text.count('\n') + 1
    stats.append((key, 'HARD' if hard else '', n, len(dropped), len(kept), ng, nc, nk))

print('%-28s %-5s %6s %7s %8s %5s %5s %5s' % ('track', 'mode', 'lines', 'dropped', 'kept_ch', 'gaps', 'comp', 'items'))
for s in stats:
    print('%-28s %-5s %6d %7d %8d %5d %5d %5d' % s)
