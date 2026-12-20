#!/usr/bin/env python3
"""Read-only full project audit for Algerian Legal AI.

Run:
  /opt/miniconda3/bin/python3 scripts/full_project_audit.py

Writes only new reports under reports/full_project_audit/.
Does not modify pipeline artifacts, rerun OCR, download models, or rebuild indexes.
"""
from __future__ import annotations

import csv
import json
import re
import hashlib
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "full_project_audit"
OUT.mkdir(parents=True, exist_ok=True)

def find_files(pattern: str):
    return sorted(p for p in ROOT.rglob(pattern)
                  if OUT not in p.parents and ".git" not in p.parts
                  and "__pycache__" not in p.parts)

def first_existing(*relative_paths):
    for rel in relative_paths:
        p = ROOT / rel
        if p.exists():
            return p
    return None

def read_jsonl(path: Path):
    rows, errors = [], []
    if not path or not path.exists():
        return rows, errors
    with path.open("r", encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                rows.append(json.loads(line))
            except Exception as e:
                errors.append({"line": n, "error": str(e)[:300]})
    return rows, errors

def read_json(path: Path):
    if not path or not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as e:
        return {"_read_error": str(e)}

def rel(p):
    try:
        return str(p.relative_to(ROOT))
    except Exception:
        return str(p)

def status(present, valid=True):
    if not present:
        return "MISSING"
    return "PASS" if valid else "PARTIAL"

def stage(name, state, summary, evidence=None, issues=None):
    return {
        "stage": name, "status": state, "summary": summary,
        "evidence": evidence or [], "issues": issues or []
    }

stages = []
inventory = []
for p in ROOT.rglob("*"):
    if p.is_file() and ".git" not in p.parts and OUT not in p.parents:
        try:
            inventory.append({"path": rel(p), "bytes": p.stat().st_size})
        except OSError:
            pass

# Discover likely artifacts by filename; explicit preferred paths avoid stale variants.
manifest = first_existing("joradp_manifest.csv")
archive_csv = first_existing("algerian_legal_ai_pipeline/archive_audit/archive_audit_all.csv")
archive_year = first_existing("algerian_legal_ai_pipeline/archive_audit/archive_audit_by_year.csv")
raw_path = first_existing("extracted_text/batch_50_v1.jsonl")
clean_path = first_existing("cleaned_text/pages_cleaned_v3.jsonl")
docs_path = first_existing("documents_v3.jsonl")
chunks3_path = first_existing("chunks_v3_all.jsonl")
refs_path = first_existing("legal_references_v3.jsonl")
align_path = first_existing("alignment_ar_fr_v3.jsonl")
chunks41_path = first_existing("artifacts_mvp/chunking_v4_1/legal_chunks_v4_1.jsonl")
emb_path = first_existing("artifacts_mvp/retrieval_v1/dense_embeddings_v1.npz")

# Manifest
manifest_info = {"path": rel(manifest) if manifest else None}
if manifest:
    try:
        with manifest.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
        langs = Counter()
        years = Counter()
        for r in rows:
            path = (r.get("path") or "").lower()
            if "arabe" in path: langs["arabe"] += 1
            elif "francais" in path or "français" in path: langs["francais"] += 1
            m = re.search(r"/(19\d{2}|20\d{2})/", path)
            if m: years[m.group(1)] += 1
        manifest_info.update({"rows": len(rows), "languages_by_path": dict(langs),
                              "folder_year_min": min(years) if years else None,
                              "folder_year_max": max(years) if years else None})
        stages.append(stage("Archive manifest", "PASS" if len(rows) else "PARTIAL",
                             f"{len(rows)} manifest records", [rel(manifest)]))
    except Exception as e:
        stages.append(stage("Archive manifest", "PARTIAL", "Manifest exists but could not be parsed",
                            [rel(manifest)], [str(e)]))
else:
    stages.append(stage("Archive manifest", "MISSING", "Manifest not found"))

# Archive audit
if archive_csv:
    import pandas as pd
    try:
        df = pd.read_csv(archive_csv)
        cols = list(df.columns)
        counts = {}
        for c in cols:
            if any(k in c.lower() for k in ("classification", "status", "language")):
                counts[c] = df[c].fillna("NULL").astype(str).value_counts().to_dict()
        stages.append(stage("Archive audit", "PASS",
            f"{len(df)} audit rows; report exists (not rerun)",
            [rel(archive_csv)] + ([rel(archive_year)] if archive_year else []),
            ["Audit classification is based on the previously documented sampled pages; this script does not re-audit PDFs."]))
    except Exception as e:
        stages.append(stage("Archive audit", "PARTIAL", "Audit file exists but is unreadable",
                            [rel(archive_csv)], [str(e)]))
else:
    stages.append(stage("Archive audit", "MISSING", "Full archive audit report not found"))

# JSONL datasets
datasets = {}
for label, path in [
    ("raw_extraction", raw_path), ("cleaned_pages", clean_path),
    ("documents_v3", docs_path), ("chunks_v3", chunks3_path),
    ("legal_references_v3", refs_path), ("alignment_ar_fr_v3", align_path),
    ("chunks_v4_1", chunks41_path)
]:
    rows, errors = read_jsonl(path)
    datasets[label] = {"path": rel(path) if path else None, "rows": len(rows),
                       "parse_errors": errors, "sample_keys": sorted(rows[0].keys()) if rows else [],
                       "rows_data": rows}
    present = bool(path)
    state = status(present, present and not errors)
    stages.append(stage(label.replace("_", " ").title(), state,
        f"{len(rows)} readable records" if present else "Expected JSONL file not found",
        [rel(path)] if path else [], [f"{len(errors)} malformed JSONL lines"] if errors else []))

raw = datasets["raw_extraction"]["rows_data"]
clean = datasets["cleaned_pages"]["rows_data"]
docs = datasets["documents_v3"]["rows_data"]
chunks3 = datasets["chunks_v3"]["rows_data"]
refs = datasets["legal_references_v3"]["rows_data"]
align = datasets["alignment_ar_fr_v3"]["rows_data"]
chunks41 = datasets["chunks_v4_1"]["rows_data"]

def duplicate_count(rows, key):
    vals = [r.get(key) for r in rows if r.get(key) not in (None, "")]
    return len(vals) - len(set(vals))

# Structural validations
checks = {}
if docs:
    ids = {d.get("document_id") for d in docs}
    checks["documents_missing_id"] = sum(not d.get("document_id") for d in docs)
    checks["documents_empty_body"] = sum(not str(d.get("document_body") or "").strip() for d in docs)
    checks["documents_duplicate_id"] = duplicate_count(docs, "document_id")
    checks["document_languages"] = dict(Counter(d.get("language", "NULL") for d in docs))
    if chunks3:
        cdoc = {c.get("document_id") for c in chunks3}
        checks["chunks3_orphan_document_ids"] = len(cdoc - ids)
        checks["documents_without_chunks"] = len(ids - cdoc)
        checks["chunks3_duplicate_ids"] = duplicate_count(chunks3, "chunk_id")
        checks["chunks3_missing_text"] = sum(not str(c.get("chunk_text") or "").strip() for c in chunks3)
if chunks41:
    checks["chunks41_duplicate_ids"] = duplicate_count(chunks41, "chunk_id")
    checks["chunks41_missing_text"] = sum(not str(c.get("chunk_text") or "").strip() for c in chunks41)
    checks["chunks41_missing_source_pages"] = sum(not c.get("source_pages") for c in chunks41)
    checks["chunks41_missing_page_verified"] = sum("page_verified" not in c for c in chunks41)
    checks["chunks41_languages"] = dict(Counter(c.get("language", "NULL") for c in chunks41))
    checks["chunks41_unit_types"] = dict(Counter(c.get("unit_type", "NULL") for c in chunks41))
    checks["chunks41_table_units"] = sum(c.get("unit_type") == "TABLE" for c in chunks41)
    checks["chunks41_annex_units"] = sum(c.get("unit_type") == "ANNEX" for c in chunks41)
    checks["chunks41_missing_table_link_status"] = sum("table_link_status" not in c for c in chunks41)
    checks["chunks41_missing_source_page_type"] = sum("source_page_type" not in c for c in chunks41)
if refs:
    checks["references_resolved"] = sum(bool(r.get("resolved_in_corpus")) for r in refs)
    checks["references_unresolved"] = len(refs) - checks["references_resolved"]
if align:
    checks["alignment_pairs"] = len(align)

# Extraction/cleaning comparison: only reliable exact keys available in both.
raw_keys = set(raw[0].keys()) if raw else set()
clean_keys = set(clean[0].keys()) if clean else set()
comparison = {"raw_rows": len(raw), "clean_rows": len(clean), "method": "available-key intersection"}
if raw and clean:
    raw_key = next((k for k in ("file", "path", "source") if k in raw_keys), None)
    clean_key = next((k for k in ("pdf_id", "file", "path") if k in clean_keys), None)
    if raw_key and clean_key:
        comparison.update({"raw_identity_key": raw_key, "clean_identity_key": clean_key,
                           "raw_unique_ids": len({str(r.get(raw_key)) for r in raw}),
                           "clean_unique_ids": len({str(r.get(clean_key)) for r in clean})})
    else:
        comparison["note"] = "No safe shared page identity key found; no equality claim made."

# Embeddings metadata
embedding_info = {"path": rel(emb_path) if emb_path else None}
if emb_path:
    try:
        import numpy as np
        z = np.load(emb_path, allow_pickle=False)
        embedding_info["arrays"] = {}
        for k in z.files:
            a = z[k]
            embedding_info["arrays"][k] = {"shape": list(a.shape), "dtype": str(a.dtype),
                                           "finite": bool(np.isfinite(a).all()) if np.issubdtype(a.dtype, np.number) else None}
        embedding_info["note"] = "Embedding file inspected only; alignment to chunk IDs requires matching metadata."
    except Exception as e:
        embedding_info["error"] = str(e)

# Retrieval/RAG/UI inventory by file presence, not functional execution.
def paths_matching(patterns):
    found = []
    for p in inventory:
        s = p["path"].lower()
        if any(re.search(pattern, s) for pattern in patterns):
            found.append(p["path"])
    return found

retrieval_files = paths_matching([r"bm25", r"retriev", r"rerank", r"rrf", r"embedding"])
rag_files = paths_matching([r"\brag\b", r"generation", r"citation", r"answer"])
ui_files = paths_matching([r"streamlit", r"(^|/)app\.py$", r"/ui/"])
test_files = paths_matching([r"(^|/)tests?/", r"test_.*\.py$", r"_test\.py$"])
eval_files = paths_matching([r"evaluat", r"gold", r"benchmark", r"metrics"])

# Stage refinements
if chunks41:
    missing_fields = [k for k in ("source_page_type", "table_link_status") if any(k not in c for c in chunks41)]
    stages.append(stage("Legal-aware chunking extensions", "PARTIAL" if missing_fields or checks.get("chunks41_table_units", 0) == 0 else "PASS",
        f"{len(chunks41)} V4.1 chunks; TABLE={checks.get('chunks41_table_units', 0)}, ANNEX={checks.get('chunks41_annex_units', 0)}",
        [rel(chunks41_path)], [f"Missing fields: {', '.join(missing_fields)}"] if missing_fields else []))
else:
    stages.append(stage("Legal-aware chunking extensions", "MISSING", "V4.1 chunk output not found"))

stages.append(stage("Embeddings", status(bool(emb_path), bool(embedding_info) and "error" not in embedding_info),
                    "Embedding artifact inspected" if emb_path else "No known embedding artifact found",
                    [rel(emb_path)] if emb_path else [], [embedding_info.get("error")] if embedding_info.get("error") else []))
stages.append(stage("Retrieval", "PASS" if retrieval_files else "MISSING",
                    f"{len(retrieval_files)} matching retrieval-related files (presence only)",
                    retrieval_files[:100]))
stages.append(stage("RAG generation and citations", "PASS" if rag_files else "MISSING",
                    f"{len(rag_files)} matching RAG/citation-related files (presence only)",
                    rag_files[:100]))
stages.append(stage("User interface", "PASS" if ui_files else "MISSING",
                    f"{len(ui_files)} matching UI-related files (presence only)",
                    ui_files[:100]))
stages.append(stage("Tests", "PASS" if test_files else "MISSING",
                    f"{len(test_files)} test-related files (presence only)",
                    test_files[:100]))
stages.append(stage("Evaluation", "PASS" if eval_files else "MISSING",
                    f"{len(eval_files)} evaluation-related files (presence only)",
                    eval_files[:100]))

# Overall report
counts = Counter(s["status"] for s in stages)
report = {
    "project": "Algerian Legal AI",
    "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
    "root": str(ROOT),
    "mode": "READ_ONLY",
    "important_limitations": [
        "This audit inspects files and lightweight structural consistency only; it does not execute the RAG or UI.",
        "A file's presence is not proof that its code works.",
        "Archive audit is read from its existing report; PDFs are not re-opened.",
        "No OCR, extraction, chunking, embedding, indexing, model download, or artifact overwrite is performed.",
        "Folder year is not treated as verified legal publication year."
    ],
    "summary": {"stages": len(stages), "status_counts": dict(counts)},
    "manifest": manifest_info,
    "dataset_counts": {k: {"path": v["path"], "rows": v["rows"],
                           "parse_errors": len(v["parse_errors"]), "sample_keys": v["sample_keys"]}
                       for k, v in datasets.items()},
    "structural_checks": checks,
    "raw_clean_comparison": comparison,
    "embedding_artifact": embedding_info,
    "stages": stages,
    "inventory_count": len(inventory),
    "inventory": inventory
}

json_path = OUT / "full_project_audit.json"
md_path = OUT / "full_project_audit.md"
csv_path = OUT / "full_project_audit.csv"
json_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

lines = [
    "# Algerian Legal AI — Full Project Audit",
    "",
    f"- Generated: {report['generated_at']}",
    f"- Root: `{ROOT}`",
    "- Mode: READ ONLY",
    "",
    "## Summary",
    f"- Stages: {len(stages)}",
    f"- PASS: {counts.get('PASS', 0)}",
    f"- PARTIAL: {counts.get('PARTIAL', 0)}",
    f"- MISSING: {counts.get('MISSING', 0)}",
    "",
    "## Stage results",
    "| Stage | Status | Summary |",
    "|---|---|---|"
]
for s in stages:
    summary = s["summary"].replace("|", "\\|")
    lines.append(f"| {s['stage']} | {s['status']} | {summary} |")
    for issue in s["issues"]:
        lines.append(f"  - Issue: {issue}")
    if s["evidence"]:
        lines.append(f"  - Evidence: {', '.join(f'`{x}`' for x in s['evidence'][:8])}")
lines += ["", "## Structural checks", "```json",
          json.dumps(checks, ensure_ascii=False, indent=2), "```",
          "", "## Important limitations"]
lines += [f"- {x}" for x in report["important_limitations"]]
md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

with csv_path.open("w", encoding="utf-8-sig", newline="") as f:
    w = csv.DictWriter(f, fieldnames=["stage", "status", "summary", "evidence", "issues"])
    w.writeheader()
    for s in stages:
        w.writerow({"stage": s["stage"], "status": s["status"], "summary": s["summary"],
                    "evidence": " ; ".join(s["evidence"]), "issues": " ; ".join(s["issues"])})

print("\nFULL PROJECT AUDIT COMPLETE — READ ONLY")
print(f"Project: {ROOT}")
print(f"Stages: {len(stages)} | PASS: {counts.get('PASS', 0)} | PARTIAL: {counts.get('PARTIAL', 0)} | MISSING: {counts.get('MISSING', 0)}")
print("\nStage results:")
for s in stages:
    print(f"[{s['status']:<7}] {s['stage']}: {s['summary']}")
print("\nStructural checks:")
print(json.dumps(checks, ensure_ascii=False, indent=2))
print("\nReports:")
print(rel(json_path))
print(rel(md_path))
print(rel(csv_path))
