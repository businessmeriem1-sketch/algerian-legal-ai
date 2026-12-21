"""Algerian Legal AI — Streamlit MVP. Run: streamlit run app.py"""
import json, csv, re, sys, collections, html
from pathlib import Path
import streamlit as st
ROOT = Path(__file__).resolve().parent; sys.path.insert(0, str(ROOT))
import config
from retrieval.engine import Engine, TYPE_AR, TYPE_FR, IndexMismatchError
from retrieval.textproc import detect_language, number_year
from rag import pipeline as P

st.set_page_config(page_title='Algerian Legal AI', page_icon='⚖️', layout='wide')
st.markdown("""<style>
.rtl{direction:rtl;text-align:right;font-family:'Noto Naskh Arabic','Geeza Pro','Arial',sans-serif;font-size:1.05rem;line-height:1.9}
.ltr{direction:ltr;text-align:left;line-height:1.6}
.cite{background:#f1f5f9;border-radius:6px;padding:4px 10px;font-size:.85rem;color:#0f172a;display:inline-block;margin:2px 0}
.badge{border-radius:10px;padding:2px 10px;font-size:.8rem;color:white}
.warn{background:#fff7ed;border-left:4px solid #f97316;padding:6px 12px;margin:6px 0;border-radius:4px}
.cov{background:#fef2f2;border:1px solid #fecaca;padding:8px 14px;border-radius:8px}
@media (max-width:700px){.rtl{font-size:1rem}}</style>""", unsafe_allow_html=True)

def block(text, lang=None, cls_extra=''):
    lang = lang or detect_language(text) or 'FR'
    st.markdown(f"<div class='{'rtl' if lang == 'AR' else 'ltr'} {cls_extra}'>{html.escape(text).replace(chr(10), '<br>')}</div>", unsafe_allow_html=True)

@st.cache_resource(show_spinner='Loading index…')
def get_engine():
    try: return Engine.load(), None
    except (IndexMismatchError, FileNotFoundError) as e: return None, str(e)
@st.cache_data
def corpus_stats():
    docs = [json.loads(l) for l in open(config.DOCS_PATH, encoding='utf-8') if l.strip()]
    ch = [json.loads(l) for l in open(config.CHUNKS_PATH, encoding='utf-8') if l.strip()]
    total = sum(1 for _ in open(config.MANIFEST_CSV, encoding='utf-8')) - 1
    pdfs = {d['pdf_id'] for d in docs}
    return docs, ch, total, pdfs

eng, err = get_engine()
docs, chunks, total_pdfs, pdfs = corpus_stats()
st.title('⚖️ Algerian Legal AI')
st.markdown(f"<div class='cov'><b>Couverture actuelle / التغطية الحالية :</b> {len(pdfs)} PDF sur {total_pdfs:,} ({100 * len(pdfs) / total_pdfs:.2f} %) — Journal officiel 2025 uniquement / "
            f"الجريدة الرسمية لسنة 2025 فقط. Les réponses ne couvrent PAS l'ensemble de l'archive 1962-2025.</div>", unsafe_allow_html=True)
if err: st.error(f'Index invalide : {err}'); st.stop()
llm = P.Ollama(); llm_models = llm.models()
with st.sidebar:
    st.header('Génération / التوليد')
    opts = ['(none — extractive evidence only)'] + (llm_models or [])
    pick = st.selectbox('Ollama model', opts, help='No model is assumed. Without a model the app only shows retrieved evidence with citations.')
    llm.model = '' if pick.startswith('(none') else pick
    st.caption(f'Ollama: {llm.status()}')
    st.caption(f"Index: {eng.manifest['index_version']} · {eng.manifest['n_chunks']} chunks · {eng.manifest['model'].split('/')[-1]}")

def show_hit(h, lang, i=None):
    c = h['citation']; st.markdown(f"<span class='cite'>{html.escape(c['formatted'])}</span>", unsafe_allow_html=True)
    if c.get('table_link_status') in ('review_required',): st.markdown("<div class='warn'>Table: association with the document needs review / الجدول يحتاج مراجعة الارتباط</div>", unsafe_allow_html=True)
    block(h['text'], lang)

tab_chat, tab_search, tab_src, tab_dash = st.tabs(['💬 Legal AI Chat', '🔎 Legal Search', '📄 Sources & Citations', '📊 Dashboard'])
with tab_chat:
    if 'history' not in st.session_state: st.session_state.history = []
    for m in st.session_state.history:
        with st.chat_message(m['role']):
            if m['role'] == 'user': block(m['content'])
            else: render = m['data']; block(render['answer'], render['language'])
    q = st.chat_input('Posez une question juridique / اطرح سؤالا قانونيا')
    if q:
        with st.chat_message('user'): block(q)
        with st.spinner('…'): a = P.answer(q, eng, llm=llm)
        with st.chat_message('assistant'):
            color = {'abstained': '#b91c1c', 'extractive_evidence_only': '#0369a1', 'llm_grounded': '#15803d'}[a['mode']]
            st.markdown(f"<span class='badge' style='background:{color}'>{a['mode']}</span>", unsafe_allow_html=True)
            block(a['answer'], a['language'])
            for w in [x for x in a['assessment'] if x.startswith('LOW_CONFIDENCE')]: st.markdown(f"<div class='warn'>{html.escape(w)}</div>", unsafe_allow_html=True)
            if a['mode'] == 'abstained': st.caption('Reason: ' + '; '.join(a['assessment']))
            for e in a['evidence']:
                with st.expander(f"[{e['ref']}] {e['citation']['formatted']}"): block(e['text'], a['language'])
            if a.get('llm_rejected_reasons'): st.warning('LLM answer rejected by the verifier: ' + '; '.join(a['llm_rejected_reasons']))
        st.session_state.history += [{'role': 'user', 'content': q}, {'role': 'assistant', 'data': a}]
with tab_search:
    c1, c2, c3, c4 = st.columns([3, 1, 1, 1])
    query = c1.text_input('Keywords / document number / كلمات مفتاحية', key='sq'); lang_f = c2.selectbox('Language', ['auto', 'AR', 'FR']); mode = c3.selectbox('Mode', ['hybrid', 'bm25', 'dense'])
    types = sorted({d['document_type'] for d in docs}); tsel = c4.multiselect('Document type', types)
    c5, c6, c7 = st.columns(3); numf = c5.text_input('Document number (e.g. 25-05)'); yr = c6.text_input('Year of enactment (from document number)', help='Derived from the number prefix (25-05 → 2025). Documents without a number are excluded when set. The PDF folder year is NOT a legal date.')
    only_tab = c7.checkbox('Tables only')
    if query:
        f = {}
        if lang_f != 'auto': f['language'] = lang_f
        if tsel: f['document_types'] = set(tsel)
        if numf.strip(): f['document_number'] = numf.strip()
        if yr.strip().isdigit(): f['year'] = int(yr)
        if only_tab: f['table_only'] = True
        r = eng.search(query, k_docs=8, filters=f, mode=mode)
        for n in r['notes']: st.info(n)
        st.caption(f"language={r['language_used']} · detected: {json.dumps({k: (sorted(v) if isinstance(v, set) else v) for k, v in r['analysis'].items() if v})}")
        for d in r['documents']:
            with st.expander(f"{d['document_type']} {d['document_number'] or ''} — {d['title'][:110]} · score {d['doc_score']}"):
                for h in d['chunks']: show_hit(h, r['language_used']); st.divider()
with tab_src:
    pick = st.text_input('Document id or number (e.g. arabe_2025_JORADP_02_D002 or 25-05)')
    if pick:
        m = [d for d in docs if d['document_id'] == pick or d['number'] == pick.strip()]
        for d in m[:6]:
            st.subheader(f"{d['document_id']}  ·  {d['document_type']}  ·  {d['number'] or 'no number'}"); block(d['title'], d['language'])
            st.caption(f"source PDF: {d['pdf_id']}.pdf · pages {d['start_page']}–{d['end_page']} · validation: {d['validation_status']} (automatic, not reviewed by a human)")
            for c in [x for x in chunks if x['document_id'] == d['document_id']]:
                label = f"{c['unit_type']} {c['article_number'] or ''} · part {c['part_number']}/{c['part_total']} · pages {c['source_pages']}" + (f" · table link: {c['table_link_status']}" if c['unit_type'] == 'TABLE' else '')
                with st.expander(label): block(c['chunk_text'], c['language'])
with tab_dash:
    st.subheader('Corpus')
    a, b, c_, d_ = st.columns(4); a.metric('Documents', len(docs)); b.metric('Chunks', len(chunks)); c_.metric('PDFs processed', f'{len(pdfs)} / {total_pdfs:,}'); d_.metric('Coverage', f'{100 * len(pdfs) / total_pdfs:.2f} %')
    st.progress(min(1.0, len(pdfs) / total_pdfs))
    cc1, cc2 = st.columns(2)
    cc1.write('Languages'); cc1.bar_chart(collections.Counter(d['language'] for d in docs))
    cc2.write('Document types'); cc2.bar_chart(collections.Counter(d['document_type'] for d in docs))
    yrs = collections.Counter(number_year(d['number']) for d in docs if d['number']); st.write('Enactment year (documents with a number)'); st.bar_chart({str(k): v for k, v in sorted(yrs.items())})
    st.caption(f"PDF folder years: {sorted({p.split('/')[1] for p in pdfs})} (folder year ≠ legal date)")
    st.write('Chunk unit types', dict(collections.Counter(c['unit_type'] for c in chunks)))
    st.subheader('Processing status')
    st.table([{'stage': s, 'status': v} for s, v in [('Extraction (50 PDFs, 2025)', 'executed; not re-run locally'), ('Cleaning v3 + Arabic repair v3_1', 'executed, reproducible'), ('Segmentation (1,173 docs)', 'executed; automatic, NOT manually reviewed'),
        ('Chunking final_v1', 'executed; 16/16 automatic checks; NOT manually reviewed'), ('Embeddings + BM25 (retrieval_v2)', 'executed, version-guarded'), ('Evaluation', 'silver set only (see report)'), ('Manual validation', 'NOT done (sample files prepared)')]])
    st.subheader('Known limitations')
    st.markdown('- 0.49 % of the archive, a single publication year.\n- 42 documents likely merge two decrees; 76 pages are outside any document; 28 titles have corrupted Hijri dates in the source PDF.\n- Abstention on absent topics is unreliable when individual words occur in the corpus (see `rag_eval_v2.md`).\n- No generation model is installed: answers are evidence quotes with citations.\n- Tables are flat text; links to documents are evidence-based and some need review.')
