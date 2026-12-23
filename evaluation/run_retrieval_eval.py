#!/usr/bin/env python3
"""Retrieval evaluation on eval_set_v1 (silver). Modes: bm25 / dense / hybrid. Writes retrieval_eval_v1.{json,md}."""
import json, re, sys, time, collections, statistics, unicodedata
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R))
import config
from retrieval.engine import Engine
L = lambda p: [json.loads(l) for l in open(p, encoding='utf-8') if l.strip()]
ES = json.load(open(R/'artifacts_final/evaluation/eval_set_v1.json', encoding='utf-8'))['questions']
pages = {(p['pdf_id'], p['page']): p['cleaned_text'] for p in L(config.ROOT/'artifacts_final/cleaning/pages_cleaned_v3_1.jsonl')}
norm = lambda t: re.sub(r'\s+', '', unicodedata.normalize('NFKC', t))
def citation_valid(hit, eng):
    c = eng.chunks[eng.by_id[hit['chunk_id']]]; cit = hit['citation']; ok = True; why = []
    if not c['source_pages']: return False, ['no pages']
    probe = norm(c['chunk_text'])[:40]
    if not any(probe in norm(pages.get((c['pdf_id'], p), '')) for p in c['source_pages']): ok = False; why.append('text not found on cited pages')
    if c.get('document_number') and c['document_number'] not in c['document_title']: ok = False; why.append('number not in title')
    if c['unit_type'] == 'ARTICLE' and c['part_number'] == 1 and not re.match(rf"^\s*(?:الماد\s*ة|Article|Art\.)\s*{re.escape(str(c['article_number']))}", c['chunk_text']): ok = False; why.append('article heading mismatch')
    if cit['pages'] != c['source_pages'] or cit['document_id'] != c['document_id']: ok = False; why.append('citation fields differ from chunk')
    return ok, why
def metrics(ranked, rel, K=(1, 3, 5)):
    out = {}; rel = set(rel)
    for k in K:
        top = ranked[:k]; hit = [d for d in top if d in rel]
        out[f'hit@{k}'] = 1.0 if hit else 0.0; out[f'precision@{k}'] = len(hit) / max(1, len(top)); out[f'recall@{k}'] = len(set(hit)) / max(1, min(len(rel), k))
    rr = next((1 / (i + 1) for i, d in enumerate(ranked) if d in rel), 0.0); out['mrr'] = rr; return out
def main():
    eng = Engine.load(); res = {'index': eng.manifest, 'modes': {}}; rows = []
    for mode in ('bm25', 'dense', 'hybrid'):
        per = []
        for q in ES:
            # lookups by document number / article are answered by an exact metadata match (retrieval mode is irrelevant): evaluate them once, as 'metadata_lookup'
            if q['category'] in ('document_number_lookup', 'article_lookup') and mode != 'hybrid': continue
            t0 = time.time(); r = eng.search(q['question'], k_docs=10, mode=mode); dt = time.time() - t0
            ranked_docs = [d['document_id'] for d in r['documents']]; chunks_sorted = sorted(r['chunks'], key=lambda h: -h['score'])
            rec = {'id': q['id'], 'category': q['category'], 'language': q['language'], 'mode': mode, 'seconds': round(dt, 3), 'top_docs': ranked_docs[:5],
                   'top_chunk_scores': [(h['chunk_id'], h['score'], h['bm25_score'], h['dense_cosine']) for h in chunks_sorted[:3]],
                   'language_correct': all(eng.chunks[eng.by_id[h['chunk_id']]]['language'] == q['language'] for h in r['chunks']), 'notes': r['notes']}
            if 'document_ids' in q['expected']:
                rec.update(metrics(ranked_docs, q['expected']['document_ids']))
                if 'chunk_ids' in q['expected']:
                    rc = [h['chunk_id'] for h in chunks_sorted]; e = set(q['expected']['chunk_ids'])
                    rec['chunk_hit@3'] = float(any(c in e for c in rc[:3])); rec['chunk_hit@5'] = float(any(c in e for c in rc[:5]))
            vs = [citation_valid(h, eng) for h in chunks_sorted[:5]]; rec['citation_valid_rate'] = sum(v[0] for v in vs) / max(1, len(vs)); rec['citation_problems'] = [w for v in vs for w in v[1]][:3]
            per.append(rec)
        rows += per; agg = {}
        for key in sorted({(p['category'], p['language']) for p in per}):
            g = [p for p in per if (p['category'], p['language']) == key]; a = {'n': len(g)}
            for m in ('hit@1', 'hit@3', 'hit@5', 'precision@5', 'recall@5', 'mrr', 'chunk_hit@3', 'chunk_hit@5'):
                v = [p[m] for p in g if m in p]
                if v: a[m] = round(statistics.mean(v), 3)
            a['language_correct'] = round(statistics.mean(p['language_correct'] for p in g), 3); a['citation_valid_rate'] = round(statistics.mean(p['citation_valid_rate'] for p in g), 3)
            a['median_seconds'] = round(statistics.median(p['seconds'] for p in g), 3); agg[f'{key[0]}|{key[1]}'] = a
        res['modes'][mode] = agg
    # exploratory cross-lingual (n=2 pairs only; NOT evidence of bilingual retrieval support)
    docs = L(config.DOCS_PATH); cl = []
    for q, lang, rx, tl in [('ما هي شروط تحويل الاعتمادات بعنوان ميزانية الدولة؟', 'FR', r'(transfert|virement) de cr[ée]dits', 'FR'), ("Quelles sont les conditions de transfert de crédits au titre du budget de l'Etat ?", 'AR', r'تحويل اعتماد', 'AR')]:
        rel = {d['document_id'] for d in docs if d['language'] == tl and re.search(rx, d['title'], re.I)}
        r = eng.search(q, k_docs=5, mode='dense', language=lang); ranked = [d['document_id'] for d in r['documents']]
        cl.append({'question': q, 'searched_language': lang, 'n_relevant': len(rel), **metrics(ranked, rel), 'top_docs': ranked})
    res['exploratory_cross_lingual_dense'] = cl
    json.dump({**res, 'rows': rows}, open(R/'artifacts_final/evaluation/retrieval_eval_v1.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    md = ['# Retrieval evaluation v1 (SILVER set, automatic; not human-judged)\n', f"Index `{eng.manifest['index_version']}` built from chunk md5 `{eng.manifest['chunks_md5']}`; {len(ES)} questions.\n"]
    for mode, agg in res['modes'].items():
        md.append(f'\n## mode = {mode}\n\n| category | n | Hit@1 | Hit@3 | Hit@5 | P@5 | R@5 | MRR | chunkHit@3 | lang ok | citation valid | median s |\n|---|---|---|---|---|---|---|---|---|---|---|---|')
        for k, a in agg.items(): md.append(f"| {k} | {a['n']} | {a.get('hit@1', '-')} | {a.get('hit@3', '-')} | {a.get('hit@5', '-')} | {a.get('precision@5', '-')} | {a.get('recall@5', '-')} | {a.get('mrr', '-')} | {a.get('chunk_hit@3', '-')} | {a['language_correct']} | {a['citation_valid_rate']} | {a['median_seconds']} |")
    md.append('\nNote: `document_number_lookup` and `article_lookup` are exact metadata lookups (mode-independent), reported under `hybrid` only; they do not measure BM25 or dense retrieval.\n\n## Exploratory cross-lingual (dense, n=2)\n' + json.dumps(cl, ensure_ascii=False, indent=1))
    open(R/'artifacts_final/evaluation/retrieval_eval_v1.md', 'w', encoding='utf-8').write('\n'.join(md)); print('\n'.join(md)[:6000])
if __name__ == '__main__': main()
