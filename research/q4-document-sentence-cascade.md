# Q4 document→sentence fixed cascade (task-147)

Дата: 2026-11-29.

## STATUS

**DONE — offline cascade отклонена.** Новый inference, training, reserve, threshold search и production changes отсутствуют. Dev-v2 — development evidence, legacy — regression only.

## RULE

По умолчанию Q4 document. Только если одновременно:

- document emotion = `neutral`;
- document confidence `< 0.60`;
- sentence emotion != `neutral`;
- sentence confidence `>= 0.60`,

использовались sentence emotion/confidence. Пороги не перебирались.

Сработало 2 fallback на dev-v2 (1 anger, 1 fear) и 1 на legacy (joy).

## RESULTS

| Dataset / metric | Q4 document | Cascade | Delta |
|---|---:|---:|---:|
| Dev accuracy | 0.644860 | 0.635514 | −0.009346 |
| Dev supported macro-F1 | **0.561031** | 0.549880 | −0.011150 |
| Dev ECE | **0.166034** | 0.179115 | +0.013081 |
| Legacy accuracy | **0.772277** | 0.762376 | −0.009901 |
| Legacy supported macro-F1 | **0.525520** | 0.513712 | −0.011808 |
| Legacy ECE | **0.070217** | 0.071341 | +0.001124 |

Aspect metrics не изменились. Dev disgust support=`0`; legacy supported только joy/anger/neutral.

## VERDICT

**Отклонить.** Cascade ухудшила macro-F1 и accuracy на обоих наборах. Не использовать как замену Q4 document. Нет independent/all-seven/final claim.

## OUTPUTS

External: `C:\Users\nikki\AppData\Local\absea-emotion\cache\q4-document-sentence-cascade-r10`.

- Dev predictions SHA-256 `4b6b8ddae2340c86d2d95ce7c4d7861659c47b9dbcc1a59263fb72c5c6f8ce30`.
- Legacy predictions SHA-256 `d6d87509198e698d8ed5a30181da795a4bc76c32bdee011942c2f2b5cad96668`.
- Оба `absa-emotion benchmark` завершились exit `0`; 80/80 и 50/50 matched documents.
