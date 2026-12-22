# Algerian Legal AI — MVP (JORADP, Arabic + French)

Evidence-grounded legal search and question answering over the Algerian Official Gazette.
**Current coverage: 50 of 10,241 PDFs (0.49 %), all from 2025.** Nothing here covers the 1962–2025 archive.

## Run
```bash
cd /Users/sa/projects/algerian_legal_ai
PY=/opt/miniconda3/bin/python3                      # Python 3.13.5, CPU only
$PY -m pip install -r requirements.txt              # only if a package is missing
$PY pipeline/run_all.py --verify                    # validate inputs/outputs/index/tests (no rebuild)
$PY pipeline/run_all.py                             # build only missing stages (never overwrites)
$PY -m unittest discover -s tests                   # 14 tests
$PY -m streamlit run app.py                         # UI (Chat, Search, Sources, Dashboard)
```
Optional generation: install an Ollama model yourself, then pick it in the sidebar (or `ALAI_LLM_MODEL=...`). Without one, the app shows **extractive evidence with citations only**; it never fabricates an answer.

## Authoritative files (V3 baseline → final)
`extracted_text/batch_50_v1.jsonl` → `cleaned_text/pages_cleaned_v3.jsonl` → `processed_documents/documents_v3.jsonl` (read-only baseline, md5-checked)
→ `artifacts_final/cleaning/{pages_cleaned,documents}_v3_1.jsonl` → `artifacts_final/chunking/legal_chunks_final_v1.jsonl`
→ `artifacts_final/embeddings/retrieval_v2/` (guarded by the chunk-file md5; `IndexMismatchError` on any mismatch).
Do NOT use `extracted_text/pages.jsonl`, `cleaned_text/{cleaned_pages,pages_cleaned_v1,pages_cleaned_v2}.jsonl` (reversed Arabic) or `artifacts_mvp/retrieval_v1` with any chunk file except `chunks_v3_all`.

## Layout
`pipeline/` stages · `retrieval/` text processing, BM25 + dense + RRF engine, index builder · `rag/` evidence assessment, prompt, Ollama adapter, verifier · `evaluation/` eval sets + runners · `ui`→`app.py` · `tests/` · `artifacts_final/` outputs · `reports/final_report.md` · `logs/`.

## Manual work still required
Fill `artifacts_final/evaluation/validation_sample/{pages,documents}_review_100.csv` (HUMAN_* columns), then `python3 pipeline/evaluate_validation.py`. Until then no accuracy figure for page classification, segmentation or chunking is manually validated.
