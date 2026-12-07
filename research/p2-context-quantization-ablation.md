# R10 P2 context / quantization ablation на dev-v2 (task-142)

## STATUS

**DONE.** На frozen dev-v2 последовательно выполнены ровно два production inference run: сначала **Q4 document**, затем **Q8 sentence**. Оба завершились с exit `0`, по 80/80 документов; OOM и inference runtime errors не было, fallback и повторные inference runs не использовались.

Фактический результат против frozen Q4 sentence baseline (`supported macro-F1 = 0.5354882436404176`):

- **Q4 document:** `0.5610305958132045`, delta **`+0.025542352172786886`**; accuracy `69/107 = 0.6448598130841121`.
- **Q8 sentence:** `0.48120532493934026`, delta **`-0.05428291870107732`**; accuracy `63/107 = 0.5887850467289719`.

Таким образом, только Q4 document показал **наблюдаемый прирост на этом dev-v2**. Это не независимо подтверждённое improvement, не all-seven acceptance и не основание обещать обобщение: reserve/locked не использовались, CI/significance не вычислялись, повторных runs не было.

## CHANGES

### Controlled protocol

| Parameter | Frozen Q4 sentence baseline | Q4 document | Q8 sentence |
|---|---|---|---|
| Inference в этом task | Нет; saved predictions | 1 run | 1 run, после Q4 |
| Profile | P2 | P2, unchanged | P2, unchanged |
| Model | `nimble:9b-q4_K_M` | `nimble:9b-q4_K_M` | `nimble:9b` |
| Quantization / digest | Q4_K_M / `d99f22c363ce…` | Q4_K_M / `d99f22c363ce…` | Q8_0 / `6aa3fde96874…` |
| Classification context | sentence | **document** | sentence, CLI default; flag absent |
| Dedup entities / timeout | true / 180 s | true / 180 s | true / 180 s |
| Started–ended, UTC | 2026-11-27 12:57:20–12:59:05 | 2026-11-28 19:02:04–19:04:03 | 2026-11-28 19:05:55–19:08:13 |
| Exit / wall time | 0 / 105583.013 ms | 0 / **119513.177 ms** | 0 / **138307.609 ms** |

Общий sanitized input: 80 документов, SHA-256 `6a8d81f6a08dc78c6ec21ed76e33a434d8feedd47e4a30eb0bb653f707de0285`; его `document_id,text` точно совпадают с frozen candidates. Frozen human gold: 80 schema-valid документов / 107 accepted emotion aspects, SHA-256 `578cc18a6c27398517eccaffd3a07adc6093e9639a0f2b1ad890e06ac7b31caf`.

Prompt/instructions/criteria, model hyperparameters, labels, dedup и production files не менялись. P2 `systemone.py` сохранил baseline SHA-256 `156103d40da81fd2f9ecf366de32417e009b7eafc047d3d65b5af8c44ae815d0`. Test-reserve, old locked, training, calibration и дополнительные variants не запускались.

Repo change ограничен этим отчётом. Все predictions, metadata, logs, benchmark и hashes записаны во внешний [seven-class-dev-ablation-r10](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-dev-ablation-r10>).

## TESTS / RESULTS

### Aggregate metrics

Macro-F1 усредняется только по шести классам с ненулевым gold support. `disgust` имеет support `0`, исключён из average и не подменяется нулём. Neutral false-emotion направление: **gold neutral → predicted non-neutral**.

| Metric | Frozen Q4 sentence | Q4 document | Q8 sentence |
|---|---:|---:|---:|
| Emotion support / correct | 107 / 66 | 107 / **69** | 107 / **63** |
| Accuracy | 0.6168224299 | **0.6448598131** | **0.5887850467** |
| Supported macro-F1 (6 classes) | 0.5354882436 | **0.5610305958** | **0.4812053249** |
| Delta macro-F1 vs baseline | — | **+0.0255423522** | **−0.0542829187** |
| ECE, 10 bins / support | 0.1950274180 / 107 | **0.1660337801** / 107 | **0.2239801750** / 107 |
| Neutral false-emotion | 12/53 = 0.2264150943 | **9/53 = 0.1698113208** | 12/53 = 0.2264150943 |
| Aspect exact F1 | 0.9954337900 | 0.9954337900 | 0.9954337900 |
| Aspect overlap F1 | 0.9954337900 | 0.9954337900 | 0.9954337900 |
| Latency p50, ms / support | 909.022300 / 80 | **890.053950** / 80 | **1176.334150** / 80 |
| Latency p95, ms / support | 3102.021995 / 80 | **5438.403820** / 80 | **4274.753120** / 80 |
| Wall time, ms | 105583.013 | 119513.177 | 138307.609 |

Q4 document улучшил на этом dev macro-F1, accuracy, ECE и neutral false-emotion, но p95 вырос на `2336.381825 ms`; p50 снизился только на `18.968350 ms`. Q8 sentence ухудшил macro-F1, accuracy и ECE; p50/p95 выросли на `267.311850` / `1172.731125 ms`. Latency описывает фактические runs на этой машине, не отдельный controlled timing benchmark; baseline был сохранён ранее.

### Per-class precision / recall / F1

`N/A` означает undefined metric, а не ноль. Полные TP/FP/FN и predicted support находятся в [comparison.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-dev-ablation-r10/comparison.json>).

| Class | Gold support | Frozen Q4 sentence P/R/F1 | Q4 document P/R/F1 | Q8 sentence P/R/F1 |
|---|---:|---:|---:|---:|
| joy | 8 | 0.625000 / 0.625000 / 0.625000 | **0.714286 / 0.625000 / 0.666667** | 0.555556 / 0.625000 / 0.588235 |
| sadness | 7 | 0.750000 / 0.428571 / 0.545455 | **1.000000 / 0.285714 / 0.444444** | 0.666667 / 0.285714 / 0.400000 |
| fear | 7 | 0.600000 / 0.428571 / 0.500000 | **0.800000 / 0.571429 / 0.666667** | 0.666667 / 0.285714 / 0.400000 |
| anger | 25 | 0.571429 / 0.480000 / 0.521739 | 0.571429 / 0.480000 / 0.521739 | 0.523810 / 0.440000 / 0.478261 |
| surprise | 7 | 0.333333 / 0.285714 / 0.307692 | 0.400000 / 0.285714 / 0.333333 | 0.333333 / 0.285714 / 0.307692 |
| disgust | **0** | 0 / N/A / 0 | N/A / N/A / N/A | 0 / N/A / 0 |
| neutral | 53 | 0.661290 / 0.773585 / 0.713043 | **0.656716 / 0.830189 / 0.733333** | 0.661290 / 0.773585 / 0.713043 |

Прирост Q4 document не универсален по классам: sadness F1 снизился `0.545455 → 0.444444`, anger не изменился; joy/fear/surprise/neutral выросли. При support rare classes 7–8 и disgust=0 устойчивые class-level выводы и all-seven claim не делаются.

### Фактические inference и benchmark commands

```powershell
# Q4 document: один run, exit 0, wall 119513.177 ms
.\.venv\Scripts\absa-emotion.exe analyze `
  --input 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-dev-ablation-r10\input.jsonl' `
  --output-jsonl 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-dev-ablation-r10\q4-document\predictions.jsonl' `
  --output-csv 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-dev-ablation-r10\q4-document\mentions.csv' `
  --model 'nimble:9b-q4_K_M' --timeout 180 --dedup-entities `
  --classification-context document

# Q8 sentence: один следующий run, exit 0, wall 138307.609 ms
.\.venv\Scripts\absa-emotion.exe analyze `
  --input 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-dev-ablation-r10\input.jsonl' `
  --output-jsonl 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-dev-ablation-r10\q8-sentence\predictions.jsonl' `
  --output-csv 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-dev-ablation-r10\q8-sentence\mentions.csv' `
  --model 'nimble:9b' --timeout 180 --dedup-entities

# Оба existing benchmark CLI calls завершились с exit 0
.\.venv\Scripts\absa-emotion.exe benchmark `
  --gold 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-dev-gold\gold.jsonl' `
  --predictions 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-dev-ablation-r10\q4-document\predictions.jsonl' `
  --report 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-dev-ablation-r10\q4-document\benchmark-report.json'
.\.venv\Scripts\absa-emotion.exe benchmark `
  --gold 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-dev-gold\gold.jsonl' `
  --predictions 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-dev-ablation-r10\q8-sentence\predictions.jsonl' `
  --report 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-dev-ablation-r10\q8-sentence\benchmark-report.json'
```

### Artifact validation

| Check | Q4 document | Q8 sentence |
|---|---:|---:|
| Input / succeeded / schema-valid documents | 80 / 80 / 80 | 80 / 80 / 80 |
| Unique IDs / ID order equals input | 80 / true | 80 / true |
| Document errors / analyze log bytes | 0 / 0 | 0 / 0 |
| All document×aspect keys | 1065 | 1065 |
| Mentioned keys = candidates = annotation rows | 108 / true | 108 / true |
| JSONL / CSV mention rows; exact key order | 110 / 110 / true | 110 / 110 / true |
| `opinion_span_method=sentence_context` сохранён | true | true |
| Independent `evaluate(...)` equals saved report | true | true |

- Перед runs подтверждены Ollama `0.40.17`, обе pinned model digests/quantization и RTX 4050 6141 MiB. После runs loaded models нет, GPU memory used=`0 MiB`.
- **11/11 protected input/gold/baseline/production hashes** before=after; gold/output schemas и benchmark implementation также unchanged. Детали: [integrity.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-dev-ablation-r10/integrity.json>).
- Neutral false-emotion и confusion добавлены offline через существующий accepted enrichment helper; enriched reports не заменяют исходные benchmark reports.
- Полный offline suite: **NOT RUN**, потому что production/test code не менялся; по task protocol выполнены benchmark recalculation, schema и hash validation. Дополнительный real smoke не запускался.
- До inference первая preflight audit-команда завершилась `KeyError: language`: candidates содержат `document_id,text,aspect_candidates`, а `language` есть только в sanitized input. Это была ошибка audit projection, не OOM/inference; после сообщения lead исправлено только сравнение `document_id,text`, без production/fallback changes. Также Harness PATH не содержал `ollama`; использован существующий официальный absolute CLI path, без установки/config changes.

## Output paths и SHA-256

Root: [seven-class-dev-ablation-r10](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-dev-ablation-r10>). Полный список из 19 files и hashes: [SHA256SUMS](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-dev-ablation-r10/SHA256SUMS>).

| Artifact | SHA-256 |
|---|---|
| [input.jsonl](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-dev-ablation-r10/input.jsonl>) | `6a8d81f6a08dc78c6ec21ed76e33a434d8feedd47e4a30eb0bb653f707de0285` |
| [Q4 predictions.jsonl](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-dev-ablation-r10/q4-document/predictions.jsonl>) | `3974c6723e22caba120e900d38502abd2832a204588346aec7e404c7643812ce` |
| [Q4 mentions.csv](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-dev-ablation-r10/q4-document/mentions.csv>) | `e585cdefa2dfa41a1f4fdb67037813d2146f59f76d5a8b2ac6fdf5f1a2c4c464` |
| [Q4 run-meta.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-dev-ablation-r10/q4-document/run-meta.json>) | `c7147ab0a07d980bf510704763c304279355cc1fbcfff731d7b0f075aec2e647` |
| [Q4 benchmark-report.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-dev-ablation-r10/q4-document/benchmark-report.json>) | `4303c0b6e42a70ca2154d5bd43cd22adab5c697e2c365805c5d18d83074bf6dc` |
| [Q4 validation.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-dev-ablation-r10/q4-document/validation.json>) | `9b0d138059e69fa3daeb3919707df8dda29aef716de036d8a43f6c83b9679ac2` |
| [Q8 predictions.jsonl](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-dev-ablation-r10/q8-sentence/predictions.jsonl>) | `cac13d864afd41312a072c2f55d957f9bd6dc094832ad3410791ebbab8716d93` |
| [Q8 mentions.csv](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-dev-ablation-r10/q8-sentence/mentions.csv>) | `fcf3f0d2a4ccefb61dbe9be6fa4122a4f3838487acd3745a171f4f95221ba28f` |
| [Q8 run-meta.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-dev-ablation-r10/q8-sentence/run-meta.json>) | `a11e8a7c139db939eb27aa38b1a06fadce98eaf7b6700856610e480209624fdf` |
| [Q8 benchmark-report.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-dev-ablation-r10/q8-sentence/benchmark-report.json>) | `e93e16032294a22fc4d9c3a304b30620a082b2abb5dff795ed0a87369f1df074` |
| [Q8 validation.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-dev-ablation-r10/q8-sentence/validation.json>) | `9b0d138059e69fa3daeb3919707df8dda29aef716de036d8a43f6c83b9679ac2` |
| [comparison.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-dev-ablation-r10/comparison.json>) | `1540e2652d06d5f5a75c8c717c2b5a235bca8d66508e7319b5a1e868a9afdc9d` |
| [preflight.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-dev-ablation-r10/preflight.json>) | `df754c4687f54c3e316413b84035599ecc8b308a05c4cfc4b35f25cc684866e0` |

## BLOCKERS / residual risks

**Blockers: нет.** Оба обязательных run и сравнение выполнены.

1. Результат Q4 document — только descriptive single-annotator dev-v2 evidence. Нужен новый independent human-labelled набор для подтверждения; reserve специально не расходовался.
2. Отсутствуют repeated-run variability и paired CI; численный delta не доказывает statistically robust improvement.
3. Gold поддерживает только 6 классов; disgust=0. Aspect F1 отражает candidate/rejected protocol, не open aspect discovery recall.
4. Не выполнялись prompt/hyperparameter tuning, training, calibration, threshold selection, reserve/locked evaluation или production rollout.
