import json, re, hashlib, statistics, collections, sys
from pathlib import Path
R = Path('/Users/sa/Projects/algerian_legal_ai')
def load(p):
    out=[]; bad=0
    with open(R/p, encoding='utf-8') as f:
        for l in f:
            l=l.strip()
            if not l: continue
            try: out.append(json.loads(l))
            except Exception: bad+=1
    return out,bad
PRES = re.compile('[\uFB50-\uFDFF\uFE70-\uFEFF]')
AR = re.compile('[\u0600-\u06FF]')
LAT = re.compile('[A-Za-z\u00C0-\u00FF]')
DIG = re.compile(r'\d')
def pct(a,b): return round(100*a/b,2) if b else 0
res={}
files = ['extracted_text/pages.jsonl','extracted_text/all_pages_v1.jsonl','extracted_text/batch_50_v1.jsonl',
 'cleaned_text/cleaned_pages.jsonl','cleaned_text/pages_cleaned_v1.jsonl','cleaned_text/pages_cleaned_v2.jsonl',
 'quality_reports/page_classification_v3.jsonl']
D={}
for f in files:
    d,bad=load(f); D[f]=d
    srcs=set(x.get('source') for x in d)
    res[f]={'records':len(d),'bad_lines':bad,'unique_sources':len(srcs),'keys':sorted(set(k for x in d for k in x))}
# source normalisation
def norm(s):
    s=s or ''
    m=re.search(r'(arabe|francais)/(\d{4})/(JORADP_\d+)',s)
    return '/'.join(m.groups()) if m else s
for f,d in D.items():
    res[f]['normalized_sources_sample']=sorted(set(norm(x.get('source')) for x in d))[:5]
    res[f]['normalized_unique']=len(set(norm(x.get('source')) for x in d))
# main: cleaned v2
c2=D['cleaned_text/pages_cleaned_v2.jsonl']; c1=D['cleaned_text/pages_cleaned_v1.jsonl']
cp=D['cleaned_text/cleaned_pages.jsonl']; p3=D['quality_reports/page_classification_v3.jsonl']
res['v2_language']=collections.Counter(x['language'] for x in c2)
res['v2_page_type']=collections.Counter(x['page_type'] for x in c2)
res['v2_rag_status']=collections.Counter(x['rag_status'] for x in c2)
res['v1_rag_status']=collections.Counter(x['rag_status'] for x in c1)
res['v1_page_type']=collections.Counter(x['page_type'] for x in c1)
res['v3_page_type_v3']=collections.Counter(x['page_type_v3'] for x in p3)
res['v3_page_type_v2']=collections.Counter(x['page_type_v2'] for x in p3)
res['v2_type_x_rag']={f"{k[0]}|{k[1]}":v for k,v in collections.Counter((x['page_type'],x['rag_status']) for x in c2).items()}
res['v2_lang_x_rag']={f"{k[0]}|{k[1]}":v for k,v in collections.Counter((x['language'],x['rag_status']) for x in c2).items()}
# differences v1 vs v2
diff_text=sum(1 for a,b in zip(c1,c2) if a['cleaned_text']!=b['cleaned_text'])
diff_type=sum(1 for a,b in zip(c1,c2) if a['page_type']!=b['page_type'])
res['v1_vs_v2']={'text_differs':diff_text,'type_differs':diff_type}
# text quality
def stats(recs,field):
    lens=[len(x.get(field) or '') for x in recs]
    return {'min':min(lens),'median':statistics.median(lens),'mean':round(statistics.mean(lens),1),'max':max(lens),
      'lt50':sum(l<50 for l in lens),'lt200':sum(l<200 for l in lens),'empty':sum(l==0 for l in lens)}
res['len_original']=stats(c2,'original_text'); res['len_cleaned']=stats(c2,'cleaned_text')
tot_o=sum(len(x['original_text']) for x in c2); tot_c=sum(len(x['cleaned_text']) for x in c2)
res['total_chars']={'original':tot_o,'cleaned':tot_c,'ratio':round(tot_c/tot_o,3)}
ar=[x for x in c2 if x['language']=='AR']
res['arabic_pages']={'n':len(ar),
 'pres_forms_pages_original':sum(1 for x in ar if PRES.search(x['original_text'])),
 'pres_forms_pages_cleaned':sum(1 for x in ar if PRES.search(x['cleaned_text'])),
 'pres_chars_original':sum(len(PRES.findall(x['original_text'])) for x in ar),
 'pres_chars_cleaned':sum(len(PRES.findall(x['cleaned_text'])) for x in ar),
 'replacement_char_pages':sum(1 for x in c2 if '\ufffd' in x['cleaned_text']),
 'ctrl_char_pages':sum(1 for x in c2 if re.search('[\x00-\x08\x0b\x0c\x0e-\x1f]',x['cleaned_text'])),
 'avg_latin_ratio':round(statistics.mean([len(LAT.findall(x['cleaned_text']))/max(1,len(x['cleaned_text'])) for x in ar]),4),
 'pages_arabic_ratio_lt_0.3':sum(1 for x in ar if len(AR.findall(x['cleaned_text']))/max(1,len(x['cleaned_text']))<0.3)}
fr=[x for x in c2 if x['language']=='FR']
res['french_pages']={'n':len(fr),'arabic_chars_pages':sum(1 for x in fr if len(AR.findall(x['cleaned_text']))>20),
 'pages_with_mojibake':sum(1 for x in fr if re.search('Ã.|â€',x['cleaned_text']))}
# duplicates
h=collections.defaultdict(list)
for x in c2:
    t=re.sub(r'\s+',' ',x['cleaned_text']).strip()
    if len(t)>30: h[hashlib.md5(t.encode()).hexdigest()].append((norm(x['source']),x['page']))
dups={k:v for k,v in h.items() if len(v)>1}
res['duplicate_pages']={'groups':len(dups),'pages_in_groups':sum(len(v) for v in dups.values()),'examples':list(dups.values())[:5]}
# repeated lines (headers/footers)
lc=collections.Counter()
for x in c2:
    for l in set(s.strip() for s in x['cleaned_text'].split('\n') if 3<len(s.strip())<120): lc[l]+=1
res['top_repeated_lines']=[(l,n) for l,n in lc.most_common(25) if n>=10]
# duplicates of source/page keys
kc=collections.Counter((norm(x['source']),x['page']) for x in c2)
res['dup_source_page_keys']=sum(1 for v in kc.values() if v>1)
srcs=collections.Counter(norm(x['source']) for x in c2)
res['sources']={'n':len(srcs),'pages_per_source_min':min(srcs.values()),'max':max(srcs.values()),'list':sorted(srcs)}
res['years']=dict(collections.Counter(s.split('/')[1] for s in srcs if '/' in s))
res['langdir']=dict(collections.Counter(s.split('/')[0] for s in srcs if '/' in s))
# language mismatch: source dir vs language field
mm=[(norm(x['source']),x['page'],x['language']) for x in c2 if ('arabe' in x['source'] and x['language']!='AR') or ('francais' in x['source'] and x['language']!='FR')]
res['lang_vs_dir_mismatch']=len(mm)
# word-order reversal heuristic: Arabic page where cleaned begins with 'العدد' near end
res['sample_cleaned']=[ar[i]['cleaned_text'][:300] for i in (0,10,200,500)]
res['sample_fr']=[fr[i]['cleaned_text'][:300] for i in (0,100)]
json.dump(res,open(R/'analysis/profile_pages.json','w',encoding='utf-8'),ensure_ascii=False,indent=1,default=list)
print(json.dumps(res,ensure_ascii=False,indent=1,default=list)[:14000])
