# R9 human annotation importer (task-87)

## Статус

**DONE (tooling + synthetic verification only).** Создан fail-fast importer для будущего `annotation-review-human.csv`. Реальный human file ещё не возвращён; human labels, class yield и agreement для R9 **не выдумывались и не измерялись**. Исходные `annotation-review.csv` и canonical JSONL использованы read-only только для проверки structured incomplete rejection. Production, существующие pilot/preannotation artifacts, dev/locked splits не изменялись.

## Public seam и CLI

Synthetic tests используют:

```python
import_annotations(human_csv_path, annotation_rows_path, output_dir)
```

CLI для будущего реального файла:

```powershell
& '.\.venv\Scripts\python.exe' tools/import_seven_class_annotations.py `
  --human-csv '<path>\annotation-review-human.csv' `
  --annotation-rows '<path>\annotation-rows-preannotated.jsonl' `
  --output-dir '<empty-output-dir>'
```

Успех: exit `0`, manifest JSON в stdout и три deterministic output files. Ошибка: exit `1`, один structured JSON object в stderr; validation errors не создают output directory/files. Для незаполненной разметки используются `status="INCOMPLETE"` и `error.code="annotation_import_incomplete"`; другие ошибки имеют `status="ERROR"` и `error.code="annotation_import_error"`.

## Контракт импорта

1. Join выполняется только по `(document_id, aspect_id)`. Duplicate keys в CSV или canonical JSONL запрещены. Key sets должны совпадать точно: changed, missing и unexpected keys отклоняются до записи outputs.
2. CSV обязан содержать key/flag fields и human fields текущего review format: `author_emotion_label`, `annotator_id`, `verified_at`, `second_annotator_id`, `agreed`, `human_notes`, `needs_adjudication`, `locked`.
3. Каждая строка обязана быть завершённой одним из двух способов:
   - **human-verified:** `needs_adjudication=false`, одна из `joy/sadness/fear/anger/surprise/disgust/neutral`, непустые `annotator_id` и `verified_at`;
   - **adjudication:** `needs_adjudication=true`; label, annotator и timestamp не требуются. Непустой label всё равно обязан быть canonical.
4. `mixed`, `positive`, `negative`, `unknown` и любой другой восьмой класс отклоняются. `locked=true` запрещён для pilot; во всех outputs записывается `locked=false`.
5. Partial row с `needs_adjudication=false` и отсутствующим label/annotator/timestamp делает весь import incomplete. Не допускается silently пропускать такие строки или переносить их в adjudication без явного human flag.
6. `text`, `mentions`, aspect/sentence spans и quotes берутся только из canonical JSONL. CSV text/evidence, включая spreadsheet-protection apostrophe, никогда не заменяют canonical values. Prelabel для agreement тоже берётся из canonical JSONL.
7. Human fields переносятся из CSV поверх копии canonical row. Verified и adjudication rows не смешиваются: это два отдельных JSONL.

## Outputs и статистика

При фактическом будущем valid human file создаются:

- `human-verified.jsonl` — только verified rows;
- `adjudication-queue.jsonl` — только явно отмеченные adjudication rows;
- `manifest.json` — counts, class yield, prelabel agreement, input/output SHA-256.

JSON/JSONL deterministic: UTF-8 без BOM, sorted keys, compact separators, LF, canonical row order; wall clock и randomness не используются. Повторный import тех же inputs даёт identical bytes. Manifest содержит `p2_benchmark=false`, `dev_split_created=false`, `locked_split_created=false`.

`class_yield` считается только по реально присутствующим verified human labels, не по preannotation и не по adjudication queue. `prelabel_agreement` сравнивает verified human label с canonical prelabel и содержит `compared_rows`, `matches`, `ratio`; при нуле verified rows `ratio=null`. Его scope явно зафиксирован как `descriptive_pilot_only_not_p2_benchmark`. Нулевые counts не доказывают отсутствие класса вне размеченного pilot.

## Synthetic coverage

`tests/test_seven_class_annotation_import.py` использует только временные synthetic documents и synthetic annotator/timestamp. Покрыты:

- deterministic valid import и byte-identical rerun;
- verified/adjudication separation, blank adjudication label без принуждения к метке;
- class yield и prelabel agreement только на verified rows;
- partial label/annotator/timestamp без outputs;
- запрет `mixed/positive/negative/unknown` и `locked=true`;
- changed/missing/duplicate human keys и duplicate canonical key;
- spreadsheet-escaped CSV text/mentions/evidence не загрязняют canonical output;
- CLI structured incomplete без outputs.

TDD red до создания importer:

```text
ModuleNotFoundError: No module named 'tools.import_seven_class_annotations'
```

Наблюдаемые прогоны:

```text
.\.venv\Scripts\python.exe -m pytest tests/test_seven_class_annotation_import.py -q -p no:cacheprovider
15 passed in 0.19s

.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
57 passed, 1 skipped in 1.05s
SKIPPED tests/test_real_smoke.py: set ABSA_REAL_SMOKE=1 for local q4_K_M inference
```

## Фактическая проверка исходного empty CSV — read-only

Входы:

- `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-preannotation\annotation-review.csv`
- `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-preannotation\annotation-rows-preannotated.jsonl`

В CSV 84 data rows; human label/annotator/timestamp пустые, `needs_adjudication=false`. Фактически выполнен CLI с output path `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-annotation-import-validation`.

Наблюдаемый результат: exit `1`, stderr:

```json
{"error":{"code":"annotation_import_incomplete","message":"incomplete human annotation at ('r9-ee56d742c736dada0430a9d4', 'ruopinionne-3715d0b69e2e0866'); missing=['author_emotion_label', 'annotator_id', 'verified_at']"},"status":"INCOMPLETE"}
```

`OutputExists=false`: ни output directory, ни real `human-verified.jsonl`, `adjudication-queue.jsonl` или `manifest.json` не созданы. До/после SHA-256 совпали:

| Input | SHA-256 |
|---|---|
| `annotation-review.csv` | `aadcbb169a2c2a44fa4fd1b239f619de83c205618f42156e109c3148e4ba15ab` |
| `annotation-rows-preannotated.jsonl` | `16d04382668892f677410422562982f564ec70a2fc6cceba54e6cea89bb66d27` |

## Blockers / residual risks

1. Реальный human CSV отсутствует — это блокирует только фактический import, реальные class yield/agreement и последующие решения о данных; tooling acceptance выполнен synthetic tests и read-only incomplete validation.
2. `annotator_id`/`verified_at` проверяются на наличие; формат timestamp и identity registry в этой задаче не нормализуются.
3. Validation завершается до записи, но три output writes не образуют транзакцию при внешнем I/O failure. Для failed validation pre-existing outputs не удаляются; для будущего реального import следует использовать пустой output directory.
4. Это pilot importer, не inter-annotator agreement calculator, не P2 benchmark, не split/training/locked-evaluation инструмент.
