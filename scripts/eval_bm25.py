"""Document-level retrieval + abstention metrics (BM25 only; no embedding model). usage: python eval_bm25.py <project_dir>"""
import sys, json, ast, math, time, numpy as np
sys.path.insert(0, sys.argv[1])
from retrieval.engine import Engine
from rag import pipeline as P
chunks = [json.loads(l) for l in open(f'{sys.argv[1]}/artifacts_final/chunking/legal_chunks_final_v1.jsonl', encoding='utf-8')]
e = Engine(chunks, np.zeros((len(chunks), 1), dtype=np.float32))
out = {}
for name in ('eval_set_v1', 'heldout_v1', 'heldout_v2'):
    S = json.load(open(f'{sys.argv[1]}/artifacts_final/evaluation/{name}.json', encoding='utf-8')); S = S if isinstance(S, list) else S.get('items') or S.get('questions')
    m = {k: [] for k in ('hit@1', 'hit@3', 'hit@5', 'recall@10', 'mrr', 'ndcg@10', 'abstain_on_negative', 'answer_on_positive', 'ms')}
    for x in S:
        g = x['expected']
        if isinstance(g, str):
            try: g = ast.literal_eval(g)
            except Exception: g = None
        g = set(g.get('document_ids', []) if isinstance(g, dict) else g or [])
        t = time.time(); r = e.search(x['question'], k_docs=10, mode='bm25'); m['ms'].append((time.time()-t)*1000)
        ok = P.assess(e, r)[0]
        if not g:
            m['abstain_on_negative'].append(not ok); continue
        m['answer_on_positive'].append(ok)
        ids = [d['document_id'] for d in r['documents']]; rel = [i in g for i in ids]
        for k in (1, 3, 5): m[f'hit@{k}'].append(any(rel[:k]))
        m['recall@10'].append(sum(rel)/min(len(g), 10)); m['mrr'].append(next((1/(i+1) for i, v in enumerate(rel) if v), 0))
        m['ndcg@10'].append(sum(v/math.log2(i+2) for i, v in enumerate(rel)) / sum(1/math.log2(i+2) for i in range(min(len(g), 10))))
    out[name] = {k: (round(float(np.mean(v)), 3), len(v)) for k, v in m.items() if v}
print(json.dumps(out))
