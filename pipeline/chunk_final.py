#!/usr/bin/env python3
"""chunk_final: final legal-aware chunker (version legal_aware_final_v1).

Reuses the paragraph->page reconstruction and the article/packing logic of notebook chunking V4.1
(cells 50 and 53 of Algerian_Legal_AI_MVP_Pipeline.ipynb) and fixes its confirmed defects:
  * TABLE pages (page_type == 'TABLE') become separate TABLE units; never merged into an article.
  * A table is linked to a document ONLY with explicit evidence (see link_table); otherwise it is
    flagged `review_required`. Page proximity alone never gives a 'linked_*' status.
  * Required schema fields are produced (part_number/part_total, source_page_type, table_link_status).
Inputs  : artifacts_final/cleaning/{documents_v3_1,pages_cleaned_v3_1}.jsonl  (derived from V3, V3 untouched)
Outputs : artifacts_final/chunking/{legal_chunks_final_v1.jsonl, unassigned_pages_v1.jsonl, chunking_final_report.json}
Deterministic. Refuses to overwrite an existing output (pass another directory as argv[1])."""
import json, re, sys, hashlib, unicodedata, collections
from pathlib import Path

R = Path(__file__).resolve().parent.parent
IN_DOCS = R/'artifacts_final/cleaning/documents_v3_1.jsonl'
IN_PAGES = R/'artifacts_final/cleaning/pages_cleaned_v3_1.jsonl'
OUT = R/'artifacts_final/chunking'
VERSION = 'legal_aware_final_v1'
MAX_CHARS = 1800


def load_jsonl(p):
    with open(p, encoding='utf-8') as f:
        return [json.loads(l) for l in f if l.strip()]


def md5(p, _b=1 << 20):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for blk in iter(lambda: f.read(_b), b''): h.update(blk)
    return h.hexdigest()


def norm_match(t):
    return re.sub(r'\s+', ' ', unicodedata.normalize('NFKC', t or '')).strip()


AR_NUM = r'(?:الأولى|الاولى|الثانية|الثالثة|الرابعة|الخامسة|السادسة|السابعة|الثامنة|التاسعة|العاشرة|[0-9٠-٩]+)'
AR_ARTICLE_RE = re.compile(rf'^\s*الماد\s*ة\s*({AR_NUM})(?:\s*(مكرر(?:\s*\d+)?))?\s*[:：.\-–]?\s*')
FR_ARTICLE_RE = re.compile(r'^\s*(?:Article|Art\.)\s*(1er|premier|[0-9]+)(?:\s+(bis|ter|quater))?\s*[.:\-–—]?\s*', re.I)


def detect_article(par, lang):
    m = (AR_ARTICLE_RE if lang == 'AR' else FR_ARTICLE_RE).match(par.strip())
    if not m:
        return None
    return m.group(1) + ((' ' + re.sub(r'(مكرر)\s*(\d)', r'\1 \2', re.sub(r'\s+', ' ', m.group(2))).strip()) if m.group(2) else '')


def reconstruct(doc, pages_by_pdf):
    rel = [p for p in pages_by_pdf.get(doc['pdf_id'], [])
           if doc['start_page'] <= p['page'] <= doc['end_page']
           and p.get('rag_status') in {'INCLUDE', 'REVIEW'} and p.get('page_type') not in {'TOC', 'COVER'}]
    flat = []
    for page in rel:
        for line in (page.get('cleaned_text') or '').split('\n'):
            if line.strip():
                flat.append((norm_match(line), page['page'], page['page_type']))
    out, search_from = [], 0
    for par in (doc.get('document_body') or '').split('\n'):
        par = par.strip()
        if not par:
            continue
        target = norm_match(par)
        found = next((i for i in range(search_from, len(flat)) if flat[i][0] == target), None)
        if found is None:
            out.append({'text': par, 'page': None, 'page_type': None, 'page_verified': False})
        else:
            out.append({'text': par, 'page': flat[found][1], 'page_type': flat[found][2], 'page_verified': True})
            search_from = found + 1
    return out


def build_units(paragraphs, lang):
    units, cur = [], None
    for it in paragraphs:
        if it['page_type'] == 'TABLE':
            if cur is None or cur['unit_type'] != 'TABLE' or cur['page'] != it['page']:
                if cur:
                    units.append(cur)
                cur = {'unit_type': 'TABLE', 'article_number': None, 'page': it['page'], 'paragraphs': []}
            cur['paragraphs'].append(it)
            continue
        art = detect_article(it['text'], lang)
        if art is not None:
            if cur:
                units.append(cur)
            cur = {'unit_type': 'ARTICLE', 'article_number': art, 'paragraphs': [it]}
        else:
            if cur is None or cur['unit_type'] == 'TABLE':
                if cur:
                    units.append(cur)
                seen_article = any(u['unit_type'] == 'ARTICLE' for u in units)
                cur = {'unit_type': 'BODY' if seen_article else 'PREAMBLE', 'article_number': None, 'paragraphs': []}
            cur['paragraphs'].append(it)
    if cur and cur['paragraphs']:
        units.append(cur)
    if not any(u['unit_type'] == 'ARTICLE' for u in units):
        for u in units:
            if u['unit_type'] in ('PREAMBLE', 'BODY'):
                u['unit_type'] = 'BODY'
    return units


def split_oversized(text, max_chars=MAX_CHARS):
    if len(text) <= max_chars:
        return [text]
    sentences, res, cur = re.split(r'(?<=[.!؟؛])\s+', text.strip()), [], ''
    for s in sentences:
        s = s.strip()
        if not s:
            continue
        if len(s) <= max_chars:
            if not cur:
                cur = s
            elif len(cur) + len(s) + 1 <= max_chars:
                cur += ' ' + s
            else:
                res.append(cur); cur = s
        else:
            if cur:
                res.append(cur); cur = ''
            rem = s
            while len(rem) > max_chars:
                cut = rem.rfind(' ', 0, max_chars)
                cut = cut if cut > 0 else max_chars
                res.append(rem[:cut].strip()); rem = rem[cut:].strip()
            cur = rem
    if cur:
        res.append(cur)
    return res


def pack(paragraphs, max_chars=MAX_CHARS):
    pieces = []
    for p in paragraphs:
        for t in split_oversized(p['text'].strip(), max_chars):
            pieces.append({'text': t, 'page': p['page'], 'page_type': p['page_type'], 'page_verified': p['page_verified']})
    packed, cur = [], []
    for pc in pieces:
        length = sum(len(x['text']) for x in cur) + len(pc['text']) + (len(cur) if cur else 0)
        if cur and length > max_chars:
            packed.append(cur); cur = [pc]
        else:
            cur.append(pc)
    if cur:
        packed.append(cur)
    return packed


def tokens(s):
    s = unicodedata.normalize('NFKC', s or '')
    s = re.sub('[\u064B-\u065F\u0670\u0640]', '', s)
    s = re.sub('[أإآ]', 'ا', s).replace('ى', 'ي').replace('ة', 'ه').lower()
    out = set()
    for w in re.findall(r"[\u0621-\u064Aa-zà-ÿ0-9]+", s):
        w = re.sub(r'^(?:وال|ال|و)', '', w)
        if len(w) >= 2:
            out.add(w)
    return out


AR_INST = re.compile(r'تحت\s+تصرف\s+(.+?)(?:\s+بالدينار|\s*$)', re.S)
FR_INST = re.compile(r"(?:mis(?:es)?\s+à\s+la\s+disposition\s+d[ue]s?|au\s+profit\s+d[ue]s?)\s+(.+?)(?:\.|\s*$)", re.I | re.S)
ANNEX_REF_AR = re.compile(r'(الجدول|الملحق|ملحق|الجداول)')
ANNEX_REF_FR = re.compile(r'(tableau|annexe|annex[ée])', re.I)
CONT_RE = re.compile(r'\(\s*تابع\s*\)|\bsuite\b', re.I)


def institution(text, lang):
    t = ' '.join((text or '').split())
    m = (AR_INST if lang == 'AR' else FR_INST).search(t)
    return m.group(1).strip(' .،') if m else None


def jaccard(a, b):
    ta, tb = tokens(a), tokens(b)
    return round(len(ta & tb) / len(ta | tb), 3) if ta and tb else 0.0


def link_table(doc, page_no, table_text, docs_in_pdf, prev_table_status):
    """Statuses: linked_title_match | linked_article_reference | linked_continuation | review_required"""
    lang = doc['language']
    head = ' '.join(table_text.split('\n')[:3])
    t_inst, d_inst = institution(head, lang), institution(doc.get('title'), lang)
    ev = {'page': page_no, 'table_institution': t_inst, 'document_institution': d_inst}
    if t_inst and d_inst:
        sc = jaccard(t_inst, d_inst); ev['institution_similarity'] = sc
        if sc >= 0.6:
            return 'linked_title_match', ev, []
        cands = sorted(((jaccard(t_inst, institution(o.get('title'), lang) or ''), o['document_id'])
                        for o in docs_in_pdf if o['document_id'] != doc['document_id']), reverse=True)
        cands = [{'document_id': d, 'similarity': s} for s, d in cands[:2] if s >= 0.4]
        ev['reason'] = 'institution_mismatch'
        return 'review_required', ev, cands
    if CONT_RE.search(head[:120]) and prev_table_status in ('linked_title_match', 'linked_article_reference', 'linked_continuation'):
        ev['reason'] = 'marked continuation and previous table page of this document is linked'
        return 'linked_continuation', ev, []
    ref_re = ANNEX_REF_AR if lang == 'AR' else ANNEX_REF_FR
    for p in doc['_paragraphs']:
        if p['page_type'] != 'TABLE':
            m = ref_re.search(p['text'])
            if m:
                ev['article_reference'] = p['text'][max(0, m.start() - 40): m.end() + 40]
                return 'linked_article_reference', ev, []
    ev['reason'] = 'inside document page range only; no institution or article evidence'
    return 'review_required', ev, []


def main(out_dir=OUT):
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir/'legal_chunks_final_v1.jsonl'
    outputs = [out_path, out_dir/'unassigned_pages_v1.jsonl', out_dir/'uncovered_content_v1.jsonl', out_dir/'chunking_final_report.json']
    existing = [str(o) for o in outputs if o.exists()]
    if existing:
        sys.exit(f'REFUSING to overwrite existing outputs {existing}. Use a new directory.')
    for p in (IN_DOCS, IN_PAGES):
        if not p.exists():
            sys.exit(f'Missing input: {p}. Run pipeline/repair_arabic_v3_1.py first.')
    docs, pages = load_jsonl(IN_DOCS), load_jsonl(IN_PAGES)
    pages_by_pdf = collections.defaultdict(list)
    for p in pages:
        pages_by_pdf[p['pdf_id']].append(p)
    for v in pages_by_pdf.values():
        v.sort(key=lambda x: x['page'])
    docs_by_pdf = collections.defaultdict(list)
    for d in docs:
        docs_by_pdf[d['pdf_id']].append(d)

    chunks, stats = [], collections.Counter()
    for doc in docs:
        paragraphs = reconstruct(doc, pages_by_pdf)
        doc['_paragraphs'] = paragraphs
        for p in paragraphs:
            stats['paragraphs_matched' if p['page_verified'] else 'paragraphs_unmatched'] += 1
        units = build_units(paragraphs, doc['language'])
        prev_status, prev_page, idx = None, None, 0
        for unit in units:
            if unit['unit_type'] == 'TABLE':
                page_no = unit['page']
                table_text = '\n'.join(p['text'] for p in unit['paragraphs'])
                status, evidence, cands = link_table(doc, page_no, table_text, docs_by_pdf[doc['pdf_id']],
                                                     prev_status if prev_page == page_no - 1 else None)
                prev_status, prev_page = status, page_no
                title_guess = unit['paragraphs'][0]['text'][:200]
                stats['table_units_' + status] += 1
            else:
                status, evidence, cands, title_guess = 'not_applicable', None, None, None
            parts = pack(unit['paragraphs'])
            for pn, part in enumerate(parts, 1):
                text = '\n'.join(x['text'] for x in part).strip()
                if not text:
                    continue
                idx += 1
                vp = sorted({x['page'] for x in part if x['page_verified'] and x['page'] is not None})
                types = sorted({x['page_type'] for x in part if x['page_type']})
                chunks.append({
                    'chunk_id': f"{doc['document_id']}_F1_C{idx:03d}",
                    'document_id': doc['document_id'], 'pdf_id': doc['pdf_id'], 'language': doc['language'],
                    'document_type': doc['document_type'], 'document_title': doc['title'],
                    'document_number': doc.get('number'), 'validation_status': doc.get('validation_status'),
                    'unit_type': unit['unit_type'], 'article_number': unit['article_number'],
                    'part_number': pn, 'part_total': len(parts),
                    'chunk_text': text, 'char_count': len(text),
                    'source_pages': vp, 'start_page': vp[0] if vp else None, 'end_page': vp[-1] if vp else None,
                    'page_verified': bool(vp),
                    'source_page_type': (types[0] if len(types) == 1 else ('MIXED' if types else None)),
                    'source_page_types': types,
                    'table_link_status': status, 'table_title': title_guess,
                    'table_link_evidence': evidence, 'table_link_candidates': cands,
                    'chunking_version': VERSION,
                })

    if not chunks:
        sys.exit('No chunks produced: check the inputs (empty documents file?). Nothing was written.')
    covered = collections.defaultdict(list)
    for d in docs:
        covered[d['pdf_id']].append((d['start_page'], d['end_page']))
    unassigned = [{'pdf_id': p['pdf_id'], 'page': p['page'], 'language': p['language'], 'page_type': p['page_type'],
                   'rag_status': p['rag_status'], 'status': 'unassigned_review_required',
                   'reason': 'page outside every document page range produced by segment_v3', 'text': p['cleaned_text']}
                  for p in pages if p['rag_status'] in ('INCLUDE', 'REVIEW') and p['page_type'] not in ('TOC', 'COVER')
                  and not any(a <= p['page'] <= b for a, b in covered[p['pdf_id']])]
    # content that is inside a document page range but present in NO document body/title (never silently dropped)
    body_sets = {d['document_id']: {norm_match(x) for x in d['document_body'].split('\n') if x.strip()} for d in docs}
    titles = {d['document_id']: norm_match(d['title']) for d in docs}
    uncovered = []
    for p in pages:
        hits = [d for d in docs_by_pdf[p['pdf_id']] if d['start_page'] <= p['page'] <= d['end_page']]
        if not hits:
            continue
        if not (p['rag_status'] in ('INCLUDE', 'REVIEW') and p['page_type'] not in ('TOC', 'COVER')):
            uncovered.append({'pdf_id': p['pdf_id'], 'page': p['page'], 'language': p['language'], 'status': 'excluded_inside_document_range',
                              'page_type': p['page_type'], 'rag_status': p['rag_status'], 'document_ids': [h['document_id'] for h in hits], 'lines': [p['cleaned_text']]})
            continue
        lines = [norm_match(x) for x in p['cleaned_text'].split('\n') if x.strip()]
        miss = [l for l in lines if not any(l in body_sets[h['document_id']] or l.startswith(titles[h['document_id']]) or titles[h['document_id']].startswith(l) for h in hits)]
        if miss:
            uncovered.append({'pdf_id': p['pdf_id'], 'page': p['page'], 'language': p['language'], 'status': 'partial_page_uncovered_lines', 'page_type': p['page_type'],
                              'document_ids': [h['document_id'] for h in hits], 'n_lines_total': len(lines), 'n_lines_uncovered': len(miss), 'lines': miss})
    with open(out_dir/'uncovered_content_v1.jsonl', 'w', encoding='utf-8') as f:
        for u in uncovered:
            f.write(json.dumps(u, ensure_ascii=False) + '\n')
    with open(out_path, 'w', encoding='utf-8') as f:
        for c in chunks:
            f.write(json.dumps(c, ensure_ascii=False) + '\n')
    with open(out_dir/'unassigned_pages_v1.jsonl', 'w', encoding='utf-8') as f:
        for u in unassigned:
            f.write(json.dumps(u, ensure_ascii=False) + '\n')
    rep = {
        'version': VERSION, 'inputs_md5': {'documents_v3_1': md5(IN_DOCS), 'pages_cleaned_v3_1': md5(IN_PAGES)},
        'documents': len(docs), 'chunks': len(chunks),
        'languages': dict(collections.Counter(c['language'] for c in chunks)),
        'unit_types': dict(collections.Counter(c['unit_type'] for c in chunks)),
        'table_units_by_link_status': {k.replace('table_units_', ''): v for k, v in stats.items() if k.startswith('table_units_')},
        'paragraphs_matched': stats['paragraphs_matched'], 'paragraphs_unmatched': stats['paragraphs_unmatched'],
        'unassigned_pages': len(unassigned), 'unassigned_by_type': dict(collections.Counter(u['page_type'] for u in unassigned)),
        'uncovered_content': dict(collections.Counter(u['status'] for u in uncovered)),
        'uncovered_lines': sum(u.get('n_lines_uncovered', 0) for u in uncovered),
        'max_chunk_chars': max(c['char_count'] for c in chunks), 'output_md5': md5(out_path),
    }
    json.dump(rep, open(out_dir/'chunking_final_report.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=2)
    print(json.dumps(rep, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else OUT)
