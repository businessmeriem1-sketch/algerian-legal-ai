"""Held-out check: decree numbers cited in the French text layer vs Arabic OCR of the same issue (first 12 pages)."""
import pymupdf, re, json, sys
from ocr_experiment import render, ocr, digits
NUM = re.compile(r'(?<![\d\-/])(\d{2})\s?-\s?(\d{1,3})(?![\d\-/])')
res = []
for n in ('05', '10'):
    fr = pymupdf.open(f'f{n}.pdf'); ar = pymupdf.open(f'a{n}.pdf'); k = min(12, len(fr), len(ar))
    ref = {f'{a}-{b}' for p in range(k) for a, b in NUM.findall(fr[p].get_text().replace('\u2011', '-'))}
    for dpi in (200, 300):
        raw, fixed = set(), set()
        for p in range(k):
            x = digits(ocr(render(f'a{n}.pdf', p+1, dpi), 'ara', 'fast'))
            for a, b in re.findall(r'(?<![\d\-/])(\d{1,3})-(\d{1,3})(?![\d\-/])', x): raw.add(f'{a}-{b}'); fixed.add(f'{b}-{a}')
        r = dict(issue=n, pages=k, dpi=dpi, ref_numbers=len(ref), found_as_is=len(ref & raw), found_after_swap=len(ref & fixed), missing=sorted(ref - fixed)[:8])
        print(json.dumps(r), flush=True); res.append(r)
json.dump(res, open('ocr_heldout.json', 'w'), indent=1)
