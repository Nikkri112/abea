# RU-JEV decision-head fit and locked regression

**Status:** `COMPLETED_MIXED_RESULT_NOT_ACCEPTED`  
**Candidate:** `ru-jev-head-v4-calibrated`  
**Decision:** P2 остаётся production baseline; candidate v4 не принимается как замена из-за macro-F1.

## 1. Данные и split

- 350 synthetic accepted records: 50/class, independent blind validation **350/350** emotion and aspect-span agreement.
- 280 synthetic fit-train records (40/class), 70 synthetic fit-dev (10/class).
- Дополнительно выбраны **20 real hard-neutral examples** из нового 100-doc conservative consensus. Held-out 50 и текущий dev 20 не использовались для fitting.
- Candidate selection по `real={0,20,40,60,100}` выполнен на одних precomputed embeddings с gate `macro-F1=max subject to neutral FPR≤0.25`.

## 2. Input contract bug, найденный проверкой

Первая реализация trainer использовала неправильную строку `Контекст: … Категория: …` вместо официального contract:

```text
instructions + JSON(state) → tokenizer(context, option)
```

Это дало direct accuracy `0.5857` против server `0.1571` на fit-dev. После исправления trainer и server совпали на всех 70 dev predictions. Candidate v1 не использовался для production claims.

## 3. Sweep results

| Real hard-neutral | Synthetic accuracy | Synthetic macro-F1 | Real neutral FPR |
|---:|---:|---:|---:|
| 0 | 0.442857 | 0.415143 | 0.708333 |
| **20** | **0.400000** | **0.376054** | **0.125000** |
| 40 | 0.371429 | 0.357424 | 0.000000 |
| 60 | 0.357143 | 0.357806 | 0.000000 |
| 100 | 0.300000 | 0.303014 | 0.000000 |

Выбран `real=20` как лучший macro-F1 среди вариантов с FPR≤0.25. `real=100` даёт neutral FPR=0, но вызывает neutral collapse, поэтому не выбран.

## 4. Calibration

Temperature подобрана только на 24 neutral-FPR dev records, не на held-out:

- `T=0.14977474510669708`;
- NLL `1.480408 → 0.327855`;
- accuracy не изменилась (`0.875`);
- FPR остался `0.125`;
- neutral ECE `0.150310`;
- coverage `0.916667`.

## 5. Единственная locked regression

50 documents, 101 emotion-bearing aspects, 103 mentions. `analyze` и `benchmark` завершились с exit `0`.

| Метрика | P2 | Candidate v4 | Δ |
|---|---:|---:|---:|
| Emotion accuracy | 0.722772 | **0.821782** | **+0.099010** |
| Macro-F1 | 0.512858 | **0.374440** | **−0.138418** |
| ECE | 0.137150 | **0.067226** | **−0.069924** |
| Coverage | 0.851485 | **0.881188** | +0.029703 |
| Aspect exact F1 | 0.873786 | 0.873786 | 0 |
| Latency p50 | 1280.668 ms | 2412.114 ms | +1131.446 ms |
| Latency p95 | 3613.303 ms | 8279.052 ms | +4665.749 ms |

Per-class locked:

- neutral recall: **82/91 = 0.9011**;
- joy recall: **0/3**;
- anger recall: **1/7 = 0.1429**;
- predicted classes без gold support: `sadness=3`, `surprise=1`, `disgust=4`.

Latency p95 `8.279 s/document` удовлетворяет `≤60 s`, но хуже P2.

## 6. Stop/go decision

**NOT ACCEPTED.** Candidate улучшил accuracy, neutral recall, ECE и coverage, но macro-F1 стал хуже P2 и далёк от целевого `0.70`. Особенно пострадали `joy` и `anger`.

Production P2 не изменён. После locked evaluation никаких новых подстроек по этому набору не выполнялось. Ensemble/gating по результатам locked set не строился — это потребовало бы нового dev protocol.

## 7. Evidence

- Locked report: `C:\Users\nikki\AppData\Local\absea-emotion\cache\benchmark\ru-jev-head-v4-locked\benchmark-report.json`.
- Candidate: `C:\Users\nikki\AppData\Local\absea-emotion\cache\ru-jev-head-candidate-v4`.
- Sweep: `C:\Users\nikki\AppData\Local\absea-emotion\cache\ru-jev-head-sweep-v4\sweep-summary.json`.
- Calibrated neutral summary: `C:\Users\nikki\AppData\Local\absea-emotion\cache\ru-jev-head-candidate-v4\summary-neutral-fpr-calibrated.json`.
- Synthetic 350: `C:\Users\nikki\AppData\Local\absea-emotion\cache\ru-jev-synthetic-train\manifest.json`.
