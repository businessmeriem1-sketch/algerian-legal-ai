# Roadmap

## Done (50-PDF baseline)
- [x] Manifest, extraction sample, cleaning V3 + Arabic repair v3_1, segmentation V3.
- [x] Legal-aware chunking with separate, evidence-linked tables.
- [x] Hybrid retrieval package (BM25 + dense + RRF, language filter, exact document/article lookup) with a version-guarded index.
- [x] Evidence-grounded RAG layer (extractive by default, optional Ollama with answer verifier) and Streamlit UI.
- [x] Unit tests (23) and an orchestrator (`pipeline/run_all.py`, read-only `--verify`).

## In progress / next
- [ ] Manual validation sample (100 pages + 100 documents prepared, `HUMAN_*` columns empty).
- [ ] Re-validate the expanded data (hashes, chunk checks, index, new evaluation questions); extend `run_all.py` to it.
- [ ] Reliable abstention (needs a relevance model or a local LLM judge; lexical rules are insufficient).
- [ ] Human evaluation of answers and citations; evaluation sets not derived from titles.
- [ ] Finish the archive (Arabic 1964–2024, French 1962–2001) with OCR quality checks per batch.
- [ ] Validate legal references; fix likely merged decrees; reconstruct table structure.
