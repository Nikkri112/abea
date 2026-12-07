# Q4 document regression на legacy held-out (task-146)

## STATUS

**DONE — только regression evidence, не final independent acceptance и не all-7 claim.** Выполнен ровно один production Q4 run с единственным поведенческим override `--classification-context document`; analyze и benchmark завершились с exit `0`, fallback/retry run не использовался.

На legacy human-adjudicated held-out supported-class emotion macro-F1 составил **0.5255203878** против frozen sentence-context P2 **0.5128580946**: наблюдаемый delta **+0.0126622932** (**+1.2662 п.п.**). Accuracy выросла с `73/101` до `78/101`, ECE снизилась, но **anger F1 ухудшился**. Результат описательный: повторных runs, paired CI и нового независимого набора нет; параметры после результата не подбирались.

## CHANGES

### Frozen protocol

| Параметр | Frozen P2 reference | Этот regression |
|---|---|---|
| Run | `q4-p2` | `heldout-q4-document-r10`, run 1 |
| Profile | P2 | P2, unchanged |
| Model / quantization | `nimble:9b-q4_K_M` / Q4_K_M | то же |
| Model manifest digest | `d99f22c363ce…` | `d99f22c363cea449151cc473887de081b98ca98e8a29b1a8710e09da916f2c79` |
| Classification context | sentence | **document** |
| Endpoint | CLI default | `http://127.0.0.1:11434`, default |
| Timeout | CLI default | **120 s**, default; flag не передавался |
| Aspect configs | production defaults | `config/aspects.json`, `config/entity_aspects.json` |
| Dedup entities | false | **false**; `--dedup-entities` не передавался |
| Started–ended, UTC | 2026-11-25 13:35:29–13:36:44 | **2026-11-28 20:39:39–20:41:05** |
| Analyze / benchmark exit | 0 / 0 | **0 / 0** |
| Wall time | 74883.444 ms | **86354.364 ms** |

В analyze явно переданы только input, output JSONL/CSV и `--classification-context document`. Model, endpoint, timeout, aspect configs и dedup остались production defaults. Prompt/instructions/criteria, model hyperparameters, threshold и production source/config не менялись. Training, calibration, reserve и дополнительные variants не запускались.

### Входы и frozen reference

| Artifact | Documents / support | SHA-256 |
|---|---:|---|
| [annotation-input.jsonl](<C:/Users/nikki/AppData/Local/absea-emotion/cache/gold/annotation-input.jsonl>) | 50 / 50 unique IDs | `f740156b5911b00dfeee3de2d55e7c8326b3b72095d8f332756c43b1cd1b6c51` |
| [gold-adjudicated.jsonl](<C:/Users/nikki/AppData/Local/absea-emotion/cache/gold/gold-adjudicated.jsonl>) | 50 schema-valid / emotion support 101 | `7a531d10aec453f215115b23aa6c0cb3ee3001d943a54be568675823b8d9a72b` |
| [Frozen P2 benchmark-report.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/benchmark/heldout-p2/benchmark-report.json>) | 50 matched / emotion support 101 | `6ea1f40c57114e3882795fab1d52f8a9e9a37ff346ea8bf4a64469c8af7c9563` |

Repo change ограничен этим отчётом. Predictions и машинные проверки сохранены только во external `cache/heldout-q4-document-r10`.

## TESTS / RESULTS

### Сравнение с frozen P2

Delta везде = **Q4 document − frozen P2 sentence**. Для ECE и latency отрицательный delta лучше; положительный latency delta означает рост наблюдаемого времени. Macro-F1 усредняется только по классам с ненулевым gold support.

| Metric | Frozen P2 | Q4 document | Delta |
|---|---:|---:|---:|
| Emotion accuracy | 0.7227722772 (`73/101`) | **0.7722772277** (`78/101`) | **+0.0495049505** |
| Supported macro-F1 (3 classes) | 0.5128580946 | **0.5255203878** | **+0.0126622932** |
| ECE, 10 bins / support 101 | 0.1371498259 | **0.0702165627** | **−0.0669332632** |
| Coverage | 0.8514851485 (`86/101`) | 0.8514851485 (`86/101`) | 0.0000000000 |
| Low-confidence accuracy | 0.5333333333 (`8/15`) | 0.6000000000 (`9/15`) | +0.0666666667 |
| Aspect exact F1 | 0.8737864078 | 0.8737864078 | 0.0000000000 |
| Aspect overlap F1 | 1.0000000000 | 1.0000000000 | 0.0000000000 |
| Latency p50, ms / support 50 | 1280.668200 | 1365.393350 | +84.725150 |
| Latency p95, ms / support 50 | 3613.303290 | 4608.285260 | +994.981970 |

Aspect exact TP/FP/FN остались `90/13/13`; overlap `103/0/0`. Совпадение aspect metrics подтверждено также структурным сравнением всех prediction mention keys/spans с frozen P2. Latency относится к двум фактическим runs на одной машине, не к controlled repeated timing benchmark.

### Supported per-class results

| Class | Gold support | Frozen P2 P/R/F1 | Q4 document P/R/F1 | Delta F1 |
|---|---:|---:|---:|---:|
| joy | 3 | 0.187500 / 1.000000 / 0.315789 | **0.272727 / 1.000000 / 0.428571** | +0.112782 |
| anger | 7 | 0.277778 / 0.714286 / 0.400000 | **0.214286 / 0.428571 / 0.285714** | **−0.114286** |
| neutral | 91 | 0.970149 / 0.714286 / 0.822785 | **0.947368 / 0.791209 / 0.862275** | +0.039491 |

Joy TP остался `3`, FP снизился `13 → 8`; neutral TP вырос `65 → 72`, FN снизился `26 → 19`. Anger TP снизился `5 → 3`, FN вырос `2 → 4`. Поэтому положительный aggregate delta не является равномерным улучшением по классам.

Gold поддерживает только **joy=3, anger=7, neutral=91**. `sadness`, `fear`, `surprise`, `disgust` имеют support `0`, их F1=`NOT_AVAILABLE`; они не подменяются нулями и не входят в macro average. All-seven quality по этому набору не измерено. Macro-F1 `0.525520` также остаётся ниже ранее заявленного target `0.70`.

### Artifact validation

| Check | Result |
|---|---:|
| Input / prediction / gold / matched documents | 50 / 50 / 50 / 50 |
| Unique prediction IDs / order equals input and gold | 50 / true / true |
| Output schema-valid documents / document errors | 50 / 0 |
| Aspect rows / mentioned aspect rows | 693 / 101 |
| JSONL / CSV mention rows | 103 / 103 |
| CSV ↔ JSONL mention key order | true |
| Structure and spans equal frozen P2, dedup absent | true |
| `opinion_span_method=sentence_context` сохранён | true |
| Offline `absa_emotion.benchmark.evaluate(...)` equals saved report | **true, exact** |
| Analyze / benchmark logs | 0 / 0 bytes |
| Protected input/gold/frozen P2/production hashes before=after | **14/14** |
| Inference runs / additional inference / fallback | **1 / 0 / false** |
| Reserve / training / prompt or hyperparameter changes | false / false / false |

Полный pytest suite **NOT RUN**: production/test code не менялся; risk-matched проверки ограничены фактическим required run, existing benchmark, output schema/provenance, CSV consistency, exact offline recalculation и hashes. Финальная проверка `SHA256SUMS`: **11/11 OK**. `git diff --check` не выполнен, поскольку `git` отсутствует в PATH; финальный отчёт проверен чтением.

До inference первая preflight projection команда дала `NameError` из-за PowerShell/Python quoting и записала null counts. До запуска inference counts были заново вычислены отдельной командой: 50 input, 50 unique IDs, 50 schema-valid gold, support 101. Это была ошибка audit projection, не model/runtime failure; production, protocol и fallback не менялись. Факт отмечен в `preflight.json`.

### Фактические inference и benchmark commands

```powershell
.\.venv\Scripts\absa-emotion.exe analyze `
  --input 'C:\Users\nikki\AppData\Local\absea-emotion\cache\gold\annotation-input.jsonl' `
  --output-jsonl 'C:\Users\nikki\AppData\Local\absea-emotion\cache\heldout-q4-document-r10\predictions.jsonl' `
  --output-csv 'C:\Users\nikki\AppData\Local\absea-emotion\cache\heldout-q4-document-r10\mentions.csv' `
  --classification-context document

.\.venv\Scripts\absa-emotion.exe benchmark `
  --gold 'C:\Users\nikki\AppData\Local\absea-emotion\cache\gold\gold-adjudicated.jsonl' `
  --predictions 'C:\Users\nikki\AppData\Local\absea-emotion\cache\heldout-q4-document-r10\predictions.jsonl' `
  --report 'C:\Users\nikki\AppData\Local\absea-emotion\cache\heldout-q4-document-r10\benchmark-report.json'
```

## Output paths и SHA-256

External root: [heldout-q4-document-r10](<C:/Users/nikki/AppData/Local/absea-emotion/cache/heldout-q4-document-r10>). Полный machine-readable набор входных, frozen P2 и output hashes: [hashes.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/heldout-q4-document-r10/hashes.json>); плоский список всех 11 output files: [SHA256SUMS](<C:/Users/nikki/AppData/Local/absea-emotion/cache/heldout-q4-document-r10/SHA256SUMS>).

| Artifact | SHA-256 |
|---|---|
| [predictions.jsonl](<C:/Users/nikki/AppData/Local/absea-emotion/cache/heldout-q4-document-r10/predictions.jsonl>) | `48682edba27722abe7aee9b1087e7c5a9ad424606236bd750c4aa80634d242ef` |
| [mentions.csv](<C:/Users/nikki/AppData/Local/absea-emotion/cache/heldout-q4-document-r10/mentions.csv>) | `58194b55ec9cabe3f3800414971e56003e33400e95bfe8d00c9be65dbc61e2a9` |
| [run-meta.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/heldout-q4-document-r10/run-meta.json>) | `3355cfb3fd2fece22bdc21c4c6adcfb8fb100578019a4f1daada5bb1e59e1229` |
| [benchmark-report.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/heldout-q4-document-r10/benchmark-report.json>) | `72b054bdc606a85f9d1587a94f9184d09189fc91d414cf585a1516a06cac8105` |
| [comparison.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/heldout-q4-document-r10/comparison.json>) | `5bb3d11d6416e059ad42f6c811560d4132b279863b87d26862b7455dc55cda8a` |
| [validation.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/heldout-q4-document-r10/validation.json>) | `4b7002ad8d05ff571648ef983584232e5aed3ac07a107f514801162a2602ca49` |
| [preflight.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/heldout-q4-document-r10/preflight.json>) | `e1a5c9b7c172047eb3756ea1fe8325f643464fa175518ac3457d91e4303b411d` |
| [integrity.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/heldout-q4-document-r10/integrity.json>) | `52c048871df00687bff1f929e149dabe46e2b3d1957cd79da573ca14c6c8e12d` |
| [hashes.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/heldout-q4-document-r10/hashes.json>) | `7378b343b4b6d217a26507db3bebf51725a7214bcccfe14702a1c40c0fdadecf` |

## BLOCKERS / limits

**Blockers: нет.** Required single run, benchmark, сравнение и сохранение артефактов завершены.

1. Это старый уже использованный legacy held-out, а не новый независимый acceptance set. Результат нельзя называть final independent confirmation или production acceptance.
2. Выполнен один run; repeated-run variability, paired CI и statistical significance не оценивались. Никакие параметры по этому результату не подбирались.
3. Только три supported classes; четыре класса имеют zero gold support. All-seven claim не делается, особенно при anger F1 regression.
4. Aspect F1 отражает frozen dictionary/candidate setup, не open aspect discovery recall. Latency — наблюдение одного batch, не общий SLA.
5. Reserve, training, calibration, dedup и дополнительные variants не использовались; production rollout и изменение frozen P2 не выполнялись.
