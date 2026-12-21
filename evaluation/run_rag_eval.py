#!/usr/bin/env python3
"""RAG evaluation: sufficiency/abstention + grounded evidence + citation validity.
Protocol: (A) default thresholds on dev + heldout, (B) calibrate abstention thresholds on DEV ONLY, (C) report on HELD-OUT.
Held-out questions were written after the dev set and never used for tuning. Generation is not evaluated unless an Ollama model exists."""
import json, re, sys, os, itertools, collections, statistics
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R)); os.environ.setdefault('HF_HUB_OFFLINE', '1')
import config
from retrieval.engine import Engine
from rag import pipeline as P
from evaluation.run_retrieval_eval import citation_valid
L = lambda p: [json.loads(l) for l in open(p, encoding='utf-8') if l.strip()]
docs = L(config.DOCS_PATH); ch = L(config.CHUNKS_PATH)
def tset(lang, rx): return sorted(d['document_id'] for d in docs if d['language'] == lang and re.search(rx, d['title'], re.I))
nums = {d['number'] for d in docs if d['number']}
held = [('AR', 'ما هي مراسيم تعيين المديرين؟', 'pos', r'تعيين مدير'), ('AR', 'ما هي المراسيم المتعلقة بتعيين سفير؟', 'pos', r'تعيين سفير'), ('AR', 'ما هي النصوص المتعلقة بالمناجم؟', 'pos', r'المناجم'),
        ('AR', 'ما هي مراسيم إنهاء المهام؟', 'pos', r'إنهاء مهام'), ('FR', 'Quels décrets portent nomination du directeur ?', 'pos', r'nomination du directeur'), ('FR', "Quels textes concernent la nomination d'un ambassadeur ?", 'pos', r'ambassadeur'),
        ('AR', 'ما هي شروط الشفعة في بيع العقار؟', 'neg', 'الشفعة'), ('AR', 'كيف تتم إجراءات الإفلاس والتسوية القضائية؟', 'neg', 'الإفلاس'), ('AR', 'كيف أحصل على الإقامة المؤقتة للأجانب؟', 'neg', 'الإقامة المؤقتة'),
        ('AR', 'ما هو معدل الضريبة على الدخل الإجمالي؟', 'neg', 'الضرائب على الدخل'),
        ('FR', "Quelle procédure s'applique en cas de faillite d'une société ?", 'neg', 'faillite'), ('FR', "Quelles sont les règles du licenciement abusif ?", 'neg', 'licenciement'),
        ('FR', "Quel est le taux de l'impôt sur le revenu ?", 'neg', 'impôt sur le revenu'), ('FR', 'Quel est le calendrier de vaccination obligatoire ?', 'neg', 'vaccination'),
        ('AR', 'ما موضوع المرسوم التنفيذي رقم 99-999؟', 'neg_number', '99-999'), ('FR', "Quel est l'objet du décret exécutif n° 98-777 ?", 'neg_number', '98-777')]
HELD = []
for i, (lang, q, kind, key) in enumerate(held, 1):
    if kind == 'pos':
        ids = tset(lang, key); assert ids, key; HELD.append({'id': f'H{i:02d}', 'language': lang, 'question': q, 'kind': 'pos', 'expected': ids, 'evidence': f'title contains «{key}» ({len(ids)} docs)'})
    else:
        if kind == 'neg': assert not any(key.lower() in c['chunk_text'].lower() for c in ch), key
        else: assert key not in nums
        HELD.append({'id': f'H{i:02d}', 'language': lang, 'question': q, 'kind': 'neg', 'expected': None, 'evidence': f'«{key}» absent from corpus'})
DEV = []
for q in json.load(open(R/'artifacts_final/evaluation/eval_set_v1.json', encoding='utf-8'))['questions']:
    if q['category'] == 'negative_absent_topic': DEV.append({'id': q['id'], 'language': q['language'], 'question': q['question'], 'kind': 'neg', 'expected': None, 'evidence': q['evidence']})
    else: DEV.append({'id': q['id'], 'language': q['language'], 'question': q['question'], 'kind': 'pos', 'expected': q['expected']['document_ids'], 'evidence': q['evidence'], 'category': q['category']})
json.dump(HELD, open(R/'artifacts_final/evaluation/heldout_v1.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
eng = Engine.load()
def features(case):
    res = eng.search(case['question'], k_docs=4, chunks_per_doc=2, mode='hybrid'); f = P.evidence_features(eng, res)
    return res, f
def decide(res, f, th):
    info = res['analysis']
    if info['document_number']: return any('matched by metadata' in n for n in res['notes'])
    if not res['chunks'] or f['n_terms'] == 0: return False
    return f['unknown_ratio'] < th['unknown_ratio'] and f['cov'] >= th['cov']
cache = {c['id']: features(c) for c in DEV + HELD}
def score(cases, th):
    pos = [c for c in cases if c['kind'] == 'pos']; neg = [c for c in cases if c['kind'] == 'neg']
    a = sum(decide(*cache[c['id']][:1], cache[c['id']][1], th) for c in pos); r = sum(not decide(cache[c['id']][0], cache[c['id']][1], th) for c in neg)
    return {'answered_positives': f'{a}/{len(pos)}', 'abstained_negatives': f'{r}/{len(neg)}', 'balanced_acc': round((a / max(1, len(pos)) + r / max(1, len(neg))) / 2, 3)}
default = dict(P.THRESH); out = {'default_thresholds': default, 'A_default': {'dev': score(DEV, default), 'heldout': score(HELD, default)}}
best, bt = -1, None
for cov, unk in itertools.product([0.3, 0.4, 0.5, 0.6, 0.7, 0.8], [0.15, 0.2, 0.26, 0.34, 0.5]):
    th = {'cov': cov, 'unknown_ratio': unk, 'max_cos': 0.0}; s = score(DEV, th)['balanced_acc']
    if s > best + 1e-9 or (abs(s - best) < 1e-9 and cov < bt['cov']): best, bt = s, th
out['B_calibrated_on_dev_only'] = bt; out['C_calibrated'] = {'dev(in-sample)': score(DEV, bt), 'heldout': score(HELD, bt)}
json.dump(bt, open(R/'artifacts_final/evaluation/abstention_thresholds_v1.json', 'w'), indent=1)
# full pipeline run with calibrated thresholds on dev+held-out (answer(): extractive when no LLM)
P.THRESH.update(bt); rows = []
for c in DEV + HELD:
    a = P.answer(c['question'], eng, force_extractive=False); ev_docs = list(dict.fromkeys(e['citation']['document_id'] for e in a['evidence']))
    cv = [citation_valid({'chunk_id': e['chunk_id'], 'citation': e['citation']}, eng)[0] for e in a['evidence']]
    if c['kind'] == 'neg': ok = a['mode'] == 'abstained'; why = 'abstained' if ok else 'ANSWERED an absent topic'
    else:
        hit = bool(set(ev_docs) & set(c['expected'])); ok = (a['mode'] != 'abstained') and hit and all(cv); why = 'abstained wrongly' if a['mode'] == 'abstained' else ('expected doc not in evidence' if not hit else ('invalid citation' if not all(cv) else 'ok'))
    rows.append({'id': c['id'], 'set': 'heldout' if c['id'].startswith('H') else 'dev', 'language': c['language'], 'kind': c['kind'], 'question': c['question'], 'expected_evidence': c['evidence'], 'n_expected_docs': len(c['expected']) if c['expected'] else 0,
                 'retrieved_documents': ev_docs, 'retrieved_articles': [f"{e['citation']['document_number'] or '-'}:{e['citation']['article_number'] or e['citation']['unit_type']}" for e in a['evidence']],
                 'mode': a['mode'], 'sufficient_evidence': a['sufficient_evidence'], 'assessment': a['assessment'], 'features': a['features'], 'citation_valid_rate': (sum(cv) / len(cv)) if cv else None, 'pass': ok, 'notes': why, 'llm_status': a.get('llm_status')})
out['D_pipeline_pass_rate'] = {s: {k: f"{sum(r['pass'] for r in rows if r['set'] == s and r['kind'] == k)}/{sum(1 for r in rows if r['set'] == s and r['kind'] == k)}" for k in ('pos', 'neg')} for s in ('dev', 'heldout')}
out['answer_modes'] = dict(collections.Counter(r['mode'] for r in rows)); out['llm_status'] = rows[0]['llm_status'] if rows[0]['llm_status'] else 'n/a (abstained first)'
out['failures'] = [{k: r[k] for k in ('id', 'question', 'notes', 'features', 'assessment')} for r in rows if not r['pass']]
json.dump({**out, 'rows': rows}, open(R/'artifacts_final/evaluation/rag_eval_v1.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in out.items()}, ensure_ascii=False, indent=1)[:5500])
