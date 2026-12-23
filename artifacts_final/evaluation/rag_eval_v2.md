# RAG evaluation v2 (automatic; silver evidence; NO human grading of answer text)

LLM status: **no_models_installed** → answers are `extractive_evidence_only` (quotes + citations, nothing generated). Answer *fluency/faithfulness of generated text* is therefore NOT evaluated.

Rule: abstain iff a content term is absent from corpus vocabulary, or document number absent; weak support => LOW_CONFIDENCE flag only

## Summary
```json
{
 "dev": {
  "answered_with_expected_doc_and_valid_citations": "57/59",
  "abstained_correctly": "6/8",
  "low_confidence_flagged_among_answered_pos": "0/59",
  "wrongly_answered_negatives_flagged_low_conf": "1/2"
 },
 "heldout1(contaminated)": {
  "answered_with_expected_doc_and_valid_citations": "5/6",
  "abstained_correctly": "8/10",
  "low_confidence_flagged_among_answered_pos": "1/6",
  "wrongly_answered_negatives_flagged_low_conf": "0/2"
 },
 "heldout2(clean)": {
  "answered_with_expected_doc_and_valid_citations": "1/8",
  "abstained_correctly": "3/16",
  "low_confidence_flagged_among_answered_pos": "5/8",
  "wrongly_answered_negatives_flagged_low_conf": "7/13"
 }
}
```

## Failures

- **dev Q057** Quelles sont les nominations de membres du conseil d'administration ? — expected doc not in evidence — ['all content terms occur in the corpus; supported by retrieved chunks']
- **dev Q058** Quels textes concernent la distribution des autorisations de programme et des crédits de paiement ? — expected doc not in evidence — ['all content terms occur in the corpus; supported by retrieved chunks']
- **dev Q064** Quelle est la peine prévue pour le vol ? — ANSWERED an absent topic — ['all content terms occur in the corpus; supported by retrieved chunks']
- **dev Q067** Quel montant de pension alimentaire doit être versé ? — ANSWERED an absent topic — ["LOW_CONFIDENCE: best chunks cover only 33% of the question's content terms", 'LOW_CONFIDENCE: max dense similarity 0.415 < 0.45']
- **heldout1(contaminated) H03** ما هي النصوص المتعلقة بالمناجم؟ — expected doc not in evidence — ['all content terms occur in the corpus; supported by retrieved chunks']
- **heldout1(contaminated) H10** ما هو معدل الضريبة على الدخل الإجمالي؟ — ANSWERED an absent topic — ['all content terms occur in the corpus; supported by retrieved chunks']
- **heldout1(contaminated) H13** Quel est le taux de l'impôt sur le revenu ? — ANSWERED an absent topic — ['all content terms occur in the corpus; supported by retrieved chunks']
- **heldout2(clean) G01** ما هي مراسيم تعيين رئيس؟ — expected doc not in evidence — ['all content terms occur in the corpus; supported by retrieved chunks']
- **heldout2(clean) G02** ما هي مراسيم الموافقة على الاتفاقات؟ — expected doc not in evidence — ["LOW_CONFIDENCE: best chunks cover only 33% of the question's content terms"]
- **heldout2(clean) G03** ما هي مراسيم تجديد انتداب؟ — expected doc not in evidence — ["LOW_CONFIDENCE: best chunks cover only 33% of the question's content terms", 'LOW_CONFIDENCE: max dense similarity 0.326 < 0.45']
- **heldout2(clean) G05** Quels textes portent renouvellement de détachement ? — expected doc not in evidence — ["LOW_CONFIDENCE: best chunks cover only 33% of the question's content terms"]
- **heldout2(clean) G06** Quels textes portent désignation des membres ? — expected doc not in evidence — ["LOW_CONFIDENCE: best chunks cover only 33% of the question's content terms"]
- **heldout2(clean) G07** Quels décrets portent nomination du doyen ? — expected doc not in evidence — ["LOW_CONFIDENCE: best chunks cover only 33% of the question's content terms"]
- **heldout2(clean) G08** Quels textes portent déclaration d'utilité publique ? — expected doc not in evidence — ['all content terms occur in the corpus; supported by retrieved chunks']
- **heldout2(clean) G10** ما هي إجراءات التعويض عن حوادث المرور؟ — ANSWERED an absent topic — ['LOW_CONFIDENCE: max dense similarity 0.403 < 0.45']
- **heldout2(clean) G12** ما هي مدة العطلة الأسبوعية للعمال؟ — ANSWERED an absent topic — ["LOW_CONFIDENCE: best chunks cover only 25% of the question's content terms", 'LOW_CONFIDENCE: max dense similarity 0.416 < 0.45']
- **heldout2(clean) G13** ما هو معدل ضريبة القيمة المضافة؟ — ANSWERED an absent topic — ['all content terms occur in the corpus; supported by retrieved chunks']
- **heldout2(clean) G14** ما هي أحكام المنافسة غير المشروعة؟ — ANSWERED an absent topic — ['all content terms occur in the corpus; supported by retrieved chunks']
- **heldout2(clean) G15** كيف يتم تسجيل براءة الاختراع؟ — ANSWERED an absent topic — ["LOW_CONFIDENCE: best chunks cover only 33% of the question's content terms"]
- **heldout2(clean) G16** ما هي شروط الحبس الاحتياطي؟ — ANSWERED an absent topic — ['all content terms occur in the corpus; supported by retrieved chunks']
- **heldout2(clean) G17** Comment déclarer un accident de la route ? — ANSWERED an absent topic — ["LOW_CONFIDENCE: best chunks cover only 33% of the question's content terms"]
- **heldout2(clean) G18** Quelles sont les conditions de l'assurance automobile obligatoire ? — ANSWERED an absent topic — ['all content terms occur in the corpus; supported by retrieved chunks']
- **heldout2(clean) G19** Quelles sont les conditions de la retraite anticipée ? — ANSWERED an absent topic — ['all content terms occur in the corpus; supported by retrieved chunks']
- **heldout2(clean) G21** Quelle est la durée de la garde à vue ? — ANSWERED an absent topic — ['all content terms occur in the corpus; supported by retrieved chunks']
- **heldout2(clean) G22** Comment obtenir un brevet d'invention ? — ANSWERED an absent topic — ['LOW_CONFIDENCE: max dense similarity 0.385 < 0.45']
- **heldout2(clean) G23** Qu'est-ce que la concurrence déloyale ? — ANSWERED an absent topic — ['LOW_CONFIDENCE: max dense similarity 0.413 < 0.45']
- **heldout2(clean) G24** Quelle est la durée de la détention provisoire ? — ANSWERED an absent topic — ["LOW_CONFIDENCE: best chunks cover only 33% of the question's content terms"]

## Per question (question | language | expected evidence | retrieved docs | retrieved articles | mode | citation valid | pass | notes)

| set | id | lang | question | expected | retrieved docs (ids tail) | articles | mode | cit. valid | pass | notes |
|---|---|---|---|---|---|---|---|---|---|---|
| dev | Q001 | AR | ما موضوع المرسوم التنفيذي رقم 25-102؟ | exact document_number + document_type metadata (unique  | ORADP_18_D002 | 25-102:7, 25-102:9, 25-102:8 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q002 | AR | ما موضوع المرسوم الرئاسي رقم 25-93؟ | exact document_number + document_type metadata (unique  | ORADP_16_D002 | 25-93:PREAMBLE, 25-93:الأولى, 25-93:الأولى | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q003 | AR | ما موضوع المرسوم التنفيذي رقم 25-225؟ | exact document_number + document_type metadata (unique  | ORADP_53_D003 | 25-225:PREAMBLE, 25-225:الأولى, 25-225:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q004 | AR | ما موضوع المرسوم الرئاسي رقم 25-179؟ | exact document_number + document_type metadata (unique  | ORADP_44_D003 | 25-179:PREAMBLE, 25-179:الأولى, 25-179:الأولى | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q005 | AR | ما موضوع المرسوم التنفيذي رقم 25-170؟ | exact document_number + document_type metadata (unique  | ORADP_40_D002 | 25-170:3, 25-170:7, 25-170:8 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q006 | AR | ما موضوع المرسوم التنفيذي رقم 25-191؟ | exact document_number + document_type metadata (unique  | ORADP_46_D002 | 25-191:PREAMBLE, 25-191:الأولى, 25-191:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q007 | AR | ما موضوع المرسوم التنفيذي رقم 25-89؟ | exact document_number + document_type metadata (unique  | ORADP_14_D003 | 25-89:PREAMBLE, 25-89:الأولى, 25-89:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q008 | AR | ما موضوع المرسوم التنفيذي رقم 25-187؟ | exact document_number + document_type metadata (unique  | ORADP_45_D004 | 25-187:4, 25-187:6, 25-187:7 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q009 | AR | ما موضوع المرسوم الرئاسي رقم 25-177؟ | exact document_number + document_type metadata (unique  | ORADP_44_D001 | 25-177:PREAMBLE, 25-177:الأولى, 25-177:الأولى | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q010 | AR | ما موضوع المرسوم الرئاسي رقم 24-433؟ | exact document_number + document_type metadata (unique  | ORADP_01_D002 | 24-433:PREAMBLE, 24-433:الأولى, 24-433:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q011 | AR | ما موضوع المرسوم التنفيذي رقم 25-90؟ | exact document_number + document_type metadata (unique  | ORADP_14_D004 | 25-90:PREAMBLE, 25-90:الأولى, 25-90:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q012 | AR | ما موضوع المرسوم الرئاسي رقم 24-432؟ | exact document_number + document_type metadata (unique  | ORADP_01_D001 | 24-432:PREAMBLE, 24-432:الأولى, 24-432:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q013 | AR | ما موضوع المرسوم التنفيذي رقم 25-136؟ | exact document_number + document_type metadata (unique  | ORADP_29_D002 | 25-136:PREAMBLE, 25-136:الأولى, 25-136:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q014 | AR | ما موضوع المرسوم الرئاسي رقم 25-156؟ | exact document_number + document_type metadata (unique  | ORADP_38_D002 | 25-156:الأولى, 25-156:الأولى, 25-156:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q015 | AR | ما موضوع المرسوم الرئاسي رقم 25-92؟ | exact document_number + document_type metadata (unique  | ORADP_16_D001 | 25-92:PREAMBLE, 25-92:الأولى, 25-92:3 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q016 | AR | ماذا تنص المادة 2 من المرسوم الرئاسي رقم 25-124؟ | ARTICLE chunk with article_number == 2 in the document  | ORADP_25_D003 | 25-124:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q017 | AR | ماذا تنص المادة 2 من المرسوم التنفيذي رقم 25-95؟ | ARTICLE chunk with article_number == 2 in the document  | ORADP_17_D001 | 25-95:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q018 | AR | ماذا تنص المادة 2 من المرسوم الرئاسي رقم 25-113؟ | ARTICLE chunk with article_number == 2 in the document  | ORADP_24_D003 | 25-113:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q019 | AR | ماذا تنص المادة 2 من المرسوم التنفيذي رقم 25-161؟ | ARTICLE chunk with article_number == 2 in the document  | ORADP_38_D008 | 25-161:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q020 | AR | ماذا تنص المادة 2 من المرسوم التنفيذي رقم 25-165؟ | ARTICLE chunk with article_number == 2 in the document  | ORADP_43_D003 | 25-165:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q021 | AR | ماذا تنص المادة 2 من المرسوم الرئاسي رقم 25-122؟ | ARTICLE chunk with article_number == 2 in the document  | ORADP_25_D001 | 25-122:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q022 | AR | ماذا تنص المادة 2 من المرسوم الرئاسي رقم 24-434؟ | ARTICLE chunk with article_number == 2 in the document  | ORADP_01_D003 | 24-434:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q023 | AR | ماذا تنص المادة 2 من المرسوم الرئاسي رقم 25-126؟ | ARTICLE chunk with article_number == 2 in the document  | ORADP_25_D005 | 25-126:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q024 | AR | ماذا تنص المادة 2 من المرسوم الرئاسي رقم 25-106؟ | ARTICLE chunk with article_number == 2 in the document  | ORADP_21_D001 | 25-106:2, 25-106:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q025 | FR | Quel est l'objet du décret présidentiel n° 25-208 ? | exact document_number + document_type metadata (unique  | ORADP_47_D006 | 25-208:PREAMBLE, 25-208:1er, 25-208:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q026 | FR | Quel est l'objet du décret exécutif n° 25-136 ? | exact document_number + document_type metadata (unique  | ORADP_29_D002 | 25-136:1er, 25-136:2, 25-136:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q027 | FR | Quel est l'objet du décret exécutif n° 25-89 ? | exact document_number + document_type metadata (unique  | ORADP_14_D003 | 25-89:PREAMBLE, 25-89:4, 25-89:5 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q028 | FR | Quel est l'objet du décret exécutif n° 25-63 ? | exact document_number + document_type metadata (unique  | ORADP_07_D006 | 25-63:1er, 25-63:2, 25-63:5 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q029 | FR | Quel est l'objet du décret exécutif n° 25-61 ? | exact document_number + document_type metadata (unique  | ORADP_07_D004 | 25-61:PREAMBLE, 25-61:1er, 25-61:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q030 | FR | Quel est l'objet du décret exécutif n° 25-184 ? | exact document_number + document_type metadata (unique  | ORADP_45_D001 | 25-184:2, 25-184:7, 25-184:5 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q031 | FR | Quel est l'objet du décret exécutif n° 25-200 ? | exact document_number + document_type metadata (unique  | ORADP_50_D002 | 25-200:1er, 25-200:16, 25-200:17 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q032 | FR | Quel est l'objet du décret exécutif n° 25-225 ? | exact document_number + document_type metadata (unique  | ORADP_53_D003 | 25-225:PREAMBLE, 25-225:1er, 25-225:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q033 | FR | Quel est l'objet du décret exécutif n° 25-55 ? | exact document_number + document_type metadata (unique  | ORADP_04_D002 | 25-55:1er, 25-55:4, 25-55:9 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q034 | FR | Quel est l'objet du décret exécutif n° 25-185 ? | exact document_number + document_type metadata (unique  | ORADP_45_D002 | 25-185:6, 25-185:12, 25-185:13 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q035 | FR | Quel est l'objet du décret exécutif n° 25-62 ? | exact document_number + document_type metadata (unique  | ORADP_07_D005 | 25-62:4, 25-62:1er, 25-62:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q036 | FR | Quel est l'objet du décret exécutif n° 25-196 ? | exact document_number + document_type metadata (unique  | ORADP_49_D003 | 25-196:1er, 25-196:2, 25-196:3 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q037 | FR | Quel est l'objet du décret exécutif n° 25-188 ? | exact document_number + document_type metadata (unique  | ORADP_45_D005 | 25-188:PREAMBLE, 25-188:3, 25-188:4 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q038 | FR | Quel est l'objet du décret exécutif n° 25-197 ? | exact document_number + document_type metadata (unique  | ORADP_49_D004 | 25-197:1er, 25-197:4, 25-197:5 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q039 | FR | Quel est l'objet du décret exécutif n° 25-201 ? | exact document_number + document_type metadata (unique  | ORADP_51_D001 | 25-201:1er, 25-201:2, 25-201:9 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q040 | FR | Que prévoit l'article 2 du décret exécutif n° 25-195 ? | ARTICLE chunk with article_number == 2 in the document  | ORADP_49_D002 | 25-195:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q041 | FR | Que prévoit l'article 2 du décret exécutif n° 25-53 ? | ARTICLE chunk with article_number == 2 in the document  | ORADP_03_D001 | 25-53:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q042 | FR | Que prévoit l'article 2 du décret exécutif n° 25-90 ? | ARTICLE chunk with article_number == 2 in the document  | ORADP_14_D004 | 25-90:2, 25-90:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q043 | FR | Que prévoit l'article 2 du décret exécutif n° 25-135 ? | ARTICLE chunk with article_number == 2 in the document  | ORADP_28_D001 | 25-135:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q044 | FR | Que prévoit l'article 2 du décret exécutif n° 25-194 ? | ARTICLE chunk with article_number == 2 in the document  | ORADP_46_D006 | 25-194:2, 25-194:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q045 | FR | Que prévoit l'article 2 du décret exécutif n° 25-155 ? | ARTICLE chunk with article_number == 2 in the document  | ORADP_37_D003 | 25-155:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q046 | FR | Que prévoit l'article 2 du décret exécutif n° 25-198 ? | ARTICLE chunk with article_number == 2 in the document  | ORADP_49_D005 | 25-198:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q047 | FR | Que prévoit l'article 2 du décret exécutif n° 25-187 ? | ARTICLE chunk with article_number == 2 in the document  | ORADP_45_D004 | 25-187:2, 25-187:2, 25-187:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q048 | FR | Que prévoit l'article 2 du décret exécutif n° 25-189 ? | ARTICLE chunk with article_number == 2 in the document  | ORADP_45_D006 | 25-189:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q049 | FR | Que prévoit l'article 2 du décret exécutif n° 24-442 ? | ARTICLE chunk with article_number == 2 in the document  | ORADP_14_D001 | 24-442:2, 24-442:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q050 | AR | ما هي شروط تحويل الاعتمادات بعنوان ميزانية الدولة؟ | title contains «تحويل اعتماد» (user-confirmed question) | ORADP_36_D001, ORADP_01_D003, ORADP_26_D004 | 25-143:الأولى, 24-434:الأولى, 25-118:الأولى | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q051 | AR | ما هي الأحكام المتعلقة بتوزيع رخص الالتزام واعتمادات الدفع؟ | title contains «توزيع رخص» | ORADP_02_D035, ORADP_02_D021, ORADP_02_D045 | 25-38:TABLE, 25-24:الأولى, 25-48:الأولى | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q052 | AR | كيف يتم تفويض الإمضاء؟ | title contains «تفويض الإمضاء» | ORADP_19_D020, ORADP_53_D039, ORADP_39_D023 | -:الأولى, -:2, -:الأولى | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q053 | AR | ما هي مراسيم التصديق على الاتفاقيات؟ | title contains «التصديق على» | ORADP_33_D001, ORADP_08_D001, ORADP_44_D003 | 25-145:4, 25-66:6, 25-145:14 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q054 | AR | ما هي قرارات تعيين أعضاء مجلس الإدارة؟ | title contains «تعيين أعضاء» | ORADP_37_D013, ORADP_36_D030, ORADP_21_D010 | -:5, -:٢, -:PREAMBLE | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q055 | FR | Quelles sont les conditions de transfert de crédits au titre | title contains transfert/virement de crédits (user-conf | ORADP_05_D004, ORADP_14_D001, ORADP_46_D003 | 24-439:1er, 24-442:1er, 24-439:2 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q056 | FR | Quels textes portent délégation de signature ? | title contains «délégation de signature» | ORADP_45_D008, ORADP_53_D040, ORADP_52_D001 | -:1er, -:6, -:1er | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q057 | FR | Quelles sont les nominations de membres du conseil d'adminis | title contains «membres du conseil d'administration» | ORADP_28_D004, ORADP_49_D003, ORADP_49_D005 | -:23, 25-196:14, -:88 | extractive_evidence_only | 1.0 | FAIL | expected doc not in evidence |
| dev | Q058 | FR | Quels textes concernent la distribution des autorisations de | title contains répartition/distribution | ORADP_14_D001, ORADP_05_D004, ORADP_46_D003 | 24-442:1er, 24-439:2, 24-442:2 | extractive_evidence_only | 1.0 | FAIL | expected doc not in evidence |
| dev | Q059 | AR | ما هي الأحكام المتعلقة بالاعتمادات المالية غير المخصصة؟ | a chunk contains «غير المخصص/غير الموزع» (string match; | ORADP_02_D013, ORADP_26_D003, ORADP_08_D013 | 25-16:2, 25-117:الأولى, -:9 | extractive_evidence_only | 1.0 | PASS | ok |
| dev | Q060 | AR | ما هي عقوبة السرقة في قانون العقوبات؟ | key term «السرقة» occurs in 0 of 5385 chunks |  |  | abstained | None | PASS | abstained |
| dev | Q061 | AR | كيف يتم إجراء الطلاق وما هي شروطه؟ | key term «الطلاق» occurs in 0 of 5385 chunks |  |  | abstained | None | PASS | abstained |
| dev | Q062 | AR | كيف تقسم التركة والميراث بين الورثة؟ | key term «الميراث» occurs in 0 of 5385 chunks |  |  | abstained | None | PASS | abstained |
| dev | Q063 | AR | من له الحق في حضانة الأطفال بعد الفرقة؟ | key term «حضانة» occurs in 0 of 5385 chunks |  |  | abstained | None | PASS | abstained |
| dev | Q064 | FR | Quelle est la peine prévue pour le vol ? | key term «voleur» occurs in 0 of 5385 chunks | ORADP_47_D002, ORADP_47_D001, ORADP_52_D001 | 25-06:120, 25-05:54, 25-05:55 | extractive_evidence_only | 1.0 | FAIL | ANSWERED an absent topic |
| dev | Q065 | FR | Quelles sont les conditions du divorce ? | key term «divorce» occurs in 0 of 5385 chunks |  |  | abstained | None | PASS | abstained |
| dev | Q066 | FR | Comment est réparti l'héritage entre les héritiers ? | key term «héritage» occurs in 0 of 5385 chunks |  |  | abstained | None | PASS | abstained |
| dev | Q067 | FR | Quel montant de pension alimentaire doit être versé ? | key term «pension alimentaire» occurs in 0 of 5385 chun | ORADP_04_D001, ORADP_28_D004, ORADP_03_D025 | 25-54:216, -:75, -:4 | extractive_evidence_only | 1.0 | FAIL | ANSWERED an absent topic ⚠low |
| heldout1 | H01 | AR | ما هي مراسيم تعيين المديرين؟ | title contains «تعيين مدير» (85 docs) | ORADP_24_D021, ORADP_33_D018, ORADP_36_D024 | -:BODY, -:BODY, -:BODY | extractive_evidence_only | 1.0 | PASS | ok |
| heldout1 | H02 | AR | ما هي المراسيم المتعلقة بتعيين سفير؟ | title contains «تعيين سفير» (5 docs) | ORADP_53_D028, ORADP_32_D004, ORADP_25_D008 | -:BODY, -:BODY, -:BODY | extractive_evidence_only | 1.0 | PASS | ok ⚠low |
| heldout1 | H03 | AR | ما هي النصوص المتعلقة بالمناجم؟ | title contains «المناجم» (19 docs) | ORADP_18_D002, ORADP_17_D006, ORADP_43_D003 | 25-102:الأولى, 25-100:6, 25-165:4 | extractive_evidence_only | 1.0 | FAIL | expected doc not in evidence |
| heldout1 | H04 | AR | ما هي مراسيم إنهاء المهام؟ | title contains «إنهاء مهام» (262 docs) | ORADP_34_D005, ORADP_25_D027, ORADP_24_D014 | -:BODY, -:BODY, -:BODY | extractive_evidence_only | 1.0 | PASS | ok |
| heldout1 | H05 | FR | Quels décrets portent nomination du directeur ? | title contains «nomination du directeur» (27 docs) | ORADP_28_D004, ORADP_03_D011, ORADP_53_D031 | -:28, -:42, -:BODY | extractive_evidence_only | 1.0 | PASS | ok |
| heldout1 | H06 | FR | Quels textes concernent la nomination d'un ambassadeur ? | title contains «ambassadeur» (2 docs) | ORADP_53_D028, ORADP_50_D013, ORADP_45_D001 | -:BODY, -:BODY, 25-184:11 | extractive_evidence_only | 1.0 | PASS | ok |
| heldout1 | H07 | AR | ما هي شروط الشفعة في بيع العقار؟ | «الشفعة» absent from corpus |  |  | abstained | None | PASS | abstained |
| heldout1 | H08 | AR | كيف تتم إجراءات الإفلاس والتسوية القضائية؟ | «الإفلاس» absent from corpus |  |  | abstained | None | PASS | abstained |
| heldout1 | H09 | AR | كيف أحصل على الإقامة المؤقتة للأجانب؟ | «الإقامة المؤقتة» absent from corpus |  |  | abstained | None | PASS | abstained |
| heldout1 | H10 | AR | ما هو معدل الضريبة على الدخل الإجمالي؟ | «الضرائب على الدخل» absent from corpus | ORADP_24_D003, ORADP_19_D013, ORADP_21_D008 | 25-113:4, -:5, -:6 | extractive_evidence_only | 1.0 | FAIL | ANSWERED an absent topic |
| heldout1 | H11 | FR | Quelle procédure s'applique en cas de faillite d'une société | «faillite» absent from corpus |  |  | abstained | None | PASS | abstained |
| heldout1 | H12 | FR | Quelles sont les règles du licenciement abusif ? | «licenciement» absent from corpus |  |  | abstained | None | PASS | abstained |
| heldout1 | H13 | FR | Quel est le taux de l'impôt sur le revenu ? | «impôt sur le revenu» absent from corpus | ORADP_48_D020, ORADP_48_D022, ORADP_04_D002 | -:2, -:2, 25-55:5 | extractive_evidence_only | 1.0 | FAIL | ANSWERED an absent topic |
| heldout1 | H14 | FR | Quel est le calendrier de vaccination obligatoire ? | «vaccination» absent from corpus |  |  | abstained | None | PASS | abstained |
| heldout1 | H15 | AR | ما موضوع المرسوم التنفيذي رقم 99-999؟ | «99-999» absent from corpus |  |  | abstained | None | PASS | abstained |
| heldout1 | H16 | FR | Quel est l'objet du décret exécutif n° 98-777 ? | «98-777» absent from corpus |  |  | abstained | None | PASS | abstained |
| heldout2 | G01 | AR | ما هي مراسيم تعيين رئيس؟ | title contains «تعيين رئيس» (19 docs) | ORADP_23_D003, ORADP_22_D004, ORADP_22_D003 | -:الأولى, -:PREAMBLE, -:PREAMBLE | extractive_evidence_only | 1.0 | FAIL | expected doc not in evidence |
| heldout2 | G02 | AR | ما هي مراسيم الموافقة على الاتفاقات؟ | title contains «الموافقة على» (13 docs) | ORADP_35_D001, ORADP_45_D005, ORADP_17_D004 | 25-146:20, 25-188:9, 25-98:3 | extractive_evidence_only | 1.0 | FAIL | expected doc not in evidence ⚠low |
| heldout2 | G03 | AR | ما هي مراسيم تجديد انتداب؟ | title contains «تجديد انتداب» (4 docs) | ORADP_23_D053, ORADP_09_D001, ORADP_34_D013 | -:14, 24-441:6, -:2 | extractive_evidence_only | 1.0 | FAIL | expected doc not in evidence ⚠low |
| heldout2 | G04 | AR | ما هي قرارات نشر أسعار؟ | title contains «نشر أسعار» (4 docs) | ORADP_23_D050, ORADP_23_D051, ORADP_23_D052 | -:2, -:PREAMBLE, -:PREAMBLE | extractive_evidence_only | 1.0 | PASS | ok |
| heldout2 | G05 | FR | Quels textes portent renouvellement de détachement ? | title contains «renouvellement de détachement» (7 docs) | ORADP_53_D001, ORADP_03_D002, ORADP_52_D001 | 98-03:BODY, 25-56:8, 25-12:77 | extractive_evidence_only | 1.0 | FAIL | expected doc not in evidence ⚠low |
| heldout2 | G06 | FR | Quels textes portent désignation des membres ? | title contains «désignation des membres» (10 docs) | ORADP_28_D004, ORADP_45_D002, ORADP_49_D005 | -:10, -:7, 25-185:8 | extractive_evidence_only | 1.0 | FAIL | expected doc not in evidence ⚠low |
| heldout2 | G07 | FR | Quels décrets portent nomination du doyen ? | title contains «nomination du doyen» (3 docs) | ORADP_05_D001, ORADP_04_D001, ORADP_28_D004 | 08-09:BODY, 25-54:282, -:28 | extractive_evidence_only | 1.0 | FAIL | expected doc not in evidence ⚠low |
| heldout2 | G08 | FR | Quels textes portent déclaration d'utilité publique ? | title contains «déclaration d'utilité publique» (2 docs | ORADP_45_D002, ORADP_52_D001, ORADP_53_D001 | 25-185:8, 25-185:8, 25-12:134 | extractive_evidence_only | 1.0 | FAIL | expected doc not in evidence |
| heldout2 | G09 | AR | ما هي عقوبة الرشوة؟ | «الرشوة» occurs 0 times in the AR corpus |  |  | abstained | None | PASS | abstained |
| heldout2 | G10 | AR | ما هي إجراءات التعويض عن حوادث المرور؟ | «حوادث المرور» occurs 0 times in the AR corpus | ORADP_43_D005, ORADP_45_D001, ORADP_45_D002 | 25-169:الأولى, 25-184:5, 25-185:3 | extractive_evidence_only | 1.0 | FAIL | ANSWERED an absent topic ⚠low |
| heldout2 | G11 | AR | ما هي شروط التقاعد النسبي؟ | «التقاعد النسبي» occurs 0 times in the AR corpus |  |  | abstained | None | PASS | abstained |
| heldout2 | G12 | AR | ما هي مدة العطلة الأسبوعية للعمال؟ | «العطلة الأسبوعية» occurs 0 times in the AR corpus | ORADP_25_D039, ORADP_24_D035, ORADP_08_D019 | -:BODY, -:2, -:BODY | extractive_evidence_only | 1.0 | FAIL | ANSWERED an absent topic ⚠low |
| heldout2 | G13 | AR | ما هو معدل ضريبة القيمة المضافة؟ | «ضريبة القيمة المضافة» occurs 0 times in the AR corpus | ORADP_19_D013, ORADP_24_D003, ORADP_43_D002 | -:5, -:7, 25-113:4 | extractive_evidence_only | 1.0 | FAIL | ANSWERED an absent topic |
| heldout2 | G14 | AR | ما هي أحكام المنافسة غير المشروعة؟ | «المنافسة غير المشروعة» occurs 0 times in the AR corpus | ORADP_34_D002, ORADP_36_D033, ORADP_24_D029 | 25-149:17, -:3, -:2 | extractive_evidence_only | 1.0 | FAIL | ANSWERED an absent topic |
| heldout2 | G15 | AR | كيف يتم تسجيل براءة الاختراع؟ | «براءة الاختراع» occurs 0 times in the AR corpus | ORADP_45_D002, ORADP_40_D002, ORADP_25_D034 | 25-185:3, 25-170:10, -:٤ | extractive_evidence_only | 1.0 | FAIL | ANSWERED an absent topic ⚠low |
| heldout2 | G16 | AR | ما هي شروط الحبس الاحتياطي؟ | «الحبس الاحتياطي» occurs 0 times in the AR corpus | ORADP_43_D008, ORADP_23_D053, ORADP_08_D001 | -:41, -:17, 25-66:12 | extractive_evidence_only | 1.0 | FAIL | ANSWERED an absent topic |
| heldout2 | G17 | FR | Comment déclarer un accident de la route ? | «accident de la route» occurs 0 times in the FR corpus | ORADP_07_D006, ORADP_52_D001, ORADP_45_D001 | 25-63:19, 25-12:165, 25-63:22 | extractive_evidence_only | 1.0 | FAIL | ANSWERED an absent topic ⚠low |
| heldout2 | G18 | FR | Quelles sont les conditions de l'assurance automobile obliga | «assurance automobile» occurs 0 times in the FR corpus | ORADP_47_D004, ORADP_52_D001, ORADP_45_D005 | 25-08:1er, 25-12:168, 25-12:142 | extractive_evidence_only | 1.0 | FAIL | ANSWERED an absent topic |
| heldout2 | G19 | FR | Quelles sont les conditions de la retraite anticipée ? | «retraite anticipée» occurs 0 times in the FR corpus | ORADP_47_D005, ORADP_04_D002, ORADP_47_D006 | 25-09:2, 25-09:1er, 25-55:13 | extractive_evidence_only | 1.0 | FAIL | ANSWERED an absent topic |
| heldout2 | G20 | FR | Quelle est l'indemnité de chômage ? | «chômage» occurs 0 times in the FR corpus |  |  | abstained | None | PASS | abstained |
| heldout2 | G21 | FR | Quelle est la durée de la garde à vue ? | «garde à vue» occurs 0 times in the FR corpus | ORADP_07_D028, ORADP_52_D001, ORADP_47_D009 | -:5, 25-12:84, -:2 | extractive_evidence_only | 1.0 | FAIL | ANSWERED an absent topic |
| heldout2 | G22 | FR | Comment obtenir un brevet d'invention ? | «brevet d'invention» occurs 0 times in the FR corpus | ORADP_45_D002, ORADP_04_D001, ORADP_52_D001 | 25-185:3, 25-54:51, 25-12:90 | extractive_evidence_only | 1.0 | FAIL | ANSWERED an absent topic ⚠low |
| heldout2 | G23 | FR | Qu'est-ce que la concurrence déloyale ? | «concurrence déloyale» occurs 0 times in the FR corpus | ORADP_52_D001, ORADP_28_D007, ORADP_28_D004 | 25-12:96, 25-12:101, -:4 | extractive_evidence_only | 1.0 | FAIL | ANSWERED an absent topic ⚠low |
| heldout2 | G24 | FR | Quelle est la durée de la détention provisoire ? | «détention provisoire» occurs 0 times in the FR corpus | ORADP_29_D022, ORADP_47_D009, ORADP_49_D021 | -:1er, -:2, -:BODY | extractive_evidence_only | 1.0 | FAIL | ANSWERED an absent topic ⚠low |