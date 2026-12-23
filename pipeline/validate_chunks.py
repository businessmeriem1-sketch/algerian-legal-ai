#!/usr/bin/env python3
"""validate_chunks: independent automatic diagnostics for a chunk file. NOT a substitute for manual review."""
import json, re, sys, collections, statistics, random, hashlib
from pathlib import Path
R = Path(__file__).resolve().parent.parent
CH = Path(sys.argv[1]) if len(sys.argv) > 1 else R/'artifacts_final/chunking/legal_chunks_final_v1.jsonl'
DOCS = R/'artifacts_final/cleaning/documents_v3_1.jsonl'; PAGES = R/'artifacts_final/cleaning/pages_cleaned_v3_1.jsonl'
L = lambda p: [json.loads(l) for l in open(p, encoding='utf-8') if l.strip()]
ch, docs, pages = L(CH), L(DOCS), L(PAGES)
dm = {d['document_id']: d for d in docs}; pm = {(p['pdf_id'], p['page']): p for p in pages}
REQ = ['chunk_id','document_id','pdf_id','language','document_type','document_title','document_number','validation_status','unit_type','article_number','part_number','part_total','chunk_text','source_pages','start_page','end_page','source_page_type','table_link_status']
res, fails = {}, []
def check(name, ok, detail=''):
    res[name] = {'pass': bool(ok), 'detail': detail}
    if not ok: fails.append(name)
check('required_fields_present', all(k in c for c in ch for k in REQ), 'every chunk has all 18 required keys (values may be null where not applicable)')
check('unique_chunk_ids', len({c['chunk_id'] for c in ch}) == len(ch))
check('no_orphan_documents', all(c['document_id'] in dm for c in ch))
check('every_document_has_chunk', {c['document_id'] for c in ch} == set(dm), f"{len({c['document_id'] for c in ch})}/{len(dm)}")
check('max_chars<=1800', max(c['char_count'] for c in ch) <= 1800, f"max={max(c['char_count'] for c in ch)}")
check('language_matches_document', all(dm[c['document_id']]['language'] == c['language'] for c in ch))
check('all_chunks_page_verified', all(c['page_verified'] for c in ch))
check('pages_within_document_range', all(dm[c['document_id']]['start_page'] <= p <= dm[c['document_id']]['end_page'] for c in ch for p in c['source_pages']))
# table separation
tb = [c for c in ch if c['unit_type'] == 'TABLE']; nt = [c for c in ch if c['unit_type'] != 'TABLE']
ptype = lambda c, p: pm[(c['pdf_id'], p)]['page_type']
check('TABLE_chunks_only_on_TABLE_pages', all(ptype(c, p) == 'TABLE' for c in tb for p in c['source_pages']), f'{len(tb)} table chunks')
check('non_table_chunks_never_on_TABLE_pages', all(ptype(c, p) != 'TABLE' for c in nt for p in c['source_pages']), f'{len(nt)} non-table chunks')
check('no_chunk_mixes_table_and_text', not any('TABLE' in c['source_page_types'] and len(c['source_page_types']) > 1 for c in ch))
check('table_link_status_values_valid', all(c['table_link_status'] in {'not_applicable','linked_title_match','linked_article_reference','linked_continuation','review_required'} for c in ch))
check('non_table_chunks_not_applicable_link', all(c['table_link_status'] == 'not_applicable' for c in nt))
# text completeness: concatenated chunk text == document body (whitespace-insensitive), per document
ws = lambda t: re.sub(r'\s+', '', t)
by = collections.defaultdict(list)
for c in ch: by[c['document_id']].append(c)
inc = [d for d, v in by.items() if ws(''.join(x['chunk_text'] for x in v)) != ws(dm[d]['document_body'])]
check('text_completeness_all_documents', not inc, f'{len(inc)} documents differ: {inc[:5]}')
# overlap/duplication: no chunk text duplicated inside a doc
dup = sum(1 for v in by.values() for t, n in collections.Counter((x['unit_type'], x['article_number'], tuple(x['source_pages']), x['part_number'], x['chunk_text']) for x in v).items() if n > 1)
check('no_duplicate_chunks_in_document', dup == 0, str(dup))
# part consistency
bad = [c['chunk_id'] for c in ch if not (1 <= c['part_number'] <= c['part_total'])]
check('part_numbers_valid', not bad, str(bad[:3]))
# diagnostics (not pass/fail)
AR = '\u0621-\u064A'
diag = {}
diag['detached_ta_in_AR_chunks'] = sum(len(re.findall(rf'[{AR}] ة(?![{AR}])', c['chunk_text'])) for c in ch if c['language'] == 'AR')
diag['AR_chunks_containing_"الماد ة"'] = sum('الماد ة' in c['chunk_text'] for c in ch)
diag['tiny_chunks_lt60'] = sum(c['char_count'] < 60 for c in ch)
diag['article_chunks_without_heading_at_start_part1'] = sum(1 for c in ch if c['unit_type'] == 'ARTICLE' and c['part_number'] == 1 and not re.match(r'^\s*(الماد\s*ة|Article|Art\.)', c['chunk_text']))
diag['chunk_starts_with_lowercase_continuation_FR_part>1'] = sum(1 for c in ch if c['language'] == 'FR' and c['part_number'] > 1 and re.match(r'^[a-zàâçéèêëîïôûùüÿ]', c['chunk_text']))
diag['unit_types'] = dict(collections.Counter(c['unit_type'] for c in ch))
diag['split_units(part_total>1)_chunks'] = sum(c['part_total'] > 1 for c in ch)
# article number sequence gaps per document (diagnostic of missed headings)
gaps = 0; docs_with_gap = []
for d, v in by.items():
    nums = []
    for c in v:
        if c['unit_type'] == 'ARTICLE' and c['part_number'] == 1 and c['article_number'] and c['article_number'].isdigit(): nums.append(int(c['article_number']))
    if len(nums) >= 3 and any(b - a not in (0, 1) for a, b in zip(nums, nums[1:])): docs_with_gap.append(d)
diag['documents_with_article_number_jumps(possible missed headings)'] = len(docs_with_gap)
diag['jump_examples'] = docs_with_gap[:5]
FIRST = {'الأولى', 'الاولى', '1', '١', '1er', 'premier'}
restart = [d for d, v in by.items() if sum(1 for c in v if c['unit_type'] == 'ARTICLE' and c['part_number'] == 1 and c['article_number'] in FIRST) >= 2]
diag['documents_with_article_1_restart(likely merged decrees, under-segmentation)'] = len(restart)
diag['restart_examples'] = restart[:8]
# D002 case
d2 = [c for c in ch if c['document_id'] == 'arabe_2025_JORADP_02_D002']
diag['D002'] = [{'id': c['chunk_id'][-7:], 'unit': c['unit_type'], 'art': c['article_number'], 'pages': c['source_pages'], 'page_type': c['source_page_type'], 'link': c['table_link_status'], 'len': c['char_count'], 'head': c['chunk_text'][:50]} for c in d2]
# known table candidates from the project notes
cand = [('arabe/2025/JORADP_01', 5), ('arabe/2025/JORADP_02', 14), ('arabe/2025/JORADP_02', 16), ('arabe/2025/JORADP_02', 18), ('arabe/2025/JORADP_02', 8)]
diag['known_table_candidates'] = {f'{p}:{n}': [(c['document_id'][-10:], c['unit_type'], c['table_link_status']) for c in ch if c['pdf_id'] == p and n in c['source_pages']][:3] for p, n in cand}
out = {'file': str(CH), 'chunks_md5': hashlib.md5(open(CH, 'rb').read()).hexdigest(), 'chunks': len(ch), 'checks': res, 'failed_checks': fails, 'diagnostics': diag, 'status': 'AUTOMATIC DIAGNOSTICS ONLY — no manual review'}
json.dump(out, open(CH.parent/'chunk_validation_final_v1.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps({'failed_checks': fails, **{k: v['pass'] for k, v in res.items()}}, ensure_ascii=False, indent=1))
print(json.dumps(diag, ensure_ascii=False, indent=1)[:4200])
