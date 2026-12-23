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
    @classmethod
    def load(cls, chunks_path=None, index_dir=None, load_model=True):
        chunks_path, index_dir = Path(chunks_path or config.CHUNKS_PATH), Path(index_dir or config.INDEX_DIR)
        man = json.load(open(index_dir/'index_manifest.json'))
        chunks = [json.loads(l) for l in open(chunks_path, encoding='utf-8') if l.strip()]
        if hashlib.md5(open(chunks_path, 'rb').read()).hexdigest() != man['chunks_md5']:
            raise IndexMismatchError(f'Index {index_dir.name} was built from a different chunk file (md5 mismatch). Rebuild; never mix versions.')
        ids = json.load(open(index_dir/'chunk_ids.json'))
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
    def search(self, query, k_docs=5, filters=None, mode='hybrid', chunks_per_doc=3, language=None):
        filters = filters or {}; info = analyse_query(query); lang = language or filters.get('language') or info['language'] or 'AR'
        idx = self.lang_idx[lang]; keep, notes = self._allowed(lang, info, filters)
        num = norm_number(filters.get('document_number') or info['document_number']); num_matched = False
        if num:
            nk = np.array([norm_number(self.chunks[i].get('document_number')) == num for i in idx])
            if nk.any(): keep &= nk; num_matched = True; notes.append(f'document number {num} matched by metadata')
            else: notes.append(f'document number {num} not present in the indexed corpus; ranking without number filter')
        art = canon_article(filters.get('article_number') or info['article_number'])
        if art and num_matched:        # exact lookup "article N of decree X": return that article only (all its parts)
            ak = np.array([self.chunks[i]['unit_type'] == 'ARTICLE' and canon_article(self.chunks[i].get('article_number')) == art for i in idx])
            if (keep & ak).any(): keep &= ak; notes.append(f'article {art} of document {num} matched by metadata')
            else: notes.append(f'article {art} not found in document {num}; returning other chunks of the document')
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
        return {'query': query, 'analysis': info, 'language_used': lang, 'mode': mode, 'notes': notes, 'documents': docs[:k_docs], 'chunks': flat}
