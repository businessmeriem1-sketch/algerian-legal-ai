#!/usr/bin/env python3
"""Version registry: classify every project file, hash it, and verify later that nothing authoritative drifted.
usage: registry.py build | verify      (never modifies project data; writes only under artifacts_final/registry)"""
import sys, json, hashlib, re, os, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config as C
P = C.PROJECT_DIR
SKIP_DIRS = {'.git', '__pycache__', '.ipynb_checkpoints', 'artifacts_final', '.venv'}
# (regex on relative path, role, reason)  — first match wins
RULES = [
 (r'^extracted_text/batch_50_v1\.jsonl$', 'AUTHORITATIVE', 'Raw extraction in logical order; 0 reversed phrases (Phase 1). Produced by Colab notebook (not in project).'),
 (r'^joradp_manifest\.csv$', 'AUTHORITATIVE', 'Corpus manifest, 10,241 rows.'),
 (r'^cleaned_text/pages_cleaned_v3\.jsonl$', 'AUTHORITATIVE', 'Reproduced byte-identical by pipeline/clean_v3.py from batch_50_v1.'),
 (r'^processed_documents/documents_v3\.jsonl$', 'AUTHORITATIVE', 'Reproduced byte-identical by pipeline/segment_v3.py. All AUTO_PENDING (not manually reviewed).'),
 (r'^processed_documents/legal_references_v3\.jsonl$', 'AUTHORITATIVE', 'Reproduced byte-identical by segment_v3.py. Only 160/2577 resolved inside the 50-PDF sample.'),
 (r'^processed_documents/alignment_ar_fr_v3\.jsonl$', 'AUTHORITATIVE', 'Reproduced byte-identical; 22 pairs only.'),
 (r'^pipeline/(clean_v3|segment_v3)\.py$', 'AUTHORITATIVE_CODE', 'Implementation that regenerates the V3 baseline (verified by md5).'),
 (r'^pipeline/(registry\.py|00_.*\.py)$', 'CODE_NEW', 'Phase 2 tooling.'),
 (r'^pipeline/README\.md$', 'DOC', 'Pipeline readme.'),
 (r'^processed_documents/chunks_v3_all\.jsonl$', 'VALID_BASELINE_V3_ONLY', 'Naive char-window chunks (5,091). Matches retrieval_v1 exactly; no article/page-exact metadata.'),
 (r'^artifacts_mvp/retrieval_v1/', 'VALID_FOR_CHUNKS_V3_ONLY', 'MiniLM embeddings (5091x384) + metadata; IDs/order/text equal chunks_v3_all; 0 overlap with V4.1. Never combine with another chunk version. Encoder truncates at 128 tokens.'),
 (r'^artifacts_mvp/chunking_v4_1/', 'BASELINE_CANDIDATE', 'Legal-aware chunks with exact source pages; fails table separation, lacks 4 required fields; generated only by notebook cell 53 (+cell 50 helpers).'),
 (r'^artifacts_mvp/chunking_v4/', 'SUPERSEDED', 'Replaced by V4.1 (adds source_pages); report unit_types counts only part 1.'),
 (r'^extracted_text/pages\.jsonl$', 'INVALID_REVERSED_ARABIC', '95.1% reversed Arabic phrases; source of cleaned_text v1/v2.'),
 (r'^cleaned_text/(cleaned_pages|pages_cleaned_v1|pages_cleaned_v2)\.jsonl$', 'INVALID_REVERSED_ARABIC', 'Derived from reversed extraction extracted_text/pages.jsonl.'),
 (r'^quality_reports/(page_classification.*|all_pages_classified_v\d)\.jsonl$', 'INVALID_REVERSED_ARABIC', 'Classification computed on reversed Arabic text.'),
 (r'^extracted_text/(all_pages_v1|arabic_pages_v1|french_pages_v1|test_extraction_v1)\.jsonl$', 'SECONDARY_VALID', 'Correct order (all_pages_v1: 0.4% reversed phrases) but batch_50_v1 is preferred (has original_text, file).'),
 (r'^processed_documents/(canonical_documents_ar_v\d|document_candidates_v\d.*|document_starts_v1|documents_test.*|document_extraction_test.*|extracted_JORADP_01_.*|chunks_JORADP_01_v1|embeddings_JORADP_01_v1|embeddings_metadata_JORADP_01_v1|legal_references_v1|legal_graph_v1)\.(jsonl|npz|graphml)$', 'LEGACY_EXPERIMENT', 'Pre-V3 experiments (12-18), superseded by V3+; not consumed downstream. document_candidates_v2 is empty.'),
 (r'^pipeline_runs/', 'LEGACY_EXPERIMENT', 'Boundary-detection experiments on JORADP_01 pages 10-20 (12-19); not consumed by V3.'),
 (r'^ocr_pipeline_test/', 'TEST_ASSET', 'OCR preprocessing / PSM comparison tests; reusable for the future OCR stage.'),
 (r'^quality_reports/(arabic_layout_test_page0\d|document_groups_page03|document_link_candidates)\.jsonl$', 'LEGACY_EXPERIMENT', 'Layout/linking experiments on 1964 scans.'),
 (r'^quality_reports/(audit_v3_report\.md|data_audit_v\d\.(md|json)|project_audit_local_v\d\.md|extraction_report\.json)$', 'REPORT', 'Audit/quality reports. Older ones (<= v2) predate V3; data_audit_v2 is partial.'),
 (r'^reports_mvp/', 'STALE_STATUS', 'Notebook status written 15:38; lists pre-V3 files only, pages_loaded=0.'),
 (r'^analysis/', 'REPORT', 'Phase-0 analysis scripts/stats (profile, comparison of extractions, clean/segment stats).'),
 (r'^logs/', 'DATA_LOG', 'Download inventory and 10 sample PDFs/PNGs (only PDFs available locally).'),
 (r'^config\.py$', 'CODE_NEW', 'Central configuration.'),
]
def sha256(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()
def records(p):
    if p.suffix == '.jsonl': return sum(1 for l in open(p, 'rb') if l.strip())
    if p.suffix == '.csv': return sum(1 for _ in open(p, 'rb')) - 1
    return None
def build():
    files = []
    for root, dirs, fs in os.walk(P):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in fs:
            if f == '.DS_Store': continue
            files.append(Path(root) / f)
    out = []
    for p in sorted(files):
        rel = str(p.relative_to(P)); role, reason = 'UNCLASSIFIED', 'no rule matched'
        for rx, r, why in RULES:
            if re.match(rx, rel): role, reason = r, why; break
        st = p.stat()
        out.append({'path': rel, 'role': role, 'reason': reason, 'size': st.st_size, 'mtime': time.strftime('%Y-%m-%d %H:%M:%S', time.localtime(st.st_mtime)),
                    'records': records(p), 'sha256': sha256(p)})
    C.DIRS['registry'].mkdir(parents=True, exist_ok=True)
    reg = {'created': time.strftime('%Y-%m-%d %H:%M:%S'), 'project': str(P), 'files': out}
    json.dump(reg, open(C.REGISTRY_JSON, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    roles = {}
    for f in out: roles.setdefault(f['role'], []).append(f)
    md = ['# Version registry (auto-generated by pipeline/registry.py build)', f"Created {reg['created']} — {len(out)} files; artifacts_final/ excluded.\n", '| Role | Files | Size MB |', '|---|---|---|']
    for r, fl in sorted(roles.items()): md.append(f"| {r} | {len(fl)} | {sum(x['size'] for x in fl)/1e6:.1f} |")
    for r, fl in sorted(roles.items()):
        md += [f'\n## {r}', '| File | Records | Size | Modified | Note |', '|---|---|---|---|---|']
        for x in fl: md.append(f"| `{x['path']}` | {x['records'] if x['records'] is not None else ''} | {x['size']/1e6:.2f} MB | {x['mtime']} | {x['reason']} |")
    (C.DIRS['registry'] / 'version_registry.md').write_text('\n'.join(md), encoding='utf-8')
    print('registry built:', len(out), 'files;', {r: len(fl) for r, fl in sorted(roles.items())})
    if 'UNCLASSIFIED' in roles: print('UNCLASSIFIED:', [x['path'] for x in roles['UNCLASSIFIED']])
def verify(quiet=False):
    reg = json.load(open(C.REGISTRY_JSON, encoding='utf-8')); bad = []
    pinned = ('AUTHORITATIVE', 'AUTHORITATIVE_CODE', 'VALID_BASELINE_V3_ONLY', 'VALID_FOR_CHUNKS_V3_ONLY', 'BASELINE_CANDIDATE')
    for f in reg['files']:
        if f['role'] not in pinned: continue
        p = P / f['path']
        if not p.exists(): bad.append((f['path'], 'MISSING')); continue
        if sha256(p) != f['sha256']: bad.append((f['path'], 'HASH CHANGED'))
    if not quiet: print('verify:', 'OK — all pinned files unchanged' if not bad else f'DRIFT: {bad}')
    return bad
if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'build': build()
    elif cmd == 'verify': sys.exit(1 if verify() else 0)
    else: print(__doc__); sys.exit(2)
