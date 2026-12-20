# ======================================================================
# VERBATIM EXTRACT from notebook cells [53] — REFERENCE ONLY, DO NOT RUN
# source: Algerian_Legal_AI_MVP_Pipeline.ipynb (sha256 5e8013c24cb4a615)
# V4.1 packing; calls reconstruct_document_paragraphs/build_legal_units from cell 50.
# ======================================================================

# ---------- cell 53 (execution_count=50) ----------

# ============================================================
# LEGAL CHUNKING V4.1 — PARAGRAPH-AWARE + PAGE-PRECISE
# Does NOT overwrite V4
# ============================================================

import json
import re
from pathlib import Path
from collections import Counter

OUT_DIR = PROJECT_DIR / "artifacts_mvp/chunking_v4_1"
OUT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_PATH_V41 = OUT_DIR / "legal_chunks_v4_1.jsonl"
REPORT_PATH_V41 = OUT_DIR / "chunking_v4_1_report.json"

MAX_CHARS_V41 = 1800


def split_oversized_paragraph(text, max_chars=MAX_CHARS_V41):
    """Split only an oversized paragraph, preserving word boundaries."""

    if len(text) <= max_chars:
        return [text]

    sentences = re.split(r"(?<=[.!؟؛])\s+", text.strip())
    result = []
    current = ""

    for sentence in sentences:
        sentence = sentence.strip()
        if not sentence:
            continue

        if len(sentence) <= max_chars:
            if not current:
                current = sentence
            elif len(current) + len(sentence) + 1 <= max_chars:
                current += " " + sentence
            else:
                result.append(current)
                current = sentence
        else:
            if current:
                result.append(current)
                current = ""

            remaining = sentence
            while len(remaining) > max_chars:
                cut = remaining.rfind(" ", 0, max_chars)
                if cut <= 0:
                    cut = max_chars
                result.append(remaining[:cut].strip())
                remaining = remaining[cut:].strip()

            current = remaining

    if current:
        result.append(current)

    return result


def paragraph_pieces(paragraph):
    """Each returned piece retains the original paragraph's page."""

    text = paragraph["text"].strip()
    pieces = split_oversized_paragraph(text)

    return [
        {
            "text": piece,
            "page": paragraph["page"],
            "page_verified": paragraph["page_verified"]
        }
        for piece in pieces
    ]


def pack_unit_paragraphs(paragraphs, max_chars=MAX_CHARS_V41):
    """
    Pack paragraphs without crossing legal-unit boundaries.
    Every piece retains its own page mapping.
    """

    pieces = []

    for paragraph in paragraphs:
        pieces.extend(paragraph_pieces(paragraph))

    packed = []
    current = []

    for piece in pieces:
        candidate_length = (
            sum(len(x["text"]) for x in current)
            + len(piece["text"])
            + (len(current) if current else 0)
        )

        if current and candidate_length > max_chars:
            packed.append(current)
            current = [piece]
        else:
            current.append(piece)

    if current:
        packed.append(current)

    return packed


chunks_v41 = []
unit_count_v41 = Counter()
page_stats_v41 = Counter()

for doc in documents:

    paragraphs = reconstruct_document_paragraphs(doc)
    units = build_legal_units(paragraphs, doc["language"])

    chunk_index = 0

    for unit in units:
        unit_count_v41[unit["unit_type"]] += 1

        packed_parts = pack_unit_paragraphs(unit["paragraphs"])

        for part_index, part in enumerate(packed_parts, 1):
            chunk_index += 1

            verified_pages = [
                x["page"]
                for x in part
                if x["page_verified"] and x["page"] is not None
            ]

            text = "\n".join(x["text"] for x in part).strip()

            if not text:
                continue

            page_start = min(verified_pages) if verified_pages else None
            page_end = max(verified_pages) if verified_pages else None

            chunks_v41.append({
                "chunk_id": (
                    f'{doc["document_id"]}_V41_C{chunk_index:03d}'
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
                "parts_count": len(packed_parts),

                "start_page": page_start,
                "end_page": page_end,
                "source_pages": sorted(set(verified_pages)),
                "page_verified": bool(verified_pages),

                "chunk_text": text,
                "char_count": len(text),
                "chunking_version": "legal_aware_v4_1"
            })

            page_stats_v41[
                "verified" if verified_pages else "unverified"
            ] += 1


with open(OUTPUT_PATH_V41, "w", encoding="utf-8") as f:
    for chunk in chunks_v41:
        f.write(json.dumps(chunk, ensure_ascii=False) + "\n")


report_v41 = {
    "version": "legal_aware_v4_1",
    "documents": len(documents),
    "chunks": len(chunks_v41),
    "languages": dict(Counter(c["language"] for c in chunks_v41)),
    "unit_types": dict(Counter(c["unit_type"] for c in chunks_v41)),
    "page_verification": dict(page_stats_v41),
    "max_chunk_chars": max(
        (c["char_count"] for c in chunks_v41), default=0
    ),
    "oversized_chunks": sum(
        c["char_count"] > MAX_CHARS_V41 for c in chunks_v41
    ),
    "duplicate_ids": (
        len(chunks_v41) - len({c["chunk_id"] for c in chunks_v41})
    ),
    "output": str(OUTPUT_PATH_V41)
}

with open(REPORT_PATH_V41, "w", encoding="utf-8") as f:
    json.dump(report_v41, f, ensure_ascii=False, indent=2)

print("V4.1 BUILD COMPLETE")
print(json.dumps(report_v41, ensure_ascii=False, indent=2))

