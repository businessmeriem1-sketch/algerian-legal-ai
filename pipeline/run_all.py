#!/usr/bin/env python3
"""Orchestrator for the 50-PDF V3 baseline pipeline.

  python3 pipeline/run_all.py --verify               # READ-ONLY: checks environment, inputs, freshness of every output (no file is written)
  python3 pipeline/run_all.py --verify --with-tests  # + unit tests (still writes nothing in the project)
  python3 pipeline/run_all.py                        # builds ONLY missing stages; never overwrites; stops at the first failure
  options: --skip-baseline-check (expanded data, see HANDOFF_AR.md) | --with-eval (re-runs evaluations, overwrites reports)
Exit codes: 0 ok · 1 a stage is stale/missing/failed · 2 precondition failed (environment or baseline), nothing was built."""
import json, sys, subprocess, hashlib, time, os, argparse
from pathlib import Path
sys.dont_write_bytecode = True
R = Path(__file__).resolve().parent.parent; PY = sys.executable
ap = argparse.ArgumentParser(); ap.add_argument('--verify', action='store_true'); ap.add_argument('--with-tests', action='store_true')
ap.add_argument('--skip-baseline-check', action='store_true'); ap.add_argument('--with-eval', action='store_true'); ARGS = ap.parse_args()
LOG = None if ARGS.verify else R/'logs'/f"run_all_{time.strftime('%Y%m%d_%H%M%S')}.log"
summary = []

def md5(p, _b=1 << 20):
    h = hashlib.md5()
    with open(p, 'rb') as f:
        for blk in iter(lambda: f.read(_b), b''): h.update(blk)
    return h.hexdigest()
def jload(p):
    try: return json.load(open(p, encoding='utf-8')), None
    except Exception as e: return None, f'{type(e).__name__}: {str(e)[:80]}'
def log(m):
    print(m, flush=True)
    if LOG: LOG.parent.mkdir(exist_ok=True); open(LOG, 'a', encoding='utf-8').write(m + '\n')
def run(cmd):
    t0 = time.time(); p = subprocess.run(cmd, cwd=R, capture_output=True, text=True, env={**os.environ, 'HF_HUB_OFFLINE': '1', 'PYTHONDONTWRITEBYTECODE': '1'})
    log(f"$ {' '.join(map(str, cmd))}\n  return code {p.returncode} in {time.time() - t0:.1f}s")
    if p.returncode != 0: log('  --- stdout (tail) ---\n' + p.stdout[-1500:] + '\n  --- stderr (tail) ---\n' + p.stderr[-2500:])
    return p.returncode == 0
def finish(code):
    log('\nSUMMARY'); [log(f'  {a:58s} {b}') for a, b in summary]
    if LOG: (R/'logs'/'run_all_last_summary.json').write_text(json.dumps(summary, indent=1))
    sys.exit(code)

# ---- 1 environment (precondition) -------------------------------------------------------------------------------
try:
    import numpy, scipy, sentence_transformers, streamlit, torch; env_ok = sys.version_info[:2] >= (3, 11); env_msg = 'python >= 3.11 required' if not env_ok else ''
except Exception as e: env_ok, env_msg = False, f'{type(e).__name__}: {e}'
summary.append(('1 environment', 'OK' if env_ok else f'FAILED ({env_msg}; use /opt/miniconda3/bin/python3)')); log(f'python {sys.version.split()[0]} | env ok={env_ok}')
if not env_ok: finish(2)
# ---- 2 baseline inputs (precondition) ---------------------------------------------------------------------------
BASE = {'extracted_text/batch_50_v1.jsonl': None, 'cleaned_text/pages_cleaned_v3.jsonl': '5479b88b76d8f6a2790f6b3e263af13e', 'processed_documents/documents_v3.jsonl': '18d067d92831f862d8e3ee0fb218e5bc', 'joradp_manifest.csv': None}
if ARGS.skip_baseline_check: summary.append(('2 input validation', 'SKIPPED (--skip-baseline-check)'))
else:
    bad = [k for k, v in BASE.items() if not (R/k).exists() or (v and md5(R/k) != v)]
    summary.append(('2 input validation (V3 baseline md5)', 'OK' if not bad else f'FAILED {bad} (expanded data? use --skip-baseline-check)')); log(f'baseline check: {bad or "ok"}')
    if bad: finish(2)
summary.append(('3-5 cleaning, page classification, segmentation (V3)', 'baseline accepted (byte-identical reproduction, see audit)'))

# ---- stages: freshness is decided from the hashes recorded in each stage's own report, never from file existence -----
A = R/'artifacts_final'; CHUNKS = A/'chunking/legal_chunks_final_v1.jsonl'
def fresh_repair():
    rep, err = jload(A/'cleaning/repair_report.json')
    if err: return False, f'report unreadable ({err})'
    cur = {'pages_cleaned_v3': md5(R/'cleaned_text/pages_cleaned_v3.jsonl'), 'documents_v3': md5(R/'processed_documents/documents_v3.jsonl')}
    return rep.get('inputs_md5') == cur, 'inputs changed since the repair layer was built' if rep.get('inputs_md5') != cur else ''
def fresh_chunking():
    rep, err = jload(A/'chunking/chunking_final_report.json')
    if err: return False, f'report unreadable ({err})'
    cur = {'documents_v3_1': md5(A/'cleaning/documents_v3_1.jsonl'), 'pages_cleaned_v3_1': md5(A/'cleaning/pages_cleaned_v3_1.jsonl')}
    if rep.get('inputs_md5') != cur: return False, 'inputs changed since chunking'
    return rep.get('output_md5') == md5(CHUNKS), '' if rep.get('output_md5') == md5(CHUNKS) else 'chunk file differs from its report'
def fresh_validation():
    v, err = jload(A/'chunking/chunk_validation_final_v1.json')
    if err: return False, f'validation report unreadable ({err})'
    if v.get('failed_checks'): return False, f"validation has failed checks: {v['failed_checks']}"
    return v.get('chunks_md5') == md5(CHUNKS), '' if v.get('chunks_md5') == md5(CHUNKS) else 'validation report is not bound to the current chunk file (no/other chunks_md5)'
def fresh_index():
    man, err = jload(A/'embeddings/retrieval_v2/index_manifest.json')
    if err: return False, f'manifest unreadable ({err})'
    if man.get('chunks_md5') != md5(CHUNKS): return False, 'index was built from a different chunk file'
    ids, err = jload(A/'embeddings/retrieval_v2/chunk_ids.json')
    if err: return False, f'chunk_ids unreadable ({err})'
    cur = [json.loads(l)['chunk_id'] for l in open(CHUNKS, encoding='utf-8') if l.strip()]
    return ids == cur, '' if ids == cur else 'chunk_ids differ from the chunk file'
STAGES = [('6 Arabic repair v3_1', [A/'cleaning/documents_v3_1.jsonl', A/'cleaning/pages_cleaned_v3_1.jsonl', A/'cleaning/repair_report.json'], [R/'cleaned_text/pages_cleaned_v3.jsonl', R/'processed_documents/documents_v3.jsonl'], fresh_repair, [PY, 'pipeline/repair_arabic_v3_1.py']),
          ('7 legal-aware chunking', [CHUNKS, A/'chunking/chunking_final_report.json'], [A/'cleaning/documents_v3_1.jsonl', A/'cleaning/pages_cleaned_v3_1.jsonl'], fresh_chunking, [PY, 'pipeline/chunk_final.py']),
          ('8 chunk validation', [A/'chunking/chunk_validation_final_v1.json'], [CHUNKS], fresh_validation, [PY, 'pipeline/validate_chunks.py']),
          ('9-10 embeddings + dense index', [A/'embeddings/retrieval_v2/embeddings.npy', A/'embeddings/retrieval_v2/chunk_ids.json', A/'embeddings/retrieval_v2/index_manifest.json'], [CHUNKS], fresh_index, [PY, 'retrieval/build_index.py'])]
ok_all = True
for name, outputs, inputs, fresh, cmd in STAGES:
    miss_in = [str(i) for i in inputs if not i.exists()]
    if miss_in: summary.append((name, f'FAILED: missing input {miss_in}')); log(f'[{name}] missing input {miss_in}'); ok_all = False; break
    miss_out = [str(o) for o in outputs if not o.exists()]
    if not miss_out:
        up, why = fresh()
        if up: summary.append((name, 'OK (inputs/outputs hashes match)')); log(f'[{name}] up to date'); continue
        summary.append((name, f'STALE: {why}. Rebuild needs a NEW output location; the stage scripts refuse to overwrite.')); log(f'[{name}] stale: {why}'); ok_all = False; break
    if ARGS.verify: summary.append((name, f'MISSING outputs (verify-only): {[Path(m).name for m in miss_out]}')); log(f'[{name}] missing {miss_out}'); ok_all = False; break
    if any(Path(o).exists() for o in outputs): summary.append((name, 'PARTIAL outputs exist; remove or move them first (never overwritten)')); ok_all = False; break
    good = run(cmd); summary.append((name, 'BUILT' if good else 'FAILED (see log)')); ok_all = ok_all and good
    if not good: break
if ok_all and (ARGS.with_tests or not ARGS.verify):
    good = run([PY, '-m', 'unittest', 'discover', '-s', 'tests']); summary.append(('11-13 retrieval, RAG, UI (unit tests)', 'OK' if good else 'FAILED (see log)')); ok_all = ok_all and good
if ok_all and ARGS.with_eval and not ARGS.verify:
    for n, s in (('14 retrieval evaluation', 'evaluation/run_retrieval_eval.py'), ('14 RAG evaluation', 'evaluation/run_rag_eval_v2.py')): g = run([PY, s]); summary.append((n, 'OK' if g else 'FAILED')); ok_all = ok_all and g
finish(0 if ok_all else 1)
