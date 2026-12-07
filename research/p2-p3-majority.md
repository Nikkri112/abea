# P2 document + P3 document + P2 sentence majority

Дата: 2026-11-29.

## STATUS

**DONE — offline majority evaluation.** Новый inference, training, reserve и production changes отсутствуют. Dev-v2 — development evidence, legacy — regression only. Это не final/all-seven acceptance.

## RULE

Три существующих prediction-набора на каждый dataset: Q4 P2 document, Q4 P3 document, Q4 P2 sentence. Если минимум два согласны — их label; если все три разные — P2 document. Confidence = среднее confidence сторонников выбранной метки; fallback = P2 document confidence. Веса/пороги не подбирались.

На dev 107/108 mentioned aspects решены большинством, один all-distinct fallback; на legacy все 101 решены большинством.

## RESULTS

| Dataset / metric | P2 sentence | P2 document | P3 document | **Majority** |
|---|---:|---:|---:|---:|
| Dev accuracy | 0.616822 | 0.644860 | **0.672897** | 0.644860 |
| Dev supported macro-F1 | 0.535488 | 0.561031 | **0.589337** | **0.578024** |
| Dev ECE | 0.195027 | 0.166034 | 0.161126 | **0.150516** |
| Legacy accuracy | 0.722772 | **0.772277** | **0.772277** | **0.772277** |
| Legacy supported macro-F1 | 0.512858 | **0.525520** | 0.508481 | **0.525520** |
| Legacy ECE | 0.137150 | 0.070217 | 0.098522 | **0.055175** |

Dev per-class F1 majority: joy `0.666667`, sadness `0.545455`, fear `0.666667`, anger `0.533333`, surprise `0.333333`, neutral `0.722689`; disgust gold support=`0`.

Legacy majority имеет те же эмоциональные метки и macro-F1, что P2 document, но лучше ECE. Legacy supported только joy/anger/neutral.

## INTERPRETATION

- Majority превосходит исходный P2 sentence по macro-F1 на обоих наборах.
- P3 single имеет лучший dev macro-F1, но проигрывает P2 document на legacy и заметно снижает anger F1.
- Majority уступает P3 на dev, но сохраняет более устойчивый P2 document результат на legacy и улучшает ECE.
- Реальная стоимость — **три классификации на аспект**, поэтому сохранённые latency контейнеров не являются стоимостью полного online ensemble.

## VERDICT

Majority — лучший компромисс по совокупности dev/regression среди проверенных offline combinations, но не promoted в production без новой independent validation. Простой Q4 P2 document остаётся более дешёвой альтернативой. Никаких all-seven/final claims.

## OUTPUTS

External: `C:\Users\nikki\AppData\Local\absea-emotion\cache\p2-p3-majority-r10`.

- Dev predictions SHA-256 `7fb149c13a86a079cbbb53ae27f9787fec6b7c906661df281dd9b8a561a8244f`.
- Legacy predictions SHA-256 `b4f13b4cca8707983036e62e2aae92313f96597976b2c5f3a1e07914111a0240`.
- Оба `absa-emotion benchmark` завершились exit `0`; 80/80 и 50/50 matched documents.
