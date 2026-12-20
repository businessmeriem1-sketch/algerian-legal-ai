# ======================================================================
# VERBATIM EXTRACT from notebook cells [20, 22] — REFERENCE ONLY, DO NOT RUN
# source: Algerian_Legal_AI_MVP_Pipeline.ipynb (sha256 5e8013c24cb4a615)
# RAG system prompt and citation catalog stub.
# ======================================================================

# ---------- cell 20 (execution_count=10) ----------
SYSTEM_PROMPT = """أنت مساعد بحث قانوني مختص بالوثائق القانونية الجزائرية.
أجب اعتمادًا حصريًا على المقاطع المسترجعة المقدمة لك.
- لا تخترع قانونًا أو مادة أو رقمًا أو تاريخًا.
- أرفق لكل ادعاء قانوني مصدرًا واضحًا: اسم الوثيقة، رقم المادة إن توفر، ورقم الصفحة.
- إذا كانت المقاطع لا تكفي للإجابة، صرّح بأن المصدر المتاح لا يكفي.
- ميّز بين النص القانوني الحرفي والتفسير المبسط.
- أجب بلغة سؤال المستخدم: العربية أو الفرنسية.
- لا تعتبر نص OCR غير الموثوق اقتباسًا حرفيًا دون تنبيه.
"""

def build_rag_prompt(question, retrieved_chunks):
    context_blocks = []
    for i, item in enumerate(retrieved_chunks, 1):
        text_value = item.get("text") or item.get("chunk_text") or ""
        source = item.get("source") or item.get("document_id") or "Source inconnue"
        page = item.get("page", "غير محددة")
        article = item.get("article_number") or item.get("article") or "غير محددة"
        context_blocks.append(
            f"[{i}] Source: {source} | Article: {article} | Page: {page}\n{text_value}"
        )
    context = "\n\n".join(context_blocks)
    return f"{SYSTEM_PROMPT}\n\nالسؤال: {question}\n\nالمصادر المسترجعة:\n{context}"

print("RAG prompt template ready.")

# ---------- cell 22 (execution_count=11) ----------
def source_catalog(retrieved_chunks):
    catalog = []
    for item in retrieved_chunks:
        catalog.append({
            "document_id": item.get("document_id") or item.get("source"),
            "page": item.get("page"),
            "article": item.get("article_number") or item.get("article")
        })
    return catalog

def evidence_is_sufficient(retrieved_chunks, min_chunks=1):
    usable = [c for c in retrieved_chunks
              if (c.get("text") or c.get("chunk_text") or "").strip()]
    return len(usable) >= min_chunks

# مثال استخدام لاحق:
# if not evidence_is_sufficient(retrieved):
#     answer = "المصادر المتاحة لا تكفي للإجابة بثقة."

