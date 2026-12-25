"""LLM layer: deterministic, no network and no model downloads."""
import os, sys, unittest
from pathlib import Path
from unittest import mock
ROOT = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(ROOT)); os.environ.setdefault('HF_HUB_OFFLINE', '1')
import numpy as np, requests
import config
from llm import (create_provider, MockProvider, OllamaProvider, LLMProvider, LLMError, ProviderUnavailableError,
                 ModelNotFoundError, ProviderTimeoutError, ProviderResponseError)
from rag import pipeline as P
from rag.prompting import INSUFFICIENT
from rag.validation import validate_answer, cited_refs
from retrieval.engine import Engine, make_citation


def hit(text, **over):
    c = {'language': 'FR', 'source_pages': [3], 'pdf_id': 'francais/2025/JORADP_01', 'document_type': 'executive_decree',
         'document_number': '25-05', 'unit_type': 'ARTICLE', 'article_number': '2', 'document_id': 'd', 'document_title': 'Décret exécutif n° 25-05'}
    c.update(over)
    return {'chunk_id': 'c1', 'text': text, 'citation': make_citation(c), 'score': 1.0}


TEXT = "Art. 2. La demande d'agrément est déposée auprès du ministère dans un délai de 30 jours."
GOOD = "Texte juridique : « La demande d'agrément est déposée auprès du ministère » [E1]\nExplication : la demande d'agrément est déposée dans un délai de 30 jours [E1]."


class Validation(unittest.TestCase):
    def check(self, answer, lang='FR'): return validate_answer(answer, [hit(TEXT)], lang)[0]
    def test_grounded_answer_passes(self): self.assertIsNone(self.check(GOOD))
    def test_empty(self):
        for a in ('', '   \n', None, '[E1]', 'Explication :'): self.assertEqual(self.check(a), 'empty_response', repr(a))
    def test_missing_citation(self): self.assertEqual(self.check("La demande d'agrément est déposée auprès du ministère."), 'missing_citations')
    def test_model_declares_insufficient(self): self.assertEqual(self.check(INSUFFICIENT), 'model_insufficient_evidence')
    def test_inventions_are_unsupported(self):
        for bad in ('Voir [E4].', 'Voir [E1] et le décret 99-123.', "Voir l'article 7 [E1].", 'Le délai est de 90 jours [E1].',
                    '« La demande est toujours refusée par le ministre » [E1]',
                    "Les contrevenants risquent une peine d'emprisonnement avec confiscation des véhicules [E1]."):
            self.assertEqual(self.check(bad), 'unsupported_answer', bad)
    def test_wrong_language(self): self.assertEqual(self.check('يودع الطلب لدى الوزارة خلال المدة المحددة [E1]'), 'unsupported_answer')
    def test_citation_groups(self): self.assertEqual(cited_refs('a [E1, E3] b [E4-E6] c [note 2] [E١]'), [1, 3, 4, 5, 6])
    def test_arabic_spelled_article_is_checked(self):
        h = [hit('المادة 3 : ينشر هذا المرسوم في الجريدة الرسمية.', language='AR', article_number='3')]
        self.assertIsNone(validate_answer('المادة الثالثة : ينشر هذا المرسوم في الجريدة الرسمية [E1]', h, 'AR')[0])
        self.assertEqual(validate_answer('المادة التاسعة : ينشر هذا المرسوم في الجريدة الرسمية [E1]', h, 'AR')[0], 'unsupported_answer')


def response(status=200, data=None, bad_json=False):
    r = mock.Mock(status_code=status)
    r.json.side_effect = ValueError('x') if bad_json else None
    r.json.return_value = data
    return r


class Ollama(unittest.TestCase):
    def p(self, model='m:7b'): return OllamaProvider(url='http://ollama.invalid', model=model, num_ctx=100)
    def test_unreachable(self):
        with mock.patch('requests.get', side_effect=requests.ConnectionError()), mock.patch('requests.post', side_effect=requests.ConnectionError()):
            self.assertEqual(self.p().status(), 'ollama_server_unreachable')
            with self.assertRaises(ProviderUnavailableError): self.p().generate('q', 's')
    def test_really_unreachable_port_does_not_raise_on_status(self):
        self.assertEqual(OllamaProvider(url='http://127.0.0.1:1', model='x').status(), 'ollama_server_unreachable')
    def test_status_values(self):
        with mock.patch('requests.get', return_value=response(data={'models': [{'name': 'm:7b'}, {'name': 'n:latest'}]})):
            self.assertEqual([self.p(m).status() for m in ('m:7b', 'n', 'm', 'zz', '')],
                             ['ready', 'ready', 'model_not_installed', 'model_not_installed', 'no_model_configured'])
        with mock.patch('requests.get', return_value=response(data={'models': []})):
            self.assertEqual(self.p('').status(), 'no_models_installed')
    def test_missing_model_never_pulls(self):
        with mock.patch('requests.post', return_value=response(404)) as post:
            with self.assertRaises(ModelNotFoundError): self.p().generate('q', 's')
        self.assertEqual([c.args[0] for c in post.call_args_list], ['http://ollama.invalid/api/generate'])
    def test_errors(self):
        with mock.patch('requests.post', side_effect=requests.Timeout()):
            with self.assertRaises(ProviderTimeoutError): self.p().generate('q', 's')
        for r in (response(500), response(bad_json=True), response(data={}), response(data={'response': None}),
                  response(data={'response': 'x', 'done_reason': 'length'}), response(data={'response': 'x', 'prompt_eval_count': 100})):
            with mock.patch('requests.post', return_value=r):
                with self.assertRaises(ProviderResponseError): self.p().generate('q', 's')
    def test_success_and_payload(self):
        with mock.patch('requests.post', return_value=response(data={'response': '<think>hm</think> ok [E1]'})) as post:
            self.assertEqual(self.p().generate('q', 's'), 'ok [E1]')
        body = post.call_args.kwargs['json']
        self.assertEqual((body['model'], body['system'], body['stream'], body['options']), ('m:7b', 's', False, {'temperature': 0.0, 'num_ctx': 100}))


class Factory(unittest.TestCase):
    def test_interface_is_abstract(self):
        with self.assertRaises(TypeError): LLMProvider()
    def test_selection_follows_config(self):
        self.assertIsInstance(create_provider('mock'), MockProvider)
        with mock.patch.object(config, 'LLM_PROVIDER', 'ollama'), mock.patch.object(config, 'LLM_MODEL', 'from-env'):
            p = create_provider(); self.assertEqual((p.name, p.model), ('ollama', 'from-env'))
        with self.assertRaises(ValueError): create_provider('nope')


class Integration(unittest.TestCase):
    """Real retrieval over a small in-memory corpus, mock generation. Needs no data files and no embedding model."""
    @classmethod
    def setUpClass(cls):
        chunk = {'chunk_id': 'x1', 'document_id': 'd1', 'language': 'FR', 'source_pages': [3], 'pdf_id': 'francais/2025/JORADP_01',
                 'document_type': 'executive_decree', 'document_number': '25-05', 'unit_type': 'ARTICLE', 'article_number': '2',
                 'document_title': 'Décret exécutif n° 25-05 relatif à la demande d\'agrément', 'chunk_text': TEXT, 'page_verified': True}
        class Zero:
            def encode(self, t, **k): return np.zeros((len(t), 4), dtype=np.float32)
        cls.eng = Engine([chunk, dict(chunk, chunk_id='x2', language='AR', document_id='d2', document_number='25-06',
                                      chunk_text='المادة 2 : ينشر هذا المرسوم.')], np.zeros((2, 4), dtype=np.float32), model=Zero())
    Q = "Que prévoit l'article 2 du décret 25-05 ?"
    def ask(self, llm, q=None, **k): return P.answer(q or self.Q, self.eng, llm=llm, **k)
    def test_grounded_answer_keeps_citations(self):
        llm = MockProvider(GOOD); a = self.ask(llm)
        self.assertEqual((a['mode'], a['llm_provider'], a['llm_model']), ('llm_grounded', 'mock', 'mock'))
        self.assertEqual(a['cited_sources'], a['citations'][:1]); self.assertEqual(a['cited_sources'][0]['source_pdf'], 'francais/2025/JORADP_01.pdf')
        self.assertTrue(a['answer'].endswith('Sources :\n[E1] ' + a['citations'][0]['formatted']))
        prompt, system = llm.calls[0]; self.assertIn(TEXT, prompt); self.assertIn(a['citations'][0]['formatted'], prompt); self.assertIn('only', system)
    def test_default_mock_is_deterministic(self):
        self.assertEqual(self.ask(MockProvider())['answer'], self.ask(MockProvider())['answer']); self.assertEqual(self.ask(MockProvider())['mode'], 'llm_grounded')
    def test_bad_output_is_never_shown_as_the_answer(self):
        for text, code in (('', 'empty_response'), ('Sans référence.', 'missing_citations'), ('Le décret 99-999 [E1].', 'unsupported_answer')):
            a = self.ask(MockProvider(text))
            self.assertEqual((a['mode'], a['llm_rejected_code']), ('extractive_evidence_only', code))
            self.assertIn(TEXT, a['answer']); self.assertNotIn('99-999', a['answer']); self.assertTrue(a['citations'])
    def test_provider_errors(self):
        for err, code in ((ProviderUnavailableError('down'), 'provider_unavailable'), (ModelNotFoundError('gone'), 'model_not_found'),
                          (LLMError('e'), 'provider_error'), (KeyError('boom'), 'provider_error')):
            a = self.ask(MockProvider(error=err)); self.assertEqual((a['mode'], a['llm_error_code']), ('extractive_evidence_only', code))
    def test_not_ready_or_forced_never_calls_the_model(self):
        for llm, k in ((MockProvider(status='model_not_installed'), {}), (MockProvider(), {'force_extractive': True})):
            self.assertEqual(self.ask(llm, **k)['mode'], 'extractive_evidence_only'); self.assertEqual(llm.calls, [])
    def test_no_evidence_never_calls_the_model(self):
        llm = MockProvider(); self.assertEqual(self.ask(llm, "Que prévoit l'article 9 du décret 99-99 ?")['mode'], 'abstained'); self.assertEqual(llm.calls, [])
    def test_cross_language_never_calls_the_model(self):
        llm = MockProvider(); a = self.ask(llm, "Que prévoit l'article 2 du décret 25-06 ?")
        self.assertEqual(a['mode'], 'extractive_evidence_only'); self.assertEqual(llm.calls, [])


if __name__ == '__main__': unittest.main()
