# ======================================================================
# VERBATIM EXTRACT from notebook cells [32, 36, 41, 43, 44] — REFERENCE ONLY, DO NOT RUN
# source: Algerian_Legal_AI_MVP_Pipeline.ipynb (sha256 5e8013c24cb4a615)
# BM25 + dense + RRF + v2/v3/v5 rerank. NOT runnable as-is: cell 32 raises before defining functions.
# ======================================================================

# ---------- cell 32 (execution_count=23) ----------

import json
import re
import numpy as np
from pathlib import Path
from collections import Counter
from sentence_transformers import SentenceTransformer

# --------------------------------------------------
# 1. Paths and source data
# --------------------------------------------------

DOCS_PATH = PROJECT_DIR / "processed_documents/documents_v3.jsonl"
CHUNKS_PATH = PROJECT_DIR / "processed_documents/chunks_v3_all.jsonl"

INDEX_DIR = PROJECT_DIR / "artifacts_mvp/retrieval_v1"
INDEX_DIR.mkdir(parents=True, exist_ok=True)

def load_jsonl(path):
    with open(path, "r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]

documents = load_jsonl(DOCS_PATH)
chunks = load_jsonl(CHUNKS_PATH)

doc_map = {d["document_id"]: d for d in documents}

print("Documents:", len(documents))
print("Chunks:", len(chunks))

# --------------------------------------------------
# 2. Enrich chunks with document metadata
# --------------------------------------------------

records = []

for chunk in chunks:
    doc = doc_map.get(chunk["document_id"])

    if doc is None:
        continue

    records.append({
        **chunk,
        "document_title": doc.get("title") or chunk.get("document_title"),
        "document_type": doc.get("document_type"),
        "document_number": doc.get("number"),
        "language": doc.get("language"),
        "pdf_id": doc.get("pdf_id"),
        "start_page": doc.get("start_page"),
        "end_page": doc.get("end_page"),
        "validation_status": doc.get("validation_status")
    })

assert len(records) == len(chunks), "Some chunks could not be linked!"

print("Enriched chunks:", len(records))

# --------------------------------------------------
# 3. Dense embeddings
# --------------------------------------------------

MODEL_NAME = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

model = SentenceTransformer(MODEL_NAME, device="cpu")

texts = [r["chunk_text"] for r in records]

embedding_file = INDEX_DIR / "dense_embeddings_v1.npz"
metadata_file = INDEX_DIR / "chunks_metadata_v1.jsonl"

if embedding_file.exists() and metadata_file.exists():
    print("Existing dense index found.")
    print("For safety, this cell will not overwrite it.")
    raise FileExistsError(
        f"Index already exists: {embedding_file}. "
        "Use a new version name if rebuilding."
    )

embeddings = model.encode(
    texts,
    batch_size=32,
    show_progress_bar=True,
    convert_to_numpy=True,
    normalize_embeddings=True
)

np.savez_compressed(
    embedding_file,
    embeddings=embeddings.astype("float32")
)

with open(metadata_file, "w", encoding="utf-8") as f:
    for record in records:
        f.write(json.dumps(record, ensure_ascii=False) + "\n")

print("Embedding shape:", embeddings.shape)
print("Saved:", embedding_file)
print("Saved:", metadata_file)

# --------------------------------------------------
# 4. BM25 implementation (no extra package needed)
# --------------------------------------------------

def tokenize(text):
    return re.findall(
        r"[a-zA-ZÀ-ÿ0-9\u0600-\u06FF]+",
        str(text).lower()
    )

tokenized_corpus = [
    tokenize(r["chunk_text"]) for r in records
]

N = len(tokenized_corpus)
avgdl = sum(map(len, tokenized_corpus)) / max(N, 1)

document_frequency = Counter()

for tokens in tokenized_corpus:
    document_frequency.update(set(tokens))

k1 = 1.5
b = 0.75

def bm25_search(query, top_k=10):
    query_tokens = tokenize(query)
    scores = np.zeros(N, dtype=np.float32)

    for term in query_tokens:
        df = document_frequency.get(term, 0)

        if df == 0:
            continue

        idf = np.log(
            1 + (N - df + 0.5) / (df + 0.5)
        )

        for i, tokens in enumerate(tokenized_corpus):
            tf = tokens.count(term)

            if tf == 0:
                continue

            dl = len(tokens)
            denominator = tf + k1 * (
                1 - b + b * dl / avgdl
            )

            scores[i] += (
                idf * tf * (k1 + 1) / denominator
            )

    indices = np.argsort(scores)[::-1][:top_k]

    return [
        {"index": int(i), "score": float(scores[i])}
        for i in indices if scores[i] > 0
    ]

# --------------------------------------------------
# 5. Dense search
# --------------------------------------------------

def dense_search(query, top_k=10):
    query_embedding = model.encode(
        [query],
        convert_to_numpy=True,
        normalize_embeddings=True
    )[0]

    scores = embeddings @ query_embedding
    indices = np.argsort(scores)[::-1][:top_k]

    return [
        {"index": int(i), "score": float(scores[i])}
        for i in indices
    ]

# --------------------------------------------------
# 6. Hybrid search using Reciprocal Rank Fusion
# --------------------------------------------------


import re
import numpy as np
from collections import Counter

# ==========================================
# HYBRID RETRIEVAL V2
# ==========================================

def detect_language(query):
    if re.search(r'[\u0600-\u06FF]', query):
        return "AR"
    return "FR"


def hybrid_search_v2(query, top_k=5, candidate_k=60,
                     language_filter=True):

    query_language = detect_language(query)

    # Dense retrieval
    dense_results = dense_search(query, candidate_k)

    # BM25 retrieval
    lexical_results = bm25_search(query, candidate_k)

    # Rank fusion
    fused = {}

    for rank, result in enumerate(dense_results, start=1):
        idx = result["index"]
        fused[idx] = fused.get(idx, 0) + 1 / (60 + rank)

    for rank, result in enumerate(lexical_results, start=1):
        idx = result["index"]
        fused[idx] = fused.get(idx, 0) + 1 / (60 + rank)

    # Apply language filter and aggregate at document level
    document_scores = {}

    for idx, score in fused.items():

        record = records[idx]

        if language_filter and record.get("language") != query_language:
            continue

        doc_id = record["document_id"]

        if doc_id not in document_scores:
            document_scores[doc_id] = {
                "score": score,
                "index": idx
            }
        elif score > document_scores[doc_id]["score"]:
            document_scores[doc_id] = {
                "score": score,
                "index": idx
            }

    ranked_docs = sorted(
        document_scores.items(),
        key=lambda x: x[1]["score"],
        reverse=True
    )[:top_k]

    output = []

    for doc_id, item in ranked_docs:

        idx = item["index"]
        r = records[idx]

        output.append({
            "chunk_id": r["chunk_id"],
            "document_id": doc_id,
            "title": r["document_title"],
            "document_type": r["document_type"],
            "number": r["document_number"],
            "language": r["language"],
            "pdf_id": r["pdf_id"],
            "start_page": r["start_page"],
            "end_page": r["end_page"],
            "chunk_text": r["chunk_text"],
            "hybrid_score": item["score"]
        })

    return output


# ==========================================
# TEST V2
# ==========================================

queries = [
    "ما هي شروط تحويل الاعتمادات بعنوان ميزانية الدولة؟",
    "ما هي الأحكام المتعلقة بالاعتمادات المالية غير المخصصة؟",
    "Quelles sont les dispositions relatives au transfert des crédits du budget de l'État ?",
    "Quels sont les décrets relatifs au transfert des crédits budgétaires en 2025 ?"
]

for query in queries:

    print("\n" + "=" * 75)
    print("QUERY:", query)

    results = hybrid_search_v2(query, top_k=5)

    for rank, r in enumerate(results, 1):
        print(f"\nRank {rank}")
        print("Title:", r["title"])
        print("Number:", r["number"])
        print("Language:", r["language"])
        print("Document:", r["document_id"])
        print("Score:", round(r["hybrid_score"], 5))
        print("Text:", r["chunk_text"][:350])

print("\nHYBRID RETRIEVAL READY")
print("Chunks indexed:", len(records))
print("Embedding dimensions:", embeddings.shape[1])


# ---------- cell 36 (execution_count=28) ----------
import re

def detect_language(query):
    arabic_chars = re.findall(r'[\u0600-\u06FF]', query)
    latin_chars = re.findall(r'[A-Za-zÀ-ÿ]', query)

    if len(arabic_chars) > len(latin_chars):
        return "AR"

    return "FR"

# ---------- cell 41 (execution_count=36) ----------

import re
from collections import defaultdict

def hybrid_search_v2(query, top_k=10, candidate_k=60, rrf_k=60):

    language = detect_language(query).upper()

    years = re.findall(r"\b(?:19|20)\d{2}\b", query)
    requested_year = years[0] if years else None

    bm25_results = bm25_search(query, top_k=candidate_k)
    dense_results = dense_search(query, top_k=candidate_k)

    # RRF fusion
    fused_scores = defaultdict(float)

    for rank, item in enumerate(bm25_results, 1):
        idx = int(item["index"])
        fused_scores[idx] += 1 / (rrf_k + rank)

    for rank, item in enumerate(dense_results, 1):
        idx = int(item["index"])
        fused_scores[idx] += 1 / (rrf_k + rank)

    # Group retrieved chunks by document
    doc_groups = defaultdict(list)

    for idx, score in fused_scores.items():

        if not 0 <= idx < len(records):
            continue

        record = records[idx]

        lang = str(record.get("language", "")).upper().strip()

        if lang != language:
            continue

        doc_id = record.get("document_id")

        if not doc_id:
            continue

        doc_groups[doc_id].append({
            "record": record,
            "score": score
        })

    results = []

    for doc_id, chunks in doc_groups.items():

        chunks.sort(
            key=lambda x: x["score"],
            reverse=True
        )

        best = chunks[0]["record"]

        title = (
            best.get("document_title")
            or best.get("title")
            or ""
        )

        number = best.get("number", "")

        # Filter only when a year is explicitly requested
        if requested_year:
            if requested_year not in str(title):
                continue

        results.append({
            "document_id": doc_id,
            "document_title": title,
            "number": number,
            "language": language,
            "document_type": best.get("document_type"),
            "pdf_id": best.get("pdf_id"),
            "score": chunks[0]["score"],
            "matched_chunks": [
                x["record"] for x in chunks[:3]
            ]
        })

    results.sort(
        key=lambda x: x["score"],
        reverse=True
    )

    return results[:top_k]


# ==========================================
# TEST
# ==========================================

test_queries = [
    "ما هي شروط تحويل الاعتمادات بعنوان ميزانية الدولة؟",
    "ما هي الأحكام المتعلقة بالاعتمادات المالية غير المخصصة؟",
    "Quelles sont les dispositions relatives au transfert des crédits du budget de l'État ?",
    "Quels sont les décrets relatifs au transfert des crédits budgétaires en 2025 ?"
]

for query in test_queries:

    print("\n" + "=" * 80)
    print("QUERY:", query)

    results = hybrid_search_v2(query, top_k=5)

    if not results:
        print("No matching documents.")
        continue

    for rank, item in enumerate(results, 1):

        print(f"\nRank {rank}")
        print("Title:", item["document_title"])
        print("Number:", item["number"])
        print("Language:", item["language"])
        print("Score:", round(item["score"], 5))

        for chunk in item["matched_chunks"]:
            print(
                "  Chunk:",
                chunk.get("chunk_id"),
                "| Length:",
                chunk.get("char_count")
            )

print("\nV2 TEST COMPLETED")


# ---------- cell 43 (execution_count=39) ----------
# ============================================================
# RETRIEVAL V3 — LANGUAGE FILTER + METADATA REPAIR
# Uses the existing embeddings and corpus. No files overwritten.
# ============================================================

import re
import unicodedata
from collections import defaultdict

def normalize_digits(text):
    """Convert Arabic-Indic digits to Western digits."""
    trans = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹",
                          "01234567890123456789")
    return str(text).translate(trans)

def extract_document_number(record):
    # Prefer the structured field
    number = str(record.get("document_number") or "").strip()
    if number and number.lower() not in ("none", "nan"):
        return normalize_digits(number)

    # Fallback: extract from the document title
    title = str(record.get("document_title") or record.get("title") or "")
    title = normalize_digits(title)

    patterns = [
        r"(?:رقم|n°|nº|numero)\s*([0-9]{1,4}\s*[-–]\s*[0-9]{1,4})",
        r"\b([0-9]{1,4}\s*[-–]\s*[0-9]{1,4})\b"
    ]

    for pattern in patterns:
        match = re.search(pattern, title, flags=re.IGNORECASE)
        if match:
            return re.sub(r"\s+", "", match.group(1)).replace("–", "-")

    return None


def hybrid_search_v3(query, top_k=5, candidate_k=100, rrf_k=60,
                     chunks_per_document=2):

    query_language = detect_language(query)

    bm25_results = bm25_search(query, top_k=candidate_k)
    dense_results = dense_search(query, top_k=candidate_k)

    fused_scores = defaultdict(float)

    # BM25 reciprocal rank fusion
    for rank, item in enumerate(bm25_results, 1):
        idx = int(item["index"])
        if 0 <= idx < len(records):
            if str(records[idx].get("language", "")).upper() == query_language:
                fused_scores[idx] += 1 / (rrf_k + rank)

    # Dense reciprocal rank fusion
    for rank, item in enumerate(dense_results, 1):
        idx = int(item["index"])
        if 0 <= idx < len(records):
            if str(records[idx].get("language", "")).upper() == query_language:
                fused_scores[idx] += 1 / (rrf_k + rank)

    # Group retrieved chunks by document
    document_groups = defaultdict(list)

    for idx, score in fused_scores.items():
        record = records[idx]
        document_id = record.get("document_id")

        if not document_id:
            continue

        document_groups[document_id].append({
            "index": idx,
            "score": score,
            "record": record
        })

    # Rank documents using their strongest matching chunks
    results = []

    for document_id, chunks in document_groups.items():
        chunks.sort(key=lambda x: x["score"], reverse=True)
        best = chunks[0]
        record = best["record"]

        results.append({
            "document_id": document_id,
            "title": record.get("document_title", ""),
            "number": extract_document_number(record),
            "language": record.get("language"),
            "document_type": record.get("document_type"),
            "pdf_id": record.get("pdf_id"),
            "start_page": record.get("start_page"),
            "end_page": record.get("end_page"),
            "validation_status": record.get("validation_status"),
            "hybrid_score": best["score"],
            "matched_chunks": [
                {
                    "chunk_id": x["record"].get("chunk_id"),
                    "chunk_text": x["record"].get("chunk_text", ""),
                    "chunk_index": x["record"].get("chunk_index"),
                    "start_page": x["record"].get("start_page"),
                    "end_page": x["record"].get("end_page"),
                    "score": x["score"]
                }
                for x in chunks[:chunks_per_document]
            ]
        })

    results.sort(key=lambda x: x["hybrid_score"], reverse=True)
    return results[:top_k]


# ============================================================
# TESTS
# ============================================================

test_queries = [
    "ما هي شروط تحويل الاعتمادات بعنوان ميزانية الدولة؟",
    "ما هي الأحكام المتعلقة بالاعتمادات المالية غير المخصصة؟",
    "Quelles sont les dispositions relatives au transfert des crédits du budget de l'État ?",
    "Quels sont les décrets relatifs au transfert des crédits budgétaires en 2025 ?"
]

for query in test_queries:
    print("\n" + "=" * 90)
    print("QUERY:", query)
    print("DETECTED LANGUAGE:", detect_language(query))

    results = hybrid_search_v3(query, top_k=5)

    if not results:
        print("No results.")
        continue

    for rank, item in enumerate(results, 1):
        print(f"\nRank {rank}")
        print("Number:", item["number"])
        print("Language:", item["language"])
        print("Title:", item["title"])
        print("PDF:", item["pdf_id"])
        print("Pages:", item["start_page"], "-", item["end_page"])
        print("Score:", round(item["hybrid_score"], 5))
        print("Chunks:")
        for chunk in item["matched_chunks"]:
            print(" ", chunk["chunk_id"],
                  "| pages:", chunk["start_page"], "-", chunk["end_page"])

# ---------- cell 44 (execution_count=41) ----------

# ============================================================
# LEGAL-AWARE RERANKING V5
# Separate legal intents + evidence-based ranking
# ============================================================

def query_intent(query):
    q = normalize_legal_text(query)

    # Specific intent must be detected BEFORE general transfer intent
    unallocated_terms = [
        "الاعتمادات المالية غير المخصصة",
        "الاعتمادات غير المخصصة",
        "اعتمادات غير مخصصة",
        "credits non affectes",
        "credits non affectees",
        "credits non repartis",
        "credits non reparties"
    ]

    if any(term in q for term in unallocated_terms):
        return "unallocated_credits"

    transfer_terms = [
        "تحويل الاعتمادات",
        "تحويل اعتماد",
        "تحويل اعتمادات",
        "transfert de credits",
        "virement de credits",
        "transfert des credits",
        "virement des credits"
    ]

    if any(term in q for term in transfer_terms):
        return "credit_transfer"

    return "general"


def legal_rerank_v5(query, top_k=5, candidate_k=200):

    base_results = hybrid_search_v3(
        query,
        top_k=candidate_k,
        candidate_k=candidate_k
    )

    intent = query_intent(query)

    year_match = re.search(
        r"\b(19\d{2}|20\d{2})\b",
        normalize_digits(query)
    )
    requested_year = int(year_match.group(1)) if year_match else None

    reranked = []

    for item in base_results:

        title = normalize_legal_text(item["title"])
        chunks = [
            normalize_legal_text(c["chunk_text"])
            for c in item["matched_chunks"]
        ]
        evidence = " ".join(chunks)

        score = float(item["hybrid_score"])
        reasons = []

        # --------------------------------------------
        # INTENT 1: Unallocated financial credits
        # --------------------------------------------
        if intent == "unallocated_credits":

            exact_ar = "الاعتمادات المالية غير المخصصة" in evidence
            exact_fr = (
                "credits non affectes" in evidence
                or "credits non affectees" in evidence
            )

            if exact_ar or exact_fr:
                score += 0.10
                reasons.append("exact unallocated-credits evidence")

            elif (
                "الاعتمادات المالية غير المخصصة" in title
                or "credits non affectes" in title
            ):
                score += 0.08
                reasons.append("unallocated-credits title match")

            else:
                score -= 0.015

            # Keep the result only if it has relevant evidence
            # or strong retrieval relevance; do not assume relevance
            # from the document type alone.

        # --------------------------------------------
        # INTENT 2: Transfer of budget credits
        # --------------------------------------------
        elif intent == "credit_transfer":

            title_match = any(term in title for term in [
                "تحويل اعتماد",
                "تحويل اعتمادات",
                "transfert de credits",
                "virement de credits"
            ])

            if title_match:
                score += 0.045
                reasons.append("credit-transfer title match")

            if any(term in evidence for term in [
                "الاعتمادات المفتوحة بعنوان ميزانية الدولة",
                "credits ouverts au titre du budget de l etat"
            ]):
                score += 0.015
                reasons.append("budget-credit evidence")

            if any(term in title for term in [
                "تمويل الارهاب",
                "تجميد الاموال",
                "mobilisation generale",
                "financement du terrorisme"
            ]):
                score -= 0.05
                reasons.append("unrelated subject")

        # --------------------------------------------
        # Publication year from legal title
        # --------------------------------------------
        legal_year = extract_legal_year(item["title"])
        item["legal_year"] = legal_year

        if requested_year is not None:
            if legal_year == requested_year:
                score += 0.03
                reasons.append("legal year match")
            elif legal_year is not None:
                score -= 0.04
                reasons.append("legal year mismatch")

        item["rerank_score"] = score
        item["rerank_reasons"] = reasons

        reranked.append(item)

    reranked.sort(
        key=lambda x: x["rerank_score"],
        reverse=True
    )

    return reranked[:top_k]


# ============================================================
# TEST
# ============================================================

queries_v5 = [
    "ما هي شروط تحويل الاعتمادات بعنوان ميزانية الدولة؟",
    "ما هي الأحكام المتعلقة بالاعتمادات المالية غير المخصصة؟",
    "Quelles sont les dispositions relatives au transfert des crédits du budget de l'État ?",
    "Quels sont les décrets relatifs au transfert des crédits budgétaires en 2025 ?"
]

for query in queries_v5:

    print("\n" + "=" * 100)
    print("QUERY:", query)
    print("INTENT:", query_intent(query))

    results = legal_rerank_v5(query, top_k=5, candidate_k=200)

    for rank, item in enumerate(results, 1):

        print(f"\nRank {rank}")
        print("Number:", item["number"])
        print("Legal year:", item.get("legal_year"))
        print("Language:", item["language"])
        print("Title:", item["title"])
        print("Score:", round(item["rerank_score"], 5))
        print("Reasons:", item["rerank_reasons"])

        for chunk in item["matched_chunks"]:
            print("\nEvidence:", chunk["chunk_id"])
            print(chunk["chunk_text"][:600])

