#!/usr/bin/env python3
"""clean_v3: rebuild cleaned pages from the CORRECT extraction (batch_50_v1.jsonl, logical order).
Non-destructive: writes cleaned_text/pages_cleaned_v3.jsonl + analysis/clean_v3_stats.json"""
import json, re, unicodedata, collections, statistics
from pathlib import Path
R = Path(__file__).resolve().parent.parent

TASHKEEL = re.compile('[\u064B-\u065F\u0670]')
INVIS = re.compile('[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff\u00ad]')
def nrm(t):  # matching-only normalisation
    t = unicodedata.normalize('NFKC', t)
    t = TASHKEEL.sub('', t).replace('\u0640', '')
    t = re.sub('[أإآ]', 'ا', t).replace('ى', 'ي').replace('ة', 'ه')
    return re.sub(r'\s+', ' ', t).strip()

HM = ['محرم','صفر','ربيع الاول','ربيع الثاني','جمادي الاولي','جمادي الثانيه','رجب','شعبان','رمضان','شوال','ذو القعده','ذو الحجه','ذي القعده','ذي الحجه','جمادى الاولى','جمادى الثانيه']
HM = [nrm(m) for m in HM]
GM = ['جانفي','فيفري','مارس','افريل','ماي','جوان','جويليه','اوت','سبتمبر','اكتوبر','نوفمبر','ديسمبر','يناير','فبراير','ابريل','مايو','يونيو','يوليو','اغسطس','اكتوبر']
AR_HDR = [
 re.compile(r'^الجريده الرسميه للجمهوريه الجزائريه'),
 re.compile(r'^\d{0,3}\s*(?:' + '|'.join(HM) + r')\s*عام\s*\d{4}\s*(?:ه|هـ)?$'),
 re.compile(r'^\d{1,2}\s*(?:' + '|'.join(GM) + r')\s*سنه\s*\d{4}\s*(?:م)?$'),
 re.compile(r'^(?:' + '|'.join(HM) + r')\s*عام\s*\d{4}$'),
 re.compile(r'^(?:' + '|'.join(GM) + r')\s*سنه\s*\d{4}$'),
 re.compile(r'^[هم]$'), re.compile(r'^\d{1,3}$'),
]
FR_MONTHS = 'janvier|f[ée]vrier|mars|avril|mai|juin|juillet|ao[uû]t|septembre|octobre|novembre|d[ée]cembre'
FR_HDR = [
 re.compile(r'^JOURNAL OFFICIEL DE LA REPUBLIQUE ALGERIENNE( DEMOCRATIQUE ET POPULAIRE)?(\s*N°\s*\d+)?(\s+\d+)?$', re.I),
 re.compile(r'^N°\s*\d+(\s+\d+)?$', re.I),
 re.compile(r'^\d{1,2}\s+(?:' + FR_MONTHS + r')\s+(?:19|20)\d\d$', re.I),
 re.compile(r'^\d{1,2}\s+[A-Za-zâÂ\'’ ]{3,22}\s+1[34]\d\d$'),     # hijri date in latin letters
 re.compile(r'^\d{1,3}$'),
]
SEP = re.compile(r'^[\s\-–—_=·.H]{4,}$')
ARLET = re.compile('[\u0621-\u064A]')

def tpl(line, lang):
    x = nrm(line) if lang == 'ar' else re.sub(r'\s+', ' ', line).strip().lower()
    return re.sub(r'\d+', '#', x)
CONTENT_START = re.compile(r'^(?:مرسوم|قرار|قانون|امر|مقرر|décret|arrêté|arrete|loi|ordonnance|art|decret|decision|décision)', re.I)
def learn_templates(pages_by_pdf):
    """per PDF: templates that repeat in top-10/bottom-3 lines of >=30% of pages = running header/footer"""
    out = {}
    for pdf, pages in pages_by_pdf.items():
        lang = 'ar' if pdf.startswith('arabe') else 'fr'
        cnt = collections.Counter()
        for txt in pages:
            L = [l for l in txt.split('\n') if l.strip()]
            seen = set(tpl(l, lang) for l in L[:10] + L[-3:] if len(l.strip()) < 80)
            cnt.update(seen)
        thr = max(3, 0.3 * len(pages))
        out[pdf] = {t for t, c in cnt.items() if c >= thr and t and not CONTENT_START.match(t)}
    return out
TEMPLATES = {}
def strip_header_footer(lines, lang, stats, pdf=None):
    pats = AR_HDR if lang == 'ar' else FR_HDR
    def is_h(l):
        s = nrm(l) if lang == 'ar' else re.sub(r'\s+', ' ', l).strip()
        return bool(s) and any(p.match(s) for p in pats)
    T = TEMPLATES.get(pdf, set())
    i = 0
    while i < len(lines) and i < 14 and (not lines[i].strip() or is_h(lines[i]) or (len(lines[i].strip()) < 80 and tpl(lines[i], lang) in T)): i += 1
    removed = [l for l in lines[:i] if l.strip()]
    lines = lines[i:]
    j = len(lines)
    while j > 0 and j > len(lines) - 4 and (not lines[j-1].strip() or re.match(r'^\d{1,3}$', lines[j-1].strip()) or tpl(lines[j-1], lang) in T): j -= 1
    removed_f = [l for l in lines[j:] if l.strip()]
    stats['header_lines'] += len(removed); stats['footer_lines'] += len(removed_f)
    return lines[:j], len(removed), len(removed_f)

def swap_parens(line):
    if not ARLET.search(line): return line, False
    o, c = line.find('('), line.find(')')
    if o != -1 and c > o and line.count('(') == line.count(')'): return line, False
    if o == -1 and c == -1 and '[' not in line and ']' not in line: return line, False
    return line.translate(str.maketrans('()[]', ')(][')), True

NEWP = re.compile(r'^(?:[–—\-•*]|Art\.|المادة|الفصل|الباب|الكتاب|القسم|الجزء|\(?\d+[\.\)\-°]|[IVX]+\s*[-.)—]|TITRE|CHAPITRE|SECTION|LIVRE)', re.I)
END = re.compile(r'[.:؛؟!»”;]\s*$')
TITLE_LINE = re.compile(r'^(?:مرسوم\s+(?:رئاسي|تنفيذي|تشريعي)|مراسيم\s+(?:رئاسية|تنفيذية)|قانون(?:\s+عضوي)?\s+رقم|أمر\s+رقم|قرار(?:ات)?\s|مقرر(?:ات)?\s|Décrets?\s|Loi(?:\s+organique)?\s+n°|Ordonnance\s|Arrêtés?\s|Décisions?\s)')
TITLE_HAS_DATE = re.compile(r'رقم|مؤر\s*خ|n°|du\s+\d', re.I)
SIGN = re.compile(r'^(?:حرر\s+بالجزائر|Fait\s+à\s+Alger)', re.I)
SECTION = re.compile(r'^(?:مراسيم\s+(?:فردية|تنظيمية|رئاسية|تنفيذية)|قرارات\s*،?\s*مقررات\s*،?\s*آراء|قرارات|مقررات|آراء|إعلانات\s+وبلاغات|(?:DECRETS?|ARRETES?|DECISIONS?|AVIS|LOIS?|COMMUNICATIONS?|ANNONCES?)(?:\s+(?:INDIVIDUELS?|INDIVIDUELLES|REGLEMENTAIRES?))?(?:\s*,\s*[A-Z ]+)*|CONVENTIONS ET ACCORDS INTERNATIONAUX|ARRETES,? DECISIONS,? AVIS.*)\s*$')
def paragraphs(lines):
    out, cur = [], []
    for l in lines:
        l = l.strip()
        if not l: continue
        if SECTION.match(l) and len(l) < 70:
            if cur: out.append(' '.join(cur)); cur = []
            continue
        if cur and ((TITLE_LINE.match(l) and TITLE_HAS_DATE.search(l)) or SIGN.match(l)):
            out.append(' '.join(cur)); cur = []
        if SEP.match(l): 
            if cur: out.append(' '.join(cur)); cur = []
            continue
        if '....' in l or '…..' in l:
            if cur: out.append(' '.join(cur)); cur = []
            out.append(l); continue
        if cur and (NEWP.match(l) or END.search(cur[-1])):
            out.append(' '.join(cur)); cur = []
        cur.append(l)
    if cur: out.append(' '.join(cur))
    return out

def clean(text, lang, stats, pdf=None):
    t = unicodedata.normalize('NFKC', text)
    t = INVIS.sub('', t).replace('\u0640', '')
    if lang == 'ar':
        t = TASHKEEL.sub('', t).replace('\u06cc', 'ي').replace('\u06a9', 'ك')
        n0 = len(t); t = re.sub(r'(?<=\d)[ \t]*\n[ \t]*[-–][ \t]*\n[ \t]*(?=\d)', '-', t)
        stats['number_joins'] += len(re.findall(r'(?<=\d)[ \t]*\n[ \t]*[-–][ \t]*\n[ \t]*(?=\d)', unicodedata.normalize('NFKC', text)))
    t = t.replace('\r', '')
    lines = t.split('\n')
    lines, h, f = strip_header_footer(lines, lang, stats, pdf)
    if lang == 'ar':
        new = []
        for l in lines:
            l2, sw = swap_parens(l); stats['paren_swapped_lines'] += sw; new.append(l2)
        lines = new
    paras = paragraphs(lines)
    t = '\n'.join(re.sub(r'[ \t]+', ' ', p).strip() for p in paras)
    return t, h, f

# ---------------- classification (rules re-implemented on clean text) ----------------
LEGAL_AR = ['المادة', 'مرسوم', 'يرسم ما ياتي', 'قرار', 'قانون', 'بناء علي', 'الدستور', 'امر رقم', 'مقرر']
LEGAL_FR = ['Art.', 'Décret', 'DECRET', 'Arrêté', 'ARRETE', 'Vu ', 'Le Président', 'Loi', 'Ordonnance', 'DECISION']
# Contents pages of OCRed Arabic issues: the heading فهرس is often misread (فضرس) and the dot leaders become noise,
# so they passed as legal text and every entry turned into an empty "document".
AR_TOC_HEAD = re.compile(r'^\s*ف[هض]ر?س\s*$')
AR_BODY = re.compile(r'يرسم ما ياتي|يقرر(?:ون|ان)? ما ياتي|بناء علي|بموجب (?:مرسوم|قرار|مقرر)|ان (?:رئيس الجمهوريه|الوزير)|الماده (?:الاولي|\d+) ?:')
AR_ENTRY = re.compile(r'^(?:مرسوم|مراسيم|قرار|قانون|امر|مقرر|راي)\b.*(?:مورخ|مؤرخ)')
def is_ar_contents(t, page):
    if page > 3 or AR_BODY.search(nrm(t)): return False
    lines = [nrm(x) for x in t.split('\n') if x.strip()]
    return any(AR_TOC_HEAD.match(x) for x in lines[:8]) or sum(1 for x in lines if AR_ENTRY.match(x)) >= 4
def classify(t, lang, page):
    n = nrm(t) if lang == 'ar' else t
    head = n[:300]
    L = [x for x in t.split('\n') if x.strip()]
    leaders = sum(1 for x in L if '....' in x)
    digits = sum(ch.isdigit() for ch in t) / max(1, len(t))
    if page == 1 and re.search(r'joradp\.dz|الاشتراك|ABONNEMENT', n, re.I): return 'COVER'
    if lang == 'ar' and is_ar_contents(t, page): return 'TOC'
    if re.search(r'فهرس|SOMMAIRE|TABLE DES MATI', head, re.I) or (leaders >= 6 and leaders / max(1, len(L)) >= 0.3 and len(t) / max(1, len(L)) > 55 and not re.match(r'^(المادة|Art\.|Article)', n.strip()) and not re.search(r'التسميه الاجتماعيه|DIRECTION GENERALE DES IMPOTS|Raison sociale|الوضعيه الماليه', n[:500], re.I)): return 'TOC'
    if re.match(r'^(الملحق|ANNEXE|Annexe)', head.strip()): return 'ANNEX'
    words = n.split()
    top = collections.Counter(words).most_common(1)
    rep = top[0][1] / max(1, len(words)) if top else 0
    if digits > 0.22 or rep > 0.15 or leaders >= 8 or (len(L) > 25 and statistics.mean(len(x) for x in L) < 22): return 'TABLE'
    markers = sum(1 for m in (LEGAL_AR if lang == 'ar' else LEGAL_FR) if m in n)
    if markers >= 1 and len(t) > 400: return 'LEGAL_TEXT'
    if len(t) > 1200 and digits < 0.10 and leaders < 3 and statistics.mean(len(x) for x in L) > 45: return 'LEGAL_TEXT'   # continuation page
    return 'UNKNOWN'
RAG = {'COVER': 'EXCLUDE', 'TOC': 'METADATA_ONLY', 'LEGAL_TEXT': 'INCLUDE', 'ANNEX': 'INCLUDE', 'TABLE': 'REVIEW', 'UNKNOWN': 'REVIEW'}

def quality(t, lang):
    toks = re.findall(r'[\u0621-\u064A]+', t); n = len(toks) or 1
    ta0 = sum(1 for w in toks if w[0] == 'ة') / n
    rev = sum(t.count(p) for p in ['الجمهورية رئيس', 'على بناء', 'المالية وزير', 'يأتي ما يرسم'])
    return {'chars': len(t), 'ta_initial': round(ta0, 4), 'reversed_phrases': rev}

def main():
    stats = collections.Counter()
    prev = {}
    for l in open(R/'quality_reports/page_classification_v3.jsonl', encoding='utf-8'):
        x = json.loads(l); m = re.search(r'(arabe|francais)/(\d{4})/(JORADP_\d+)', x['source']); prev[('/'.join(m.groups()), x['page'])] = x['page_type_v3']
    rows = []
    raw = [json.loads(l) for l in open(R/'extracted_text/batch_50_v1.jsonl', encoding='utf-8')]
    by_pdf = collections.defaultdict(list)
    for x in raw:
        mm = re.search(r'(arabe|francais)/(\d{4})/(JORADP_\d+)', x['source']); by_pdf['/'.join(mm.groups())].append(unicodedata.normalize('NFKC', x['text']).replace('\u0640', ''))
    TEMPLATES.update(learn_templates(by_pdf))
    stats['templates_learned'] = sum(len(v) for v in TEMPLATES.values())
    for x in raw:
        m = re.search(r'(arabe|francais)/(\d{4})/(JORADP_\d+)', x['source'])
        pdf_id = '/'.join(m.groups()); lang = 'ar' if m.group(1) == 'arabe' else 'fr'
        ct, h, f = clean(x['text'], lang, stats, pdf_id)
        pt = classify(ct, lang, x['page'])
        q = quality(ct, lang)
        status = RAG[pt]
        if status == 'INCLUDE' and (q['chars'] < 300 or q['reversed_phrases'] > 2 or q['ta_initial'] > 0.03): status = 'REVIEW'
        rows.append({'pdf_id': pdf_id, 'year': int(m.group(2)), 'issue': m.group(3), 'language': lang.upper(), 'page': x['page'],
            'page_type': pt, 'rag_status': status, 'prev_page_type_v3': prev.get((pdf_id, x['page'])),
            'header_lines_removed': h, 'footer_lines_removed': f, 'quality': q,
            'raw_text': x['text'], 'cleaned_text': ct, 'cleaning_version': 'v3_from_batch_50'})
        stats['pages'] += 1; stats['raw_chars'] += len(x['text']); stats['clean_chars'] += len(ct)
    with open(R/'cleaned_text/pages_cleaned_v3.jsonl', 'w', encoding='utf-8') as out:
        for r in rows: out.write(json.dumps(r, ensure_ascii=False) + '\n')
    S = dict(stats)
    S['page_type'] = dict(collections.Counter(r['page_type'] for r in rows))
    S['rag_status'] = dict(collections.Counter(r['rag_status'] for r in rows))
    S['by_lang_rag'] = {f'{k[0]}|{k[1]}': v for k, v in collections.Counter((r['language'], r['rag_status']) for r in rows).items()}
    S['agree_with_v3'] = sum(1 for r in rows if r['prev_page_type_v3'] == r['page_type'])
    S['confusion_prev_vs_new'] = {f'{k[0]}->{k[1]}': v for k, v in collections.Counter((r['prev_page_type_v3'], r['page_type']) for r in rows).most_common()}
    ar = [r for r in rows if r['language'] == 'AR']
    S['ar_ta_initial_mean'] = round(statistics.mean([r['quality']['ta_initial'] for r in ar] or [0]), 5)
    S['ar_reversed_phrases_total'] = sum(r['quality']['reversed_phrases'] for r in ar)
    S['short_pages_lt300'] = sum(1 for r in rows if r['quality']['chars'] < 300)
    S['pages_no_header_removed'] = sum(1 for r in rows if r['header_lines_removed'] == 0 and r['page'] != 1)
    json.dump(S, open(R/'analysis/clean_v3_stats.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(S, ensure_ascii=False, indent=1))
if __name__ == '__main__': main()
