# R9 train-expansion-v3 из pinned RU GoEmotions (task-119)

## STATUS

**DONE — actual 80-doc unannotated candidate pool, exact quotas, zero проверенных overlaps/duplicates.** Shortfall отсутствует; quotas не уменьшались и slots не перераспределялись. Это не ABSA gold и не фактический train/dev/test split. Inference, training, human annotation, preannotation, locked/quality evaluation и новые downloads не выполнялись.

Lead отдельно подтвердил: low ABSA yield зафиксировать как domain-mismatch evidence, extractor не менять, artificial aspects не добавлять и human annotation этих 80 не запускать. Решение об auxiliary comment-level training вне scope данной задачи.

## CHANGES

- `tools/build_go_emotions_pool.py`: minimal deterministic builder поверх существующих helpers `build_seven_class_pilot.py` (`normalized`, SHA-256 ranks, character 5-gram Jaccard, references, aspect candidate/sentence context, JSON/JSONL hashing) и `entity_candidates(..., dedup_entities=True)`. CLI читает из parquet только `ru_text,labels_ekman,id`; English `text` и исходный `labels` не читаются.
- `tests/test_go_emotions_pool.py`: synthetic public-builder regressions для single-label gate, exact bucket shortfall без output, reference/selected near-dedup, hidden source fields, entity dedup, blank review fields и deterministic rebuild.
- Существующий `tools/build_annotation_pool.py` использован без изменений для BOM/formula-safe blind CSV с пустыми `aspect_valid,aspect_review_note`.
- Production `src`, configs, существующие builders и existing pools не редактировались. Единственные repo write scopes — два файла выше и этот report.

Builder SHA-256: `0c6cbc6df7846d4207876bf2a5812bde115bfe232b990d69a45c99d724530565`. Test SHA-256: `6bee4ef8d6407d1a3ae17df3a58b1ede45eaefde8d0d47593f99588533365147`.

## OUTPUT

Root: `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-train-expansion-v3`.

| Artifact | SHA-256 |
|---|---|
| `candidates.jsonl` | `7c72d1069743350b47f93e77e4cc51b2d9d771bcda025b785de5fe6bf38600aa` |
| `worklist.jsonl` | `25d13458ea6d908118e44233e749e4f9ecf1df3100801aaae7c15b0aae131747` |
| `annotation-rows.jsonl` | `7d47f8704f7508d79c31013ab335f305789e307a0e93291be7674d03191aef11` |
| `provenance.jsonl` | `26d6d57af3220ccd55319f8c87d768d40ebc2795968fac4b7e1002b7ee473d2a` |
| `manifest.json` | `442dc0a2e0aa1f77e02feb07b3fdea4c4b60b70a839b4a5ac15945282cacdd1d` |
| `annotation-blind.csv` | `232c3480f6e7ebbe8c1d9ce3e3314fa9b200651cc7e07918bc65481c24ebe29a` |
| `comparison.json` | `f27ab2eeb493de41222edcb1030a7cf49d7e6179b41951645c743ed2082bafb2` |
| `source-check.json` | `de1da2bcdb7747ec8458d9aaa2930d8c33671840755061b58cf194d5cf3ba3e8` |
| `verification.json` | `3d5ff8577bc4d618b9cff414b623fb6806e2359b26ecfa06405ad9fce2002c88` |
| `SHA256SUMS` | `568c079aa5536544b5abc770a2785d9158e3afaf791bfcc8a42e8a6d4e7c50ea` |

Все 9 checksum entries для остальных files перечитаны и валидны. Четыре canonical JSONL byte-identical compact UTF-8/LF serialization. Blind CSV имеет UTF-8 BOM и formula guard; canonical JSONL spreadsheet prefixes не получает.

## ACTUAL COUNTS / SELECTION

Pinned input: `cache/datasets/ru-go-emotions-ekman/train.parquet`, revision `a139ea270e223d4a1d1a00555db41c545a99faef`, 43 410 rows, SHA-256 `9ced1b693a3bb1c889d2ee61741dc8bc12dd149c1a24ff902e857363cc3d474f`. Seed: `seven-class-train-expansion-r9-v3`. ID: `r9-go-` + первые 24 hex SHA-256(normalized Russian text).

Sequential source gates: multi/invalid Ekman label **3 855**, length reject **6 764**, Cyrillic reject **75**, same-bucket normalized source duplicates **8**. Итоговый eligible pool **32 708**; `43 410 − 3 855 − 6 764 − 75 − 8 = 32 708`. Reference ID/exact/normalized exclusions на этом snapshot дали 0 additional removals.

| Bucket | Eligible после gates/source dedup | Required | Actual | Shortfall |
|---|---:|---:|---:|---:|
| disgust | 411 | 20 | **20** | 0 |
| surprise | 3 388 | 10 | **10** | 0 |
| joy | 12 409 | 10 | **10** | 0 |
| sadness | 2 044 | 10 | **10** | 0 |
| fear | 446 | 10 | **10** | 0 |
| anger | 3 653 | 10 | **10** | 0 |
| neutral | 10 357 | 10 | **10** | 0 |
| **Total** | **32 708** | **80** | **80** | **0** |

Unique IDs / normalized texts: **80 / 80**. Независимый join всех 80 provenance source IDs к полному pinned parquet подтвердил: exactly one `labels_ekman` у каждой source row, bucket match **80/80**, exact Russian `ru_text.strip()` match **80/80**. Source IDs и retrieval buckets находятся только в provenance с `selection_only_not_gold=true`; English source text и source label arrays не перенесены в candidates/worklist/annotation rows/blind CSV.

## REFERENCES / OVERLAPS / DEDUP

Reference snapshot перед selection: **314 files**, **4 998 document rows**, **1 120 unique available IDs**, **1 025 unique normalized texts**; canonical inventory SHA-256 `02900fe46ec4e2ba8c2d8c2bd0ddbfd9099ed0fb4f6231e3fd30f4265e0d55ac`. Policy — все текущие non-dataset JSONL вне output, top-level nonempty `text` и available `document_id`.

- Внутри v3: **3 160 pairs**, near pairs `>=0.85` = **0**, max Jaccard **0.1956521739130435**.
- Против всего reference snapshot: exact/normalized/ID/near overlap = **0**, max selected-to-reference Jaccard **0.2**.
- Combined independent comparison против каждого requested protected pool:

| v3 против | Unique ref docs | Pairs checked | ID / exact / normalized / near | Max Jaccard |
|---|---:|---:|---:|---:|
| primary | 80 | 6 400 | 0 / 0 / 0 / 0 | 0.11666666666666667 |
| v1dev | 80 | 6 400 | 0 / 0 / 0 / 0 | 0.2 |
| v1reserve | 80 | 6 400 | 0 / 0 / 0 / 0 | 0.06569343065693431 |
| v2dev | 80 | 6 400 | 0 / 0 / 0 / 0 | 0.09615384615384616 |
| v2reserve | 50 | 4 000 | 0 / 0 / 0 / 0 | 0.06341463414634146 |
| blind human | 47 | 3 760 | 0 / 0 / 0 / 0 | 0.06437768240343347 |

Старые pool-to-pool pairs повторно не смешивались в этот отчёт: comparison отвечает именно на вопрос disjointness нового v3 с каждым reference. Повторная запись comparison дала identical bytes.

Entity audit независимо повторно вызвал raw/dedup helper: **6 raw → 5 deduped**, removed **1**, residual mergeable cross-source same-surface groups **0**, residual duplicate aspect IDs **0**. Все exact aspect/sentence spans и quotes прошли пересчёт через `sentence_context`.

## ANNOTATION / LOW ABSA YIELD

- Theme candidates: 12 × 80 = **960**; detected deduped entity candidates: **5**; total aspect candidates **965**.
- Mentioned document×aspect rows / annotation JSONL / blind CSV: **7 / 7 / 7**.
- Documents с хотя бы одним mentioned aspect: **7 из 80**; mentioned by type: **5 entity + 2 theme**.
- Все 80 worklist rows имеют пустые `human_labels,human_notes`; все 7 annotation/CSV rows имеют пустые human и `aspect_valid,aspect_review_note`, `needs_adjudication=false`, `locked=false`.
- Emotional gold documents: **0**. Никакие labels не были преобразованы в author/aspect emotions.

Это **очень низкий lexicon/ABSA yield**, а не качество модели и не подтверждённая emotion class yield. Изменять extractor или добавлять synthetic aspects ради количества запрещено решением lead; pool сохранён как доказательство mismatch и candidate artifact, а не как готовый ABSA training set.

## TESTS / RESULTS

TDD red→green: первый synthetic test завершился ожидаемым `ModuleNotFoundError` до builder; второй — отсутствующим `candidates.jsonl` до package implementation. После minimal fixes финальные проверки:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_go_emotions_pool.py -q -p no:cacheprovider
# 2 passed in 0.20s

.\.venv\Scripts\python.exe -m pytest tests/test_go_emotions_pool.py tests/test_seven_class_pilot.py tests/test_annotation_pool.py tests/test_entity_dedup.py -q -p no:cacheprovider
# 20 passed in 0.70s

.\.venv\Scripts\python.exe -m py_compile tools/build_go_emotions_pool.py tests/test_go_emotions_pool.py
# exit 0

.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
# 181 passed, 1 skipped in 3.02s
# SKIP tests/test_real_smoke.py: set ABSA_REAL_SMOKE=1 for local q4_K_M inference
```

Actual build выполнен isolated data-only Python 3.12.14 + pyarrow 26.0.1, без установки зависимостей:

```powershell
$env:PYTHONPATH = "$PWD\src;$PWD"
& 'C:\Users\nikki\AppData\Local\absea-emotion\cache\runtimes\data-bootstrap\Scripts\python.exe' -m tools.build_go_emotions_pool
# PASS; 80 docs; exact buckets; zero reference/selected overlaps

.\.venv\Scripts\python.exe -m tools.build_annotation_pool --package 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-train-expansion-v3' --aspect-review-fields
# PASS; 80 docs, 7 blind rows, all human/review fields empty
```

Build + blind export повторены: **7/7 core artifacts identical**, включая manifest, CSV и тогдашний SHA256SUMS. Последующие comparison/source-check/verification добавлены в final SHA256SUMS отдельно. Full suite запущен после final builder code и до создания только этого report.

Protected audit: **14/14 unchanged** — production `aspects.py/pipeline.py/cli.py`, обе aspect configs, два существующих builder helpers и manifests primary/v1dev/v1reserve/v2dev/v2reserve/blind-human/human-pilot. Source parquet hash также совпал с pinned task-118 evidence.

## BLOCKERS / DOMAIN CAVEATS

**Blockers: нет.** Residual limitations:

1. GoEmotions — Reddit comment-level data, не target Russian news/review ABSA. Pinned card заявляет machine translation через free Google Translate API/`deep-translator`; human verification перевода не заявлена. Соответствие русской языковой норме и целевому domain не доказано.
2. `labels_ekman` использованы только для unambiguous single-label retrieval. Они не задают aspect targets/spans и не являются author-evaluation ABSA labels; direct use этого pool как готового training gold некорректен.
3. Низкий fixed-lexicon yield (7 docs с mentioned aspects из 80) ограничивает непосредственную ABSA ценность пакета. Auxiliary comment-level training требует отдельного решения и не выполнялся.
4. Character 5-gram Jaccard `<0.85` не гарантирует удаление semantic paraphrases. Reference exclusion ограничен доступными cached non-dataset JSONL rows с top-level `document_id`/`text`; результат воспроизводим для inventory hash выше.
5. Entity dedup — существующее узкое правило two-source `cabsar`/`ruopinionne` same-normalized-surface, не fuzzy entity resolution.
