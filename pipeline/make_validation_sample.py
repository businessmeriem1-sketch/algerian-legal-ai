#!/usr/bin/env python3
"""Create the reproducible manual-review sample (seed 42): 100 pages + 100 documents, stratified.
Human columns are left EMPTY on purpose. Nothing here is ground truth until a person fills them."""
import json, csv, random, collections
from pathlib import Path
R = Path('/Users/sa/projects/algerian_legal_ai'); OUT = R/'artifacts_final/evaluation/validation_sample'
SEED = 42
L = lambda p: [json.loads(l) for l in open(p, encoding='utf-8') if l.strip()]
pages = L(R/'artifacts_final/cleaning/pages_cleaned_v3_1.jsonl'); docs = L(R/'artifacts_final/cleaning/documents_v3_1.jsonl')
chunks = L(R/'artifacts_final/chunking/legal_chunks_final_v1.jsonl')

def stratified(items, key, n, rng):
    groups = collections.defaultdict(list)
    for it in items: groups[key(it)].append(it)
    keys = sorted(groups); total = len(items)
    alloc = {k: max(1, round(n * len(groups[k]) / total)) for k in keys}
    while sum(alloc.values()) > n:            # trim the largest strata first
        k = max(alloc, key=lambda x: alloc[x]); alloc[k] -= 1
    while sum(alloc.values()) < n:
        k = max(keys, key=lambda x: len(groups[x]) - alloc[x]); alloc[k] += 1
    out = []
    for k in keys:
        g = sorted(groups[k], key=lambda x: json.dumps(x, sort_keys=True, ensure_ascii=False)[:200]); rng.shuffle(g)
        out += g[:min(alloc[k], len(g))]
    return out[:n]

rng = random.Random(SEED)
ps = stratified(pages, lambda p: (p['language'], p['page_type']), 100, rng)
with open(OUT/'pages_review_100.csv', 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.writer(f); w.writerow(['sample_id', 'pdf_id', 'page', 'language', 'auto_page_type', 'auto_rag_status', 'text_head_600', 'HUMAN_page_type', 'HUMAN_notes'])
    for i, p in enumerate(sorted(ps, key=lambda x: (x['pdf_id'], x['page'])), 1):
        w.writerow([f'P{i:03d}', p['pdf_id'], p['page'], p['language'], p['page_type'], p['rag_status'], p['cleaned_text'][:600].replace('\n', ' ⏎ '), '', ''])
rng = random.Random(SEED + 1)
ds = stratified(docs, lambda d: (d['language'], d['document_type']), 100, rng)
by = collections.defaultdict(list)
for c in chunks: by[c['document_id']].append(c)
with open(OUT/'documents_review_100.csv', 'w', encoding='utf-8-sig', newline='') as f:
    w = csv.writer(f)
    w.writerow(['sample_id', 'document_id', 'pdf_id', 'language', 'auto_type', 'auto_number', 'auto_title_300', 'start_page', 'end_page', 'n_chunks', 'units(A=article,T=table,P=preamble,B=body)',
                'body_head_300', 'body_tail_200',
                'HUMAN_boundary_correct(Y/N)', 'HUMAN_number_correct(Y/N/NA)', 'HUMAN_type_correct(Y/N)', 'HUMAN_title_correct(Y/N)',
                'HUMAN_article_boundaries_ok(Y/N/NA)', 'HUMAN_source_pages_ok(Y/N)', 'HUMAN_table_separation_ok(Y/N/NA)', 'HUMAN_text_complete(Y/N)', 'HUMAN_broken_words_count', 'HUMAN_notes'])
    for i, d in enumerate(sorted(ds, key=lambda x: x['document_id']), 1):
        u = ''.join({'ARTICLE': 'A', 'TABLE': 'T', 'PREAMBLE': 'P', 'BODY': 'B'}[c['unit_type']] for c in by[d['document_id']] if c['part_number'] == 1)
        w.writerow([f'D{i:03d}', d['document_id'], d['pdf_id'], d['language'], d['document_type'], d['number'], d['title'][:300], d['start_page'], d['end_page'], len(by[d['document_id']]), u,
                    d['document_body'][:300].replace('\n', ' ⏎ '), d['document_body'][-200:].replace('\n', ' ⏎ '), '', '', '', '', '', '', '', '', '', ''])
json.dump({'seed': SEED, 'pages': len(ps), 'documents': len(ds),
           'page_strata': {f'{k[0]}|{k[1]}': v for k, v in sorted(collections.Counter((p['language'], p['page_type']) for p in ps).items())},
           'doc_strata': {f'{k[0]}|{k[1]}': v for k, v in sorted(collections.Counter((d['language'], d['document_type']) for d in ds).items())},
           'distinct_pdfs_pages': len({p['pdf_id'] for p in ps}), 'distinct_pdfs_docs': len({d['pdf_id'] for d in ds}),
           'status': 'NOT MANUALLY REVIEWED: HUMAN_* columns are empty'}, open(OUT/'sample_manifest.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(open(OUT/'sample_manifest.json', encoding='utf-8').read())
