# Algerian Legal AI — MVP (JORADP, Arabic + French)

Evidence-grounded legal search and question answering over the Algerian Official Gazette.
**Coverage depends on the installed data and is shown in the app header/dashboard.** The verified baseline is 50 of 10,241 PDFs (0.49 %, all 2025); an expanded, *not manually reviewed* dataset (1,964 PDFs) is described in `HANDOFF_AR.md`. Nothing here covers the full 1962–2025 archive.

## Run
```bash
cd /Users/sa/projects/algerian_legal_ai
PY=/opt/miniconda3/bin/python3                      # Python 3.13.5, CPU only
$PY -m pip install -r requirements.txt              # only if a package is missing
$PY pipeline/run_all.py --verify                    # READ-ONLY: environment, baseline md5, hash-based freshness of every stage (writes nothing)
$PY pipeline/run_all.py --verify --with-tests       # + unit tests (still writes nothing)
$PY pipeline/run_all.py                             # build only MISSING stages; stops at the first failure; stale outputs are reported, never overwritten
#   expanded data: add --skip-baseline-check (the md5 baseline describes the 50-PDF data); not verified for the expanded data
$PY -m unittest discover -s tests                   # 27 tests
$PY -m streamlit run app.py                         # UI (Chat, Search, Sources, Dashboard)
```
`streamlit` is configured with `.streamlit/config.toml` (`fileWatcherType = none`): this silences non-fatal `torchvision` import errors caused by Streamlit's module watcher on transformers' lazy modules; torchvision is NOT needed for this project.

Optional generation: install an Ollama model yourself, then pick it in the sidebar (or `ALAI_LLM_MODEL=...`). Without one, the app shows **extractive evidence with citations only**; it never fabricates an answer.

### LLM settings (environment variables)
`ALAI_LLM_PROVIDER` (`ollama`, or `mock` for tests) · `ALAI_LLM_MODEL` · `ALAI_OLLAMA_URL` · `ALAI_LLM_TIMEOUT` · `ALAI_LLM_TEMPERATURE` · `ALAI_LLM_NUM_CTX` · `ALAI_LLM_MAX_TOKENS` · `ALAI_LLM_EVIDENCE_CHARS` · `ALAI_LLM_MIN_SUPPORT`.
Generated text is shown only if it passes `rag/validation.py` (lexical checks, not proof of correctness); otherwise the app shows the quoted evidence and the reason.

### Arabic OCR
`scripts/bulk_extract.py` OCRs Arabic at 200 dpi and repairs number order. Issues already in `bulk/parts` are skipped, so re-extract into a **new** `--out` folder. OCR still drops some repeated digits.

## Authoritative files (V3 baseline → final)
`extracted_text/batch_50_v1.jsonl` → `cleaned_text/pages_cleaned_v3.jsonl` → `processed_documents/documents_v3.jsonl` (read-only baseline, md5-checked)
→ `artifacts_final/cleaning/{pages_cleaned,documents}_v3_1.jsonl` → `artifacts_final/chunking/legal_chunks_final_v1.jsonl`
→ `artifacts_final/embeddings/retrieval_v2/` (guarded by the chunk-file md5; `IndexMismatchError` on any mismatch).
Do NOT use `extracted_text/pages.jsonl`, `cleaned_text/{cleaned_pages,pages_cleaned_v1,pages_cleaned_v2}.jsonl` (reversed Arabic) or `artifacts_mvp/retrieval_v1` with any chunk file except `chunks_v3_all`.

## Layout
`pipeline/` stages · `retrieval/` text processing, BM25 + dense + RRF engine, index builder · `rag/` evidence assessment, prompt, Ollama adapter, verifier · `evaluation/` eval sets + runners · `ui`→`app.py` · `tests/` · `artifacts_final/` outputs · `reports/final_report.md` · `logs/`.

## Manual work still required
Fill `artifacts_final/evaluation/validation_sample/{pages,documents}_review_100.csv` (HUMAN_* columns), then `python3 pipeline/evaluate_validation.py`. Until then no accuracy figure for page classification, segmentation or chunking is manually validated.

## التشغيل على المدونة الكاملة (1,964 ملف PDF)
```
pip install -r requirements.txt
python run_full.py
```
أول تشغيل يفك ضغط `data_new/` وينزّل الفهرس الجاهز (إصدار `full-index-v1`). يلزم Python 3.13 وذاكرة 8GB على الأقل (16GB أفضل)، ومساحة نحو 3GB. التحميل يستغرق بضع دقائق. `python -m streamlit run app.py` وحده يشغّل نسخة الـ50 عدداً.
