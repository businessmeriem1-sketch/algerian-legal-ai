#!/usr/bin/env python3
"""RAG eval v2: rule-based abstention (no tuning). Sets: dev (eval_set_v1), heldout1 (seen while designing the rule -> contaminated),
heldout2 (written afterwards, verified-absent terms; clean estimate). Writes rag_eval_v2.{json,md}."""
import json, re, sys, os, collections
from pathlib import Path
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R)); os.environ.setdefault('HF_HUB_OFFLINE', '1')
import config
from retrieval.engine import Engine
from rag import pipeline as P
from evaluation.run_retrieval_eval import citation_valid
L = lambda p: [json.loads(l) for l in open(p, encoding='utf-8') if l.strip()]
docs = L(config.DOCS_PATH); ch = L(config.CHUNKS_PATH); lang_text = {l: ' '.join(c['chunk_text'] for c in ch if c['language'] == l).lower() for l in ('AR', 'FR')}
tset = lambda lang, rx: sorted(d['document_id'] for d in docs if d['language'] == lang and re.search(rx, d['title'], re.I))
H2 = [('AR', 'ما هي مراسيم تعيين رئيس؟', 'pos', r'تعيين رئيس'), ('AR', 'ما هي مراسيم الموافقة على الاتفاقات؟', 'pos', r'الموافقة على'), ('AR', 'ما هي مراسيم تجديد انتداب؟', 'pos', r'تجديد انتداب'),
      ('AR', 'ما هي قرارات نشر أسعار؟', 'pos', r'نشر أسعار'), ('FR', 'Quels textes portent renouvellement de détachement ?', 'pos', r'renouvellement de détachement'),
      ('FR', 'Quels textes portent désignation des membres ?', 'pos', r'désignation des membres'), ('FR', 'Quels décrets portent nomination du doyen ?', 'pos', r'nomination du doyen'),
      ('FR', "Quels textes portent déclaration d'utilité publique ?", 'pos', r"déclaration d'utilité publique"),
      ('AR', 'ما هي عقوبة الرشوة؟', 'neg', 'الرشوة'), ('AR', 'ما هي إجراءات التعويض عن حوادث المرور؟', 'neg', 'حوادث المرور'), ('AR', 'ما هي شروط التقاعد النسبي؟', 'neg', 'التقاعد النسبي'),
      ('AR', 'ما هي مدة العطلة الأسبوعية للعمال؟', 'neg', 'العطلة الأسبوعية'), ('AR', 'ما هو معدل ضريبة القيمة المضافة؟', 'neg', 'ضريبة القيمة المضافة'), ('AR', 'ما هي أحكام المنافسة غير المشروعة؟', 'neg', 'المنافسة غير المشروعة'),
      ('AR', 'كيف يتم تسجيل براءة الاختراع؟', 'neg', 'براءة الاختراع'), ('AR', 'ما هي شروط الحبس الاحتياطي؟', 'neg', 'الحبس الاحتياطي'),
      ('FR', "Comment déclarer un accident de la route ?", 'neg', 'accident de la route'), ('FR', "Quelles sont les conditions de l'assurance automobile obligatoire ?", 'neg', 'assurance automobile'),
      ('FR', "Quelles sont les conditions de la retraite anticipée ?", 'neg', 'retraite anticipée'), ('FR', "Quelle est l'indemnité de chômage ?", 'neg', 'chômage'), ('FR', "Quelle est la durée de la garde à vue ?", 'neg', 'garde à vue'),
      ('FR', "Comment obtenir un brevet d'invention ?", 'neg', "brevet d'invention"), ('FR', "Qu'est-ce que la concurrence déloyale ?", 'neg', 'concurrence déloyale'), ('FR', "Quelle est la durée de la détention provisoire ?", 'neg', 'détention provisoire')]
HELD2 = []
for i, (lang, q, kind, key) in enumerate(H2, 1):
    if kind == 'pos': ids = tset(lang, key); assert ids, key; HELD2.append({'id': f'G{i:02d}', 'language': lang, 'question': q, 'kind': 'pos', 'expected': ids, 'evidence': f'title contains «{key}» ({len(ids)} docs)'})
    else: assert lang_text[lang].count(key.lower()) == 0, key; HELD2.append({'id': f'G{i:02d}', 'language': lang, 'question': q, 'kind': 'neg', 'expected': None, 'evidence': f'«{key}» occurs 0 times in the {lang} corpus'})
json.dump(HELD2, open(R/'artifacts_final/evaluation/heldout_v2.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
SETS = {'dev': [], 'heldout1(contaminated)': json.load(open(R/'artifacts_final/evaluation/heldout_v1.json', encoding='utf-8')), 'heldout2(clean)': HELD2}
for q in json.load(open(R/'artifacts_final/evaluation/eval_set_v1.json', encoding='utf-8'))['questions']:
    SETS['dev'].append({'id': q['id'], 'language': q['language'], 'question': q['question'], 'kind': 'neg' if q['category'] == 'negative_absent_topic' else 'pos', 'expected': q['expected'].get('document_ids'), 'evidence': q['evidence'], 'category': q['category']})
eng = Engine.load(); rows = []
for sname, cases in SETS.items():
    for c in cases:
        a = P.answer(c['question'], eng); ev_docs = list(dict.fromkeys(e['citation']['document_id'] for e in a['evidence']))
        cv = [citation_valid({'chunk_id': e['chunk_id'], 'citation': e['citation']}, eng)[0] for e in a['evidence']]
        low = any('LOW_CONFIDENCE' in x for x in a['assessment'])
        if c['kind'] == 'neg': ok = a['mode'] == 'abstained'; why = 'abstained' if ok else 'ANSWERED an absent topic'
        else:
            hit = bool(set(ev_docs) & set(c['expected'])); ok = a['mode'] != 'abstained' and hit and all(cv)
            why = 'abstained wrongly' if a['mode'] == 'abstained' else ('expected doc not in evidence' if not hit else ('invalid citation' if not all(cv) else 'ok'))
        rows.append({'set': sname, 'id': c['id'], 'language': c['language'], 'kind': c['kind'], 'category': c.get('category'), 'question': c['question'], 'expected_evidence': c['evidence'], 'retrieved_documents': ev_docs,
                     'retrieved_articles': [f"{e['citation']['document_number'] or '-'}:{e['citation']['article_number'] or e['citation']['unit_type']}" for e in a['evidence']], 'mode': a['mode'],
                     'assessment': a['assessment'], 'low_confidence_flag': low, 'citation_valid_rate': (sum(cv) / len(cv)) if cv else None, 'pass': ok, 'notes': why})
summ = {}
for s in SETS:
    for k, kn in (('pos', 'answered_with_expected_doc_and_valid_citations'), ('neg', 'abstained_correctly')):
        g = [r for r in rows if r['set'] == s and r['kind'] == k]; summ.setdefault(s, {})[kn] = f"{sum(r['pass'] for r in g)}/{len(g)}"
    g = [r for r in rows if r['set'] == s and r['kind'] == 'pos' and r['mode'] != 'abstained']; summ[s]['low_confidence_flagged_among_answered_pos'] = f"{sum(r['low_confidence_flag'] for r in g)}/{len(g)}"
    g = [r for r in rows if r['set'] == s and r['kind'] == 'neg' and r['mode'] != 'abstained']; summ[s]['wrongly_answered_negatives_flagged_low_conf'] = f"{sum(r['low_confidence_flag'] for r in g)}/{len(g)}"
fails = [{k: r[k] for k in ('set', 'id', 'question', 'notes', 'assessment')} for r in rows if not r['pass']]
out = {'rule': 'abstain iff a content term is absent from corpus vocabulary, or document number absent; weak support => LOW_CONFIDENCE flag only', 'llm_status': P.Ollama().status(), 'modes': dict(collections.Counter(r['mode'] for r in rows)), 'summary': summ, 'failures': fails}
json.dump({**out, 'rows': rows}, open(R/'artifacts_final/evaluation/rag_eval_v2.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
md = ['# RAG evaluation v2 (automatic; silver evidence; NO human grading of answer text)\n', f"LLM status: **{out['llm_status']}** → answers are `extractive_evidence_only` (quotes + citations, nothing generated). Answer *fluency/faithfulness of generated text* is therefore NOT evaluated.\n",
      f"Rule: {out['rule']}\n", '## Summary\n```json\n' + json.dumps(summ, ensure_ascii=False, indent=1) + '\n```\n', '## Failures\n']
md += [f"- **{f['set']} {f['id']}** {f['question']} — {f['notes']} — {f['assessment']}" for f in fails]
md += ['\n## Per question (question | language | expected evidence | retrieved docs | retrieved articles | mode | citation valid | pass | notes)\n', '| set | id | lang | question | expected | retrieved docs (ids tail) | articles | mode | cit. valid | pass | notes |', '|---|---|---|---|---|---|---|---|---|---|---|']
for r in rows: md.append(f"| {r['set'][:8]} | {r['id']} | {r['language']} | {r['question'][:60]} | {r['expected_evidence'][:55]} | {', '.join(d[-13:] for d in r['retrieved_documents'][:3])} | {', '.join(r['retrieved_articles'][:3])} | {r['mode']} | {r['citation_valid_rate']} | {'PASS' if r['pass'] else 'FAIL'} | {r['notes']}{' ⚠low' if r['low_confidence_flag'] else ''} |")
open(R/'artifacts_final/evaluation/rag_eval_v2.md', 'w', encoding='utf-8').write('\n'.join(md)); print(json.dumps({'llm_status': out['llm_status'], 'modes': out['modes'], 'summary': summ}, ensure_ascii=False, indent=1)); print('FAILURES:'); [print(' ', f['set'][:8], f['id'], f['question'][:60], '|', f['notes'], '|', f['assessment']) for f in fails]
