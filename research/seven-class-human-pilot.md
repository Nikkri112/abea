# R9 single-annotator human pilot import (task-102)

## STATUS

**DONE.** Пользовательская single-annotator разметка нормализована только в разрешённых metadata fields и фактически импортирована существующим `tools/import_seven_class_annotations.py`. Получены **84/84 validated human-verified rows из 37 документов**; фактическая adjudication queue пуста (**0 rows**), поскольку во всех исходных 84 rows `needs_adjudication=FALSE`. Ни одна метка или flag не были изменены ради этого результата.

Исходный пользовательский CSV и canonical `annotation-rows-preannotated.jsonl` не изменялись. Production, `DELIVERY-PLAN`, существующий importer и tests не изменялись. Не создавались dev/test/locked splits или quality artifacts; обучение, inference, сеть и P2 evaluation не выполнялись.

## Источники и metadata normalization

Исходный CSV:

`C:\Users\nikki\Downloads\absea\annotation-review - annotation-review.csv.csv`

Canonical rows:

`C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-preannotation\annotation-rows-preannotated.jsonl`

Перед normalization подтверждены 84 data rows, 37 документов, 84 уникальных `(document_id, aspect_id)`, точное совпадение key sets и row order с canonical JSONL. Во всех rows заполнен `author_emotion_label`, `needs_adjudication=FALSE`, `locked=FALSE`; `annotator_id`, `verified_at`, `second_annotator_id`, `agreed` были пусты. Два непустых `human_notes` сохранены.

Во внешний cache записана новая копия `annotation-review-normalized.csv`. Для каждой из 84 строк установлены только:

- `annotator_id=single_user`;
- `verified_at=2026-11-27` — по явному пользовательскому подтверждению в этой дате;
- `second_annotator_id=""` и `agreed=""` — оставлены пустыми.

`metadata_source=user_report` и `single_annotator=true` зафиксированы в `normalization.json`. Это provenance предоставленной пользователем разметки, а не выдуманный второй review. Построчное сравнение original/normalized после сериализации подтвердило, что emotion labels, flags, text, preannotation, notes и все остальные fields не изменились; различия есть только в разрешённых metadata fields. SHA-256 исходного CSV и canonical JSONL до/после normalization и import совпали.

| Input | SHA-256 |
|---|---|
| Original user CSV | `5605ebdccbf17c18f1d197afd74b794cc6378f79318c018853d23a3af952dd61` |
| Normalized CSV | `42fb6d5bdf035748b1f2e55afc91089d79c91de36564a380a7d2f219021cbc16` |
| Canonical annotation rows | `16d04382668892f677410422562982f564ec70a2fc6cceba54e6cea89bb66d27` |

## Actual import

Фактически выполнено:

```powershell
& '.\.venv\Scripts\python.exe' tools/import_seven_class_annotations.py `
  --human-csv 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-human-pilot\annotation-review-normalized.csv' `
  --annotation-rows 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-preannotation\annotation-rows-preannotated.jsonl' `
  --output-dir 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-human-pilot'
```

Результат: exit `0`, `status=PASS`, `canonical_rows=84`, `human_verified=84`, `needs_adjudication=0`. Существующий manifest сохраняет собственное значение `task=task-87`; оно не переписывалось. Provenance данного запуска зафиксирован отдельно как `task-102` в `normalization.json` и этом отчёте.

Дополнительный post-import audit заново прочитал original, normalized, canonical и outputs и проверил:

- 84 output keys уникальны и находятся в canonical row order;
- каждая imported row точно равна ожидаемому canonical row плюс normalized human fields;
- canonical `text`, `mentions`, aspect/sentence spans и quotes сохранены exact;
- все 84 labels совпадают с пользовательскими labels; flags и оба `human_notes` сохранены;
- во всех verified rows `annotator_id=single_user`, `verified_at=2026-11-27`, `second_annotator_id=""`, `agreed=""`, `needs_adjudication=false`, `locked=false`;
- `adjudication-queue.jsonl` действительно имеет нулевую длину;
- manifest input/artifact hashes и независимо пересчитанные counts совпадают;
- original/canonical hashes не изменились; split/quality files отсутствуют.

## Counts и class yield

| Показатель | Фактическое значение |
|---|---:|
| Canonical / validated human-verified rows | 84 / 84 |
| Documents | 37 |
| Adjudication queue | 0 |
| Second annotator | Отсутствует |
| Inter-annotator agreement | `NOT_AVAILABLE` |

Observed class yield только по 84 verified human labels:

| Class | Rows |
|---|---:|
| joy | 4 |
| sadness | 7 |
| fear | 6 |
| anger | 14 |
| surprise | 0 |
| disgust | 1 |
| neutral | 52 |
| **Total** | **84** |

Нулевой observed yield для surprise не доказывает отсутствие класса вне этого pilot. Распределение не является сбалансированным train corpus и не оценивает качество модели.

Importer также рассчитал descriptive `prelabel_agreement`: **55/84 = 0.6547619047619048**. Это только совпадение human label с ранее показанной P2 preannotation, **не inter-annotator agreement и не unbiased P2 quality**.

## Tests / results

Фактически выполнены offline команды:

```text
.\.venv\Scripts\python.exe -m pytest tests/test_seven_class_annotation_import.py -q -p no:cacheprovider
15 passed in 0.12s

.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
122 passed, 1 skipped in 2.04s
SKIPPED tests/test_real_smoke.py: set ABSA_REAL_SMOKE=1 for local q4_K_M inference
```

Skip является ожидаемым opt-in real-inference smoke и не относится к offline import. Все остальные tests прошли.

## Output paths и SHA-256

External root:

`C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-human-pilot`

| File | SHA-256 |
|---|---|
| `annotation-review-normalized.csv` | `42fb6d5bdf035748b1f2e55afc91089d79c91de36564a380a7d2f219021cbc16` |
| `normalization.json` | `86824e45c1cdd1ec3ee806b11fc1940047dae10180630846597ba0edad8b011f` |
| `human-verified.jsonl` | `009c09d8a452f26c33564f0f83fa401eb21867130100b854228ce56507724e2f` |
| `adjudication-queue.jsonl` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `manifest.json` | `940de4faa2b722035c228ed638c6aee4f36ec646e3c09ec0c03860030c497517` |

Repo report: `research/seven-class-human-pilot.md`.

## Limitations / residual risks / blockers

- `single_annotator=true`; второй annotator отсутствует, поэтому `inter_annotator_agreement=NOT_AVAILABLE`. Пустые `agreed` не интерпретируются как согласие.
- `assisted_preannotation_review=true`: reviewer видел P2 prelabels. Разметка не является независимым blind review; prelabel match ratio нельзя использовать как unbiased P2 quality или calibration estimate.
- Допустимое назначение данных: **pilot/train-pool only**. Это не dev/test/locked evaluation set; split и обучение в task-102 не выполнялись.
- Пакет содержит только 37 документов и 84 mentioned document×aspect rows, с преобладанием neutral (52/84) и нулевым observed surprise. Генерализация на корпус и редкие классы ограничена.
- Importer проверяет наличие `verified_at`, но не является timestamp/identity registry; значения даты и identity нормализованы здесь строго по `user_report`.
- **Blockers: нет.** Acceptance task-102 выполнен; независимая review не подменяется этим post-import audit.
