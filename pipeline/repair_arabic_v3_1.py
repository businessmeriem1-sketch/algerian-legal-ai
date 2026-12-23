#!/usr/bin/env python3
"""repair_arabic_v3_1: NEW derived layer (V3 files are never modified).
Fixes detached Arabic letter fragments caused by shadda/kashida extraction splits:
  rule 1 (always safe): a standalone 'ة' after an Arabic letter  -> joined ('الماد ة' -> 'المادة')
  rule 2 (data-driven): (a, b) where b has 1-2 letters, a+b exists >=3 times in the corpus and a alone is
                        rare (f(a) < 0.5 f(a+b))  -> joined ('المؤر خ' -> 'المؤرخ')
Applied per LINE so that paragraph<->page exact matching used by the chunker is preserved.
Outputs -> artifacts_final/cleaning/"""
import json, re, collections, random, hashlib, os, sys, contextlib
from pathlib import Path
R = Path(__file__).resolve().parent.parent
_args = [a for a in sys.argv[1:] if not a.startswith('--')]; FORCE = '--force' in sys.argv
OUT = Path(_args[0]) if _args else R/'artifacts_final/cleaning'      # usage: repair_arabic_v3_1.py [OUT_DIR] [--force]
OUT.mkdir(parents=True, exist_ok=True)
_TARGETS = ['pages_cleaned_v3_1.jsonl', 'documents_v3_1.jsonl', 'repair_report.json', 'repair_pairs.json', 'repair_review_sample_100.jsonl']
_existing = [t for t in _TARGETS if (OUT/t).exists()]
if _existing and not FORCE:
    sys.exit(f'REFUSING to overwrite existing outputs in {OUT}: {_existing}. Use a new OUT_DIR, or --force to replace them.')
@contextlib.contextmanager
def AW(path):
    """atomic write: a failed run never leaves a half-written output"""
    tmp = path.with_name(path.name + '.tmp'); f = open(tmp, 'w', encoding='utf-8')
    try: yield f
    except BaseException:
        f.close(); tmp.unlink(missing_ok=True); raise
    else: f.close(); os.replace(tmp, path)
_ws = lambda t: re.sub(r'\s+', '', t)
AR = '\u0621-\u064A'
TA = re.compile(rf'(?<=[{AR}]) ة(?=$|[\s\.,،:؛)\]»"\'”])')
WORD = re.compile(rf'([{AR}]+) ([{AR}]{{1,2}})(?![{AR}])')
GUARD_B = {'في','من','لا','ما','أو','إن','أن','عن','لم','لن','ذو','ذي','هو','هي','قد','له','به','كل','لك','أي','يا','إذ'}
def load(p): return [json.loads(l) for l in open(R/p, encoding='utf-8') if l.strip()]
def md5(p): return hashlib.md5(open(R/p, 'rb').read()).hexdigest()

pages = load('cleaned_text/pages_cleaned_v3.jsonl'); docs = load('processed_documents/documents_v3.jsonl')
src_md5 = {'pages_cleaned_v3': md5('cleaned_text/pages_cleaned_v3.jsonl'), 'documents_v3': md5('processed_documents/documents_v3.jsonl')}

# vocabulary from Arabic pages after rule 1
tok = collections.Counter()
for p in pages:
    if p['language'] == 'AR':
        for line in p['cleaned_text'].split('\n'): tok.update(re.findall(rf'[{AR}]+', TA.sub('ة', line)))
pairs = {}
for p in pages:
    if p['language'] != 'AR': continue
    for line in p['cleaned_text'].split('\n'):
        for a, b in WORD.findall(TA.sub('ة', line)):
            if b in GUARD_B or len(a) < 2 or (a, b) in pairs: continue
            ab = a + b
            if tok.get(ab, 0) >= 3 and tok.get(a, 0) < 0.5 * tok[ab]: pairs[(a, b)] = tok[ab]
stats = collections.Counter(); applied = collections.Counter(); examples = []
def repair_line(s, language):
    if language != 'AR' or not s: return s
    n = len(TA.findall(s)); 
    if n: stats['ta_marbuta_joins'] += n; s = TA.sub('ة', s)
    def rep(m):
        a, b = m.group(1), m.group(2)
        if (a, b) in pairs:
            applied[(a, b)] += 1; stats['fragment_joins'] += 1
            return a + b
        return m.group(0)
    return WORD.sub(rep, s)
def repair_text(t, language): return '\n'.join(repair_line(l, language) for l in t.split('\n'))

with AW(OUT/'pages_cleaned_v3_1.jsonl') as f:
    for p in pages:
        q = dict(p); before = p['cleaned_text']; q['cleaned_text'] = repair_text(before, p['language'])
        q['repair_version'] = 'v3_1'; q['repaired'] = q['cleaned_text'] != before
        assert _ws(q['cleaned_text']) == _ws(before) and re.findall(r'\d', q['cleaned_text']) == re.findall(r'\d', before), f"repair altered content on {p['pdf_id']} p{p['page']}"
        stats['pages_changed'] += q['repaired']; f.write(json.dumps(q, ensure_ascii=False) + '\n')
random.seed(42); dchanged = 0
with AW(OUT/'documents_v3_1.jsonl') as f:
    for d in docs:
        q = dict(d); q['title'] = repair_text(d['title'], d['language']); q['document_body'] = repair_text(d['document_body'], d['language'])
        assert _ws(q['title']) == _ws(d['title']) and _ws(q['document_body']) == _ws(d['document_body']), f"repair altered content in {d['document_id']}"
        q['repair_version'] = 'v3_1'; dchanged += (q['title'] != d['title'] or q['document_body'] != d['document_body']); f.write(json.dumps(q, ensure_ascii=False) + '\n')
# human-reviewable sample of replacements
sample = []
for p in pages:
    if p['language'] != 'AR': continue
    for line in p['cleaned_text'].split('\n'):
        r = repair_line(line, 'AR')
        if r != line: sample.append({'pdf_id': p['pdf_id'], 'page': p['page'], 'before': line[:160], 'after': r[:160]})
random.shuffle(sample)
stats_out = {'version': 'v3_1', 'inputs_md5': src_md5, 'pairs_learned': len(pairs), 'pairs_applied': len(applied), 'documents_changed': dchanged, **stats,
             'top_pairs_applied': [[a + ' ' + b, '->', a + b, n] for (a, b), n in applied.most_common(40)], 'rule': 'see module docstring'}
with AW(OUT/'repair_report.json') as _f: json.dump(stats_out, _f, ensure_ascii=False, indent=1)
with AW(OUT/'repair_pairs.json') as _f: json.dump([{'a': a, 'b': b, 'joined_freq': n} for (a, b), n in sorted(pairs.items(), key=lambda kv: -kv[1])], _f, ensure_ascii=False, indent=0)
with AW(OUT/'repair_review_sample_100.jsonl') as f:
    for s in sample[:100]: f.write(json.dumps(s, ensure_ascii=False) + '\n')
print(json.dumps({k: v for k, v in stats_out.items() if k != 'top_pairs_applied'}, ensure_ascii=False, indent=1)); print(stats_out['top_pairs_applied'][:15])
