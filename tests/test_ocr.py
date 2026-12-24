import unittest, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'pipeline'))
from ocr_ar import fix_number_order

class NumberOrder(unittest.TestCase):
    def test_swaps_visual_order(self):
        self.assertEqual(fix_number_order('مرسوم رقم 433-24 ومادة 7-91'), 'مرسوم رقم 24-433 ومادة 91-7')
    def test_leaves_dates_and_longer_chains(self):
        for s in ('2025-01-07', '1-2-3', 'سنة 2024'): self.assertEqual(fix_number_order(s), s)

if __name__ == '__main__': unittest.main()
