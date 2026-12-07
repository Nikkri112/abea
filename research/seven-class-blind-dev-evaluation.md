# R9 blind human → gold → saved P2: descriptive dev evaluation (task-115)

## STATUS

**DONE.** Выполнены normalization → blind import → document-level gold → benchmark **ранее сохранённых** P2 predictions. Получены `accepted=107`, `rejected=1`, `adjudication=0`, `review=0`; reviewed key set ровно равен 108 canonical `(document_id, aspect_id)` keys. Все 80 gold documents проходят `schemas/gold.schema.json`.

Это **single-annotator descriptive dev baseline**, не all-seven acceptance, не locked/test-reserve evaluation и не training result. Новый inference, обучение и test-reserve не запускались. Исходный CSV, saved predictions, dev-v2 pool и production/config/schema files не изменены.

Главный фактический результат на 107 accepted emotion aspects:

- **accuracy:** `66/107 = 0.616822429906542`;
- **macro-F1:** `0.5354882436404176` по шести классам с ненулевым gold support;
- **ECE:** `0.19502741801498463`, support `107`, 10 bins;
- **aspect exact/overlap F1:** `0.9954337899543378` / `0.9954337899543378`;
- **latency:** p50 `909.0223000384867 ms`, p95 `3102.021994977258 ms`, support `80`.

## CHANGES

### Inputs и protocol

| Input | Path / наблюдение | SHA-256 |
|---|---|---|
| Original user CSV | `C:\Users\nikki\Downloads\absea\annotation-blind - annotation-blind.csv.csv`; 108 unique rows, 47 document IDs с mentioned candidates | `fb2bfce257d12c47137a27132f1fd2d5c606171a91abbf685d3ace0cb74f02f2` |
| Canonical rows | `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-dev-v2\annotation-rows.jsonl`; 108 keys, exact CSV key/order match | `eacbcf7046e1429212439915a1ef63e2b6f9e9a1ae7df70ff2ea41642c9c34b2` |
| Candidates | `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-dev-v2\candidates.jsonl`; 80 docs, 1065 aspect candidates, 108 mentioned candidate keys | `4ae5386d53bdc7137c3d3beecdf4096243c1b1282f791a02ccca2052aaa3defe` |
| Saved P2 predictions | `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-dev-p2-baseline\predictions.jsonl`; 80 docs, 108 mentioned keys | `e090412c2b1e3f6b79bf660558066c3cd0fc88d8d68fdb2ad575ec0d41133663` |

47 document IDs в annotation CSV не противоречат 80 gold documents: остальные 33 candidate documents не имеют mentioned candidate rows, но сохраняют свои 12 `not_mentioned` theme aspects в gold.

P2 run был выполнен до blind labels: `2026-11-27T12:57:20.3985885Z`—`2026-11-27T12:59:05.9868233Z`, profile `P2`, model `nimble:9b-q4_K_M`, `--dedup-entities`, default `classification_context=sentence`. Human `verified_at=2026-11-28` нормализовано по `metadata_source=user_report`. Predictions не перезапускались и не редактировались.

Annotator был один: `annotator_id=single_user`; `second_annotator_id` и `agreed` пустые; `inter_annotator_agreement=NOT_AVAILABLE`. Blind CSV не содержал P2/prelabel/source/retrieval emotion hints. При этом reviewer проверял заранее предложенные aspect candidates/spans, а не выполнял открытый aspect discovery.

### Normalization и post-normalization diff

Normalized copy: `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-human\annotation-blind-normalized.csv`.

Для всех 108 rows установлены только `annotator_id=single_user` и `verified_at=2026-11-28`; пустые `second_annotator_id/agreed` сохранены. Логический original↔normalized diff пересчитан независимо и содержит ровно **219 changed cells**:

| Change | Cells | Семантика |
|---|---:|---|
| `annotator_id` | 108 | metadata по user report |
| `verified_at` | 108 | metadata по user report |
| `aspect_valid` | 1 | только NULL row → `rejected` |
| `author_emotion_label` | 2 | NULL row → пусто; одна отдельно авторизованная typo correction |
| **Total** | **219** | других изменений нет |

Специальная row — `(r9-95d545bd2b357180a1e98b0c, ruopinionne-b528c741eeb24107)` (`Ли`, `aspect_review_note=Не аспект`):

- `author_emotion_label=NULL` → `""`;
- `aspect_valid=""` → `rejected`;
- **не** `neutral`, **не** `accepted`;
- в rejected partition emotion пустая; в gold — `status=not_mentioned`, `emotion=null`, `dominant_emotion=null`, `mentions=[]`.

В исходном CSV обнаружена неканоническая метка `amger` в `(r9-50cfb26a4137d040e508649c, ruopinionne-d4d95b3fbd007b13)`. Поскольку исходная инструкция запрещала менять остальные labels, выполнение было остановлено до записи и запрошено решение lead. Lead явно разрешил **ровно эту одну** correction `amger`→`anger`; она отдельно раскрыта в `normalization-diff.json` и `normalization.json`. Семантика всех остальных labels/flags/text/notes не изменена. Original CSV сохраняет исходные `NULL` и `amger`.

`text`, evidence, mentions, human notes и остальные fields не входят в diff, потому что не менялись. Normalized CSV повторно прочитан и сравнен с ожидаемыми logical rows; key set/order остался точно равен canonical JSONL.

### Blind import и gold

Actual import partitions:

| Partition | Rows |
|---|---:|
| `human-verified.jsonl` / accepted | **107** |
| `rejected-aspects.jsonl` | **1** |
| `adjudication-queue.jsonl` | **0** |
| `aspect-review-queue.jsonl` | **0** |
| **Total reviewed** | **108** |

Проверено: accepted и rejected disjoint; их union точно равен 108 canonical mentioned candidate keys и 108 P2 mentioned keys. Ни один reviewed key не потерян и не продублирован.

Exact gold path:

`C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-dev-gold\gold.jsonl`

| Gold check | Actual |
|---|---:|
| Schema-valid documents / unique IDs | **80 / 80** |
| All candidate/gold aspect keys | **1065 / 1065**, exact set match |
| Reviewed keys = accepted + rejected | **108 = 107 + 1** |
| Gold mentioned accepted aspects | **107** |
| Gold accepted mentions | **109** |
| Rejected entity as `not_mentioned` | **1** |
| Unchanged `not_mentioned` candidates | **957** |
| Total gold `not_mentioned` | **958** |
| Emotion support | **107**; rejected не входит |

Таким образом, «exact 108 gold keys» относится к reviewed mentioned-candidate partition; полный document-level gold дополнительно содержит 957 unchanged negative candidates, всего 1065 aspect keys.

## TESTS / RESULTS

### Actual class yield и P2 per-class metrics

Class yield равен gold support и считается только по 107 accepted rows. `predicted`, TP/FP/FN и метрики относятся к тем же 107 gold-mentioned aspects. Rejected aspect в emotion denominator не входит.

| Emotion | Gold support | Predicted | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| joy | 8 | 8 | 5 | 3 | 3 | 0.625000 | 0.625000 | 0.625000 |
| sadness | 7 | 4 | 3 | 1 | 4 | 0.750000 | 0.428571 | 0.545455 |
| fear | 7 | 5 | 3 | 2 | 4 | 0.600000 | 0.428571 | 0.500000 |
| anger | 25 | 21 | 12 | 9 | 13 | 0.571429 | 0.480000 | 0.521739 |
| surprise | 7 | 6 | 2 | 4 | 5 | 0.333333 | 0.285714 | 0.307692 |
| disgust | **0** | 1 | 0 | 1 | 0 | 0.000000 | `NOT_AVAILABLE` | 0.000000 |
| neutral | 53 | 62 | 41 | 21 | 12 | 0.661290 | 0.773585 | 0.713043 |
| **Total / accuracy** | **107** | **107** | **66** | **41** | **41** | — | — | **accuracy 0.616822** |

**Macro-F1 = 0.5354882436404176** усредняет F1 только шести supported classes (`joy/sadness/fear/anger/surprise/neutral`). Zero-support `disgust` не подменяется нулём в macro average и не входит в него; его displayed per-class F1=0 связан с одним predicted FP при support=0.

### Aggregate emotion/calibration/confidence

| Metric | Actual |
|---|---:|
| Emotion support / correct | 107 / 66 |
| Accuracy | **0.616822429906542** |
| Macro-F1, six supported classes | **0.5354882436404176** |
| ECE / ECE support / bins | **0.19502741801498463** / 107 / 10 |
| Coverage | **0.7476635514018691** (`80/107`) |
| Low-confidence support / correct | 27 / 14 |
| Low-confidence accuracy | **0.5185185185185185** |

ECE вычислен существующим benchmark на сохранённых confidence; это наблюдаемая calibration statistic данного dev run, не новая калибровка.

### Aspect detection и rejected FP semantics

| Mode | Gold mention support | Predicted | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Exact | 109 | 110 | 109 | **1** | 0 | 0.990909090909091 | 1.0 | **0.9954337899543378** |
| Overlap | 109 | 110 | 109 | **1** | 0 | 0.990909090909091 | 1.0 | **0.9954337899543378** |

Rejected `(r9-95d545bd2b357180a1e98b0c, ruopinionne-b528c741eeb24107)` остаётся gold `not_mentioned`, тогда как сохранённый P2 prediction содержит этот aspect как `mentioned` с одним mention. Поэтому он корректно создаёт **FP=1**, а не gold FN и не emotion neutral.

Независимая проверка удалила **только в памяти** этот rejected prediction aspect и повторно вызвала существующий `evaluate(...)`: exact и overlap изменились с `TP/FP/FN=109/1/0`, predicted=110 на `109/0/0`, predicted=109; emotion metrics остались byte-for-byte равны как JSON objects. Saved `predictions.jsonl` при этом не изменялся. Это подтверждает, что rejected row является единственным aspect FP.

Aspect candidates/spans были сформированы lexicon/helper до human review, а gold builder использует их exact evidence. Поэтому высокий aspect F1 измеряет согласованность на этом candidate protocol и rejected acceptance; это **не** оценка открытого aspect extraction recall на непредложенных аспектах.

### Latency

| Support | p50 | p95 |
|---:|---:|---:|
| 80 documents | **909.0223000384867 ms** | **3102.021994977258 ms** |

Это latency ранее сохранённого P2 run на данной машине; новый timing/inference в task-115 не выполнялся.

### Independent validation и protected inputs

Post-build audit повторно вызвал `absa_emotion.benchmark.evaluate` на gold и saved predictions: пересчитанный report полностью равен сохранённому `benchmark-report.json`. Дополнительно проверены schema, exact key sets, partitions, class counts, rejected semantics, normalization diff, manifest hashes и FP ablation.

Protected integrity after all operations:

- original user CSV: hash before = after = `fb2bfce257d12c47137a27132f1fd2d5c606171a91abbf685d3ace0cb74f02f2`;
- saved P2 predictions: hash before = after = `e090412c2b1e3f6b79bf660558066c3cd0fc88d8d68fdb2ad575ec0d41133663`;
- dev-v2 pool: **6/6 checksum entries** совпали; `SHA256SUMS` сам не изменился (`1cc8b33e4dd9ca3b1d868e5fcc41d52f63399f9117a067f509de8d1493f42a59`);
- saved P2 baseline: **7/7 checksum entries** совпали;
- production/config/schema: **19/19** предварительно зафиксированных SHA-256 совпали after suite; полная before/after hash map находится в evaluation `validation.json`.

### Commands actually run и test results

Основные CLI runs (все exit `0`):

```powershell
.\.venv\Scripts\python.exe tools/import_blind_annotations.py `
  --blind-csv 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-human\annotation-blind-normalized.csv' `
  --annotation-rows 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-dev-v2\annotation-rows.jsonl' `
  --candidates 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-dev-v2\candidates.jsonl' `
  --output-dir 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-human'

.\.venv\Scripts\python.exe tools/build_blind_dev_gold.py `
  --candidates 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-dev-v2\candidates.jsonl' `
  --human-verified 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-human\human-verified.jsonl' `
  --adjudication-queue 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-human\adjudication-queue.jsonl' `
  --rejected-aspects 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-human\rejected-aspects.jsonl' `
  --aspect-review-queue 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-human\aspect-review-queue.jsonl' `
  --output-dir 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-dev-gold'

.\.venv\Scripts\absa-emotion.exe benchmark `
  --gold 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-dev-gold\gold.jsonl' `
  --predictions 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-dev-p2-baseline\predictions.jsonl' `
  --report 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-dev-evaluation\benchmark-report.json'
```

Normalization, independent diff/key/schema/hash audit и in-memory FP ablation выполнены inline через `.venv\Scripts\python.exe` со stdlib + installed `jsonschema`/project benchmark; отдельный production/tooling script не добавлялся.

Tests:

```text
.\.venv\Scripts\python.exe -m pytest tests/test_import_blind_annotations.py tests/test_blind_dev_gold.py -q -p no:cacheprovider
43 passed in 0.95s

Remove-Item Env:ABSA_REAL_SMOKE -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
179 passed, 1 skipped in 3.22s
SKIPPED tests/test_real_smoke.py: set ABSA_REAL_SMOKE=1 for local q4_K_M inference
```

Skip — ожидаемый opt-in real-inference smoke; он специально не включался. До финального прогона тот же full suite дал `179 passed, 1 skipped in 3.38s`. Training/test-reserve tests и real inference отдельно не запускались; full suite использует synthetic/offline tests.

## Output paths и SHA-256

### Human normalization/import

Root: `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-human`

| File | SHA-256 |
|---|---|
| `annotation-blind-normalized.csv` | `27abe9b7211eafb40b28ef4a87377b576cad9dcb0f294cb2ee11d723e59561f5` |
| `normalization.json` | `c0e02121734544e89f1c296278325b5a040ebffe9b96d9d38ddc824b4aad0ec7` |
| `normalization-diff.json` | `39dfe3fde1233cc50c94a8a8b995c3e2a2c3cd58ca4f353f3ebe4d56716bdc2a` |
| `human-verified.jsonl` | `ce12b6f3d2cb357ba473afa2701b064d72690a2036a9fc97df01f3c6aa454a98` |
| `rejected-aspects.jsonl` | `9854774a8311f8da3ae0fa0f2b039c801f30341eb45a780e9c18bc730e386c8f` |
| `adjudication-queue.jsonl` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `aspect-review-queue.jsonl` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `manifest.json` | `be193512c669c7d915a670959881699bc3d12742ae06632d62bff76decb715bd` |

### Gold

Root: `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-dev-gold`

| File | SHA-256 |
|---|---|
| `gold.jsonl` | `578cc18a6c27398517eccaffd3a07adc6093e9639a0f2b1ad890e06ac7b31caf` |
| `manifest.json` | `15d53455ed0cdd49667e6341f9254a4fe4baf1690d6eabd064164fd07ea2584e` |

### Evaluation

Root: `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-dev-evaluation`

| File | SHA-256 |
|---|---|
| `benchmark-report.json` | `8ff22e7287af5ca18f0919f6b52ec11214e28ff73520157557fd4aa972cd013d` |
| `validation.json` | `ca000b3830e664f02a9fa10ccc6ed729fb71e54e176ca057ae3985cdf1f0a19a` |
| `SHA256SUMS` | `87f10b046d59f573392941a645a493ce56981647ae8adb6f53a7668070676102` |

Repo change ограничен этим report: `research/seven-class-blind-dev-evaluation.md`. External outputs содержат human labels и canonical text только в разрешённом cache; report не содержит raw news/per-document emotion listings.

## BLOCKERS / residual risks

**Blockers: нет.** Все acceptance checks task-115 выполнены после отдельно согласованной typo correction.

Residual risks и границы интерпретации:

1. **Single annotator:** agreement `NOT_AVAILABLE`; пустой `agreed` не означает межаннотаторское согласие. Независимый второй review/adjudication отсутствует.
2. **Class support:** `disgust=0`; joy=8, sadness=7, fear=7, surprise=7, anger=25. Только neutral=53 превышает 50. Набор не пригоден для all-seven support≥50 acceptance или устойчивых выводов по редким классам; macro-F1 описывает лишь шесть observed classes.
3. **Descriptive dev only:** selection содержит enriched retrieval, поэтому distribution не является естественной корпусной частотностью. Не выполнялись locked evaluation, test-reserve, bootstrap CI, training, calibration или threshold/model selection.
4. **Aspect protocol:** candidates и spans были показаны reviewer; gold не содержит непредложенных новых aspects. Aspect F1 нельзя интерпретировать как полный open-extraction recall.
5. **Sentence context:** gold opinion spans используют `sentence_context`; это approximation, а не отдельно размеченный human opinion span.
6. **Blind emotion, не полностью blind aspects:** P2 emotion prelabels отсутствовали в CSV, но candidate aspect identity/evidence были видны. Сравнение корректно для сохранённого P2 на этом dev protocol, не для независимой оценки всех компонентов extraction.
7. **Raw typo сохранён:** downstream должен использовать normalized CSV/imported gold, а не исходный `amger`; любое повторное normalization должно сохранить disclosed diff и original hash.
