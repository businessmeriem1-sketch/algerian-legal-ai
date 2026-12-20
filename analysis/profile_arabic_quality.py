import json, re, collections, statistics, csv
from pathlib import Path
R=Path('/Users/sa/Projects/algerian_legal_ai')
def load(p):
    return [json.loads(l) for l in open(R/p,encoding='utf-8') if l.strip()]
c2=load('cleaned_text/pages_cleaned_v2.jsonl')
AR=re.compile('[\u0621-\u064A]')
tok=re.compile(r'[\u0621-\u064A\u064B-\u0652]+')
# impossible word-initial letters in Arabic: ة (ta marbuta) and also words starting with ً etc. ; shadda/tashkeel detached
def score(t):
    ws=tok.findall(t)
    if not ws: return None
    n=len(ws)
    ta=sum(1 for w in ws if w[0]=='ة')
    # words ending in 'ال' or 'لا'+... stub: word ending with definite article 'ال' (len>3)
    endal=sum(1 for w in ws if len(w)>3 and w.endswith('ال') )
    # ta marbuta mid-word followed by letters (ة not at end): 'ةالجزائري'
    mid=sum(1 for w in ws if 'ة' in w[:-1] and not w.endswith('ة') and w.index('ة')<len(w)-1 and w.index('ة')<=1)
    # arabic-indic digits scrambled
    return {'n':n,'ta_initial':ta/n,'ends_al':endal/n,'ta_early':mid/n}
rows=[]
for x in c2:
    if x['language']!='AR': continue
    s=score(x['cleaned_text'])
    if not s: continue
    s['bad']=round(s['ta_initial']+s['ends_al']+s['ta_early'],4)
    s['src']=re.search(r'JORADP_\d+',x['source']).group(0); s['page']=x['page']; s['rag']=x['rag_status']; s['ptype']=x['page_type']
    s['indic']=len(re.findall('[\u0660-\u0669]',x['cleaned_text']))
    s['indic_bad']=len(re.findall('[\u0660-\u0669]{2,}',x['original_text']))
    rows.append(s)
bads=[r['bad'] for r in rows]
out={'arabic_pages_scored':len(rows),'bad_mean':round(statistics.mean(bads),4),'bad_median':round(statistics.median(bads),4),
 'thr':{}}
for t in (0.02,0.05,0.10,0.20):
    out['thr'][t]=sum(b>=t for b in bads)
# baseline: clean French page-> n/a. Show distribution by buckets
buckets=collections.Counter()
for b in bads:
    k='<0.02' if b<0.02 else '<0.05' if b<0.05 else '<0.10' if b<0.10 else '<0.20' if b<0.2 else '>=0.20'
    buckets[k]+=1
out['buckets']=dict(buckets)
out['by_rag']={k:{'n':len(v),'mean_bad':round(statistics.mean(v),4)} for k,v in ((rg,[r['bad'] for r in rows if r['rag']==rg]) for rg in set(r['rag'] for r in rows))}
out['worst']=[(r['src'],r['page'],r['bad']) for r in sorted(rows,key=lambda r:-r['bad'])[:10]]
out['best']=[(r['src'],r['page'],r['bad']) for r in sorted(rows,key=lambda r:r['bad'])[:5]]
# per source
bs=collections.defaultdict(list)
for r in rows: bs[r['src']].append(r['bad'])
out['per_source_mean']={k:round(statistics.mean(v),3) for k,v in sorted(bs.items(),key=lambda kv:-statistics.mean(kv[1]))}
json.dump(rows,open(R/'analysis/arabic_page_scores.json','w'),ensure_ascii=False)
print(json.dumps(out,ensure_ascii=False,indent=1))
# samples of best and worst
by={(r['src'],r['page']):r for r in rows}
def show(s,p):
    for x in c2:
        if x['language']=='AR' and re.search(s,x['source']) and x['page']==p: print('\n---',s,p,'\n',x['cleaned_text'][:400])
w=out['worst'][0]; b=out['best'][0]
show(w[0],w[1]); show(b[0],b[1])
