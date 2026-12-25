"""Resumable Arabic OCR for JORADP issues (Tesseract, 200 dpi). Raw output is kept; number-order repair is written beside it.

usage: python pipeline/ocr_ar.py --pdf-dir DIR --out ocr_runs/v1 [--tessdata DIR] [--limit N]
"""
import argparse, hashlib, json, os, re, subprocess, tempfile, time
from pathlib import Path

HYPHEN_NUM = re.compile(r'(?<![\d\-/])(\d{1,3})-(\d{1,3})(?![\d\-/])')

def fix_number_order(text):
    """Tesseract (ara) emits hyphenated numbers in visual order: printed 24-433 comes out as 433-24. Swap them back."""
    return HYPHEN_NUM.sub(r'\2-\1', re.sub('[\u200e\u200f\u202a-\u202e]', '', text))

# Seen on JORADP 12/2025 p.4: 'رئاسي' read as 'ركاسي' hid a whole decree from the segmenter. Title keyword only.
MISREAD_TITLE = re.compile(r'(مرسوم\s+)ر[كنيى]اسي')

def fix_title_keywords(text):
    return MISREAD_TITLE.sub(r'\1رئاسي', text)

def version():
    return subprocess.run(['tesseract', '--version'], capture_output=True, text=True).stdout.split('\n')[0]

def ocr_page(page, tessdata, dpi):
    with tempfile.TemporaryDirectory() as d:
        png = os.path.join(d, 'p.png'); page.get_pixmap(dpi=dpi, colorspace='gray').save(png)
        cmd = ['tesseract', png, 'stdout', '-l', 'ara', '--psm', '3'] + (['--tessdata-dir', tessdata] if tessdata else [])
        return subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', check=True, timeout=180).stdout

def write(path, text):
    tmp = path.with_suffix('.tmp'); tmp.write_text(text, encoding='utf-8'); tmp.replace(path)

def main():
    import pymupdf
    ap = argparse.ArgumentParser()
    ap.add_argument('--pdf-dir', required=True); ap.add_argument('--out', required=True)
    ap.add_argument('--tessdata'); ap.add_argument('--dpi', type=int, default=200); ap.add_argument('--limit', type=int)
    a = ap.parse_args(); out = Path(a.out); engine = version()
    for pdf in sorted(Path(a.pdf_dir).rglob('*.pdf'))[:a.limit]:
        sha = hashlib.sha256(pdf.read_bytes()).hexdigest()
        d = out / f'{pdf.stem}_{sha[:8]}'; d.mkdir(parents=True, exist_ok=True); man = d / 'manifest.json'
        if man.exists() and json.loads(man.read_text(encoding='utf-8'))['status'] == 'processed': print('skip', pdf.name); continue
        rec = {'source': str(pdf), 'sha256': sha, 'engine': engine, 'dpi': a.dpi, 'status': 'processing', 'failed_pages': [], 'empty_pages': []}
        t = time.time()
        try:
            doc = pymupdf.open(pdf); rec['pages'] = len(doc)
            for i, page in enumerate(doc, 1):
                raw = d / f'p{i:04d}.raw.txt'
                if not raw.exists():
                    try: write(raw, ocr_page(page, a.tessdata, a.dpi))
                    except Exception as e: rec['failed_pages'].append({'page': i, 'error': repr(e)[:200]}); continue
                s = raw.read_text(encoding='utf-8')
                if len(s.strip()) < 20: rec['empty_pages'].append(i)
                write(d / f'p{i:04d}.fixed.txt', fix_title_keywords(fix_number_order(s)))
            rec['status'] = 'requires_manual_review' if rec['failed_pages'] or rec['empty_pages'] else 'processed'
        except Exception as e:
            rec['status'] = 'failed'; rec['error'] = repr(e)[:200]
        rec['seconds'] = round(time.time() - t, 1)
        write(man, json.dumps(rec, ensure_ascii=False, indent=1)); print(pdf.name, rec['status'], rec.get('pages'), rec['seconds'])

if __name__ == '__main__': main()
