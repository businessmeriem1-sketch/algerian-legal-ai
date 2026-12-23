# Data and Artifacts

`joradp_manifest.csv`: 10,241 source PDFs (AR 5,034 / FR 5,207, 1962–2025). Original PDFs are not in the repository. Upstream: https://github.com/dz-open-data/dz-open-data

## Authoritative chain (50-PDF baseline, verified)
| Stage | File | Records |
|---|---|---:|
| Extraction (correct order) | `extracted_text/batch_50_v1.jsonl` | 1,501 pages |
| Cleaning V3 | `cleaned_text/pages_cleaned_v3.jsonl` | 1,501 |
| Segmentation V3 | `processed_documents/documents_v3.jsonl` | 1,173 |
| Arabic repair layer | `artifacts_final/cleaning/{pages_cleaned,documents}_v3_1.jsonl` | 1,501 / 1,173 |
| Final chunks | `artifacts_final/chunking/legal_chunks_final_v1.jsonl` | 5,385 (AR 3,123 / FR 2,262) |
| Dense index | `artifacts_final/embeddings/retrieval_v2/` | 5,385 × 384, bound to the chunk file md5 |
| Page-level gaps | `unassigned_pages_v1.jsonl`, `uncovered_content_v1.jsonl` | 76 pages; 22 records (13 partial pages + 9 excluded TOC pages) |
Legal references V3: 2,577 · Arabic/French alignment pairs: 22 (`processed_documents/`).

## Compatibility rules
- An index is valid only for the exact chunk file it was built from (`Engine.load` raises `IndexMismatchError` otherwise).
- `artifacts_mvp/retrieval_v1` matches `processed_documents/chunks_v3_all.jsonl` only, never V4.1 or the final chunks.
- Do not use `extracted_text/pages.jsonl` or `cleaned_text/{cleaned_pages,pages_cleaned_v1,pages_cleaned_v2}.jsonl` (reversed Arabic).
- Historical, not used by the final chain: `chunks_v3_all` (5,091), chunking V4/V4.1 (5,371 / 5,315, notebook only; archived in `artifacts_final/legacy_code/`).

## Expanded data (`data_new/*.jsonl.gz`, installed by `scripts/setup_new_data.py`)
Reported in `HANDOFF_AR.md`: 1,964 PDFs, 45,133 documents, 250,001 chunks. Not hashed or checked by this repository's tests; not manually reviewed. After installing, the 50-PDF files are kept as `*_50pdf_backup.jsonl` and the old index as `retrieval_v2_50pdf_backup/`; the old evaluation files describe the old data only.

## Notes
Counts describe available artifacts, not complete processing of the manifest. Structural JSON validation does not establish OCR accuracy or legal correctness.
