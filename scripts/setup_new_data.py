#!/usr/bin/env python3
"""Install the expanded chunk file (run once, from anywhere). Old file and old index are kept as backups."""
import gzip, shutil, sys
from pathlib import Path
R = Path(__file__).resolve().parent.parent
FILES = {'legal_chunks': R/'artifacts_final/chunking/legal_chunks_final_v1.jsonl',
         'documents': R/'artifacts_final/cleaning/documents_v3_1.jsonl'}
def backup_of(p): return p.with_name(p.stem + '_50pdf_backup.jsonl')
missing = [f'{n}_part{i}.jsonl.gz' for n in FILES for i in (1, 2) if not (R/'data_new'/f'{n}_part{i}.jsonl.gz').exists()]
if missing: sys.exit(f'Missing {missing}: unzip ALL the zip files into the same place first.')
for name, target in FILES.items():
    if backup_of(target).exists(): print(name, ': already installed, skipped'); continue
    tmp = target.with_suffix('.tmp')
    with open(tmp, 'wb') as out:
        for i in (1, 2):
            with gzip.open(R/'data_new'/f'{name}_part{i}.jsonl.gz', 'rb') as f: shutil.copyfileobj(f, out)
    target.rename(backup_of(target)); tmp.rename(target); print(name, ': installed')
idx = R/'artifacts_final/embeddings/retrieval_v2'
old = idx.with_name('retrieval_v2_50pdf_backup')
if idx.exists() and not old.exists(): idx.rename(old)
print('Next: python retrieval/build_index.py')
