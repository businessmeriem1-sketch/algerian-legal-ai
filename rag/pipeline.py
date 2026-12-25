"""Evidence-grounded RAG. Never answers without retrieved evidence; abstains when evidence is insufficient;
falls back to extractive evidence-only output when no local LLM is available or the LLM output fails verification."""
import json, re, sys, requests
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config
from retrieval.engine import index_text
from retrieval.textproc import tokenize, analyse_query, norm_ar, strip_accents
import numpy as np

SYSTEM_PROMPT = ("You are an Algerian legal information assistant. Answer only from the supplied retrieved evidence. "
                 "Do not invent laws, articles, dates, legal interpretations, or citations. If the evidence is insufficient, say so clearly.")
ABSTAIN = {'AR': 'لا تتوفر في المدونة المفهرسة أدلة كافية للإجابة عن هذا السؤال. (المدونة لا تغطي كامل أرشيف الجريدة الرسمية.)',
           'FR': "Le corpus indexé ne contient pas de preuves suffisantes pour répondre à cette question. (Il ne couvre pas toutes les archives du Journal officiel.)"}
STATUS_MSG = {
    'document_not_found': {'AR': 'الوثيقة رقم {num} غير موجودة في المدونة المفهرسة.', 'FR': "Le document n° {num} est absent du corpus indexé."},
    'article_not_found': {'AR': 'الوثيقة رقم {num} موجودة، لكن المادة {art} غير موجودة ضمن موادها المستخرجة.',
                          'FR': "Le document n° {num} a été trouvé, mais l'article {art} ne figure pas parmi ses articles extraits."},
    'article_empty': {'AR': 'الوثيقة رقم {num} والمادة {art} موجودتان، لكن نص المادة المستخرج فارغ.',
                      'FR': "L'article {art} du document n° {num} existe, mais son texte extrait est vide."},
    'ambiguous_question': {'AR': 'السؤال لا يحدد الوثيقة: اذكر رقم الوثيقة (مثل المرسوم 24-433) أو عنوانها حتى أتمكن من البحث عن المادة المطلوبة.',
                           'FR': "La question ne précise pas le document : indiquez son numéro (par ex. décret 24-433) ou son titre pour que je puisse chercher l'article demandé."}}
META_LABELS = {'AR': {'title': 'العنوان', 'number': 'الرقم', 'type': 'النوع', 'date': 'التاريخ', 'language': 'اللغة', 'institution': 'المؤسسة المعنية', 'issue': 'عدد الجريدة الرسمية', 'year': 'سنة النشر (مجلد الملف)', 'pages': 'الصفحات', 'source': 'المصدر'},
               'FR': {'title': 'Titre', 'number': 'Numéro', 'type': 'Type', 'date': 'Date', 'language': 'Langue', 'institution': 'Institution concernée', 'issue': 'Numéro du JO', 'year': 'Année de publication (dossier du fichier)', 'pages': 'Pages', 'source': 'Source'}}
META_KEY = {'title': 'title', 'number': 'number', 'type': 'type', 'date': 'date', 'language': 'language', 'institution': 'institution', 'issue': 'issue', 'year': 'publication_year', 'pages': 'pages', 'source': 'source_pdf'}
NA = {'AR': 'غير متوفر', 'FR': 'non disponible'}
LANG_NAME = {'AR': {'AR': 'العربية', 'FR': 'الفرنسية'}, 'FR': {'AR': 'arabe', 'FR': 'français'}}
def metadata_answer(metas, fields, lang):
    order = ['title', 'number', 'type', 'date', 'institution', 'language', 'issue', 'year', 'pages', 'source']
    want = [f for f in order if (not fields or f in fields or f in ('number', 'type'))]
    blocks = []
    for m in metas:
        val = lambda f: LANG_NAME[lang].get(m.get('language'), m.get('language')) if f == 'language' else (m.get(META_KEY[f]) or NA[lang])
        blocks.append('\n'.join(f"{META_LABELS[lang][f]} : {val(f)}" for f in want))
    return ('\n\n').join(blocks)
CROSS_NOTE = {'AR': 'النسخة العربية لهذه الوثيقة غير موجودة في المدونة المفهرسة؛ يُعرض النص الفرنسي الأصلي دون ترجمة.',
              'FR': "La version française de ce document n'est pas dans le corpus indexé ; le texte arabe original est affiché sans traduction."}
AR_TO_FR_NOTE = 'لم يوجد نص عربي ذو صلة كافية في المدونة المفهرسة؛ هذه نصوص فرنسية أصلية دون ترجمة.'
_reranker = None
def get_reranker():
    global _reranker
    if _reranker is None:
        import torch
        from sentence_transformers import CrossEncoder
        _reranker = CrossEncoder(config.RERANKER, device='cuda' if torch.cuda.is_available() else 'cpu', max_length=1024)
    return _reranker

def rerank_search(question, eng, filters, language=None):
    """Wide hybrid search, then cross-encoder ordering. Returns (result, [(score, hit), ...])."""
    f = dict(filters or {})
    if language: f['language'] = language
    res = eng.search(question, k_docs=50, chunks_per_doc=3, filters=f)
    hits = res['chunks']
    if not hits: return res, []
    scores = get_reranker().predict([(question, index_text(eng.chunks[eng.by_id[h['chunk_id']]])) for h in hits])
    return res, sorted(((float(s), h) for s, h in zip(scores, hits)), key=lambda x: -x[0])

GENERIC = {'AR': set(map(lambda w: norm_ar(w), 'شروط شرط احكام حكم متعلق المتعلقه ماذا تنص تنصه مضمون محتوي محتواها موضوع قانون مرسوم قرار مادة الماده كيف يتم تتم يتم نص نصوص هل مبلغ ما هو هي'.split())),
           'FR': set('conditions condition dispositions disposition quel quelle quels quelles prevu prevoit objet texte textes article loi decret arrete comment quelle dit dire contenu contient stipule indique precise dispose enonce'.split())}

def _df_ratio(eng, lang, tok):
    b = eng.bm25[lang]; j = b.vocab.get(tok)
    return None if j is None else (b.W.indptr[j + 1] - b.W.indptr[j]) / b.W.shape[0]

def evidence_features(eng, res):
    """Query-term coverage of the best retrieved chunks + best dense cosine. Used for abstention."""
    lang = res['language_used']; chunks = res['chunks']
    qt = [t for t in dict.fromkeys(tokenize(res['query'], lang)) if not t.startswith('n:') and t not in GENERIC[lang] and not t.isdigit()]
    distinct = []
    for t in qt:
        r = _df_ratio(eng, lang, t)
        if r is None or r <= 0.2: distinct.append((t, r))                   # unknown or reasonably specific
    if not distinct: return {'cov': 0.0, 'unknown_ratio': 0.0, 'unknown_terms': [], 'max_cos': 0.0, 'n_terms': 0}
    best = 0.0
    for h in sorted(chunks, key=lambda x: -x['score'])[:3]:
        toks = set(tokenize(h['text'] + ' ' + h['citation']['document_title'], lang)); best = max(best, sum(1 for t, _ in distinct if t in toks) / len(distinct))
    cos = [h['dense_cosine'] for h in chunks if h.get('dense_cosine') is not None]
    return {'cov': round(best, 3), 'unknown_ratio': round(sum(1 for _, r in distinct if r is None) / len(distinct), 3), 'unknown_terms': [t for t, r in distinct if r is None], 'max_cos': round(max(cos) if cos else 0.0, 3), 'n_terms': len(distinct)}

# Abstention rule v2 (principled, NOT tuned): a content term of the question that never occurs in the whole corpus
# vocabulary cannot be supported by any evidence -> abstain. Weak-support warnings (cov/cosine) never abstain;
# they label the evidence as low confidence. An earlier threshold calibration on a dev set did not generalise to a
# held-out set (see evaluation/rag_eval_v1.json) and was abandoned.
THRESH = {'warn_cov': 0.5, 'warn_cos': 0.45}

def assess(eng, res):
    info = res['analysis']; feats = evidence_features(eng, res)
    status = res.get('status', 'ranked')
    if status in ('document', 'article_found') and res['chunks']: return True, ['document number matched by metadata'], feats
    if status in STATUS_MSG: return False, [f"{status}: {res['notes'][-1]}"], feats
    if not res['chunks']: return False, ['no chunks retrieved'], feats
    if feats['n_terms'] == 0: return False, ['no content terms in the question'], feats
    if feats['unknown_ratio'] > 0: return False, [f"question terms absent from the whole corpus: {', '.join(feats['unknown_terms'])}"], feats
    warn = []
    if feats['cov'] < THRESH['warn_cov']: warn.append(f"LOW_CONFIDENCE: best chunks cover only {feats['cov']:.0%} of the question's content terms")
    if feats['max_cos'] < THRESH['warn_cos']: warn.append(f"LOW_CONFIDENCE: max dense similarity {feats['max_cos']} < {THRESH['warn_cos']}")
    return True, (warn or ['all content terms occur in the corpus; supported by retrieved chunks']), feats

class Ollama:
    def __init__(self, url=None, model=None): self.url = (url or config.OLLAMA_URL).rstrip('/'); self.model = model or config.LLM_MODEL
    def models(self):
        try: return [m['name'] for m in requests.get(self.url + '/api/tags', timeout=3).json().get('models', [])]
        except Exception: return None
    def status(self):
        ms = self.models()
        if ms is None: return 'ollama_server_unreachable'
        if not self.model: return 'no_model_configured' if ms else 'no_models_installed'
        return 'ready' if self.model in ms or any(m.split(':')[0] == self.model for m in ms) else 'model_not_installed'
    def generate(self, prompt, system):
        r = requests.post(self.url + '/api/generate', json={'model': self.model, 'prompt': prompt, 'system': system, 'stream': False,
                          'options': {'temperature': 0, 'num_ctx': 6144}}, timeout=config.LLM_TIMEOUT); r.raise_for_status(); return r.json()['response']

def build_prompt(question, hits, lang):
    blocks = [f"[E{i}] {h['citation']['formatted']}\n{h['text'][:1400]}" for i, h in enumerate(hits, 1)]
    if lang == 'AR':
        instr = ("أجب بالعربية فقط اعتمادا على الأدلة أدناه. استعمل الصيغة: «النص القانوني:» (اقتباس مباشر مع المرجع [E#]) ثم «الشرح:» (تلخيص موجز لا يضيف معلومة). "
                 "لا تذكر مادة أو رقم مرسوم أو تاريخ غير وارد في الأدلة. إن لم تكف الأدلة فقل ذلك صراحة.")
    else:
        instr = ("Répondez en français uniquement à partir des preuves ci-dessous. Format : « Texte juridique : » (citation directe avec référence [E#]) puis « Explication : » (résumé bref sans information ajoutée). "
                 "Ne mentionnez aucun article, numéro de décret ou date absent des preuves. Si les preuves sont insuffisantes, dites-le explicitement.")
    return f"{instr}\n\nEVIDENCE:\n" + '\n\n'.join(blocks) + f"\n\nQUESTION: {question}\nANSWER:"

NUMPAT = re.compile(r'\d{2,4}\s*[-–]\s*\d{1,4}'); ARTPAT = re.compile(r'(?:المادة|Article|article|art\.)\s*(\d+)')
def verify_answer(answer, hits):
    """Reject answers citing evidence ids that do not exist, or document numbers / article numbers absent from the evidence."""
    ev_text = ' '.join(h['text'] + ' ' + h['citation']['formatted'] for h in hits); problems = []
    for m in re.findall(r'\[E(\d+)\]', answer):
        if not (1 <= int(m) <= len(hits)): problems.append(f'unknown evidence id E{m}')
    ev_nums = {re.sub(r'\s', '', n) for n in NUMPAT.findall(ev_text)}
    for n in NUMPAT.findall(answer):
        if re.sub(r'\s', '', n) not in ev_nums: problems.append(f'number {n} not in evidence')
    ev_arts = set(ARTPAT.findall(ev_text)) | set(re.findall(r'الأولى|premier|1er', ev_text))
    for a in ARTPAT.findall(answer):
        if a not in ev_arts: problems.append(f'article {a} not in evidence')
    return problems

def extractive(question, hits, lang):
    head = 'الأدلة المسترجعة من النصوص القانونية (عرض استخراجي دون توليد أو استنتاج):' if lang == 'AR' else 'Preuves extraites des textes juridiques (affichage extractif, sans génération ni interprétation) :'
    lines = [head]
    for i, h in enumerate(hits, 1):
        t = re.sub(r'\s+', ' ', h['text']).strip(); t = t if len(t) <= 450 else t[:450].rsplit(' ', 1)[0] + ' …'
        lines.append(f"\n[E{i}] {h['citation']['formatted']}\n« {t} »")
    return '\n'.join(lines)

def answer(question, eng, llm=None, k_docs=4, chunks_per_doc=2, filters=None, force_extractive=False):
    res = eng.search(question, k_docs=k_docs, filters=filters, chunks_per_doc=chunks_per_doc, mode='hybrid'); lang = res['language_used']
    lang = res['language_used']; ranked, fallback = None, False
    if config.RERANKER and res['status'] == 'ranked':
        res, ranked = rerank_search(question, eng, filters)
        # Arabic text covers fewer years: try the French corpus before abstaining
        if lang == 'AR' and not (filters or {}).get('language') and (not ranked or ranked[0][0] < config.RERANK_THRESHOLD):
            fr_res, fr_ranked = rerank_search(question, eng, filters, 'FR')
            if fr_ranked and fr_ranked[0][0] >= config.RERANK_THRESHOLD: res, ranked, fallback = fr_res, fr_ranked, True
    ok, reasons, feats = assess(eng, res)
    status = res['status']
    if ranked is not None:
        top = ranked[0][0] if ranked else 0.0
        ok = top >= config.RERANK_THRESHOLD; reasons = [f'reranker top score {top:.3f} (threshold {config.RERANK_THRESHOLD})']
    out = {'status': status, 'documents_metadata': [d['metadata'] for d in res['documents'] if 'metadata' in d], 'question': question, 'language': lang, 'sufficient_evidence': ok, 'assessment': reasons, 'features': feats, 'retrieval_notes': res['notes'], 'analysis': res['analysis']}
    if not ok and not res['analysis']['document_number'] and res['analysis']['article_number'] and feats['n_terms'] == 0:
        status = out['status'] = 'ambiguous_question'      # an article number with no document and no other content terms
    if not ok:
        msg = ABSTAIN[lang]
        if status in STATUS_MSG:
            num = res['analysis']['document_number'] or (filters or {}).get('document_number')
            msg = STATUS_MSG[status][lang].format(num=num, art=res['analysis']['article_number'] or (filters or {}).get('article_number'))
        out.update(mode='abstained', answer=msg, evidence=[], citations=[]); return out
    if status == 'document' and res['analysis'].get('intent') == 'metadata':       # RET-04: a document-level request returns metadata, not text
        metas = [d['metadata'] for d in res['documents'] if 'metadata' in d]
        out.update(mode='metadata_lookup', answer=metadata_answer(metas, res['analysis']['metadata_fields'], lang), evidence=[],
                   citations=[{'ref': f'M{i}', 'document_id': m['document_id'], 'document_title': m['title'], 'document_number': m['number'], 'language': m['language'], 'source_pdf': m['source_pdf'], 'pages': m['pages']} for i, m in enumerate(metas, 1)])
        if res.get('evidence_language', lang) != lang: out['answer'] = re.split(r'[;؛]', CROSS_NOTE[lang])[0].rstrip(' .') + '.\n' + out['answer']
        return out
    # lookups keep every part in document order; ranked search keeps the best few
    hits = [h for _, h in ranked[:max(3, k_docs + 1)]] if ranked is not None else res['chunks'] if status != 'ranked' else sorted(res['chunks'], key=lambda h: -h['score'])[:max(3, k_docs + 1)]
    out['evidence'] = [{'ref': f'E{i}', 'chunk_id': h['chunk_id'], 'text': h['text'], 'citation': h['citation'], 'score': h['score']} for i, h in enumerate(hits, 1)]
    out['citations'] = [{'ref': f'E{i}', **h['citation']} for i, h in enumerate(hits, 1)]
    llm = llm or Ollama(); st = llm.status(); out['llm_status'] = st
    cross = fallback or res.get('evidence_language', lang) != lang
    if force_extractive or cross or st != 'ready':   # never let a model translate legal text
        text = extractive(question, hits, lang)
        if cross: text = (AR_TO_FR_NOTE if fallback else CROSS_NOTE[lang]) + '\n' + text
        out.update(mode='extractive_evidence_only', answer=text); return out
    try:
        txt = llm.generate(build_prompt(question, hits, lang), SYSTEM_PROMPT); problems = verify_answer(txt, hits)
        if problems: out.update(mode='extractive_evidence_only', answer=extractive(question, hits, lang), llm_rejected_reasons=problems, llm_raw_answer=txt)
        else: out.update(mode='llm_grounded', answer=txt, llm_model=llm.model)
    except Exception as e:
        out.update(mode='extractive_evidence_only', answer=extractive(question, hits, lang), llm_error=str(e)[:200])
    return out
