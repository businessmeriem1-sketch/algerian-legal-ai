# تسليم المشروع (22 ديسمبر 2026)

## الوضع الحالي
| | قبل | الآن |
|---|---|---|
| الأعداد | 50 | 1,964 من 10,241 |
| الوثائق | 1,173 | 45,133 |
| المقاطع | 5,385 | 250,001 |

- الفرنسية: 1,911 عدداً (2002–2025). 9 أعداد ملفاتها فارغة في المصدر.
- العربية: 53 عدداً من 2025 (33 من المعالجة القديمة و20 جديدة بـ OCR).
- المشروع نظام RAG: لا يوجد تدريب نموذج، بل فهرسة للنصوص.

## التشغيل في VS Code
افتحي مجلد المشروع في VS Code، ثم في Terminal:

    python -m venv .venv
    source .venv/bin/activate            # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    python scripts/setup_new_data.py
    python retrieval/build_index.py      # أول مرة ينزّل النموذج؛ قد يستغرق وقتاً طويلاً على CPU
    python -m streamlit run app.py

- `setup_new_data.py` يستبدل ملفي البيانات بالنسخة الكبيرة. لا ترفعيهما إلى GitHub (أكبر من 100 MB).
- الذاكرة: يلزم 8 GB على الأقل ويُفضّل 16 GB.
- Python 3.13 (البيئة التي ثُبتت عليها نسخ المكتبات).
- فتح التطبيق أول مرة يستغرق دقائق لبناء فهرس BM25.

## المقارنة مع النسخة القديمة
بعد التركيب، شغّلي `python scripts/run_old_version.py` (يفتح على المنفذ 8502) واطرحي الأسئلة نفسها في النسختين.

## إكمال الأرشيف
يلزم Tesseract بحزمتي `ara` و`fra`، ثم `pip install pymupdf numpy`.

    python3 scripts/bulk_extract.py --lang arabe    --years 2002-2025 --out bulk
    python3 scripts/bulk_extract.py --lang arabe    --years 1964-2001 --out bulk
    python3 scripts/bulk_extract.py --lang francais --years 1962-2001 --out bulk

- المستخرج سابقاً في `bulk/parts` لا يعاد. الأمر الأول يستخرج أيضاً الأعداد العربية الـ33 القديمة، لأن نصها الخام غير موجود في المشروع.
- **شغّلي الأمر الأول قبل إعادة بناء البيانات**، وإلا ستضيع تلك الأعداد الـ33 من النتيجة.

إعادة البناء (على نسخة من المشروع، لأنها تكتب فوق الملفات القديمة):

    mkdir -p extracted_text cleaned_text
    cat bulk/parts/*.jsonl > extracted_text/batch_50_v1.jsonl
    python3 pipeline/clean_v3.py && python3 pipeline/segment_v3.py && python3 pipeline/repair_arabic_v3_1.py --force
    python3 pipeline/chunk_final.py new_chunks

ثم انسخي `new_chunks/legal_chunks_final_v1.jsonl` إلى `artifacts_final/chunking/` وأعيدي بناء الفهرس (بعد إبعاد مجلد `retrieval_v2` القديم).
لا تستعملي `run_all.py` مع البيانات الجديدة إلا بالخيار `--skip-baseline-check` (فحص md5 يخص بيانات الـ50 عدداً)؛ والتحقق من الفهرس والـ chunks فيه غير مختبر على البيانات الجديدة.

ملاحظات بعد التدقيق: `repair_arabic_v3_1.py` صار يرفض استبدال مخرجاته (استعملي `--force` أو مجلداً جديداً)، و`chunk_final.py` يرفض الكتابة إذا وُجد أي من مخرجاته ويكتب ملفاً جديداً `uncovered_content_v1.jsonl` (أسطر لم تدخل أي مقطع).

## ما يحتاج عملاً
1. بناء الفهرس وإعادة التقييم بأسئلة جديدة (الأسئلة الحالية بُنيت على البيانات القديمة).
2. رسالة الامتناع وشريط التغطية مكتوبان يدوياً في `rag/pipeline.py` و`app.py`؛ حدّثيهما عند إضافة سنوات.
3. مراجعة عينة يدوياً: البيانات الجديدة لم تُراجع، وOCR العربي فيه أخطاء في بعض الكلمات والأرقام.
4. النموذج يقرأ أول 256 token من المقطع فقط؛ جرّبي مقاطع أصغر أو حداً أعلى.

ملاحظة: الملفات والتقارير الأخرى في `artifacts_final/` و`processed_documents/` تخص البيانات القديمة (50 عدداً).
