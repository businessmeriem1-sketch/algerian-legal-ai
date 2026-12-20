# ======================================================================
# VERBATIM EXTRACT from notebook cells [50] — REFERENCE ONLY, DO NOT RUN
# source: Algerian_Legal_AI_MVP_Pipeline.ipynb (sha256 5e8013c24cb4a615)
# V4 chunker: article detection, paragraph->page reconstruction, build_legal_units. V4.1 depends on these helper functions.
# ======================================================================

# ---------- cell 50 (execution_count=47) ----------

import json
import re
import unicodedata
from pathlib import Path
from collections import Counter

# ============================================================
# 1. PATHS
# ============================================================

PROJECT_DIR = Path("/Users/sa/projects/algerian_legal_ai")

DOCS_PATH = PROJECT_DIR / "processed_documents/documents_v3.jsonl"
PAGES_PATH = PROJECT_DIR / "cleaned_text/pages_cleaned_v3.jsonl"

OUT_DIR = PROJECT_DIR / "artifacts_mvp/chunking_v4"
OUT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_PATH = OUT_DIR / "legal_chunks_v4.jsonl"
REPORT_PATH = OUT_DIR / "chunking_v4_report.json"

MAX_CHARS = 1800

# ============================================================
# 2. LOAD DATA
# ============================================================

def load_jsonl(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]

documents = load_jsonl(DOCS_PATH)
pages = load_jsonl(PAGES_PATH)

print("Documents:", len(documents))
print("Pages:", len(pages))

# Index pages by PDF, preserving page order.
pages_by_pdf = {}

for p in pages:
    pages_by_pdf.setdefault(p["pdf_id"], []).append(p)

for pdf in pages_by_pdf:
    pages_by_pdf[pdf].sort(key=lambda x: x["page"])

# ============================================================
# 3. TEXT NORMALIZATION FOR MATCHING
# ============================================================

def normalize_for_match(text):
    text = unicodedata.normalize("NFKC", text or "")
    text = re.sub(r"\s+", " ", text)
    return text.strip()

# ============================================================
# 4. ARTICLE HEADING DETECTION
# ============================================================

AR_NUM = r"(?:الأولى|الاولى|الثانية|الثالثة|الرابعة|الخامسة|السادسة|السابعة|الثامنة|التاسعة|العاشرة|[0-9٠-٩]+)"

AR_ARTICLE_RE = re.compile(
    rf"^\s*الماد\s*ة\s*({AR_NUM})\s*[:：.]?\s*",
    re.IGNORECASE
)

FR_ARTICLE_RE = re.compile(
    r"^\s*(?:Article|Art\.)\s*"
    r"(1er|premier|[0-9]+)\s*[.:\-–—]?\s*",
    re.IGNORECASE
)

def detect_article(paragraph, language):
    p = paragraph.strip()

    if language == "AR":
        match = AR_ARTICLE_RE.match(p)
        if match:
            return match.group(1), match.end()

    elif language == "FR":
        match = FR_ARTICLE_RE.match(p)
        if match:
            return match.group(1), match.end()

    return None, None

# ============================================================
# 5. RECONSTRUCT PARAGRAPHS WITH PAGE NUMBERS
# ============================================================

def reconstruct_document_paragraphs(doc):
    """
    Reconnect each original document paragraph to its source page.
    Uses exact normalized paragraph matching.
    Does not infer page numbers from chunk position.
    """

    pdf_pages = pages_by_pdf.get(doc["pdf_id"], [])

    relevant_pages = [
        p for p in pdf_pages
        if doc["start_page"] <= p["page"] <= doc["end_page"]
        and p.get("rag_status") in {"INCLUDE", "REVIEW"}
        and p.get("page_type") not in {"TOC", "COVER"}
    ]

    page_paragraphs = []

    for page in relevant_pages:
        for line in (page.get("cleaned_text") or "").split("\n"):
            text = line.strip()

            if text:
                page_paragraphs.append({
                    "text": text,
                    "page": page["page"]
                })

    source_paragraphs = [
        p.strip()
        for p in (doc.get("document_body") or "").split("\n")
        if p.strip()
    ]

    reconstructed = []
    search_from = 0

    for paragraph in source_paragraphs:
        target = normalize_for_match(paragraph)
        found = None

        # Search forward to preserve document order.
        for i in range(search_from, len(page_paragraphs)):
            candidate = normalize_for_match(
                page_paragraphs[i]["text"]
            )

            if candidate == target:
                found = i
                break

        if found is not None:
            reconstructed.append({
                "text": paragraph,
                "page": page_paragraphs[found]["page"],
                "page_verified": True
            })
            search_from = found + 1

        else:
            # Do not invent a page number.
            reconstructed.append({
                "text": paragraph,
                "page": None,
                "page_verified": False
            })

    return reconstructed

# ============================================================
# 6. BUILD LEGAL UNITS
# ============================================================

def build_legal_units(paragraphs, language):
    units = []
    current = {
        "unit_type": "PREAMBLE",
        "article_number": None,
        "paragraphs": []
    }

    for item in paragraphs:
        text = item["text"]
        article_number, heading_end = detect_article(text, language)

        if article_number is not None:

            if current["paragraphs"]:
                units.append(current)

            current = {
                "unit_type": "ARTICLE",
                "article_number": article_number,
                "paragraphs": [item]
            }

        else:
            current["paragraphs"].append(item)

    if current["paragraphs"]:
        units.append(current)

    # If no article headings were detected, retain the document as BODY.
    if not any(u["unit_type"] == "ARTICLE" for u in units):
        return [{
            "unit_type": "BODY",
            "article_number": None,
            "paragraphs": paragraphs
        }]

    return units

# ============================================================
# 7. SAFE SPLITTING FOR LONG LEGAL UNITS
# ============================================================

def split_long_text(text, max_chars=MAX_CHARS):
    """
    Split long text without cutting words.
    Prefer sentence boundaries.
    """

    if len(text) <= max_chars:
        return [text]

    sentences = re.split(r"(?<=[.!؟؛])\s+", text)

    pieces = []
    current = ""

    for sentence in sentences:

        if not sentence.strip():
            continue

        if not current:
            current = sentence

        elif len(current) + len(sentence) + 1 <= max_chars:
            current += " " + sentence

        else:
            pieces.append(current.strip())
            current = sentence

        # Handle an individual sentence longer than the limit.
        while len(current) > max_chars:
            cut = current.rfind(" ", 0, max_chars)

            if cut <= 0:
                cut = max_chars

            pieces.append(current[:cut].strip())
            current = current[cut:].strip()

    if current.strip():
        pieces.append(current.strip())

    return pieces

# ============================================================
# 8. CREATE V4 CHUNKS
# ============================================================

all_chunks = []
reconstruction_stats = Counter()
unit_stats = Counter()

for doc in documents:

    paragraphs = reconstruct_document_paragraphs(doc)

    for p in paragraphs:
        reconstruction_stats[
            "matched" if p["page_verified"] else "unmatched"
        ] += 1

    units = build_legal_units(paragraphs, doc["language"])

    chunk_index = 0

    for unit in units:

        unit_stats[unit["unit_type"]] += 1

        unit_paragraphs = unit["paragraphs"]

        full_text = "\n".join(
            p["text"] for p in unit_paragraphs
        ).strip()

        if not full_text:
            continue

        # Determine page range only from verified source mapping.
        verified_pages = [
            p["page"]
            for p in unit_paragraphs
            if p["page_verified"] and p["page"] is not None
        ]

        page_start = min(verified_pages) if verified_pages else None
        page_end = max(verified_pages) if verified_pages else None

        # Preserve article identity when a long article is split.
        parts = split_long_text(full_text)

        for part_index, part in enumerate(parts, 1):

            chunk_index += 1

            all_chunks.append({
                "chunk_id": (
                    f'{doc["document_id"]}_V4_C{chunk_index:03d}'
                ),
                "document_id": doc["document_id"],
                "pdf_id": doc["pdf_id"],
                "language": doc["language"],
                "document_type": doc["document_type"],
                "document_number": doc.get("number"),
                "document_title": doc["title"],
                "validation_status": doc.get("validation_status"),

                "unit_type": unit["unit_type"],
                "article_number": unit["article_number"],
                "part_index": part_index,
                "parts_count": len(parts),

                "start_page": page_start,
                "end_page": page_end,
                "page_verified": bool(verified_pages),

                "chunk_text": part,
                "char_count": len(part),

                "chunking_version": "legal_aware_v4"
            })

# ============================================================
# 9. WRITE NEW OUTPUTS
# ============================================================

with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
    for chunk in all_chunks:
        f.write(json.dumps(chunk, ensure_ascii=False) + "\n")

report = {
    "version": "legal_aware_v4",
    "documents": len(documents),
    "chunks": len(all_chunks),
    "languages": dict(Counter(c["language"] for c in all_chunks)),
    "unit_types": dict(unit_stats),
    "reconstruction": dict(reconstruction_stats),
    "unverified_page_chunks": sum(
        not c["page_verified"] for c in all_chunks
    ),
    "max_chunk_chars": max(
        (c["char_count"] for c in all_chunks),
        default=0
    ),
    "average_chunk_chars": round(
        sum(c["char_count"] for c in all_chunks) /
        max(len(all_chunks), 1),
        2
    ),
    "output": str(OUTPUT_PATH)
}

with open(REPORT_PATH, "w", encoding="utf-8") as f:
    json.dump(report, f, ensure_ascii=False, indent=2)

print("\n" + "=" * 65)
print("LEGAL CHUNKING V4 — COMPLETE")
print("=" * 65)
print(json.dumps(report, ensure_ascii=False, indent=2))

