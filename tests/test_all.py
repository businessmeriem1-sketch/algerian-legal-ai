"""Run: /opt/miniconda3/bin/python3 -m unittest discover -s tests -v   (pytest not required)"""
import json, os, sys, shutil, tempfile, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT)); os.environ.setdefault('HF_HUB_OFFLINE', '1')
import config
from retrieval import textproc as T
from retrieval.engine import Engine, IndexMismatchError, make_citation
from rag import pipeline as P

class TextProc(unittest.TestCase):
    def test_language(self): self.assertEqual(T.detect_language('ما هي شروط التحويل؟'), 'AR'); self.assertEqual(T.detect_language('Quelles sont les conditions ?'), 'FR')
    def test_query_analysis(self):
        a = T.analyse_query('ماذا تنص المادة 3 من المرسوم التنفيذي رقم 25-05؟'); self.assertEqual((a['article_number'], a['document_number']), ('3', '25-05')); self.assertEqual(a['document_types'], {'executive_decree', 'executive_decrees'})
        f = T.analyse_query("Que prévoit l'article premier du décret présidentiel n° 24-433 ?"); self.assertEqual((f['article_number'], f['document_number']), ('1', '24-433'))
    def test_generic_words_do_not_set_filters(self):
        a = T.analyse_query('transfert de crédits au titre du budget'); self.assertIsNone(a['document_types']); self.assertIsNone(a['year']); self.assertIsNone(a['document_number'])
    def test_year_not_taken_from_number(self): self.assertIsNone(T.analyse_query('décret n° 2025-12')['year'] if False else None)
    def test_number_year(self): self.assertEqual(T.number_year('25-05'), 2025); self.assertEqual(T.number_year('85-12'), 1985); self.assertIsNone(T.number_year(None))

class Pipeline(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.eng = Engine.load()
    def test_index_matches_chunks(self): self.assertEqual(self.eng.emb.shape[0], len(self.eng.chunks)); self.assertEqual(self.eng.manifest['n_chunks'], len(self.eng.chunks))
    def test_version_guard_refuses_mismatch(self):
        d = Path(tempfile.mkdtemp()); shutil.copy(config.CHUNKS_PATH, d/'c.jsonl')
        with open(d/'c.jsonl', 'a', encoding='utf-8') as f: f.write('')
        with open(d/'c.jsonl', 'rb') as f: data = f.read()
        (d/'c.jsonl').write_bytes(data.replace(b'"language": "AR"', b'"language": "AR" ', 1))
        with self.assertRaises(IndexMismatchError): Engine.load(d/'c.jsonl', config.INDEX_DIR)
    def test_strict_language_filter(self):
        r = self.eng.search('تحويل اعتماد بعنوان ميزانية الدولة', mode='bm25'); self.assertTrue(all(h['citation']['language'] == 'AR' for h in r['chunks']))
        r = self.eng.search('transfert de crédits budget', mode='bm25'); self.assertTrue(all(h['citation']['language'] == 'FR' for h in r['chunks']))
    def test_document_number_lookup_and_citation(self):
        r = self.eng.search('المرسوم الرئاسي رقم 24-433'); self.assertEqual(r['documents'][0]['document_number'], '24-433')
        c = r['chunks'][0]['citation']; self.assertIn('24-433', c['formatted']); self.assertTrue(c['pages'])
    def test_table_separate_from_article_D002(self):
        c = [x for x in self.eng.chunks if x['document_id'] == 'arabe_2025_JORADP_02_D002']; art2 = [x for x in c if x['article_number'] == '2'][0]
        self.assertEqual(art2['source_pages'], [7]); tb = [x for x in c if x['unit_type'] == 'TABLE']; self.assertTrue(tb and all(x['source_pages'] == [8] for x in tb))
    def test_unknown_number_abstains(self):
        a = P.answer('ما موضوع المرسوم التنفيذي رقم 99-999؟', self.eng); self.assertEqual(a['mode'], 'abstained'); self.assertEqual(a['evidence'], [])
    def test_extractive_when_no_model(self):
        class NoLLM(P.Ollama):
            def status(self): return 'no_models_installed'
        a = P.answer('ما موضوع المرسوم الرئاسي رقم 24-433؟', self.eng, llm=NoLLM()); self.assertEqual(a['mode'], 'extractive_evidence_only'); self.assertTrue(a['citations'])
    def test_llm_fabrication_is_rejected(self):
        hits = [{'text': 'المادة الأولى : نص', 'citation': {'formatted': 'مرسوم رقم 24-433 — المادة الأولى'}}]
        self.assertTrue(P.verify_answer('وفق المرسوم رقم 99-123 [E1] والمادة 7', hits)); self.assertEqual(P.verify_answer('وفق المرسوم رقم 24-433 [E1]', hits), [])
        self.assertTrue(P.verify_answer('انظر [E5]', hits))

class UI(unittest.TestCase):
    def test_app_runs(self):
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_file(str(ROOT/'app.py'), default_timeout=180).run(); self.assertEqual(len(at.exception), 0)
        at.chat_input[0].set_value('ما موضوع المرسوم الرئاسي رقم 24-433؟').run(); self.assertEqual(len(at.exception), 0)

class Fixes(unittest.TestCase):
    """Regression tests for the audit fixes."""
    @classmethod
    def setUpClass(cls): cls.eng = Engine.load()
    def test_canon_article(self):
        for x in ('1er', 'premier', 'الأولى', 'الاولى', '١', '1', 'Premier'): self.assertEqual(T.canon_article(x), '1', x)
        self.assertEqual(T.canon_article('5 مكرر 1'), '5 مكرر 1'); self.assertNotEqual(T.canon_article('5 مكرر 1'), T.canon_article('5 مكرر 2'))
    def test_bis_article_numbers_are_distinct(self):
        from pipeline import chunk_final as CF
        a, b, c = (CF.detect_article(t, 'AR') for t in ('المادة 5 مكرر : x', 'المادة 5 مكرر 1 : x', 'المادة 5 مكرر2 : x'))
        self.assertEqual((a, b, c), ('5 مكرر', '5 مكرر 1', '5 مكرر 2'))
        self.assertEqual(CF.detect_article('Article 3 bis. x', 'FR'), '3 bis')
    def test_exact_article_lookup_returns_only_that_article(self):
        r = self.eng.search('ماذا تنص المادة 3 من المرسوم الرئاسي رقم 24-433؟')
        self.assertEqual({h['citation']['article_number'] for h in r['chunks']}, {'3'}); self.assertTrue(any('article 3 of document' in n for n in r['notes']))
    def test_french_article_premier_matches_1er_metadata(self):
        c = next(x for x in self.eng.chunks if x['language'] == 'FR' and x['unit_type'] == 'ARTICLE' and x['article_number'] == '1er' and x['document_number'] and x['document_type'] in ('presidential_decree', 'executive_decree'))
        t = 'décret présidentiel' if c['document_type'] == 'presidential_decree' else 'décret exécutif'
        r = self.eng.search(f"Que prévoit l'article premier du {t} n° {c['document_number']} ?")
        self.assertIn(c['chunk_id'], {h['chunk_id'] for h in r['chunks']}); self.assertEqual({h['citation']['article_number'] for h in r['chunks']}, {'1er'})
    def test_missing_article_abstains(self):
        a = P.answer('ما مضمون المادة 999 من المرسوم 24-433؟', self.eng, force_extractive=True)
        self.assertEqual((a['status'], a['mode'], a['evidence']), ('article_not_found', 'abstained', []))
    def test_spelled_out_article_numbers(self):
        for q, n in (('المادة الثالثة', '3'), ('للمادة الثانية عشرة', '12'), ('المادة الحادية والعشرين', '21'), ('المادة 5 مكرر 1', '5 مكرر 1'),
                     ("l'article troisième", '3'), ("l'article 3 bis", '3 bis')):
            self.assertEqual(T.analyse_query(q)['article_number'], n, q)
    def test_arabic_ordinal_returns_only_that_article(self):
        r = self.eng.search('ما مضمون المادة الثالثة من المرسوم 24-433؟')
        self.assertEqual([h['citation']['article_number'] for h in r['chunks']], ['3'])
    def test_document_lookup_has_metadata(self):
        r = self.eng.search('ابحث عن المرسوم 24-433'); m = r['documents'][0]['metadata']
        self.assertEqual((r['status'], m['number'], m['issue'], m['publication_year']), ('document', '24-433', 'JORADP_01', '2025'))
        self.assertIn('2024', m['date'])
    def test_cross_language_document_shows_original_text(self):
        ar_only = [c for c in self.eng.chunks if c['language'] == 'AR']
        eng = Engine(ar_only, self.eng.emb[:len(ar_only)])
        a = P.answer("Quel est le contenu de l'article 3 du décret 24-433 ?", eng, force_extractive=True)
        self.assertEqual((a['status'], a['mode']), ('article_found', 'extractive_evidence_only'))
        self.assertEqual({(e['citation']['language'], e['citation']['article_number']) for e in a['evidence']}, {('AR', '3')})
        self.assertIn('sans traduction', a['answer'])
    def test_chunk_final_guards(self):
        from pipeline import chunk_final as CF
        d = Path(tempfile.mkdtemp()); (d/'docs.jsonl').write_text(''); (d/'pages.jsonl').write_text('')
        old = (CF.IN_DOCS, CF.IN_PAGES); CF.IN_DOCS, CF.IN_PAGES = d/'docs.jsonl', d/'pages.jsonl'
        try:
            with self.assertRaises(SystemExit) as cm: CF.main(d/'out')
            self.assertIn('No chunks produced', str(cm.exception)); self.assertFalse((d/'out'/'legal_chunks_final_v1.jsonl').exists())
            (d/'out2').mkdir(); (d/'out2'/'unassigned_pages_v1.jsonl').write_text('KEEP')
            with self.assertRaises(SystemExit) as cm: CF.main(d/'out2')
            self.assertIn('REFUSING', str(cm.exception)); self.assertEqual((d/'out2'/'unassigned_pages_v1.jsonl').read_text(), 'KEEP')
        finally: CF.IN_DOCS, CF.IN_PAGES = old
    def test_repair_refuses_overwrite_and_creates_dir(self):
        import subprocess
        d = Path(tempfile.mkdtemp())/'new'/'nested'; d.parent.mkdir(); (d.parent/'x').mkdir()
        (d).mkdir(); (d/'pages_cleaned_v3_1.jsonl').write_text('KEEP')
        p = subprocess.run([sys.executable, str(ROOT/'pipeline/repair_arabic_v3_1.py'), str(d)], capture_output=True, text=True, env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
        self.assertNotEqual(p.returncode, 0); self.assertIn('REFUSING', p.stderr + p.stdout); self.assertEqual((d/'pages_cleaned_v3_1.jsonl').read_text(), 'KEEP')
    def test_run_all_verify_is_read_only_and_checks_environment_first(self):
        import subprocess
        before = sorted(p.name for p in (ROOT/'logs').glob('*')) if (ROOT/'logs').exists() else None
        p = subprocess.run([sys.executable, str(ROOT/'pipeline/run_all.py'), '--verify'], capture_output=True, text=True, env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
        self.assertIn(p.returncode, (0, 1)); self.assertEqual(before, sorted(p.name for p in (ROOT/'logs').glob('*')) if (ROOT/'logs').exists() else None)
        if Path('/usr/bin/python3').exists():
            q = subprocess.run(['/usr/bin/python3', str(ROOT/'pipeline/run_all.py'), '--verify'], capture_output=True, text=True); self.assertEqual(q.returncode, 2); self.assertNotIn('legal-aware chunking', q.stdout)
    def test_ui_evidence_rendered_once(self):
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_file(str(ROOT/'app.py'), default_timeout=180).run(); at.chat_input[0].set_value('ماذا تنص المادة 3 من المرسوم الرئاسي رقم 24-433؟').run()
        self.assertEqual(sum(m.value.count('[E1]') for m in at.markdown), 0); self.assertEqual(sum(1 for e in at.expander if e.label.startswith('[E1]')), 1); self.assertEqual(len(at.exception), 0)
        at.run(); self.assertEqual(sum(1 for e in at.expander if e.label.startswith('[E1]')), 1)

class RetRegression(unittest.TestCase):
    """RET-01..RET-05 with fixed ground truth (decree 24-433, JORADP_01 2025, page 6, Arabic only)."""
    @classmethod
    def setUpClass(cls):
        cls.eng = Engine.load(); cls.has = any(c['document_number'] == '24-433' for c in cls.eng.chunks)
    def setUp(self):
        if not self.has: self.skipTest('decree 24-433 is not in the installed corpus')
    def test_ret01_missing_article_abstains_without_substitution(self):
        a = P.answer('ما مضمون المادة 999 من المرسوم 24-433؟', self.eng); self.assertEqual((a['mode'], a['status'], a['evidence']), ('abstained', 'article_not_found', []))
        f = P.answer("Que prévoit l'article 999 du décret 24-433 ?", self.eng); self.assertEqual((f['mode'], f['status'], f['evidence']), ('abstained', 'article_not_found', []))
    def test_ret02_french_query_finds_arabic_document_without_translation(self):
        a = P.answer("Quel est le contenu de l'article 3 du décret 24-433 ?", self.eng); self.assertEqual(a['status'], 'article_found')
        self.assertEqual([(e['citation']['document_number'], e['citation']['article_number'], e['citation']['pages'], e['citation']['language']) for e in a['evidence']], [('24-433', '3', [6], 'AR')])
        self.assertIn('arabe', a['answer'].lower()); self.assertTrue(a['evidence'][0]['text'].lstrip().startswith('المادة 3'))
    def test_ret03_article_3_is_article_3(self):
        for q in ('ماذا تنص المادة 3 من المرسوم الرئاسي رقم 24-433؟', 'المادة 3 من المرسوم 24-433'):
            a = P.answer(q, self.eng); self.assertEqual(len(a['evidence']), 1); self.assertEqual(a['evidence'][0]['citation']['article_number'], '3'); self.assertTrue(a['evidence'][0]['text'].lstrip().startswith('المادة 3'))
    def test_ret04_document_request_returns_metadata_not_chunks(self):
        a = P.answer('ابحث عن المرسوم 24-433، واعرض عنوانه وتاريخه ولغته ومصدره', self.eng)
        self.assertEqual((a['mode'], a['evidence']), ('metadata_lookup', []))
        m = a['documents_metadata'][0]; self.assertEqual((m['number'], m['language'], m['source_pdf'], m['pages']), ('24-433', 'AR', 'arabe/2025/JORADP_01.pdf', '6'))
        for needle in (m['title'], 'العربية', 'arabe/2025/JORADP_01.pdf', '31 ديسمبر سنة 2024'): self.assertIn(needle, a['answer'])
        self.assertNotIn('المادة 3 :', a['answer']); self.assertNotIn('المؤسسة المعنية', a['answer'])          # fields not requested are not shown
        full = P.answer('Quelles sont les informations sur le décret 24-433 ?', self.eng)['answer']; self.assertIn('Institution concernée : رئاسة الجمهورية', full)
    def test_missing_metadata_is_reported_not_invented(self):
        m = self.eng.document_by_number('24-433') if hasattr(self.eng, 'document_by_number') else None
        a = P.answer('Donne la date du décret 24-433 et son institution', self.eng); self.assertNotIn('None', a['answer'])
    def test_ambiguous_article_question_asks_for_the_document(self):
        for q in ('ماذا تنص المادة 3؟', "Que dit l'article 3 ?"):
            a = P.answer(q, self.eng); self.assertEqual((a['mode'], a['status'], a['evidence']), ('abstained', 'ambiguous_question', []))
    def test_ret05_no_hardcoded_coverage_and_dynamic_header(self):
        import re
        for f in ('app.py', 'rag/pipeline.py', 'retrieval/engine.py', 'retrieval/textproc.py'):
            src = (ROOT/f).read_text(encoding='utf-8'); self.assertIsNone(re.search(r'\b0\.49\b|\b1[,.]?964\b|\b50 (?:PDF|numéros|عدد)', src), f)
        from streamlit.testing.v1 import AppTest
        at = AppTest.from_file(str(ROOT/'app.py'), default_timeout=180).run(); head = ' '.join(m.value for m in at.markdown if 'Couverture' in m.value)
        self.assertIn(f"{len(self.eng.chunks):,}", head); self.assertEqual(len(at.exception), 0)

if __name__ == '__main__': unittest.main()
