# Retrieval evaluation v1 (SILVER set, automatic; not human-judged)

Index `retrieval_v2` built from chunk md5 `f5bdba14ce47ddf413ca01282551a2c1`; 67 questions.


## mode = bm25

| category | n | Hit@1 | Hit@3 | Hit@5 | P@5 | R@5 | MRR | chunkHit@3 | lang ok | citation valid | median s |
|---|---|---|---|---|---|---|---|---|---|---|---|
| article_lookup|AR | 9 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1 | 1.0 | 0.004 |
| article_lookup|FR | 10 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1 | 1.0 | 0.005 |
| document_number_lookup|AR | 15 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | - | 1 | 1.0 | 0.004 |
| document_number_lookup|FR | 15 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | - | 1 | 1.0 | 0.006 |
| negative_absent_topic|AR | 4 | - | - | - | - | - | - | - | 1 | 0.75 | 0.009 |
| negative_absent_topic|FR | 4 | - | - | - | - | - | - | - | 1 | 1.0 | 0.007 |
| topical_text_phrase|AR | 1 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | - | 1 | 1.0 | 0.009 |
| topical_title_phrase|AR | 5 | 0.8 | 1.0 | 1.0 | 0.8 | 0.8 | 0.867 | - | 1 | 1.0 | 0.009 |
| topical_title_phrase|FR | 4 | 0.5 | 0.75 | 0.75 | 0.4 | 0.55 | 0.661 | - | 1 | 1.0 | 0.009 |

## mode = dense

| category | n | Hit@1 | Hit@3 | Hit@5 | P@5 | R@5 | MRR | chunkHit@3 | lang ok | citation valid | median s |
|---|---|---|---|---|---|---|---|---|---|---|---|
| article_lookup|AR | 9 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1 | 1.0 | 0.033 |
| article_lookup|FR | 10 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1 | 1.0 | 0.041 |
| document_number_lookup|AR | 15 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | - | 1 | 1.0 | 0.035 |
| document_number_lookup|FR | 15 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | - | 1 | 1.0 | 0.037 |
| negative_absent_topic|AR | 4 | - | - | - | - | - | - | - | 1 | 1.0 | 0.044 |
| negative_absent_topic|FR | 4 | - | - | - | - | - | - | - | 1 | 1.0 | 0.046 |
| topical_text_phrase|AR | 1 | 0.0 | 1.0 | 1.0 | 0.2 | 0.2 | 0.333 | - | 1 | 1.0 | 0.046 |
| topical_title_phrase|AR | 5 | 0.2 | 0.4 | 0.8 | 0.4 | 0.4 | 0.4 | - | 1 | 1.0 | 0.048 |
| topical_title_phrase|FR | 4 | 0.25 | 0.5 | 0.5 | 0.2 | 0.271 | 0.375 | - | 1 | 1.0 | 0.061 |

## mode = hybrid

| category | n | Hit@1 | Hit@3 | Hit@5 | P@5 | R@5 | MRR | chunkHit@3 | lang ok | citation valid | median s |
|---|---|---|---|---|---|---|---|---|---|---|---|
| article_lookup|AR | 9 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1 | 1.0 | 0.035 |
| article_lookup|FR | 10 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1 | 1.0 | 0.036 |
| document_number_lookup|AR | 15 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | - | 1 | 1.0 | 0.034 |
| document_number_lookup|FR | 15 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | 1.0 | - | 1 | 1.0 | 0.037 |
| negative_absent_topic|AR | 4 | - | - | - | - | - | - | - | 1 | 1.0 | 0.083 |
| negative_absent_topic|FR | 4 | - | - | - | - | - | - | - | 1 | 1.0 | 0.077 |
| topical_text_phrase|AR | 1 | 1.0 | 1.0 | 1.0 | 0.8 | 0.8 | 1.0 | - | 1 | 1.0 | 0.053 |
| topical_title_phrase|AR | 5 | 0.8 | 0.8 | 1.0 | 0.8 | 0.8 | 0.85 | - | 1 | 1.0 | 0.048 |
| topical_title_phrase|FR | 4 | 0.5 | 0.5 | 0.75 | 0.35 | 0.467 | 0.55 | - | 1 | 1.0 | 0.057 |

## Exploratory cross-lingual (dense, n=2)
[
 {
  "question": "ما هي شروط تحويل الاعتمادات بعنوان ميزانية الدولة؟",
  "searched_language": "FR",
  "n_relevant": 4,
  "hit@1": 1.0,
  "precision@1": 1.0,
  "recall@1": 1.0,
  "hit@3": 1.0,
  "precision@3": 0.6666666666666666,
  "recall@3": 0.6666666666666666,
  "hit@5": 1.0,
  "precision@5": 0.6,
  "recall@5": 0.75,
  "mrr": 1.0,
  "top_docs": [
   "francais_2025_JORADP_05_D004",
   "francais_2025_JORADP_14_D001",
   "francais_2025_JORADP_46_D002",
   "francais_2025_JORADP_47_D001",
   "francais_2025_JORADP_46_D003"
  ]
 },
 {
  "question": "Quelles sont les conditions de transfert de crédits au titre du budget de l'Etat ?",
  "searched_language": "AR",
  "n_relevant": 27,
  "hit@1": 1.0,
  "precision@1": 1.0,
  "recall@1": 1.0,
  "hit@3": 1.0,
  "precision@3": 1.0,
  "recall@3": 1.0,
  "hit@5": 1.0,
  "precision@5": 0.8,
  "recall@5": 0.8,
  "mrr": 1.0,
  "top_docs": [
   "arabe_2025_JORADP_35_D002",
   "arabe_2025_JORADP_25_D004",
   "arabe_2025_JORADP_01_D003",
   "arabe_2025_JORADP_32_D001",
   "arabe_2025_JORADP_02_D013"
  ]
 }
]