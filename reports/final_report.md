# Algerian Legal AI — Final report (MVP)

Status vocabulary: **implemented / executed / validated (automatic) / manually reviewed**. Nothing below is manually reviewed.

## Coverage (read this first)
50 of 10,241 PDFs (0.49 %), single publication year (2025): 1,173 documents (AR 831, FR 342), 5,385 chunks. The system does **not** cover the archive.

## What existed before
V3 pipeline (reproducible), notebook-only chunking V4/V4.1, retrieval v1 (embeddings valid only for `chunks_v3_all`, functions living in a non-re-runnable notebook), no evaluation, no generator, no UI.

## Reused / corrected / rebuilt
| | |
|---|---|
| Reused | V3 baseline (`batch_50_v1` → `pages_cleaned_v3` → `documents_v3`, md5-checked), V4.1 article/packing logic, MiniLM-L12-v2 |
| Corrected | table/article mixing (83 mixed + 168 ARTICLE-on-TABLE chunks in V4.1 → 0); detached Arabic letters (6,410 joins, new layer v3_1); missing schema fields; V4 report count bug; query-type filter ignoring «ال» (found by a unit test) |
| Rebuilt | chunks `legal_aware_final_v1` (5,385); dense index `retrieval_v2` (5385×384, md5-guarded); BM25 (own, sparse); hybrid RRF; citations; RAG layer; Streamlit UI; tests; orchestrator |
| Not touched | every original file (md5 of V3 inputs unchanged; `retrieval_v1` and all old outputs preserved) |

## Executed and passed (automatic)
- V3 scripts reproduce the V3 outputs byte-identically (audit).
- Chunking: 16/16 checks (schema, IDs, ≤1,800 chars, exact pages, table separation, text completeness for all 1,173 documents).
- D002 (decree 25-05): Article 2 on page 7; page 8 = separate TABLE linked by institution match; page 9 untouched. Known tables JORADP_01 p5, JORADP_02 p14/16/18 linked correctly.
- Table links: 47 title-match, 81 article-reference (weakest tier), 14 continuation, 9 review_required.
- 14/14 unit tests; `run_all.py --verify` green; Streamlit starts (health ok, HTTP 200, AppTest without exceptions).

## Retrieval evaluation (67 silver questions; evidence derived from metadata/titles, not human judgement)
Lookups by document number / article: Hit@1 = 1.0 in all modes (expected: metadata match, not a hard test). Topical questions, hybrid vs dense:
AR (n=5): Hit@1 0.8 vs 0.2, MRR 0.85 vs 0.40. FR (n=4): Hit@1 0.5 vs 0.25, MRR 0.55 vs 0.38. Small n; BM25 alone is competitive (AR MRR 0.87, FR 0.66). Language correctness 100 %; citation validity 100 % (checked against page text). Median latency ≈ 0.04 s.

## RAG evaluation — what FAILED
- Mode: `extractive_evidence_only` (Ollama has no model). Generated-text quality is **not evaluated**.
- Abstention is unreliable when the individual words of an absent topic occur in the corpus: clean held-out v2 → correct abstention 3/16, answered positives with expected document 1/8 (part of this is the strict title-phrase metric).
- A threshold calibration on dev did not generalise (0/6 on held-out) and was abandoned; the final rule (abstain if a content term never occurs in the corpus, or the document number is absent) is principled but not sufficient. Weak support is only flagged `LOW_CONFIDENCE`.
- dev: positives 57/59, negatives 6/8. held-out1 was seen while designing the rule (contaminated).

## Known limitations
0.49 % coverage; 42 documents likely merge two decrees; 76 usable pages outside any document (preserved in `unassigned_pages_v1.jsonl`); 28 titles with corrupted Hijri dates in the source PDFs; flat table text; year = PDF folder (legal year only via document-number prefix); no OCR, no downloads; cross-lingual retrieval only explored (n=2).

## Requires manual review / decisions
1. Fill the 100-page and 100-document review CSVs, then run `pipeline/evaluate_validation.py`.
2. Sample `linked_article_reference` and the 9 `review_required` tables.
3. For reliable abstention and generation: approve a local LLM (Ollama) and/or a multilingual cross-encoder download, then re-evaluate on a fresh held-out set.
4. Second corpus batch (2024) only after the above, with extraction-quality checks (reversed text, scans, duplicates) before cleaning.

## Commands
```bash
cd /Users/sa/projects/algerian_legal_ai && PY=/opt/miniconda3/bin/python3
$PY pipeline/run_all.py --verify && $PY -m unittest discover -s tests && $PY -m streamlit run app.py
```
