#!/usr/bin/env python3
"""Orchestrator. Validates inputs, runs each stage only if its output is missing/stale, never overwrites, logs everything.
Usage: python3 pipeline/run_all.py            # build missing stages + verify
       python3 pipeline/run_all.py --verify   # verify only (no building)"""
import json, sys, subprocess, hashlib, time, os
from pathlib import Path
R = Path(__file__).resolve().parent.parent; PY = sys.executable; VERIFY_ONLY = '--verify' in sys.argv
LOG = R/'logs'/f"run_all_{time.strftime('%Y%m%d_%H%M%S')}.log"; LOG.parent.mkdir(exist_ok=True); summary = []
def md5(p): return hashlib.md5(open(p, 'rb').read()).hexdigest()
def log(m):
    print(m, flush=True); open(LOG, 'a', encoding='utf-8').write(m + '\n')
def run(cmd, env=None):
    p = subprocess.run(cmd, cwd=R, capture_output=True, text=True, env={**os.environ, 'HF_HUB_OFFLINE': '1', **(env or {})}); open(LOG, 'a', encoding='utf-8').write(p.stdout[-3000:] + p.stderr[-1500:]); return p.returncode == 0, p
def stage(name, inputs, output, cmd=None, check=None):
    miss = [str(i) for i in inputs if not Path(i).exists()]
    if miss: summary.append((name, 'FAILED: missing input ' + ', '.join(miss))); log(f'[{name}] FAILED missing input {miss}'); return False
    if Path(output).exists() and (check is None or check()): summary.append((name, 'OK (up to date, skipped)')); log(f'[{name}] up to date'); return True
    if VERIFY_ONLY or cmd is None: summary.append((name, 'MISSING/STALE (verify-only)')); log(f'[{name}] missing or stale'); return False
    ok, p = run(cmd); summary.append((name, 'BUILT' if ok else 'FAILED (see log)')); log(f'[{name}] {"built" if ok else "FAILED"}'); return ok
# 1 environment
try:
    import numpy, scipy, sentence_transformers, streamlit, torch; env_ok = sys.version_info[:2] >= (3, 11)
except Exception as e: env_ok = False; log(f'environment: {e}')
summary.append(('1 environment', 'OK' if env_ok else 'FAILED (use /opt/miniconda3/bin/python3)')); log(f'python {sys.version.split()[0]} | env ok={env_ok}')
# 2 input validation (V3 baseline is read-only)
base = {'extracted_text/batch_50_v1.jsonl': None, 'cleaned_text/pages_cleaned_v3.jsonl': '5479b88b76d8f6a2790f6b3e263af13e', 'processed_documents/documents_v3.jsonl': '18d067d92831f862d8e3ee0fb218e5bc', 'joradp_manifest.csv': None}
bad = [k for k, v in base.items() if not (R/k).exists() or (v and md5(R/k) != v)]
summary.append(('2 input validation (V3 baseline md5)', 'OK' if not bad else f'FAILED {bad}')); log(f'baseline check: {bad or "ok"}')
# 3-4 cleaning/page classification (V3) are verified by byte-identical reproduction in /tmp (see audit); not rebuilt here.
summary.append(('3-5 cleaning, page classification, segmentation (V3)', 'baseline accepted (reproduced byte-identical in audit)'))
C = R/'artifacts_final'
ok = stage('6 Arabic repair v3_1', [R/'cleaned_text/pages_cleaned_v3.jsonl'], C/'cleaning/documents_v3_1.jsonl', [PY, 'pipeline/repair_arabic_v3_1.py'])
ok = ok and stage('7 legal-aware chunking', [C/'cleaning/documents_v3_1.jsonl', C/'cleaning/pages_cleaned_v3_1.jsonl'], C/'chunking/legal_chunks_final_v1.jsonl', [PY, 'pipeline/chunk_final.py'])
ok = ok and stage('8 chunk validation', [C/'chunking/legal_chunks_final_v1.jsonl'], C/'chunking/chunk_validation_final_v1.json', [PY, 'pipeline/validate_chunks.py'],
                  check=lambda: not json.load(open(C/'chunking/chunk_validation_final_v1.json'))['failed_checks'])
def idx_ok():
    m = json.load(open(C/'embeddings/retrieval_v2/index_manifest.json')); return m['chunks_md5'] == md5(C/'chunking/legal_chunks_final_v1.jsonl')
ok = ok and stage('9-10 embeddings + dense index (BM25 built at load)', [C/'chunking/legal_chunks_final_v1.jsonl'], C/'embeddings/retrieval_v2/embeddings.npy', [PY, 'retrieval/build_index.py'], check=idx_ok)
if ok:
    t = run([PY, '-m', 'unittest', 'discover', '-s', 'tests']); summary.append(('11-13 hybrid retrieval, RAG, UI smoke (unit tests)', 'OK' if t[0] else 'FAILED (see log)'))
    if not VERIFY_ONLY:
        for n, s in (('14 retrieval evaluation', 'evaluation/run_retrieval_eval.py'), ('14 RAG evaluation', 'evaluation/run_rag_eval_v2.py')): summary.append((n, 'OK' if run([PY, s])[0] else 'FAILED'))
log('\nSUMMARY'); [log(f'  {a:58s} {b}') for a, b in summary]
json.dump(summary, open(R/'logs'/'run_all_last_summary.json', 'w'), indent=1); sys.exit(0 if all(not b.startswith(('FAILED', 'MISSING')) for _, b in summary) else 1)
