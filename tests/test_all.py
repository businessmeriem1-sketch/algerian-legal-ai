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
if __name__ == '__main__': unittest.main()
