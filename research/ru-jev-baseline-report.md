# RU-JEV baseline: neutral-FPR и CEDR emotion-only diagnostic

Дата: 2026-11-26. Статус: **DONE, zero-shot baseline слабый; дообучение decision head оправдано только на новых aspect-conditioned данных.**

## Scope и ограничения

- Официальный `besktech/ru-jev` v1.3, released head, CPU float32, temperature `1.864`, `max_len=256`.
- Model revision `526577b4d3643b6c4796f753d76b8a197d7868b7`; code `6dc3c2d2d5597b7de8e60d78ee6c4d063385fcce`.
- Официальный localhost `/v1/systemone`, не stock zero-shot pipeline.
- Predictions получены для **24 neutral-FPR mentions** и **70 CEDR auxiliary documents**; все responses HTTP 200.
- Held-out 50 документов не использовался для настройки. CEDR — только emotion-only diagnostic, не ABSA target и не полный 7-class benchmark (`disgust=0`).
- Raw texts/labels остаются в external cache; отчёт содержит только aggregate evidence.

## 1. Neutral-FPR ABSA slice

Gold: все 24 mentions имеют `neutral`.

| Метрика | Значение |
|---|---:|
| Neutral accuracy/recall | 4/24 = **0.166667** |
| Neutral false-positive rate | 20/24 = **0.833333** |
| Pred `sadness` | 20/24 |
| Pred `neutral` | 4/24 |
| Macro-F1 (single class) | 0.285714 |
| ECE, 10 bins | 0.222137 |
| Latency p50 / p95 | 1115.239 / 1202.479 ms |

**Интерпретация:** zero-shot RU-JEV в текущем prompt/domain contract склонен приписывать `sadness` даже нейтральным aspect mentions. Для сравнения P2 на этом dev slice давал neutral recall 18/24 и FPR 6/24 = 0.25. Поэтому zero-shot RU-JEV хуже P2 на author-emotion neutral discrimination.

## 2. CEDR emotion-only auxiliary

Поддержка: `joy=10`, `sadness=10`, `fear=10`, `anger=10`, `surprise=10`, `neutral=20`. Всего 70 документов.

| Метрика | Значение |
|---|---:|
| Accuracy | 23/70 = **0.328571** |
| Macro-F1 по 6 классам | **0.165476** |
| ECE, 10 bins | 0.173720 |
| Neutral FPR | 1/20 = **0.050000** |
| Latency p50 / p95 | 491.458 / 615.745 ms |

Predicted distribution: `neutral=60`, `fear=6`, `sadness=4`; остальные классы не выбраны.

| Class | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| joy | 0 | 0 | 10 | NOT_AVAILABLE | 0.000 | 0.000 |
| sadness | 1 | 3 | 9 | 0.250 | 0.100 | 0.142857 |
| fear | 3 | 3 | 7 | 0.500 | 0.300 | 0.375 |
| anger | 0 | 0 | 10 | NOT_AVAILABLE | 0.000 | 0.000 |
| surprise | 0 | 0 | 10 | NOT_AVAILABLE | 0.000 | 0.000 |
| neutral | 19 | 41 | 1 | 0.316667 | 0.950 | 0.475 |

**Интерпретация:** модель преимущественно схлопывается в `neutral` на document-level emotion diagnostic. CEDR не используется как ABSA target и не доказывает ABSA-качество.

## 3. Решение stop/go

**Zero-shot RU-JEV в текущем виде НЕ является улучшением текущего P2.** Простая замена модели не приносит желаемого результата.

Допустимый следующий шаг: **доменное дообучение только decision head/LoRA на новых aspect-conditioned данных**. Нельзя обучать на текущем held-out. Сначала подготовить новый corpus, затем baseline vs head/LoRA на независимом dev; если head не даёт устойчивого прироста над P2 — остановить RU-JEV и перейти к Nimble LoRA только после memory benchmark.

## 4. Evidence

External predictions:

| Artifact | Records | SHA-256 |
|---|---:|---|
| `predictions-neutral-fpr.jsonl` | 24 | `3155740887d1ae4f4e17352c2b03d23c37987325251720b5198b357a0080d418` |
| `predictions-cedr-auxiliary.jsonl` | 70 | `f62b4f285336497c3634342a4c2a12065e6f56c170d50705fa6a10981a6241ef` |

Root: `C:\Users\nikki\AppData\Local\absea-emotion\cache\ru-jev-eval`.

Captain independently recomputed accuracy, per-class P/R/F1, macro-F1, neutral FPR, ECE and p50/p95 from these prediction files. Official server был остановлен после завершения eval; активного listener на момент отчёта нет.
