"""Arabic / French text processing, language detection and query analysis (no external NLP deps)."""
import re, unicodedata
AR_CH = re.compile(r'[\u0600-\u06FF]'); LAT_CH = re.compile(r'[A-Za-zÀ-ÿ]')
TASHKEEL = re.compile('[\u064B-\u065F\u0670\u0640]')
AR_STOP = set('في من على الى إلى عن ان أن إن التي الذي الذين هذا هذه ذلك تلك هو هي هم كما او أو ثم قد لا ما لم لن كل بعد قبل عند حتى اذا إذا كان كانت يكون تكون بين مع غير هناك وفق طبقا لدى حيث اي أي ماذا ما هي هل كيف متى اين أين'.split())
FR_STOP = set("le la les un une des du de d l au aux et ou en à a dans par pour sur sous avec sans est sont été être ce cet cette ces se sa son ses leur leurs qui que quoi dont où quel quelle quels quelles ne pas plus il elle ils elles on nous vous je tu y est comment quand pourquoi que qu quelles quel".split())
def detect_language(text):
    a, l = len(AR_CH.findall(text)), len(LAT_CH.findall(text))
    return None if a + l == 0 else ('AR' if a >= l else 'FR')
def _digits(t): return t.translate(str.maketrans('٠١٢٣٤٥٦٧٨٩', '0123456789'))
def norm_ar(t):
    t = _digits(unicodedata.normalize('NFKC', t)); t = TASHKEEL.sub('', t)
    t = re.sub('[أإآٱ]', 'ا', t).replace('ى', 'ي').replace('ة', 'ه')
    return t
def _strip_ar(w):
    for p in ('وبال', 'وال', 'بال', 'كال', 'فال', 'لل', 'ال'):
        if w.startswith(p) and len(w) - len(p) >= 2: return w[len(p):]
    if w.startswith('و') and len(w) > 4: return w[1:]
    return w
def strip_accents(t): return ''.join(c for c in unicodedata.normalize('NFD', t) if unicodedata.category(c) != 'Mn')
NUM_RE = re.compile(r'(?<!\d)(\d{2,4})\s*[-–/]\s*(\d{1,4})(?!\d)')
def tokenize(text, lang):
    toks = []
    for m in NUM_RE.finditer(_digits(text)): toks.append(f'n:{int(m.group(1))}-{int(m.group(2))}')   # '25-05' == '25-5'
    if lang == 'AR':
        t = norm_ar(text)
        for w in re.findall(r'[\u0621-\u064A]+|\d+', t):
            if w in AR_STOP or norm_ar(w) in AR_STOP or (len(w) < 2 and not w.isdigit()): continue
            toks.append(_strip_ar(w))
    else:
        t = strip_accents(text.lower())
        for w in re.findall(r"[a-z]+|\d+", t):
            if w in FR_STOP or (len(w) < 2 and not w.isdigit()): continue
            if len(w) > 4 and w.endswith('s'): w = w[:-1]
            toks.append(w)
    return toks
TYPE_PATTERNS = [   # explicit phrases only; generic words never trigger a filter
 (re.compile(r'(?:ال)?مرسوم\s+(?:ال)?تنفيذي|décret\s+ex[ée]cutif', re.I), {'executive_decree', 'executive_decrees'}),
 (re.compile(r'(?:ال)?مرسوم\s+(?:ال)?رئاسي|décret\s+pr[ée]sidentiel', re.I), {'presidential_decree', 'presidential_decrees'}),
 (re.compile(r'قرار\s+وزاري\s+مشترك|arrêté\s+interminist[ée]riel', re.I), {'joint_ministerial_order'}),
 (re.compile(r'قانون\s+عضوي|loi\s+organique', re.I), {'organic_law'}),
]
def _ordinals():
    """Spelled-out article numbers (1-99 Arabic, 1-20 French) -> digits. Arabic keys are in norm_ar() form."""
    u = 'الاولي الثانيه الثالثه الرابعه الخامسه السادسه السابعه الثامنه التاسعه العاشره'.split()
    ar = {w: i for i, w in enumerate(u, 1)}
    units = ['الحاديه'] + u[1:9]
    for i, w in enumerate(units, 1):
        ar[f'{w} عشره'] = 10 + i
    for t, name in enumerate('عشر ثلاث اربع خمس ست سبع ثمان تسع'.split(), 2):
        for suf in ('ون', 'ين'):
            ten = ('ال' + name + suf) if name != 'عشر' else 'العشر' + suf
            ar[ten] = t * 10
            for i, w in enumerate(units, 1): ar[f'{w} و{ten}'] = t * 10 + i
    fr = 'premier deuxieme troisieme quatrieme cinquieme sixieme septieme huitieme neuvieme dixieme onzieme douzieme treizieme quatorzieme quinzieme seizieme'.split()
    fr = {w: i for i, w in enumerate(fr, 1)}; fr.update({'premiere': 1, 'second': 2, 'seconde': 2, 'vingtieme': 20})
    return ar, fr
ORD_AR, ORD_FR = _ordinals()
def _alt(d): return '|'.join(sorted(d, key=len, reverse=True))
# Both are applied to normalised text (see analyse_query).
ART_AR = re.compile(rf'ماده\s*(?:رقم\s*)?((?:{_alt(ORD_AR)})(?!\w)|\d+)(\s*مكرر(?:\s*\d+)?)?')
ART_FR = re.compile(rf'\b(?:article|art\.?)\s*(?:n[°o]\s*)?(1er|(?:{_alt(ORD_FR)})\b|\d+)(\s+(?:bis|ter|quater)\b)?')
YEAR_RE = re.compile(r'(?<!\d)(19[6-9]\d|20[0-3]\d)(?!\d)')
META_FIELDS = {   # field -> trigger stems (matched on the normalised query)
    'title': {'AR': ('عنوان',), 'FR': ('titre', 'intitule', 'objet')}, 'date': {'AR': ('تاريخ',), 'FR': ('date',)}, 'language': {'AR': ('لغه', 'لغت', 'لغات'), 'FR': ('langue',)},
    'source': {'AR': ('مصدر',), 'FR': ('source', 'provenance')}, 'issue': {'AR': ('عدد الجريده', 'رقم الجريده'), 'FR': ('numero du jo', 'journal officiel n')},
    'year': {'AR': ('سنه النشر',), 'FR': ('annee de publication',)}, 'institution': {'AR': ('المؤسسه', 'الجهه', 'الوزاره'), 'FR': ('institution', 'ministere', 'organisme')},
    'pages': {'AR': ('صفحه', 'صفحات'), 'FR': ('page',)}, 'type': {'AR': ('نوع',), 'FR': ('nature', 'type de')}}
META_ALL = {'AR': ('بيانات', 'معلومات', 'ميتاداتا'), 'FR': ('metadonnees', 'informations', 'fiche', 'metadata')}
def analyse_query(q):
    q0 = _digits(q); lang = detect_language(q)
    info = {'language': lang, 'document_number': None, 'article_number': None, 'document_types': None, 'year': None, 'intent': None, 'metadata_fields': []}
    m = NUM_RE.search(q0)
    if m: info['document_number'] = f'{int(m.group(1)):02d}-{int(m.group(2)):02d}' if int(m.group(1)) < 100 else f'{int(m.group(1))}-{int(m.group(2))}'
    for pat, types in TYPE_PATTERNS:
        if pat.search(q): info['document_types'] = types; break
    a = ART_AR.search(norm_ar(q)) if lang == 'AR' else ART_FR.search(strip_accents(q0.lower()))
    if a: info['article_number'] = canon_article(a.group(1) + (' ' + a.group(2).strip() if a.group(2) else ''))
    y = YEAR_RE.search(q0)
    if y and not (m and y.group(1) in m.group(0)): info['year'] = int(y.group(1))
    qn = norm_ar(q) if lang == 'AR' else strip_accents(q0.lower())
    fields = [f for f, pats in META_FIELDS.items() if any(t in qn for t in pats.get(lang or 'AR', ()))]
    if any(t in qn for t in META_ALL.get(lang or 'AR', ())): fields = list(META_FIELDS)
    info['metadata_fields'] = fields
    # "show title / date / language / source of decree N": a document-level request, not a request for its text
    if info['document_number'] and not info['article_number'] and fields: info['intent'] = 'metadata'
    return info
def canon_article(a):
    """Canonical form of an article number so that metadata ('1er', 'الأولى', 'premier', '1') and queries compare equal.
    'مكرر'/'bis' suffixes (and their digit) are kept: '5 مكرر 1' != '5 مكرر'."""
    if a is None: return None
    s = re.sub(r'\s+', ' ', _digits(str(a))).strip().lower()
    s = re.sub(r'(مكرر)\s*(\d)', r'\1 \2', s)
    m = re.match(r'(.*?)(\s+(?:مكرر|bis|ter|quater)(?:\s+\d+)?)?$', s)
    base, suffix = m.group(1), m.group(2) or ''
    n = 1 if base == '1er' else ORD_AR.get(norm_ar(base), ORD_FR.get(strip_accents(base)))
    return (str(n) if n else base) + suffix or None
def number_year(number):
    """Enactment year encoded in a document number like '25-05' -> 2025. None if no number."""
    if not number: return None
    yy = int(number.split('-')[0]); return yy if yy > 999 else (2000 + yy if yy <= 40 else 1900 + yy)
def norm_number(n):
    m = NUM_RE.search(_digits(str(n))) if n else None
    return f'{int(m.group(1))}-{int(m.group(2))}' if m else None
