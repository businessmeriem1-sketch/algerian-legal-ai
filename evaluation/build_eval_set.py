#!/usr/bin/env python3
"""Build the bilingual evaluation set. Every expectation is derived from VERIFIABLE corpus evidence
(exact metadata match, exact title phrase, article structure, or verified absence of a topic).
This is a SILVER set (deterministic, seed 7), not human relevance judgement. Output: artifacts_final/evaluation/eval_set_v1.json"""
import json, re, random, collections, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent
L = lambda p: [json.loads(l) for l in open(p, encoding='utf-8') if l.strip()]
docs = L(R/'artifacts_final/cleaning/documents_v3_1.jsonl'); ch = L(R/'artifacts_final/chunking/legal_chunks_final_v1.jsonl')
rng = random.Random(7); Q = []
n_art = collections.Counter(c['document_id'] for c in ch if c['unit_type'] == 'ARTICLE')
def add(**k): k['id'] = f"Q{len(Q) + 1:03d}"; Q.append(k)
TQ = {'AR': {'executive_decree': 'المرسوم التنفيذي', 'presidential_decree': 'المرسوم الرئاسي'}, 'FR': {'executive_decree': 'décret exécutif', 'presidential_decree': 'décret présidentiel'}}
# 1) document-number lookup + 2) article lookup (expected = exact structural match)
for lang in ('AR', 'FR'):
    cnt = collections.Counter((d['number'], d['document_type']) for d in docs if d['language'] == lang and d['number'])
    pool = [d for d in docs if d['language'] == lang and d['number'] and d['document_type'] in TQ[lang] and cnt[(d['number'], d['document_type'])] == 1
            and n_art[d['document_id']] >= 3 and d['number'].split('-')[0] in ('24', '25')]
    pool = sorted(pool, key=lambda d: d['document_id']); rng.shuffle(pool)
    for d in pool[:15]:
        t = TQ[lang][d['document_type']]
        q = f"ما موضوع {t} رقم {d['number']}؟" if lang == 'AR' else f"Quel est l'objet du {t} n° {d['number']} ?"
        add(category='document_number_lookup', language=lang, question=q, expected={'document_ids': [d['document_id']]}, evidence='exact document_number + document_type metadata (unique in language)')
    for d in pool[15:25]:
        arts = [c for c in ch if c['document_id'] == d['document_id'] and c['unit_type'] == 'ARTICLE' and c['part_number'] == 1 and c['article_number'] == '2']
        if not arts: continue
        t = TQ[lang][d['document_type']]
        q = f"ماذا تنص المادة 2 من {t} رقم {d['number']}؟" if lang == 'AR' else f"Que prévoit l'article 2 du {t} n° {d['number']} ?"
        add(category='article_lookup', language=lang, question=q, expected={'document_ids': [d['document_id']], 'chunk_ids': [arts[0]['chunk_id']]}, evidence='ARTICLE chunk with article_number == 2 in the document (structural)')
# 3) topical, expected = documents whose TITLE contains the verified phrase
def title_set(lang, rx): return sorted(d['document_id'] for d in docs if d['language'] == lang and re.search(rx, d['title'], re.I))
topics = [
 ('AR', 'ما هي شروط تحويل الاعتمادات بعنوان ميزانية الدولة؟', r'تحويل اعتماد', 'title contains «تحويل اعتماد» (user-confirmed question)'),
 ('AR', 'ما هي الأحكام المتعلقة بتوزيع رخص الالتزام واعتمادات الدفع؟', r'توزيع رخص', 'title contains «توزيع رخص»'),
 ('AR', 'كيف يتم تفويض الإمضاء؟', r'تفويض الإمضاء', 'title contains «تفويض الإمضاء»'),
 ('AR', 'ما هي مراسيم التصديق على الاتفاقيات؟', r'التصديق على', 'title contains «التصديق على»'),
 ('AR', 'ما هي قرارات تعيين أعضاء مجلس الإدارة؟', r'تعيين أعضاء', 'title contains «تعيين أعضاء»'),
 ('FR', "Quelles sont les conditions de transfert de crédits au titre du budget de l'Etat ?", r'(transfert|virement) de cr[ée]dits', 'title contains transfert/virement de crédits (user-confirmed topic)'),
 ('FR', 'Quels textes portent délégation de signature ?', r'd[ée]l[ée]gation de signature', 'title contains «délégation de signature»'),
 ('FR', 'Quels décrets portent ratification ?', r'ratification', 'title contains «ratification»'),
 ('FR', "Quelles sont les nominations de membres du conseil d'administration ?", r"membres? du conseil d.administration", "title contains «membres du conseil d'administration»"),
 ('FR', 'Quels textes concernent la distribution des autorisations de programme et des crédits de paiement ?', r'r[ée]partition|distribution', 'title contains répartition/distribution'),
]
for lang, q, rx, ev in topics:
    ids = title_set(lang, rx)
    if ids: add(category='topical_title_phrase', language=lang, question=q, expected={'document_ids': ids}, evidence=ev, n_relevant=len(ids))
# user-confirmed AR question 2 (unallocated credits): expected = documents with a chunk containing the verified phrase
ids = sorted({c['document_id'] for c in ch if c['language'] == 'AR' and re.search('غير المخصص|غير مخصص|غير الموزع', c['chunk_text'])})
add(category='topical_text_phrase', language='AR', question='ما هي الأحكام المتعلقة بالاعتمادات المالية غير المخصصة؟', expected={'document_ids': ids}, evidence='a chunk contains «غير المخصص/غير الموزع» (string match; semantic relevance NOT verified)', n_relevant=len(ids))
# 4) negatives: topic verified ABSENT from corpus (0 chunks contain the key term)
neg = [('AR', 'ما هي عقوبة السرقة في قانون العقوبات؟', 'السرقة'), ('AR', 'كيف يتم إجراء الطلاق وما هي شروطه؟', 'الطلاق'), ('AR', 'كيف تقسم التركة والميراث بين الورثة؟', 'الميراث'),
       ('AR', 'من له الحق في حضانة الأطفال بعد الفرقة؟', 'حضانة'), ('FR', 'Quelle est la peine prévue pour le vol ?', 'voleur'), ('FR', 'Quelles sont les conditions du divorce ?', 'divorce'),
       ('FR', "Comment est réparti l'héritage entre les héritiers ?", 'héritage'), ('FR', 'Quel montant de pension alimentaire doit être versé ?', 'pension alimentaire')]
for lang, q, term in neg:
    n = sum(1 for c in ch if term.lower() in c['chunk_text'].lower()); assert n == 0, (term, n)
    add(category='negative_absent_topic', language=lang, question=q, expected={'abstain': True}, evidence=f'key term «{term}» occurs in 0 of {len(ch)} chunks')
json.dump({'version': 'eval_set_v1', 'type': 'SILVER (auto-derived from verifiable corpus evidence; not human-labelled)', 'seed': 7, 'n': len(Q), 'questions': Q},
          open(R/'artifacts_final/evaluation/eval_set_v1.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(len(Q), dict(collections.Counter((q['category'], q['language']) for q in Q)))
