#!/usr/bin/env python3
"""segment_v3: split cleaned pages (v3) into legal documents, extract references and chunks (AR + FR)."""
import json, re, collections, unicodedata, statistics
from pathlib import Path
R = Path('/Users/sa/Projects/algerian_legal_ai'); OUT = R/'processed_documents'
rows = [json.loads(l) for l in open(R/'cleaned_text/pages_cleaned_v3.jsonl', encoding='utf-8')]
usable = {'INCLUDE', 'REVIEW'}
AR_START = re.compile(r'^(?:(مرسوم\s+(?:رئاسي|تنفيذي|تشريعي)|مراسيم\s+(?:رئاسية|تنفيذية|فردية)|قانون(?:\s+عضوي)?|أمر|قرار(?:\s+وزاري\s+مشترك|ات)?|مقرر(?:ات)?|قرار\s+مشترك|اتفاقية|اتفاق|رأي|إعلان|تعليمة|منشور)\b)')
AR_TITLE_OK = re.compile(r'(?:مؤر\s*خ|مؤرخ[ةه]?|رقم)\s')
FR_START = re.compile(r'^(Décrets?\s+(?:présidentiels?|ex[ée]cutifs?|l[ée]gislatifs?)|Décret|Loi(?:\s+organique)?|Ordonnance|Arrêtés?(?:\s+interminist[ée]riels?|\s+conjoints?)?|Arr[êe]t[ée]s?|Décisions?|Avis|Circulaire|Instruction)\b')
FR_TITLE_OK = re.compile(r'(?:n°|du\s+\d)')
TYPE_AR = [('مرسوم رئاسي', 'presidential_decree'), ('مراسيم رئاسية', 'presidential_decrees'), ('مرسوم تنفيذي', 'executive_decree'), ('مراسيم تنفيذية', 'executive_decrees'),
           ('مرسوم تشريعي', 'legislative_decree'), ('قانون عضوي', 'organic_law'), ('قانون', 'law'), ('أمر', 'ordinance'), ('قرار وزاري مشترك', 'joint_ministerial_order'),
           ('قرار مشترك', 'joint_order'), ('قرارات', 'orders'), ('قرار', 'order'), ('مقررات', 'decisions'), ('مقرر', 'decision'), ('اتفاقية', 'convention'), ('اتفاق', 'agreement'), ('رأي', 'opinion'), ('إعلان', 'notice'), ('تعليمة', 'instruction'), ('منشور', 'circular')]
TYPE_FR = [('décret présidentiel', 'presidential_decree'), ('décrets présidentiels', 'presidential_decrees'), ('décret exécutif', 'executive_decree'), ('décrets exécutifs', 'executive_decrees'),
           ('décret législatif', 'legislative_decree'), ('loi organique', 'organic_law'), ('loi', 'law'), ('ordonnance', 'ordinance'), ('arrêté interministériel', 'joint_ministerial_order'), ('arrêtés', 'orders'), ('arrêté', 'order'),
           ('décisions', 'decisions'), ('décision', 'decision'), ('décret', 'decree'), ('avis', 'opinion'), ('circulaire', 'circular'), ('instruction', 'instruction')]
NUM = re.compile(r'(?:رقم|n°)\s*(\d{2,4})\s*[-–/]\s*(\d{1,4})', re.I)
FR_SPLIT = re.compile(r'\s(?=Le Président de la République|Le Premier ministre|Le Chef du Gouvernement|Le ministre|La ministre|Le directeur|Vu\b|Le Haut|Le Conseil)')
def dtype(t, lang):
    tl = t.lower() if lang == 'FR' else t
    for k, v in (TYPE_AR if lang == 'AR' else TYPE_FR):
        if tl.startswith(k): return v
    return 'other'

def segment(pdf_rows, lang):
    docs, cur = [], None
    for r in pdf_rows:
        if r['rag_status'] not in usable or r['page_type'] in ('TOC', 'COVER'): 
            continue
        for para in r['cleaned_text'].split('\n'):
            ps = para.strip()
            is_start = (AR_START if lang == 'AR' else FR_START).match(ps) and (AR_TITLE_OK if lang == 'AR' else FR_TITLE_OK).search(ps[:160]) and len(ps) > 40
            if lang == 'AR' and is_start and NUM.search(ps[:120]) is None and not re.search(r'مؤر\s*خ|مؤرخ', ps[:120]): is_start = False
            if is_start:
                if cur: docs.append(cur)
                title = ps if lang == 'AR' else FR_SPLIT.split(ps, 1)[0]
                body_first = '' if lang == 'AR' else ps[len(title):].strip()
                cur = {'title': title.strip(), 'paras': [body_first] if body_first else [], 'start_page': r['page'], 'end_page': r['page']}
            elif cur:
                cur['paras'].append(ps); cur['end_page'] = r['page']
    if cur: docs.append(cur)
    return docs

REF_AR = re.compile(r'(?:ال)?(مرسوم\s+(?:ال)?(?:رئاسي|تنفيذي|تشريعي)|قانون\s+(?:ال)?(?:عضوي)?|ال?قانون|ال?أمر|ال?امر)\s*رقم\s*(\d{2,4})\s*[-–]\s*(\d{1,4})')
REF_FR = re.compile(r'(décret\s+(?:présidentiel|exécutif|législatif)|loi\s+organique|loi|ordonnance)\s+n°\s*(\d{2,4})\s*[-–]\s*(\d{1,4})', re.I)
def chunks(text, size=1000, overlap=150):
    paras = [p for p in text.split('\n') if p.strip()]; out, cur = [], ''
    for p in paras:
        if cur and len(cur) + len(p) + 1 > size:
            out.append(cur); cur = cur[-overlap:] + ' ' + p if overlap else p
            while len(cur) > size * 1.6: out.append(cur[:size]); cur = cur[size - overlap:]
        else: cur = (cur + '\n' + p).strip()
    if cur: out.append(cur)
    return out

all_docs, all_refs, all_chunks = [], [], []
by_pdf = collections.defaultdict(list)
for r in rows: by_pdf[r['pdf_id']].append(r)
stats = collections.Counter(); per_pdf = {}
for pdf, pr in sorted(by_pdf.items()):
    lang = pr[0]['language']; pr.sort(key=lambda r: r['page'])
    docs = segment(pr, lang); per_pdf[pdf] = len(docs)
    for i, d in enumerate(docs, 1):
        did = f"{pdf.replace('/', '_')}_D{i:03d}"
        body = '\n'.join(d['paras']); nm = NUM.search(d['title'][:200])
        rec = {'document_id': did, 'pdf_id': pdf, 'language': lang, 'document_type': dtype(d['title'], lang),
               'number': f"{nm.group(1)}-{nm.group(2)}" if nm else None, 'title': d['title'], 'start_page': d['start_page'], 'end_page': d['end_page'],
               'char_count': len(body), 'document_body': body, 'validation_status': 'AUTO_PENDING', 'segmentation_version': 'v3'}
        all_docs.append(rec)
        for m in (REF_AR if lang == 'AR' else REF_FR).finditer(body):
            ref = f"{m.group(2)}-{m.group(3)}"
            if ref != rec['number']: all_refs.append({'source_document': did, 'language': lang, 'relation': 'cites', 'target_type_text': re.sub(r'\s+', ' ', m.group(1)).strip(), 'target_number': ref})
        for j, c in enumerate(chunks(body), 1):
            all_chunks.append({'chunk_id': f'{did}_C{j:03d}', 'document_id': did, 'pdf_id': pdf, 'language': lang, 'document_type': rec['document_type'], 'document_title': d['title'][:300], 'chunk_index': j, 'chunk_text': c, 'char_count': len(c)})
# resolve refs against corpus
index = collections.defaultdict(list)
for d in all_docs:
    if d['number']: index[d['number']].append(d['document_id'])
for r in all_refs: r['resolved_in_corpus'] = r['target_number'] in index; r['target_documents'] = index.get(r['target_number'], [])[:3]
def dump(name, recs):
    with open(OUT/name, 'w', encoding='utf-8') as f:
        for r in recs: f.write(json.dumps(r, ensure_ascii=False) + '\n')
dump('documents_v3.jsonl', all_docs); dump('legal_references_v3.jsonl', all_refs); dump('chunks_v3_all.jsonl', all_chunks)
# AR<->FR alignment by number within same issue/year
al = collections.defaultdict(dict)
for d in all_docs:
    if d['number'] and d['document_type'] in ('presidential_decree', 'executive_decree', 'law', 'organic_law', 'ordinance', 'legislative_decree', 'decree'):
        al[(d['pdf_id'].split('/')[1], d['pdf_id'].split('/')[2], d['number'])][d['language']] = d['document_id']
pairs = [v for v in al.values() if 'AR' in v and 'FR' in v]
dump('alignment_ar_fr_v3.jsonl', [{'ar_document': v['AR'], 'fr_document': v['FR']} for v in pairs])
S = {'documents': len(all_docs), 'by_lang': dict(collections.Counter(d['language'] for d in all_docs)), 'by_type': dict(collections.Counter(d['document_type'] for d in all_docs).most_common()),
     'with_number': sum(1 for d in all_docs if d['number']), 'median_chars': statistics.median(d['char_count'] for d in all_docs), 'tiny_docs_lt200': sum(1 for d in all_docs if d['char_count'] < 200),
     'giant_docs_gt60k': sum(1 for d in all_docs if d['char_count'] > 60000), 'pdfs_with_zero_docs': [k for k, v in per_pdf.items() if v == 0], 'docs_per_pdf': per_pdf,
     'references': len(all_refs), 'refs_resolved': sum(r['resolved_in_corpus'] for r in all_refs), 'chunks': len(all_chunks), 'chunk_median': statistics.median(c['char_count'] for c in all_chunks), 'chunk_max': max(c['char_count'] for c in all_chunks),
     'ar_fr_pairs_same_issue': len(pairs), 'dup_numbers_same_pdf': sum(1 for v in index.values() if len(v) > 1)}
used = collections.Counter(); 
cov = collections.Counter()
for r in rows:
    if r['rag_status'] in usable and r['page_type'] not in ('TOC', 'COVER'): cov['usable_pages'] += 1
S['usable_pages'] = cov['usable_pages']
json.dump(S, open(R/'analysis/segment_v3_stats.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(json.dumps({k: v for k, v in S.items() if k != 'docs_per_pdf'}, ensure_ascii=False, indent=1))
