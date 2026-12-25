import unittest, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'pipeline'))
from ocr_ar import fix_number_order

class NumberOrder(unittest.TestCase):
    def test_swaps_visual_order(self):
        self.assertEqual(fix_number_order('مرسوم رقم 433-24 ومادة 7-91'), 'مرسوم رقم 24-433 ومادة 91-7')
    def test_leaves_dates_and_longer_chains(self):
        for s in ('2025-01-07', '1-2-3', 'سنة 2024'): self.assertEqual(fix_number_order(s), s)

class BulkPath(unittest.TestCase):
    """The bulk extractor must apply the repairs to 'text' and keep the raw OCR in 'original_text'."""
    def test_arabic_is_repaired_at_200_dpi_and_raw_is_kept(self):
        import json, tempfile, types
        from pathlib import Path
        from unittest import mock
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'scripts'))
        import bulk_extract as B
        raw = 'مرسوم ركاسي رقم 81-25'
        page = types.SimpleNamespace(get_text=lambda: '')
        class Doc(list):
            def __enter__(self): return self
            def __exit__(self, *a): return False
        with tempfile.TemporaryDirectory() as d, mock.patch.dict(sys.modules, {'pymupdf': types.SimpleNamespace(open=lambda p: Doc([page]))}), mock.patch.object(B, 'ocr', return_value=raw):
            out = Path(d); (out / 'parts').mkdir(); (out / 'pdfs').mkdir(); (out / 'pdfs' / 'arabe_2025_X.pdf').write_bytes(b'x')
            B.process({'path': 'joradp/arabe/2025/X.pdf'}, out, True)
            rec = json.loads((out / 'parts' / 'arabe_2025_X.jsonl').read_text(encoding='utf-8'))
        self.assertEqual((rec['text'], rec['original_text']), ('مرسوم رئاسي رقم 25-81', raw))
        self.assertEqual((B.OCR_DPI['ara'], rec['ocr_dpi']), (200, 200))

class ContentsPage(unittest.TestCase):
    def setUp(self):
        import clean_v3
        self.classify = clean_v3.classify
    ENTRY = 'مرسوم رئاسي مؤرخ في 19 شعبان عام 1446, يتضمن إنهاء مهام والي ممم مه عه'
    def test_misread_contents_heading_is_toc(self):
        self.assertEqual(self.classify('فضرس\nمراسيم فردية\n' + self.ENTRY, 'ar', 2), 'TOC')
    def test_contents_continuation_without_heading_is_toc(self):
        self.assertEqual(self.classify('\n'.join([self.ENTRY] * 5), 'ar', 3), 'TOC')
    def test_real_decree_pages_are_not_toc(self):
        for body in ('إن رئيس الجمهورية,\n- بناء على الدستور', 'بموجب مرسوم رئاسي تنهى مهام السيد', 'المادة 2 : ينشر هذا المرسوم'):
            self.assertNotEqual(self.classify('\n'.join([self.ENTRY] * 5 + [body]), 'ar', 3), 'TOC')

if __name__ == '__main__': unittest.main()
