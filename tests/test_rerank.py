import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
import numpy as np, config
from retrieval.engine import Engine
from rag import pipeline as P

class Zero:
    def encode(self, t, **k): return np.zeros((len(t), 384), dtype=np.float32)

class Fake:   # scores a pair high only when the passage is in the wanted language
    def __init__(self, lang): self.lang = lang
    def predict(self, pairs):
        arabic = lambda s: any('\u0621' <= c <= '\u064a' for c in s)
        return [0.9 if self.lang and arabic(t) == (self.lang == 'AR') else 0.01 for _, t in pairs]

class Rerank(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.eng = Engine.load(); cls.eng._model = Zero()
    def setUp(self): config.RERANKER = 'fake'
    def tearDown(self): config.RERANKER = ''; P._reranker = None
    def ask(self, q, lang):
        P._reranker = Fake(lang); return P.answer(q, self.eng, force_extractive=True)
    def test_low_score_abstains(self):
        self.assertEqual(self.ask('ما هي شروط إنشاء جمعية؟', None)['mode'], 'abstained')
    def test_arabic_falls_back_to_french_with_note(self):
        a = self.ask('ما هي شروط إنشاء جمعية؟', 'FR')
        self.assertEqual({e['citation']['language'] for e in a['evidence']}, {'FR'}); self.assertIn('فرنسية', a['answer'])
    def test_french_never_falls_back_to_arabic(self):
        self.assertEqual(self.ask("Quelles sont les conditions de création d'une association ?", 'AR')['mode'], 'abstained')
    def test_exact_lookup_ignores_reranker(self):
        self.assertEqual(self.ask('ما مضمون المادة 3 من المرسوم 24-433؟', None)['status'], 'article_found')

if __name__ == '__main__': unittest.main()
