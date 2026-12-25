"""Run the app on the full corpus (1,964 PDFs, 250,001 chunks):  python run_full.py

First run: unpacks data_new/ and downloads the prebuilt embedding index (GitHub release) into artifacts_full/.
"""
import gzip, os, shutil, subprocess, sys, urllib.request, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'artifacts_full'
INDEX = OUT / 'index'
URL = os.environ.get('ALAI_INDEX_URL', 'https://github.com/businessmeriem1-sketch/algerian-legal-ai/releases/download/full-index-v1/index_minilm_full.zip')
FILES = ('embeddings.npy', 'chunk_ids.json', 'index_manifest.json')

def unpack(name, target):
    if target.exists(): return
    print('unpacking', name, '...')
    tmp = target.with_suffix('.tmp')
    with open(tmp, 'wb') as out:                     # raw bytes: the index stores the md5 of this exact file
        for i in (1, 2):
            with gzip.open(ROOT / f'data_new/{name}_part{i}.jsonl.gz', 'rb') as f: shutil.copyfileobj(f, out)
    tmp.replace(target)

def get_index():
    if all((INDEX / f).exists() for f in FILES): return
    archive = OUT / 'index_minilm_full.zip'
    if not archive.exists():
        print('downloading the index (several hundred MB) ...')
        tmp = archive.with_suffix('.part')
        urllib.request.urlretrieve(URL, tmp); tmp.replace(archive)
    INDEX.mkdir(exist_ok=True)
    with zipfile.ZipFile(archive) as z:
        for f in FILES: z.extract(f, INDEX)

def main():
    OUT.mkdir(exist_ok=True)
    unpack('legal_chunks', OUT / 'chunks.jsonl'); unpack('documents', OUT / 'documents.jsonl')
    get_index()
    env = dict(os.environ, ALAI_CHUNKS=str(OUT / 'chunks.jsonl'), ALAI_DOCS=str(OUT / 'documents.jsonl'),
               ALAI_INDEX=str(INDEX), HF_HUB_OFFLINE='0', PYTHONUTF8='1')
    if '--prepare-only' not in sys.argv:
        print('starting the app; loading 250,001 chunks takes a few minutes ...')
        sys.exit(subprocess.call([sys.executable, '-m', 'streamlit', 'run', str(ROOT / 'app.py')], env=env))

if __name__ == '__main__': main()
