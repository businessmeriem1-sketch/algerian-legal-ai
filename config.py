"""Central configuration for Algerian Legal AI (final MVP). Paths are relative to this file.
Authoritative inputs are pinned here; stages must read them from config, never hard-code paths."""
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent
PYTHON = "/opt/miniconda3/bin/python3"          # 3.13.5; /usr/local/bin/python3 (3.14) has no numpy: do not use

# ---- authoritative V3 inputs (verified in Phase 1/2) ----
RAW_PAGES      = PROJECT_DIR / "extracted_text/batch_50_v1.jsonl"
MANIFEST       = PROJECT_DIR / "joradp_manifest.csv"
PAGES_V3       = PROJECT_DIR / "cleaned_text/pages_cleaned_v3.jsonl"
DOCUMENTS_V3   = PROJECT_DIR / "processed_documents/documents_v3.jsonl"
REFERENCES_V3  = PROJECT_DIR / "processed_documents/legal_references_v3.jsonl"
ALIGNMENT_V3   = PROJECT_DIR / "processed_documents/alignment_ar_fr_v3.jsonl"
CHUNKS_V3      = PROJECT_DIR / "processed_documents/chunks_v3_all.jsonl"          # baseline; matches retrieval_v1 only
CHUNKS_V4_1    = PROJECT_DIR / "artifacts_mvp/chunking_v4_1/legal_chunks_v4_1.jsonl"  # starting point for the final chunker
RETRIEVAL_V1   = PROJECT_DIR / "artifacts_mvp/retrieval_v1"                        # valid for CHUNKS_V3 only; never overwrite

# ---- final working area (all new outputs go here; previous files are never overwritten) ----
FINAL = PROJECT_DIR / "artifacts_final"
DIRS = {k: FINAL / k for k in ["audit", "registry", "backups", "cleaning", "segmentation", "chunking", "embeddings", "retrieval", "evaluation", "logs", "legacy_code"]}
REGISTRY_JSON = DIRS["registry"] / "version_registry.json"

# ---- expected counts (verified 2026-12-20) ----
EXPECTED = {"pages": 1501, "documents": 1173, "documents_AR": 831, "documents_FR": 342, "references": 2577, "alignment": 22,
            "chunks_v3": 5091, "chunks_v4_1": 5315, "embeddings_v1": (5091, 384), "manifest_rows": 10241}
REQUIRED_KEYS = {
    "pages_v3": {"pdf_id", "language", "page", "page_type", "rag_status", "cleaned_text", "raw_text"},
    "documents_v3": {"document_id", "pdf_id", "language", "document_type", "number", "title", "start_page", "end_page", "document_body", "validation_status"},
    "raw_pages": {"source", "file", "page", "text", "original_text"},
}

# ---- constants ----
LANGUAGES = ("AR", "FR")
MAX_CHUNK_CHARS = 1800
SEED = 42
EMBED_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
EMBED_DIM = 384
EMBED_MAX_TOKENS = 128          # model cap (sentence_bert_config.json). Chunks longer than this are truncated by the encoder.
