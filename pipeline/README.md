# تشغيل المسار (لا يحتاج مكتبات خارجية)
python3 pipeline/clean_v3.py     # extracted_text/batch_50_v1.jsonl -> cleaned_text/pages_cleaned_v3.jsonl
python3 pipeline/segment_v3.py   # -> processed_documents/{documents,chunks,legal_references,alignment}_v3*.jsonl
# المدخل الصحيح هو batch_50_v1 (ترتيب منطقي). لا تستعمل extracted_text/pages.jsonl (معكوس).
