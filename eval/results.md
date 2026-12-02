# Retrieval evaluation

## Retrieval quality

21 questions (7 exact, 8 paraphrase, 6 bare), user `gc.sharma`, top 10 candidates.

| Method | hit@3 | MRR | hit@3 exact | hit@3 paraphrase | hit@3 bare |
|---|---|---|---|---|---|
| Dense only | 0.81 | 0.73 | 1.00 | 0.88 | 0.50 |
| BM25 only | 0.90 | 0.81 | 1.00 | 0.75 | 1.00 |
| Hybrid | 0.86 | 0.81 | 1.00 | 0.62 | 1.00 |
| Hybrid + rerank (ms-marco-MiniLM-L-6-v2) | 0.95 | 0.88 | 1.00 | 0.88 | 1.00 |
| Hybrid + rerank (bge-reranker-base, not used) | 0.95 | 0.94 | 1.00 | 0.88 | 1.00 |

Rank of the first right document (- = not in the top 10):

| Question | Kind | Dense only | BM25 only | Hybrid | Hybrid + rerank (ms-marco-MiniLM-L-6-v2) | Hybrid + rerank (bge-reranker-base, not used) |
|---|---|---|---|---|---|---|
| Q01 What does Clause 12.1 of the vendor MSA say? | exact | 2 | 1 | 1 | 1 | 1 |
| Q02 When is trademark TM-4851122 due for renewal? | exact | 1 | 1 | 1 | 1 | 1 |
| Q03 Is Section 12A mediation required before a commercial suit? | exact | 1 | 1 | 1 | 1 | 1 |
| Q04 What is patent IN 512345? | exact | 1 | 1 | 1 | 1 | 1 |
| Q05 What is complaint HL-2026-0447 about? | exact | 1 | 1 | 1 | 1 | 1 |
| Q06 Under the approval authority matrix, who signs a contract worth 3 crore? | exact | 1 | 1 | 1 | 1 | 1 |
| Q07 What is the pre-clearance threshold in the insider trading code? | exact | 1 | 1 | 1 | 1 | 1 |
| Q08 How quickly must a vendor tell us about a data leak? | paraphrase | 1 | 1 | 1 | 1 | 1 |
| Q09 Who must approve a settlement of 1 crore rupees? | paraphrase | 1 | 2 | 1 | 2 | 1 |
| Q10 How do I report wrongdoing without giving my name? | paraphrase | 1 | 3 | 2 | 1 | 1 |
| Q11 Do I need permission before buying a lot of company shares? | paraphrase | 2 | 6 | 4 | 3 | 2 |
| Q12 How long do we have to keep signed contracts? | paraphrase | 2 | 5 | 5 | 2 | 1 |
| Q13 Can I accept a present from a supplier? | paraphrase | 1 | 3 | 1 | 1 | 1 |
| Q14 What must we do with emails once someone threatens to sue us? | paraphrase | 9 | 2 | 4 | 7 | 4 |
| Q15 How long does the duty of confidentiality last in our NDAs? | paraphrase | 1 | 1 | 1 | 1 | 1 |
| B1 TM-4851123 | bare | 2 | 1 | 1 | 1 | 1 |
| B2 IN 538874 | bare | 1 | 1 | 1 | 1 | 1 |
| B3 HL-2026-0447 | bare | - | 1 | 2 | 1 | 1 |
| B4 VLH-LIT-003 | bare | - | 1 | 3 | 1 | 1 |
| B5 Clause 12.2 | bare | 1 | 1 | 1 | 1 | 1 |
| B6 Section 64 Patents Act | bare | 4 | 1 | 1 | 1 | 1 |

## Why there is no relevance threshold

Lowest best score of a question whose answer exists: -10.77 (Q14).
Highest best score of a matter-wall question: -4.99 (W3 comp.bose).
When the first number is lower than the second, no fixed threshold can tell the two cases apart.
