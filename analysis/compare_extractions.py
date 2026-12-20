import json, re, unicodedata, collections, statistics
from pathlib import Path
R=Path('/Users/sa/Projects/algerian_legal_ai')
def load(p): return [json.loads(l) for l in open(R/p,encoding='utf-8') if l.strip()]
def key(x):
    m=re.search(r'(arabe|francais)/(\d{4})/(JORADP_\d+)',x['source']); return ('/'.join(m.groups()),x['page'])
FWD=['رئيس الجمهورية','الجمهورية الجزائرية','وزير المالية','بناء على','الجريدة الرسمية','يرسم ما يأتي','المادة الأولى','الشعبية','مرسوم رئاسي','مرسوم تنفيذي','وزير الدولة','في ']
REV=['الجمهورية رئيس','الجزائرية الجمهورية','المالية وزير','على بناء','الرسمية الجريدة','يأتي ما يرسم','الأولى المادة','رئاسي مرسوم','تنفيذي مرسوم','الدولة وزير']
tok=re.compile(r'[\u0621-\u064A]+')
def nz(t): return unicodedata.normalize('NFKC',t or '')
def metrics(t):
    t=re.sub(r'[\u064B-\u0652\u0640]','',nz(t)); t=re.sub(r'\s+',' ',t)
    f=sum(t.count(p) for p in FWD[:-1]); r=sum(t.count(p) for p in REV)
    ws=tok.findall(t); n=len(ws) or 1
    ta=sum(1 for w in ws if w[0]=='ة')/n
    return f,r,ta,n
srcs={'pages.jsonl':('extracted_text/pages.jsonl','text'),
 'all_pages_v1.text':('extracted_text/all_pages_v1.jsonl','text'),
 'batch_50.text':('extracted_text/batch_50_v1.jsonl','text'),
 'batch_50.original':('extracted_text/batch_50_v1.jsonl','original_text'),
 'cleaned_pages.original':('cleaned_text/cleaned_pages.jsonl','original_text'),
 'cleaned_v2.cleaned':('cleaned_text/pages_cleaned_v2.jsonl','cleaned_text')}
out={}
perpdf={}
for name,(p,fld) in srcs.items():
    recs=[r for r in load(p) if re.search('arabe',r['source'])]
    F=R_=0; tas=[]; pages=0
    for r in recs:
        f,rv,ta,n=metrics(r.get(fld)); F+=f; R_+=rv; tas.append(ta); pages+=1
        d=perpdf.setdefault((name,key(r)[0]),[0,0]); d[0]+=f; d[1]+=rv
    out[name]={'ar_pages':pages,'fwd_phrases':F,'rev_phrases':R_,'rev_share_%':round(100*R_/max(1,F+R_),1),'ta_initial_mean_%':round(100*statistics.mean(tas),2)}
print(json.dumps(out,indent=1))
# per-pdf: which pdfs have reversed in pages.jsonl vs fine in batch_50.text
pdfs=sorted(set(k[1] for k in perpdf))
print('\nPDF | pages.jsonl fwd/rev | all_pages_v1 fwd/rev | batch50.text fwd/rev')
for p in pdfs:
    row=[perpdf.get((n,p)) for n in ('pages.jsonl','all_pages_v1.text','batch_50.text')]
    print(p,row)
