# Algerian Legal AI

A bilingual (Arabic/French) research MVP for exploring and retrieving information from Algerian legal documents published in the Official Journal of the Algerian Republic (JORADP).

## Project status

This repository contains research pipelines, intermediate datasets, audit reports, document segmentation and chunking outputs, and experimental retrieval components.

**This is a work in progress, not a production-ready legal assistant.**

The user interface, integrated RAG answer-generation pipeline, automated evaluation suite, and complete standalone retrieval package are not yet implemented.

## Objectives

- Process Arabic and French legal documents.
- Extract and clean document text.
- Segment documents and identify legal references.
- Create legal-aware text chunks with source-page metadata.
- Develop bilingual retrieval and evidence-grounded answering.
- Support traceable citations and abstention when evidence is insufficient.

## Dataset

The repository includes a manifest describing 10,241 JORADP documents.

The current processed sample includes:
- 1,501 extracted pages.
- 1,173 segmented documents.
- 5,091 V3 chunks.
- 5,315 V4.1 chunks.
- 2,577 legal-reference records.
- 22 Arabic/French alignment pairs.

These counts describe the available artifacts, not complete processing of all 10,241 source PDFs.

The original PDF archive is not included. See the manifest and upstream dataset:
https://github.com/dz-open-data/dz-open-data

## Current pipeline artifacts

| Stage | Available artifacts |
|---|---|
| Source inventory | `joradp_manifest.csv` |
| Extraction sample | `extracted_text/batch_50_v1.jsonl` |
| Cleaning V3 | `cleaned_text/pages_cleaned_v3.jsonl` |
| Cleaning V3.1 | `artifacts_final/cleaning/` |
| Segmentation V3 | `processed_documents/documents_v3.jsonl` |
| Legal references | `processed_documents/legal_references_v3.jsonl` |
| Arabic/French alignment | `processed_documents/alignment_ar_fr_v3.jsonl` |
| Chunking V3 | `processed_documents/chunks_v3_all.jsonl` |
| Chunking V4.1 | `artifacts_mvp/chunking_v4_1/` |
| Retrieval V1 artifacts | `artifacts_mvp/retrieval_v1/` |
| Audit and quality reports | `analysis/`, `quality_reports/`, `reports/` |

## Repository structure

```text
.
├── analysis/
├── artifacts_final/
├── artifacts_mvp/
├── cleaned_text/
├── docs/
├── extracted_text/
├── pipeline/
├── processed_documents/
├── quality_reports/
├── reports/
├── scripts/
├── config.py
├── joradp_manifest.csv
└── README.md
```
