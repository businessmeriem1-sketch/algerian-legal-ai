# Algerian Legal AI — Full Project Audit

- Generated: 2026-12-20T20:10:40+01:00
- Root: `/Users/sa/projects/algerian_legal_ai`
- Mode: READ ONLY

## Summary
- Stages: 16
- PASS: 6
- PARTIAL: 1
- MISSING: 9

## Stage results
| Stage | Status | Summary |
|---|---|---|
| Archive manifest | PASS | 10241 manifest records |
  - Evidence: `joradp_manifest.csv`
| Archive audit | MISSING | Full archive audit report not found |
| Raw Extraction | PASS | 1501 readable records |
  - Evidence: `extracted_text/batch_50_v1.jsonl`
| Cleaned Pages | PASS | 1501 readable records |
  - Evidence: `cleaned_text/pages_cleaned_v3.jsonl`
| Documents V3 | MISSING | Expected JSONL file not found |
| Chunks V3 | MISSING | Expected JSONL file not found |
| Legal References V3 | MISSING | Expected JSONL file not found |
| Alignment Ar Fr V3 | MISSING | Expected JSONL file not found |
| Chunks V4 1 | PASS | 5315 readable records |
  - Evidence: `artifacts_mvp/chunking_v4_1/legal_chunks_v4_1.jsonl`
| Legal-aware chunking extensions | PARTIAL | 5315 V4.1 chunks; TABLE=0, ANNEX=0 |
  - Issue: Missing fields: source_page_type, table_link_status
  - Evidence: `artifacts_mvp/chunking_v4_1/legal_chunks_v4_1.jsonl`
| Embeddings | PASS | Embedding artifact inspected |
  - Evidence: `artifacts_mvp/retrieval_v1/dense_embeddings_v1.npz`
| Retrieval | PASS | 5 matching retrieval-related files (presence only) |
  - Evidence: `processed_documents/embeddings_metadata_JORADP_01_v1.jsonl`, `processed_documents/embeddings_JORADP_01_v1.npz`, `artifacts_final/legacy_code/retrieval_cells_32_36_41_43_44.py`, `artifacts_mvp/retrieval_v1/dense_embeddings_v1.npz`, `artifacts_mvp/retrieval_v1/chunks_metadata_v1.jsonl`
| RAG generation and citations | MISSING | 0 matching RAG/citation-related files (presence only) |
| User interface | MISSING | 0 matching UI-related files (presence only) |
| Tests | MISSING | 0 test-related files (presence only) |
| Evaluation | MISSING | 0 evaluation-related files (presence only) |

## Structural checks
```json
{
  "chunks41_duplicate_ids": 0,
  "chunks41_missing_text": 0,
  "chunks41_missing_source_pages": 0,
  "chunks41_missing_page_verified": 0,
  "chunks41_languages": {
    "AR": 3054,
    "FR": 2261
  },
  "chunks41_unit_types": {
    "PREAMBLE": 468,
    "ARTICLE": 3984,
    "BODY": 863
  },
  "chunks41_table_units": 0,
  "chunks41_annex_units": 0,
  "chunks41_missing_table_link_status": 5315,
  "chunks41_missing_source_page_type": 5315
}
```

## Important limitations
- This audit inspects files and lightweight structural consistency only; it does not execute the RAG or UI.
- A file's presence is not proof that its code works.
- Archive audit is read from its existing report; PDFs are not re-opened.
- No OCR, extraction, chunking, embedding, indexing, model download, or artifact overwrite is performed.
- Folder year is not treated as verified legal publication year.
