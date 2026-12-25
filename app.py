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
@st.cache_resource
def corpus_stats(_eng):
    """Coverage computed from the chunks of the ACTIVE index, so it cannot go stale."""
    with open(config.DOCS_PATH, encoding='utf-8') as f:
        docs = [{k: v for k, v in json.loads(l).items() if k != 'document_body'} for l in f if l.strip()]
    with open(config.MANIFEST_CSV, encoding='utf-8') as f: total = sum(1 for _ in csv.DictReader(f))
    cov = {}
    for l in ('AR', 'FR'):
        cs = [c for c in _eng.chunks if c['language'] == l]
        cov[l] = {'pdfs': len({c['pdf_id'] for c in cs}), 'documents': len({c['document_id'] for c in cs}), 'chunks': len(cs),
                  'years': sorted({c['pdf_id'].split('/')[1] for c in cs})}
    return docs, total, {c['pdf_id'] for c in _eng.chunks}, cov

def span(years): return (years[0] if len(years) == 1 else f'{years[0]}–{years[-1]}') if years else '—'

eng, err = get_engine()
st.title('⚖️ Algerian Legal AI')
if err: st.error(f'Index invalide : {err}'); st.stop()
docs, total_pdfs, pdfs, cov = corpus_stats(eng)
chunks = eng.chunks
n_docs = sum(v['documents'] for v in cov.values())
lines = ' · '.join(f"{l}: {v['pdfs']:,} PDF, {v['documents']:,} documents, {v['chunks']:,} chunks, {span(v['years'])}" for l, v in cov.items())
st.markdown(f"<div class='cov'><b>Couverture indexée / التغطية المفهرسة :</b> {len(pdfs):,} PDF / {total_pdfs:,} ({100 * len(pdfs) / total_pdfs:.1f} %) · {n_docs:,} documents · {len(chunks):,} chunks<br>"
            f"{lines}<br>Version: {html.escape(eng.manifest['index_version'])} · indexé le {html.escape(eng.manifest.get('built_at', '—'))} · Embedding: {html.escape(eng.manifest.get('model', '—'))}</div>", unsafe_allow_html=True)
llm = P.create_provider(); llm_models = llm.models()
with st.sidebar:
    st.header('Génération / التوليد')
    opts = ['(none — extractive evidence only)'] + (llm_models or [])
    pick = st.selectbox(f'{llm.name} model', opts, index=opts.index(llm.model) if llm.model in opts else 0, help='No model is assumed. Without a model the app only shows retrieved evidence with citations.')
    llm.model = '' if pick.startswith('(none') else pick
    st.caption(f'{llm.name}: {llm.status()}')
    st.caption(f"Index: {eng.manifest['index_version']} · {eng.manifest['n_chunks']} chunks · {eng.manifest['model'].split('/')[-1]}")

def show_metadata(m, ui_lang):
    ar = ui_lang == 'AR'
    names = (['العنوان', 'الرقم', 'النوع', 'التاريخ', 'اللغة', 'عدد الجريدة الرسمية', 'سنة النشر', 'الصفحات', 'المصدر', 'حالة التحقق'] if ar else
             ['Titre', 'Numéro', 'Type', 'Date', 'Langue', 'Numéro du JO', 'Année de publication', 'Pages', 'Source', 'Validation'])
    keys = ['title', 'number', 'type', 'date', 'language', 'issue', 'publication_year', 'pages', 'source_pdf', 'validation_status']
    block('\n'.join(f"{n} : {m[k] or ('غير متوفر' if ar else 'non disponible')}" for n, k in zip(names, keys)), ui_lang)

def show_hit(h, lang, i=None):
    c = h['citation']; st.markdown(f"<span class='cite'>{html.escape(c['formatted'])}</span>", unsafe_allow_html=True)
    if c.get('table_link_status') in ('review_required',): st.markdown("<div class='warn'>Table: association with the document needs review / الجدول يحتاج مراجعة الارتباط</div>", unsafe_allow_html=True)
    block(h['text'], c['language'])

tab_chat, tab_search, tab_src, tab_dash = st.tabs(['💬 Legal AI Chat', '🔎 Legal Search', '📄 Sources & Citations', '📊 Dashboard'])
def render_assistant(a):
    """One renderer for live and replayed answers. Extractive answers: only the header line is shown as text,
    the evidence itself is shown ONCE, in the expanders (the answer text also contains it, so it must not be printed twice)."""
    color = {'abstained': '#b91c1c', 'extractive_evidence_only': '#0369a1', 'llm_grounded': '#15803d', 'metadata_lookup': '#7c3aed'}[a['mode']]
    st.markdown(f"<span class='badge' style='background:{color}'>{a['mode']}</span>", unsafe_allow_html=True)
    block(a['answer'].split('\n', 1)[0] if a['mode'] == 'extractive_evidence_only' else a['answer'], a['language'])
    for w in [x for x in a['assessment'] if x.startswith('LOW_CONFIDENCE')]: st.markdown(f"<div class='warn'>{html.escape(w)}</div>", unsafe_allow_html=True)
    if a['mode'] == 'abstained': st.caption('Reason: ' + '; '.join(a['assessment']))
    for n in a.get('retrieval_notes', []): st.caption(n)
    for m in a.get('documents_metadata', []) if a['mode'] not in ('abstained', 'metadata_lookup') else []: show_metadata(m, a['language'])
    for e in a['evidence']:
        with st.expander(f"[{e['ref']}] {e['citation']['formatted']}", expanded=True):
            block(e['citation']['document_title'], e['citation']['language']); block(e['text'], e['citation']['language'])
    if a.get('llm_rejected_reasons'): st.warning('LLM answer rejected by the verifier: ' + '; '.join(a['llm_rejected_reasons']))
    if a.get('llm_error'): st.warning(f"LLM unavailable ({a['llm_error_code']}): {a['llm_error']}")
with tab_chat:
    if 'history' not in st.session_state: st.session_state.history = []
    for m in st.session_state.history:
        with st.chat_message(m['role']):
            if m['role'] == 'user': block(m['content'])
            else: render_assistant(m['data'])
    q = st.chat_input('Posez une question juridique / اطرح سؤالا قانونيا')
    if q:
        with st.chat_message('user'): block(q)
        with st.spinner('…'): a = P.answer(q, eng, llm=llm)
        with st.chat_message('assistant'): render_assistant(a)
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
    st.subheader('Known limitations')
    st.markdown('- The data is processed automatically and NOT manually reviewed.\n- Arabic OCR text contains some wrong words and numbers.\n- Abstention on absent topics is unreliable.\n- The app does not tell whether a text is still in force.')
