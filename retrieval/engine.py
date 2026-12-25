"""Hybrid retrieval engine: BM25 (own, sparse-vectorised) + dense (MiniLM) + RRF, strict language filter,
document-level aggregation, duplicate suppression, verified citations, index/chunk version guard."""
import json, hashlib, re, math, collections, sys
from pathlib import Path
import numpy as np
from scipy import sparse
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config
from retrieval.textproc import tokenize, analyse_query, number_year, norm_number, detect_language, canon_article

TYPE_AR = {'presidential_decree': 'مرسوم رئاسي', 'presidential_decrees': 'مراسيم رئاسية', 'executive_decree': 'مرسوم تنفيذي', 'executive_decrees': 'مراسيم تنفيذية',
           'legislative_decree': 'مرسوم تشريعي', 'organic_law': 'قانون عضوي', 'law': 'قانون', 'ordinance': 'أمر', 'joint_ministerial_order': 'قرار وزاري مشترك',
           'order': 'قرار', 'orders': 'قرارات', 'decision': 'مقرر', 'decisions': 'مقررات', 'opinion': 'رأي', 'other': 'نص قانوني', 'decree': 'مرسوم'}
TYPE_FR = {'presidential_decree': 'Décret présidentiel', 'presidential_decrees': 'Décrets présidentiels', 'executive_decree': 'Décret exécutif', 'executive_decrees': 'Décrets exécutifs',
           'legislative_decree': 'Décret législatif', 'organic_law': 'Loi organique', 'law': 'Loi', 'ordinance': 'Ordonnance', 'joint_ministerial_order': 'Arrêté interministériel',
           'order': 'Arrêté', 'orders': 'Arrêtés', 'decision': 'Décision', 'decisions': 'Décisions', 'opinion': 'Avis', 'other': 'Texte juridique', 'decree': 'Décret'}
class IndexMismatchError(RuntimeError): pass

DATE_RE = {'AR': re.compile(r'الموافق\s*(\d{1,2}\s*\S+(?:\s+\S+)?\s+سنة\s*\d{4})'),
           'FR': re.compile(r'correspondant\s+au\s+((?:1er|\d{1,2})\s+\S+\s+\d{4})', re.I)}
ART_HEAD = re.compile(r'^\s*(?:الماد\s*ة\s*\S+(?:\s*مكرر(?:\s*\d+)?)?|(?:Article|Art\.)\s*\S+(?:\s+(?:bis|ter|quater))?)\s*[.:：\-–—]*', re.I)
MAX_DOC_CHUNKS = 8

INST_RE = {'AR': re.compile(r'(?:يوضع|توضع|موضوع[ةه]?)\s+تحت\s+تصرف\s+(.+?)\s*[.،]?\s*$', re.S), 'FR': re.compile(r"mis(?:e|es)?\s+à\s+la\s+disposition\s+(?:du|de la|de l'|des)\s*(.+?)\s*\.?\s*$", re.I | re.S)}
def document_metadata(chunks):
    """Metadata of one document from its chunks. A value that cannot be read is None, never guessed."""
    c = chunks[0]; lang = c['language']; m = DATE_RE[lang].search(c['document_title']); parts = c['pdf_id'].split('/')
    pages = sorted({p for x in chunks for p in (x.get('source_pages') or [])})
    return {'document_id': c['document_id'], 'title': c['document_title'], 'number': c.get('document_number'),
            'type': (TYPE_AR if lang == 'AR' else TYPE_FR).get(c['document_type']), 'date': m.group(1) if m else None,
            'language': lang, 'issue': parts[-1], 'publication_year': parts[1] if parts[1].isdigit() else None,
            'pages': f'{pages[0]}–{pages[-1]}' if len(pages) > 1 else (str(pages[0]) if pages else None),
            'institution': (lambda mm: mm.group(1).strip() if mm else None)(INST_RE[lang].search(' '.join(c['document_title'].split()))),
            'source_pdf': c['pdf_id'] + '.pdf', 'validation_status': c.get('validation_status')}

def index_text(c):
    """Text that is embedded / BM25-indexed. chunk_text itself stays untouched."""
    t = (TYPE_AR if c['language'] == 'AR' else TYPE_FR).get(c['document_type'], '')
    head = f"{t} {c.get('document_number') or ''} — {c['document_title'][:200]}"
    if c['unit_type'] == 'ARTICLE' and c.get('article_number'): head += f" | {'المادة' if c['language'] == 'AR' else 'Article'} {c['article_number']}"
    if c['unit_type'] == 'TABLE': head += ' | ' + ('جدول' if c['language'] == 'AR' else 'Tableau')
    return head + '\n' + c['chunk_text']

def make_citation(c):
    lang = c['language']; pages = c.get('source_pages') or []
    pg = (f"{pages[0]}" if len(pages) == 1 else f"{pages[0]}–{pages[-1]}") if pages else None
    tname = (TYPE_AR if lang == 'AR' else TYPE_FR).get(c['document_type'], '')
    issue = c['pdf_id'].split('/')[-1]; folder = c['pdf_id'].split('/')[1]
    art = c.get('article_number') if c['unit_type'] == 'ARTICLE' else None
    parts = []
    if lang == 'AR':
        parts.append(f"{tname} رقم {c['document_number']}" if c.get('document_number') else f"{tname} (بدون رقم في العنوان)")
        parts.append(f"المادة {art}" if art else ('جدول ملحق' if c['unit_type'] == 'TABLE' else ('المادة: غير محددة' if c['unit_type'] != 'ARTICLE' else 'المادة: غير محددة')))
        parts.append(f"الجريدة الرسمية {issue} ({folder})" + (f"، ص {pg}" if pg else '، الصفحة غير محددة'))
    else:
        parts.append(f"{tname} n° {c['document_number']}" if c.get('document_number') else f"{tname} (sans numéro dans le titre)")
        parts.append(f"Article {art}" if art else ('Tableau annexé' if c['unit_type'] == 'TABLE' else 'Article non déterminé'))
        parts.append(f"JORADP {issue} ({folder})" + (f", p. {pg}" if pg else ', page non déterminée'))
    out = {'formatted': ' — '.join(parts), 'document_id': c['document_id'], 'document_title': c['document_title'], 'document_number': c.get('document_number'),
           'document_type': c['document_type'], 'language': lang, 'article_number': art, 'unit_type': c['unit_type'], 'source_pdf': c['pdf_id'] + '.pdf',
           'pages': pages, 'page_verified': c.get('page_verified', False), 'directory_year': int(folder) if folder.isdigit() else None}
    if c['unit_type'] == 'TABLE': out['table_link_status'] = c.get('table_link_status')
    return out

class _BM25:
    def __init__(self, token_lists, k1=1.5, b=0.75):
        self.vocab = {}; rows, cols, vals = [], [], []
        dl = np.array([len(t) for t in token_lists], dtype=np.float32); avg = dl.mean() if len(dl) else 1.0
        for i, toks in enumerate(token_lists):
            for w, tf in collections.Counter(toks).items():
                j = self.vocab.setdefault(w, len(self.vocab)); rows.append(i); cols.append(j); vals.append(tf)
        tf = sparse.csr_matrix((vals, (rows, cols)), shape=(len(token_lists), len(self.vocab)), dtype=np.float32)
        df = np.asarray((tf > 0).sum(axis=0)).ravel(); idf = np.log(1 + (len(token_lists) - df + 0.5) / (df + 0.5)).astype(np.float32)
        tf = tf.tocoo(); denom = tf.data + k1 * (1 - b + b * dl[tf.row] / avg)
        self.W = sparse.csc_matrix((idf[tf.col] * tf.data * (k1 + 1) / denom, (tf.row, tf.col)), shape=tf.shape)
    def scores(self, q_tokens):
        ids = [self.vocab[w] for w in set(q_tokens) if w in self.vocab]
        return np.asarray(self.W[:, ids].sum(axis=1)).ravel() if ids else np.zeros(self.W.shape[0], dtype=np.float32)

class Engine:
    def __init__(self, chunks, embeddings, model=None):
        self.chunks = chunks; self.emb = embeddings; self._model = model
        self.lang_idx = {l: np.array([i for i, c in enumerate(chunks) if c['language'] == l]) for l in ('AR', 'FR')}
        self.bm25 = {l: _BM25([tokenize(index_text(chunks[i]), l) for i in idx]) for l, idx in self.lang_idx.items()}
        self.by_id = {c['chunk_id']: i for i, c in enumerate(chunks)}
        self.by_number = collections.defaultdict(list)
        for i, c in enumerate(chunks):
            n = norm_number(c.get('document_number'))
            if n: self.by_number[n].append(i)
    @classmethod
    def load(cls, chunks_path=None, index_dir=None, load_model=True):
        chunks_path, index_dir = Path(chunks_path or config.CHUNKS_PATH), Path(index_dir or config.INDEX_DIR)
        man = json.loads((index_dir/'index_manifest.json').read_text(encoding='utf-8'))
        with open(chunks_path, encoding='utf-8') as f: chunks = [json.loads(l) for l in f if l.strip()]
        with open(chunks_path, 'rb') as f: digest = hashlib.file_digest(f, 'md5').hexdigest()
        if digest != man['chunks_md5']:
            raise IndexMismatchError(f'Index {index_dir.name} was built from a different chunk file (md5 mismatch). Rebuild; never mix versions.')
        ids = json.loads((index_dir/'chunk_ids.json').read_text(encoding='utf-8'))
        if ids != [c['chunk_id'] for c in chunks]: raise IndexMismatchError('chunk_id order differs between index and chunk file')
        emb = np.load(index_dir/'embeddings.npy')
        if emb.shape != (len(chunks), man['dim']) or not np.isfinite(emb).all(): raise IndexMismatchError('embedding matrix invalid')
        eng = cls(chunks, emb); eng.manifest = man; eng._load_model = load_model
        return eng
    @property
    def model(self):
        if self._model is None:
            import os; os.environ.setdefault('HF_HUB_OFFLINE', '1')
            from sentence_transformers import SentenceTransformer
            self._model = SentenceTransformer(config.EMBED_MODEL, device='cpu'); self._model.max_seq_length = config.EMBED_MAX_SEQ
        return self._model
    def _allowed(self, lang, info, filters):
        idx = self.lang_idx[lang]; keep = np.ones(len(idx), dtype=bool); notes = []
        types = filters.get('document_types') or info['document_types']
        if types: keep &= np.array([self.chunks[i]['document_type'] in types for i in idx])
        yr = filters.get('year') or info['year']
        if yr:
            ky = np.array([number_year(self.chunks[i].get('document_number')) == yr for i in idx])
            if ky.any(): keep &= ky; notes.append(f'year {yr} filter applied via document-number prefix (documents without number excluded)')
            else: notes.append(f'year {yr} requested but no numbered document matches; filter NOT applied')
        if filters.get('table_only'): keep &= np.array([self.chunks[i]['unit_type'] == 'TABLE' for i in idx])
        if filters.get('exclude_tables'): keep &= np.array([self.chunks[i]['unit_type'] != 'TABLE' for i in idx])
        return keep, notes
    def _lookup(self, query, info, lang, num, art, filters, k_docs):
        """Lookup by document number (and article). Exact metadata match only: no ranking fallback, no embedding model."""
        res = {'query': query, 'analysis': info, 'language_used': lang, 'mode': 'metadata_lookup', 'notes': [], 'documents': [], 'chunks': [],
               'status': 'document_not_found', 'other_languages': [], 'evidence_language': lang}
        everywhere = self.by_number.get(num, [])
        ids = [i for i in everywhere if self.chunks[i]['language'] == lang]
        if not ids:
            res['other_languages'] = sorted({self.chunks[i]['language'] for i in everywhere})
            if not res['other_languages']:
                res['notes'].append(f'document number {num} not present in the indexed corpus'); return res
            res['evidence_language'] = res['other_languages'][0]; ids = [i for i in everywhere if self.chunks[i]['language'] == res['evidence_language']]
            res['notes'].append(f"document number {num} is not indexed in {lang}; showing the {res['evidence_language']} text")
        types = filters.get('document_types') or info['document_types']
        if types:
            typed = [i for i in ids if self.chunks[i]['document_type'] in types]
            if typed: ids = typed
            else: res['notes'].append(f'number {num} exists under another document type than the one requested')
        by_doc = collections.OrderedDict()
        for i in ids: by_doc.setdefault(self.chunks[i]['document_id'], []).append(i)
        res['notes'].append(f'document number {num} matched by metadata')
        if len(by_doc) > 1: res['notes'].append(f'{len(by_doc)} documents carry number {num}; check the type and title of each')
        res['status'] = 'article_not_found' if art else 'document'
        ev = res['evidence_language']
        bm = None if art else self.bm25[ev].scores(tokenize(query, ev))
        pos = None if art else {int(i): j for j, i in enumerate(self.lang_idx[ev])}
        for did, members in by_doc.items():
            meta = document_metadata([self.chunks[i] for i in members])
            if art:
                sel = [i for i in members if self.chunks[i]['unit_type'] == 'ARTICLE' and canon_article(self.chunks[i].get('article_number')) == art]
                if not sel: continue
                if not any(ART_HEAD.sub('', self.chunks[i]['chunk_text']).strip() for i in sel):
                    res['status'] = 'article_empty' if res['status'] != 'article_found' else res['status']; continue
                res['status'] = 'article_found'
            else:
                sel = [i for i in members if self.chunks[i]['chunk_text'].strip()]
                if filters.get('table_only'): sel = [i for i in sel if self.chunks[i]['unit_type'] == 'TABLE']
                if len(sel) > MAX_DOC_CHUNKS:
                    res['notes'].append(f'{did}: showing {MAX_DOC_CHUNKS} of {len(sel)} parts')
                    sel = sorted(sorted(sel, key=lambda i: -bm[pos[i]])[:MAX_DOC_CHUNKS])
                if not sel: continue
            hits = [{'chunk_id': self.chunks[i]['chunk_id'], 'score': 1.0, 'bm25_score': 0.0, 'dense_cosine': None, 'text': self.chunks[i]['chunk_text'],
                     'unit_type': self.chunks[i]['unit_type'], 'citation': make_citation(self.chunks[i])} for i in sel]
            res['documents'].append({'document_id': did, 'doc_score': 1.0, 'title': meta['title'], 'document_number': meta['number'],
                                     'document_type': self.chunks[members[0]]['document_type'], 'metadata': meta, 'chunks': hits})
        res['documents'] = res['documents'][:k_docs]
        res['chunks'] = [h for d in res['documents'] for h in d['chunks']]
        if art: res['notes'].append(f"article {art} of document {num}: {res['status']}")
        return res
    def search(self, query, k_docs=5, filters=None, mode='hybrid', chunks_per_doc=3, language=None):
        filters = filters or {}; info = analyse_query(query); lang = language or filters.get('language') or info['language'] or 'AR'
        num = norm_number(filters.get('document_number') or info['document_number'])
        art = canon_article(filters.get('article_number') or info['article_number'])
        if num: return self._lookup(query, info, lang, num, art, filters, k_docs)
        idx = self.lang_idx[lang]; keep, notes = self._allowed(lang, info, filters)
        qtok = tokenize(query, lang); bm = self.bm25[lang].scores(qtok)
        bm_m = np.where(keep, bm, -1.0); dn = None
        if mode in ('hybrid', 'dense'):
            qv = self.model.encode([query], normalize_embeddings=True)[0]; dn = self.emb[idx] @ qv; dn = np.where(keep, dn, -2.0)
        fused = collections.defaultdict(float); ranks = {}
        if mode in ('hybrid', 'bm25'):
            for r, j in enumerate([j for j in np.argsort(-bm_m)[:config.CANDIDATES] if bm_m[j] > 0]):
                fused[j] += 1 / (config.RRF_K + r + 1); ranks.setdefault(j, {})['bm25_rank'] = r + 1
        if dn is not None:
            for r, j in enumerate([j for j in np.argsort(-dn)[:config.CANDIDATES] if dn[j] > -1.5]):
                fused[j] += 1 / (config.RRF_K + r + 1); ranks.setdefault(j, {})['dense_rank'] = r + 1
        if art:
            for j in fused:
                c = self.chunks[idx[j]]
                if c['unit_type'] == 'ARTICLE' and canon_article(c.get('article_number')) == art: fused[j] += 0.02
        seen, per_doc = set(), collections.OrderedDict()
        for j, s in sorted(fused.items(), key=lambda kv: -kv[1]):
            c = self.chunks[idx[j]]; h = hashlib.md5(re.sub(r'\s+', ' ', c['chunk_text']).encode()).hexdigest()
            if h in seen: continue
            seen.add(h)
            per_doc.setdefault(c['document_id'], []).append({'chunk_id': c['chunk_id'], 'score': round(s, 5), 'bm25_score': round(float(bm[j]), 3),
                'dense_cosine': round(float(self.emb[idx[j]] @ qv), 4) if dn is not None else None, **ranks.get(j, {}), 'text': c['chunk_text'],
                'unit_type': c['unit_type'], 'citation': make_citation(c)})
        docs = []
        for did, hits in per_doc.items():
            sc = hits[0]['score'] + (0.3 * hits[1]['score'] if len(hits) > 1 else 0)
            docs.append({'document_id': did, 'doc_score': round(sc, 5), 'title': hits[0]['citation']['document_title'], 'document_number': hits[0]['citation']['document_number'],
                         'document_type': hits[0]['citation']['document_type'], 'chunks': hits[:chunks_per_doc]})
        docs.sort(key=lambda d: -d['doc_score'])
        flat = [h for d in docs[:k_docs] for h in d['chunks']]
        return {'query': query, 'analysis': info, 'language_used': lang, 'mode': mode, 'notes': notes, 'documents': docs[:k_docs], 'chunks': flat, 'status': 'ranked', 'other_languages': []}
