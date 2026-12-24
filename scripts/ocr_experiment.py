"""OCR comparison on sample JORADP pages. References: French = embedded PDF text layer (not a verified transcription);
Arabic = legal numbers read from the page image by the assistant (not yet human-verified)."""
import pymupdf, subprocess, time, re, json, sys, collections, resource
from PIL import Image, ImageOps
AR = {('ar01.pdf', 6): '24-433 24-434 18-15 23-22 24-02 24-10 24-11 91-7'.split(),
      ('ar03.pdf', 4): '25-56 25-53 21-01 84-09 95-24 04-08 08-09 18-07 23-404 24-374 15-234 66-155 66-156 75-58 75-59 90-11'.split()}
FR = [('fr01.pdf', 5), ('fr03.pdf', 4)]
def render(pdf, page, dpi):
    px = pymupdf.open(pdf)[page-1].get_pixmap(dpi=dpi, colorspace='gray')
    return Image.frombytes('L', (px.width, px.height), px.samples)
def ocr(img, lang, model):
    img.save('p.png')
    return subprocess.run(['tesseract', 'p.png', 'stdout', '--tessdata-dir', f'/tmp/td_{model}', '-l', lang, '--psm', '3'], capture_output=True, text=True, check=True).stdout
def digits(s): return re.sub('[\u200e\u200f\u202a-\u202e]', '', s).translate(str.maketrans('٠١٢٣٤٥٦٧٨٩', '0123456789'))
def words(s): return re.findall(r'\w+', s.lower())
def f1(a, b):
    a, b = collections.Counter(words(a)), collections.Counter(words(b)); m = sum((a & b).values())
    return 2*m/(sum(a.values())+sum(b.values()))
def main():
    out = []
    for model in ('fast', 'best'):
        for dpi, pre in ((200, 'none'), (300, 'none'), (300, 'binarize')):
            def get(pdf, page, lang):
                im = render(pdf, page, dpi)
                if pre == 'binarize': im = ImageOps.autocontrast(im).point(lambda v: 255 if v > 160 else 0)
                return ocr(im, lang, model)
            t = time.time(); ok = rev = n = 0; ar_text = []
            for (pdf, page), nums in AR.items():
                x = digits(get(pdf, page, 'ara')); ar_text.append(x); found = set(re.findall(r'(?<![\d-])\d{1,3}-\d{1,3}(?![\d-])', x))
                for k in nums:
                    n += 1; a, b = k.split('-')
                    if k in found: ok += 1
                    elif f'{b}-{a}' in found: rev += 1
            ta = (time.time()-t)/len(AR)
            t = time.time(); score = []
            for pdf, page in FR: score.append(f1(get(pdf, page, 'fra'), pymupdf.open(pdf)[page-1].get_text()))
            r = dict(model=model, dpi=dpi, preprocessing=pre, ar_numbers_correct=ok, ar_numbers_reversed=rev, ar_numbers_total=n,
                     ar_sec_per_page=round(ta, 1), fr_word_f1_vs_textlayer=round(sum(score)/len(score), 4), fr_sec_per_page=round((time.time()-t)/len(FR), 1))
            print(json.dumps(r), flush=True); out.append(r)
            if model == 'best' and dpi == 300 and pre == 'none': open('sample_ar.txt', 'w').write('\n=====\n'.join(ar_text))
    json.dump(out, open('ocr_results.json', 'w'), indent=1)
if __name__ == '__main__': main()
