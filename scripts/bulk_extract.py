#!/usr/bin/env python3
"""Bulk extraction of JORADP issues listed in joradp_manifest.csv (download -> text layer or OCR).
Resumable: one JSONL per issue in OUT/parts; finished issues are skipped. Re-run after any interruption.
Output records match extracted_text/batch_50_v1.jsonl usage (source, file, page, text, original_text) + method.

  python bulk_extract.py --manifest joradp_manifest.csv --out bulk --lang francais --years 2002-2025
  python bulk_extract.py --manifest joradp_manifest.csv --out bulk --lang arabe --years 2002-2025 --workers 8

Needs: pip install pymupdf ; Tesseract with 'ara' and 'fra' for OCR pages."""
import os
os.environ.setdefault('OMP_THREAD_LIMIT', '1')  # one thread per tesseract; parallelism comes from --workers
import argparse, csv, hashlib, json, subprocess, sys, time, unicodedata, urllib.request
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'pipeline'))
from ocr_ar import fix_number_order, fix_title_keywords

# Arabic is OCRed at 200 dpi: at 300 dpi Tesseract drops repeated digits more often (25-56 read as 56-5).
OCR_DPI = {'ara': 200, 'fra': 300}

def blob_sha(b):  # manifest 'sha' column is the git blob SHA-1
    return hashlib.sha1(b'blob %d\0' % len(b) + b).hexdigest()

def tesseract(png, lang):
    p = subprocess.run(['tesseract', 'stdin', 'stdout', '-l', lang], input=png, capture_output=True, check=True, timeout=300)
    return p.stdout.decode('utf-8', 'replace')

def find_gutter(pix):
    """x position of the column separator (blank band or thin vertical rule) near the page centre, else None."""
    import numpy as np
    a = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.stride)[:, :pix.width]
    h, w = a.shape
    body = a[int(h * .12):int(h * .92)] < 150
    ink = body.mean(axis=0)
    lo, hi = int(w * .42), int(w * .58)
    rule = lo + int(ink[lo:hi].argmax())
    if ink[rule] > .6:                       # printed vertical rule
        return rule
    blank = np.convolve((ink < .02).astype(float), np.ones(15) / 15, 'same')[lo:hi]
    if blank.max() > .99:
        xs = np.where(blank > .99)[0] + lo
        return int(xs[np.abs(xs - w / 2).argmin()])
    return None

def ocr(page, lang):
    import pymupdf
    pix = page.get_pixmap(dpi=300, colorspace='gray')
    x = find_gutter(pix)          # column detection is calibrated on the 300 dpi render
    dpi = OCR_DPI[lang]
    if x is None:
        return tesseract(page.get_pixmap(dpi=dpi, colorspace='gray').tobytes('png'), lang)
    r, s = page.rect, 72 / 300
    cut, head = r.x0 + x * s, r.y0 + r.height * .075
    part = lambda box: tesseract(page.get_pixmap(dpi=dpi, colorspace='gray', clip=box).tobytes('png'), lang)
    left = pymupdf.Rect(r.x0, head, cut - 1.5, r.y1)
    right = pymupdf.Rect(cut + 1.5, head, r.x1, r.y1)
    cols = (right, left) if lang == 'ara' else (left, right)   # reading order
    return '\n'.join([part(pymupdf.Rect(r.x0, r.y0, r.x1, head))] + [part(c) for c in cols])

def garbled(t):
    """Broken font encodings show up as control characters instead of letters/spaces."""
    return sum(c < ' ' and c not in '\n\r\t' for c in t) > 0.01 * len(t)

def process(row, out, keep_pdf):
    import pymupdf
    _, lang, year, name = row['path'].split('/')
    part = out / 'parts' / f'{lang}_{year}_{name[:-4]}.jsonl'
    if part.exists():
        return 'skipped', 0
    pdf = out / 'pdfs' / f'{lang}_{year}_{name}'
    if not pdf.exists():
        for attempt in range(3):
            try:
                data = urllib.request.urlopen(row['download_url'], timeout=120).read(); break
            except Exception:
                if attempt == 2: raise
                time.sleep(3 * (attempt + 1))
        if blob_sha(data) != row['sha']:
            raise ValueError('checksum mismatch')
        pdf.write_bytes(data)
    records = []
    with pymupdf.open(pdf) as doc:
        for i, page in enumerate(doc, 1):
            native = page.get_text()
            # Arabic text layers in this archive are often broken (wrong encoding, duplicated glyphs): always OCR.
            if lang == 'francais' and len(native.strip()) > 200 and not garbled(native):
                text, method = native, 'text_layer'
            else:
                text, method = ocr(page, 'ara' if lang == 'arabe' else 'fra'), 'ocr'
            # original_text stays exactly as extracted; only 'text' gets the Arabic OCR repairs.
            fixed = fix_title_keywords(fix_number_order(text)) if method == 'ocr' and lang == 'arabe' else text
            records.append({'source': row['path'], 'file': name, 'page': i,
                            'text': unicodedata.normalize('NFKC', fixed), 'original_text': text, 'method': method,
                            **({'ocr_repaired': True, 'ocr_dpi': OCR_DPI['ara']} if method == 'ocr' and lang == 'arabe' else {})})
    tmp = part.with_suffix('.tmp')
    tmp.write_text(''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in records), encoding='utf-8')
    tmp.replace(part)
    if not keep_pdf:
        pdf.unlink()
    return 'done', len(records)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--manifest', default='joradp_manifest.csv')
    ap.add_argument('--out', default='bulk')
    ap.add_argument('--lang', choices=['arabe', 'francais'], required=True)
    ap.add_argument('--years', default='2002-2025', help='e.g. 2025 or 1962-2001')
    ap.add_argument('--workers', type=int, default=os.cpu_count())
    ap.add_argument('--max-minutes', type=float, default=0, help='stop starting new issues after this time')
    ap.add_argument('--keep-pdf', action='store_true')
    a = ap.parse_args()
    lo, _, hi = a.years.partition('-'); lo, hi = int(lo), int(hi or lo)
    out = Path(a.out); (out / 'parts').mkdir(parents=True, exist_ok=True); (out / 'pdfs').mkdir(exist_ok=True)
    rows = [r for r in csv.DictReader(open(a.manifest, encoding='utf-8'))
            if r['path'].split('/')[1] == a.lang and lo <= int(r['path'].split('/')[2]) <= hi]
    rows.sort(key=lambda r: (-int(r['path'].split('/')[2]), r['path']))  # newest first
    pending = [r for r in rows if not (out / 'parts' / '{}_{}_{}.jsonl'.format(*r['path'].split('/')[1:3], r['path'].split('/')[3][:-4])).exists()]
    print(f'{len(rows)} issues selected, {len(pending)} pending', flush=True)
    start = time.time(); n = pages = 0; errors = []
    with ProcessPoolExecutor(a.workers) as ex:
        queue = iter(pending); running = {}
        def submit():
            if a.max_minutes and time.time() - start > a.max_minutes * 60: return
            r = next(queue, None)
            if r: running[ex.submit(process, r, out, a.keep_pdf)] = r
        for _ in range(a.workers * 2): submit()
        while running:
            f = next(as_completed(running)); r = running.pop(f)
            try:
                _, p = f.result(); n += 1; pages += p
            except Exception as e:
                errors.append({'path': r['path'], 'error': str(e)[:200]})
            if n % 100 == 0 and n: print(f'{n} issues, {pages} pages, {time.time()-start:.0f}s', flush=True)
            submit()
    (out / f'errors_{a.lang}.json').write_text(json.dumps(errors, indent=1), encoding='utf-8')
    print(f'finished: {n} issues, {pages} pages, {len(errors)} errors, {time.time()-start:.0f}s')

if __name__ == '__main__':
    sys.exit(main())
