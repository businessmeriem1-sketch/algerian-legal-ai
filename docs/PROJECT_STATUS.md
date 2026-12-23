# Project Status

Algerian Legal AI is a research MVP: bilingual (Arabic/French) retrieval and evidence-grounded question answering over the Algerian Official Gazette (JORADP).
Status words: **implemented** (code exists) · **executed** (output exists) · **validated** (automatic checks pass) · **reviewed** (a person checked it).

## Two data states
| | 50-PDF baseline | Expanded data (`data_new/`, see `HANDOFF_AR.md`) |
|---|---|---|
| Coverage | 50 of 10,241 PDFs, all 2025 | 1,964 of 10,241 PDFs (FR 2002–2025, AR 2025 only) — figures reported in HANDOFF, not verified here |
| Pipeline reproducible | yes (V3 outputs reproduced byte-identically) | built by `scripts/bulk_extract.py` (OCR for new Arabic issues) |
| `pipeline/run_all.py --verify` | supported | **not supported** (md5 baseline); use `--skip-baseline-check` only to skip that precondition |
| Automatic checks | 16/16 chunk checks, 23 unit tests | not re-run on the expanded data |
| Manual review | none | none (Arabic OCR contains wrong words/numbers) |

## Implemented and executed
Extraction sample · cleaning V3 + Arabic repair layer v3_1 · segmentation · legal-aware chunking `legal_aware_final_v1` (articles, tables kept separate, evidence-based table links) · hybrid retrieval (BM25 + dense + RRF, strict language filter, exact document-number/article lookup) · evidence-grounded RAG layer (extractive evidence-only by default; optional Ollama generation with a verifier) · Streamlit UI (`app.py`) · evaluation scripts · unit tests.

## Not done / not reliable
- No manual validation of page classification, segmentation, chunking or any answer.
- Abstention on absent topics is unreliable when individual words occur in the corpus (see `artifacts_final/evaluation/rag_eval_v2.md`).
- No generation model is assumed; generated-text quality is not evaluated.
- Evaluation sets (`eval_set_v1`, held-out sets) were built on the 50-PDF data and are silver (derived from titles/metadata), not human-judged.
- The app does not say whether a text is still in force.

## Known data limitations (50-PDF baseline)
42 documents likely merge two decrees; 76 usable pages lie outside every document range (`unassigned_pages_v1.jsonl`); 113 lines on 13 pages and 9 TOC pages inside document ranges are in no chunk (`uncovered_content_v1.jsonl`); 28 titles have corrupted Hijri dates in the source PDFs; tables are flat text.
