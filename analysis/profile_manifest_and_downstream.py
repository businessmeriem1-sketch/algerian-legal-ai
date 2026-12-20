import csv, json, collections, re, statistics
from pathlib import Path
R=Path('/Users/sa/Projects/algerian_legal_ai')
rows=list(csv.DictReader(open(R/'joradp_manifest.csv',encoding='utf-8')))
out={'manifest_rows':len(rows),'cols':list(rows[0].keys())}
def parse(p):
    m=re.match(r'.*?(arabe|francais)/(\d{4})/(.+)$',p); return m.groups() if m else (None,None,p)
cnt=collections.Counter(); size=collections.Counter(); bylang=collections.Counter()
shas=collections.defaultdict(list); odd=[]
for r in rows:
    l,y,f=parse(r['path'])
    if not l: odd.append(r['path']); continue
    cnt[(l,y)]+=1; size[l]+=int(r['size']); bylang[l]+=1; shas[r['sha']].append(r['path'])
out['by_lang']=dict(bylang); out['size_GB']={k:round(v/1e9,2) for k,v in size.items()}
yrs=sorted(set(y for _,y in cnt))
out['year_range']=(yrs[0],yrs[-1]); out['n_years']=len(yrs)
out['per_year']={y:{'ar':cnt.get(('arabe',y),0),'fr':cnt.get(('francais',y),0)} for y in yrs}
out['year_imbalance']=[y for y in yrs if cnt.get(('arabe',y),0)!=cnt.get(('francais',y),0)]
out['dup_sha_groups']=[v for v in shas.values() if len(v)>1]
out['odd_paths']=odd[:5]
sz=[int(r['size']) for r in rows]
out['size_stats']={'min':min(sz),'median':statistics.median(sz),'max':max(sz),'lt50KB':sum(s<50000 for s in sz)}
out['largest']=[(r['path'],round(int(r['size'])/1e6,1)) for r in sorted(rows,key=lambda r:-int(r['size']))[:5]]
# which manifest files were processed
proc=set()
for l in open(R/'cleaned_text/pages_cleaned_v2.jsonl',encoding='utf-8'):
    x=json.loads(l); m=re.search(r'(arabe|francais)/(\d{4})/(JORADP_\d+)',x['source']); proc.add('/'.join(m.groups()))
out['processed_pdfs']=len(proc); out['coverage_pct']=round(100*len(proc)/len(rows),2)
# downstream
D=R/'processed_documents'
down={}
for f in sorted(D.iterdir()):
    if f.suffix=='.jsonl':
        recs=[json.loads(l) for l in open(f,encoding='utf-8') if l.strip()]
        down[f.name]={'n':len(recs),'keys':sorted(set(k for r in recs for k in r))[:14]}
    else: down[f.name]={'size_KB':round(f.stat().st_size/1024,1)}
out['downstream']=down
for name in ['canonical_documents_ar_v2.jsonl','chunks_JORADP_01_v1.jsonl','legal_references_v1.jsonl']:
    recs=[json.loads(l) for l in open(D/name,encoding='utf-8') if l.strip()]
    out['sample_'+name]=json.dumps(recs[min(2,len(recs)-1)],ensure_ascii=False)[:600]
    out['types_'+name]=dict(collections.Counter(r.get('document_type') or r.get('ref_type') or r.get('type') for r in recs).most_common(8))
print(json.dumps(out,ensure_ascii=False,indent=1))
