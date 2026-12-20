# Algerian Legal AI — Phase 1 Audit Report (read-only)

Audit date: 2026-12-20. Project: `/Users/sa/projects/algerian_legal_ai` (same folder as `/Users/sa/Projects/...`; macOS is case-insensitive).
**No existing file was modified.** All checks ran from `/tmp` or in-memory. Independent verification scripts: `/tmp/audit_phase1.py`, `/tmp/repro_v3/`.

Status vocabulary: **Implemented** (code exists) / **Executed** (output exists) / **Validated** (checked here against the data) / **Manually reviewed** (human labels). Nothing in this project is *manually reviewed* yet.

## 1. Headline findings

1. **The V3 baseline is real and reproducible.** Re-running `pipeline/clean_v3.py` + `pipeline/segment_v3.py` in a temp copy from `extracted_text/batch_50_v1.jsonl` produced **byte-identical** (md5) `pages_cleaned_v3`, `documents_v3`, `chunks_v3_all`, `legal_references_v3`, `alignment_ar_fr_v3`.
2. **The embeddings and the V4.1 chunks do NOT belong together.** `retrieval_v1` (5091×384) matches `chunks_v3_all` exactly (same IDs, same order, identical texts, unit norms). V4.1 has 5315 chunks with a different ID scheme (`..._V41_C###`): **0 shared chunk IDs**. Any retrieval built on `retrieval_v1` returns V3 chunks, not V4.1.
3. **V4.1 is structurally the best chunker, but not final.** It adds article detection and exact source pages, but: 4 required fields are missing/renamed, **83 chunks mix TABLE and non-table pages**, **168 chunks labelled ARTICLE sit on TABLE pages** (the D002 defect is confirmed), and it exists **only as notebook cells** (no script).
4. **The retrieval stack is notebook-only and the notebook cannot be re-run top to bottom.** Cell 32 raises `FileExistsError` *before* it defines `bm25_search`, `dense_search`, `records`, `embeddings`; those objects only exist in a live kernel. Execution counts are out of order (23, 25, 26, 28, 30, 29, 31…), cells 38 and 39 ended in errors, cell 33 never ran.
5. **There is no evaluation, no generator, no UI.** `evaluation_questions` is empty, `retrieve()` is a `NotImplementedError` stub, no `app.py`, Ollama has **0 models**.
6. **A new data defect was found that affects both chunking and retrieval:** detached Arabic ta marbuta (`الماد ة`, `الجمهوري ة`). 1,025 occurrences in V3 Arabic chunks; 351 V4.1 chunks contain `الماد ة` vs 1,557 with `المادة`. It splits BM25 tokens and weakens exact article matching.

## 2. Verification of figures reported in the master prompt

| Claim | Verified? | Actual |
|---|---|---|
| manifest 10,241 (AR 5,034 / FR 5,207) | Yes | matches (and `logs/github_pdf_inventory.jsonl` = 10,241) |
| extracted coverage 50 PDFs, all 2025 | Yes | 50 PDFs, 1,501 pages, `pdf_id` year = 2025 for all 1,173 documents |
| documents_v3 1,173 (AR 831 / FR 342), all AUTO_PENDING, no empty bodies | Yes | exact |
| chunks_v3_all 5,091 (AR 3,029 / FR 2,062), no dup IDs/orphans, every doc covered | Yes | exact |
| references 2,577 (AR 1,600 / FR 977), 160 resolved | Yes | exact |
| alignment 22 pairs | Yes | 22 |
| V4.1: 1,173 docs, 5,315 chunks (AR 3,054 / FR 2,261), all pages verified, max 1,800, no dup IDs | Yes | exact; report JSON consistent with the file |
| dense index (5091, 384) float32, finite, metadata 5091, IDs/order match | Yes — **for V3 chunks only** | also confirmed texts identical and L2 norm = 1.0 |
| V4 report | **Discrepancy** | `chunking_v4_report.json` unit_types (399/3387/774) counts only `part_index==1`; true file counts are PREAMBLE 469 / ARTICLE 4050 / BODY 852 (sum 5,371). Report bug, data fine. |
| "28 corrupted Hijri titles", "11 duplicate PDFs" | Partly re-checked | 28 titles reproduced (source PDF glitch, e.g. `ماع لا وش1446`); the 11-file sha duplicate group is in the manifest |

## 3. Pipeline version inventory

| Stage | Files | Version / date | Status | Verified? | Recommended action |
|---|---|---|---|---|---|
| Manifest | `joradp_manifest.csv`, `logs/github_pdf_inventory.jsonl` | 12-18 | Executed | Yes (10,241 rows) | Keep as is |
| Raw extraction | `extracted_text/batch_50_v1.jsonl` | 12-18 | Executed (Colab, absolute `/content/drive/...` paths) | Yes: 0 reversed phrases, logical order | **Authoritative raw input** |
| | `all_pages_v1.jsonl`, `arabic_/french_pages_v1`, `test_extraction_v1` | 12-18 | Executed | Yes (0.4% reversed in all_pages) | Secondary, not used |
| | `pages.jsonl` | 12-18 | Executed | **Invalid**: 95.1% reversed | Never use for Arabic |
| Cleaning | `cleaned_text/pages_cleaned_v3.jsonl` + `pipeline/clean_v3.py` | 12-20 14:42 | Implemented + Executed | **Yes, reproduced byte-identical** | Authoritative |
| | `pages_cleaned_v1/v2`, `cleaned_pages.jsonl` | 12-18 | Executed | **Invalid** (derived from reversed `pages.jsonl`) | Preserve, exclude |
| Page classification | `page_type` inside `pages_cleaned_v3` (rules in `clean_v3.py`) | 12-20 | Implemented + Executed | Diagnostics only; **not manually reviewed** | Keep; validate on sample |
| | `quality_reports/page_classification*.jsonl`, `all_pages_classified_v*.jsonl` | 12-18 | Executed | **Invalid** (built on reversed text) | Preserve, exclude |
| Segmentation | `processed_documents/documents_v3.jsonl` + `pipeline/segment_v3.py` | 12-20 14:42 | Implemented + Executed | **Yes, reproduced**; all AUTO_PENDING | Authoritative |
| | `canonical_documents_ar_v1/v2`, `document_candidates_v1/2/3`, `document_starts_v1`, `documents_test*`, `extracted_JORADP_01_*`, `pipeline_runs/document_detection_v2/*` | 12-18/19 | Executed (experiments) | Not consumed by any V3+ stage; `document_candidates_v2` is empty | Preserve, exclude |
| References / alignment | `legal_references_v3`, `alignment_ar_fr_v3` | 12-20 | Executed | Yes (counts) | Authoritative; `legal_references_v1`, `legal_graph_v1` legacy |
| Chunking (naive) | `processed_documents/chunks_v3_all.jsonl` | 12-20 14:42 | Implemented (`segment_v3.py`) + Executed | Yes, reproduced | Baseline / what `retrieval_v1` indexes |
| Chunking V4 | `artifacts_mvp/chunking_v4/` | 12-20 16:13 | Notebook cell 50 only | Data valid; report has a count bug; no source pages | Superseded by V4.1 |
| Chunking V4.1 | `artifacts_mvp/chunking_v4_1/legal_chunks_v4_1.jsonl` | 12-20 16:15 | Notebook cell 53 only | Counts valid; **fails** table separation, missing fields | **Starting point** for the final chunker, not final |
| Embeddings | `artifacts_mvp/retrieval_v1/dense_embeddings_v1.npz` + `chunks_metadata_v1.jsonl` | 12-20 15:45 | Executed (notebook cell 32, first run) | Yes, **valid for `chunks_v3_all` only** | Keep untouched; build `retrieval_v2` for the final chunks |
| | `embeddings_JORADP_01_v1.npz` (+metadata) | 12-18 | Executed | Legacy, 37 chunks | Preserve, exclude |
| BM25 / hybrid / rerank | notebook cells 32, 41, 43, 44 (`hybrid_search_v2/v3`, `legal_rerank_v5`) | 12-20 | Implemented in notebook memory only | **Not reproducible**; v5 intents hard-coded to 2 topics | Re-implement as module |
| RAG | notebook cells 20, 22 (prompt, citation catalog) | 12-20 | Template only | No generator, `retrieve()` stub | Build |
| Evaluation | `evaluation_questions = []` | — | Not implemented | — | Build |
| UI | none | — | Not implemented | — | Build |
| Status file | `reports_mvp/mvp_notebook_status.json` | 12-20 15:38 | Stale (lists old files, `pages_loaded: 0`) | — | Ignore |

Notebook copies: authoritative = `~/Desktop/master2/nlpproject /Algerian_Legal_AI_MVP_Pipeline.ipynb` (16:23, 645 KB, 60 cells; note the **trailing space** in the folder name). Older/smaller copies (21.8 KB) in `Downloads/` and `Desktop/master2/nlp project /` are templates. `Algerian_Legal_AI_Pipeline_clean.ipynb` is the earlier bilingual-law (FR/AR article-alignment) notebook and is not an input to this pipeline.

## 4. Dependency map

```
joradp_manifest.csv ─(10,241 URLs; PDFs NOT local)
        │
[Colab notebook, not in project]──► extracted_text/batch_50_v1.jsonl   (1,501 pages, 50 PDFs)
        │                                   │
        │                                   ▼
        │            pipeline/clean_v3.py ──► cleaned_text/pages_cleaned_v3.jsonl   (reproduced)
        │                                   │            (+page_type, rag_status)
        │                                   ▼
        │            pipeline/segment_v3.py ─┬► processed_documents/documents_v3.jsonl          (1,173)
        │                                    ├► processed_documents/chunks_v3_all.jsonl         (5,091)  ──┐
        │                                    ├► processed_documents/legal_references_v3.jsonl   (2,577)    │
        │                                    └► processed_documents/alignment_ar_fr_v3.jsonl    (22)       │
        │                                                                                                  │
        │   notebook cell 32 (MiniLM-L12-v2, CPU) ◄───────── documents_v3 + chunks_v3_all ◄────────────────┘
        │        └► artifacts_mvp/retrieval_v1/{dense_embeddings_v1.npz, chunks_metadata_v1.jsonl}  (5,091)
        │
   documents_v3 + pages_cleaned_v3 ──► notebook cell 50 ──► chunking_v4   (5,371)
                                  └──► notebook cell 53 ──► chunking_v4_1 (5,315)   ✗ NO consumer, ✗ no embeddings
```
Critical break: **no downstream stage consumes V4.1.** Embeddings → V3 chunks; V4.1 → nothing.

## 5. Defects and risks (ordered)

1. Embeddings/V4.1 version mismatch (Section 1, #2). Rule: never mix; build a new versioned index for the final chunks.
2. Table/article mixing: 192 V4.1 chunks touch TABLE pages, 83 mix table + non-table pages, 168 ARTICLE chunks are on TABLE pages. Confirmed on `arabe_2025_JORADP_02_D002` (decree 25-05, pages 7–8): chunk `C003` (Article 2) spans pages [7, 8] and `C004` is raw table text still tagged `ARTICLE 2`.
3. Detached ta marbuta in Arabic text (1,025 occurrences, V3 chunks). A standalone `ة` is never a valid Arabic word, so repair is safe, but it changes text and must be a **new derived layer**, not an overwrite of V3.
4. Schema gap in V4.1 against the required output: `part_number`→`part_index`, `part_total`→`parts_count` (rename only); `source_page_type` and `table_link_status` missing. 17 chunks < 60 characters.
5. Year metadata is the PDF directory (`2025` for every document). There is no verified publication-date field. Do not filter or boost by year until dates are parsed from titles; a "25-05" style number encodes the *enactment year* and is a better signal.
6. Retrieval v5 rules (`credit_transfer`, `unallocated_credits`) were built around the two test queries; results are qualitative, with no gold set and no metrics. French intent detection is weak (known from earlier tests).
7. Coverage: 50 of 10,241 PDFs (0.49%). Single publication year. Any quality statement applies only to this sample.
8. Reproducibility: raw extraction (Colab) and chunking V4/V4.1 + retrieval are not scripted locally; PDFs are not in the project (only ~10 test PDFs in `logs/download_test/`).
9. Environment: `/opt/miniconda3/bin/python3` is 3.13.5 with numpy 2.3.1, pandas, sentence-transformers, torch, transformers, scikit-learn, networkx, **streamlit (available)**, jiwer. **Not installed:** faiss, rank_bm25, chromadb, ollama (python), pytest. `ollama` CLI exists, **0 models**. 16 GB RAM, CPU only. `paraphrase-multilingual-MiniLM-L12-v2` is already in the local HF cache. `/usr/local/bin/python3` (3.14.5) has no numpy and must not be used.

## 6. Proposed decisions for Phase 2 (need your approval before any change)

| Stage | Proposed authoritative input / action |
|---|---|
| Raw → pages → documents | Keep `batch_50_v1` → `pages_cleaned_v3` → `documents_v3` unchanged |
| Arabic ta repair | New layer under `artifacts_final/cleaning/` (`pages_cleaned_v3_1`), V3 untouched; log every replacement count |
| Chunking | Extract V4.1 logic from notebook cell 53 into `pipeline/chunk_final.py`, add TABLE units, `table_link_status` (`linked` / `unassigned_review`), `source_page_type`, the renamed part fields; output in `artifacts_final/chunking/` with new ID scheme |
| Embeddings / BM25 | New `retrieval_v2` built only from the final chunk file; `retrieval_v1` kept untouched; add a hash/ID check that refuses mismatched index + chunks |
| Retrieval | Own BM25 (no new deps; vectorized), dense via cached MiniLM, RRF, strict language filter, improved FR intents, no year-only boosting |
| Generation | Check hardware-compatible Ollama model only with your approval of a download; extractive evidence-only fallback by default |

## 7. What is *not* verified

Page-type accuracy, document boundary accuracy, article boundaries, and retrieval relevance have **no human labels**. I did not re-run notebook cells 50 and 53 (V4/V4.1 generation); their outputs are judged from the files and reports. I did not read PDFs; no OCR or downloads were done.
