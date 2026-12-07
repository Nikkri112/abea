# P2 context ensemble (task-144)

Дата: 2026-11-29.

## STATUS

**DONE — offline aggregation существующих predictions; ensemble отклонён.** Новый inference, training, reserve и production changes отсутствуют. Это результаты только на dev-v2, не independent/final claim.

## INPUTS / RULES

Использованы 80 документов, 1 065 aspect keys и 108 mentioned aspects из трёх согласованных prediction-наборов:

- Q4 sentence baseline: `cache/seven-class-dev-p2-baseline/predictions.jsonl`, SHA-256 `e090412c2b1e3f6b79bf660558066c3cd0fc88d8d68fdb2ad575ec0d41133663`.
- Q4 document: `cache/seven-class-dev-ablation-r10/q4-document/predictions.jsonl`, SHA-256 `3974c6723e22caba120e900d38502abd2832a204588346aec7e404c7643812ce`.
- Q8 sentence: `cache/seven-class-dev-ablation-r10/q8-sentence/predictions.jsonl`, SHA-256 `cac13d864afd41312a072c2f55d957f9bd6dc094832ad3410791ebbab8716d93`.

Gold: `cache/seven-class-blind-dev-gold/gold.jsonl`, SHA-256 `578cc18a6c27398517eccaffd3a07adc6093e9639a0f2b1ad890e06ac7b31caf`.

Правила были зафиксированы до вычисления:

1. `majority`: эмоция с ≥2 голосами; при трёх разных — Q4 document. Confidence = среднее confidence сторонников выбранной метки; fallback = Q4 document confidence.
2. `confidence_weighted`: сумма confidence по каждой метке; при равенстве — Q4 document. Confidence = среднее confidence сторонников выбранной метки.

Веса и пороги не подбирались. Во всех 108 строках хотя бы две модели согласились, поэтому all-distinct fallback не потребовался. Оба правила изменили 4 метки относительно Q4 document и дали одинаковые эмоциональные метки.

## RESULTS

| Metric | Q4 sentence | **Q4 document** | Majority | Confidence-weighted |
|---|---:|---:|---:|---:|
| Emotion accuracy | 0.616822 | **0.644860** | 0.626168 | 0.626168 |
| Supported macro-F1 (6 classes) | 0.535488 | **0.561031** | 0.528045 | 0.528045 |
| ECE | 0.195027 | **0.166034** | 0.192660 | 0.192660 |
| Neutral false-emotion | 12/53 = 0.226415 | **9/53 = 0.169811** | 10/53 = 0.188679 | 10/53 = 0.188679 |
| Aspect exact/overlap F1 | 0.995434 | 0.995434 | 0.995434 | 0.995434 |

Per-class F1 ансамблей: joy `0.625`, sadness `0.444444`, fear `0.545455`, anger `0.510638`, surprise `0.307692`, neutral `0.735043`; disgust gold support=`0`, predicted=`1`.

## VERDICT

**Отклонить ensemble.** Оба варианта хуже Q4 document по macro-F1 (`−0.032985`), accuracy и ECE. Q8 sentence не улучшает сильный Q4 document сигнал. Оставить Q4 document как лучший измеренный dev candidate; никаких independent/all-seven claims. `disgust=0` в gold.

## OUTPUTS / VERIFICATION

External: `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-dev-ensemble-r10`.

- `majority-predictions.jsonl` SHA-256 `6968b59caf62e2df8bdaac0f3140873c609b0e88299964f801baede83eb4bda2`.
- `confidence_weighted-predictions.jsonl` SHA-256 `d8227b526dae0e0a77cd2906a7ee2766206eebb321483191a6b0f0ac7761410c`.
- Оба `absa-emotion benchmark` завершились exit `0`; reports содержат 80/80 matched documents.

## LIMITATIONS

Одна dev-v2 выборка, single-annotator human gold, без CI и repeated-run variability. Latency унаследована от Q4 document container и не является стоимостью реального трёхmodel inference. Production не изменялся; reserve/old held-out не использовались.
