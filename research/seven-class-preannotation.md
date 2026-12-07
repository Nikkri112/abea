# R9 P2 Q4 preannotation и human review export (task-85)

## Статус

**DONE.** На frozen 80-document R9 pilot фактически выполнен текущий production **P2 / `nimble:9b-q4_K_M`** через существующий `absa-emotion analyze`. Exit `0`, **80/80 successful documents**, 80 unique IDs, 0 document errors, все 80 canonical predictions прошли `absa_emotion.validation.validate_result`. Получены **84 unique mentioned aspects / 86 mentions** и joined **84/84 frozen annotation rows** по `(document_id, aspect_id)`.

Primary `seven-class-pilot`, production source/config, prompt, README и DELIVERY-PLAN не изменялись. Внешняя сеть, другие модели, prompt overrides, обучение, locked evaluation, quality/retrieval-cue metrics и split creation не использовались.

External root:

`C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-preannotation`

## Вход и фактический P2 Q4 run

Sanitized input содержит только `document_id`, `text`, `language`; aspect candidates, source/CEDR/retrieval/selection metadata не копировались. Создание входа (фактическая команда):

```powershell
$env:PYTHONDONTWRITEBYTECODE='1'
& '.\.venv\Scripts\python.exe' -c "import hashlib,json; from pathlib import Path; src=Path(r'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-pilot\candidates.jsonl'); dst=Path(r'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-preannotation\input.jsonl'); rows=[json.loads(line) for line in src.read_text(encoding='utf-8').splitlines() if line.strip()]; dst.parent.mkdir(parents=True,exist_ok=True); data=b''.join((json.dumps({'document_id':r['document_id'],'text':r['text'],'language':'ru'},ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode('utf-8') for r in rows); dst.write_bytes(data); print(json.dumps({'documents':len(rows),'unique_document_ids':len({r['document_id'] for r in rows}),'fields':['document_id','language','text'],'path':str(dst),'sha256':hashlib.sha256(data).hexdigest()},sort_keys=True))"
# {"documents": 80, "unique_document_ids": 80, "sha256": "0d4476685546066db14ef8ff0d4faa34863111581a1cee5e52d8cabb6d26b8b0", ...}
```

Точный CLI syntax подтверждён по README и `src/absa_emotion/cli.py`; `analyze --help` завершился с exit `0`. Inference запущен с фактическими аргументами:

```powershell
& '.\.venv\Scripts\absa-emotion.exe' analyze `
  --input 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-preannotation\input.jsonl' `
  --output-jsonl 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-preannotation\predictions.jsonl' `
  --output-csv 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-preannotation\prediction-mentions.csv' `
  --aspects 'config\aspects.json' `
  --entity-aspects 'config\entity_aspects.json' `
  --endpoint 'http://127.0.0.1:11434' `
  --model 'nimble:9b-q4_K_M' `
  --timeout 180
```

| Run fact | Значение |
|---|---|
| Started / ended UTC | `2026-11-26T16:11:28.1763618Z` / `2026-11-26T16:12:58.9990513Z` |
| Wall time | `90.8226895 s` |
| Exit / stdout / stderr | `0` / 0 bytes / 0 bytes |
| Input / successful predictions / failed | `80 / 80 / 0` |
| Schema-valid / prediction errors | `80 / 0` |
| Mentioned aspects / mentions | `84 / 86` |
| Production prompt module SHA-256 | `486dc57005c47826400b081fd18747029cc6faa617dadcecf832d81adeb1f44c` |

Structured inference error был обработан существующим production CLI: при `PipelineError` он печатает JSON в stderr и возвращает `1`; результаты записываются только после обработки и validation всех документов. В этом run ошибки не возникли, silent skip не выполнялся.

## Deterministic join/export

Публичный seam: `build_review(input_path, annotation_rows_path, predictions_path, output_dir)` в `tools/build_seven_class_preannotation.py`. До записи outputs инструмент проверяет:

- одинаковые document keys и exact text во input/predictions, unique IDs;
- canonical prediction schema/provenance и aggregate aliases через существующий validator;
- exact equality frozen и predicted mentioned-aspect key sets;
- уникальность каждого `(document_id, aspect_id)`;
- совпадение aspect metadata и полного mention/sentence span/quote evidence;
- пустые human fields и `needs_adjudication=false`, `locked=false`.

При mismatch выбрасывается ошибка до создания output files; CLI дополнительно возвращает structured JSON error. Preannotation берётся только из aspect aggregate `dominant_emotion`, `dominant_confidence`, `low_confidence` и записывается в `preannotation_label`, `preannotation_confidence`, `preannotation_low_confidence`. Оно не копируется в `author_emotion_label`.

Фактическая команда:

```powershell
& '.\.venv\Scripts\python.exe' tools/build_seven_class_preannotation.py `
  --input 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-preannotation\input.jsonl' `
  --annotation-rows 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-pilot\annotation-rows.jsonl' `
  --predictions 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-preannotation\predictions.jsonl' `
  --output-dir 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-preannotation'
```

Наблюдаемый результат:

```json
{"status":"PASS","counts":{"documents":80,"annotation_rows":84,"preannotation_low_confidence":19},"preannotation_label_distribution":{"anger":18,"disgust":1,"fear":10,"joy":6,"neutral":49,"sadness":0,"surprise":0}}
```

### Human files

- `annotation-rows-preannotated.jsonl`: ровно 84 canonical UTF-8 JSONL rows, sorted keys, compact separators, LF, без BOM. Сохраняет frozen mentions с aspect/sentence offsets и quotes, добавляет text и три отдельных preannotation fields.
- `annotation-review.csv`: ровно 84 data rows при чтении через `csv.DictReader` (physical lines больше из-за multiline evidence), UTF-8 **BOM**, стандартный `csv.DictWriter`, text/aspect/mention/sentence evidence. Поля `author_emotion_label`, `annotator_id`, `verified_at`, `second_annotator_id`, `agreed`, `human_notes` пустые во всех 84 rows; `needs_adjudication=false`, `locked=false`.
- Spreadsheet formula-injection guard: в свободных текстовых CSV fields (`text`, `label`, `aspect_mentions`, `sentence_evidence`, `human_notes`) значение, у которого после leading whitespace первый символ `=`, `+`, `-` или `@`, получает leading apostrophe. IDs, predefined labels/types, numeric confidence и boolean fields не изменяются. Canonical JSONL остаётся exact и не получает такого prefix.

CEDR, retrieval, source и selection labels в joined outputs не переносятся.

## Preannotation distribution

Это только observed prelabel counts на 84 joined mentioned aspects, **не quality и не class yield**.

| Label | Rows |
|---|---:|
| joy | 6 |
| sadness | 0 |
| fear | 10 |
| anger | 18 |
| surprise | 0 |
| disgust | 1 |
| neutral | 49 |
| **Total** | **84** |

`preannotation_low_confidence=true`: **19/84** по существующему threshold `<0.60`. Это флаг для review, не correctness estimate.

## Tests и наблюдаемый вывод

Synthetic tests используют только временные искусственные документы. TDD red до реализации:

```text
ModuleNotFoundError: No module named 'tools.build_seven_class_preannotation'
```

Risk-matched tests и полный offline suite:

```text
.\.venv\Scripts\python.exe -m pytest tests/test_seven_class_preannotation.py -q -p no:cacheprovider
...                                                                      [100%]
3 passed in 0.23s

.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
............................s.............                               [100%]
41 passed, 1 skipped in 1.01s
SKIPPED tests/test_real_smoke.py: set ABSA_REAL_SMOKE=1 for local q4_K_M inference
```

Три synthetic tests проверяют deterministic aggregate join и пустые human fields, fail-fast при неполном key set без partial outputs, canonical JSONL, BOM и formula guards с неизменными IDs/numeric/boolean fields. Два дополнительных ad-hoc audit вызова не дошли до Python из-за PowerShell quoting; они не засчитаны как verification. Фактический join и оба pytest run завершились успешно.

## Output paths и SHA-256

Root для всех ниже: `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-preannotation`.

| File | SHA-256 |
|---|---|
| `input.jsonl` | `0d4476685546066db14ef8ff0d4faa34863111581a1cee5e52d8cabb6d26b8b0` |
| `predictions.jsonl` | `e158b5c852f54f2f0d667d4e624a04b280e4f3f3b0f4ed2f4cfb23302ff61bb8` |
| `prediction-mentions.csv` | `52b997478c570f95e09d69c3606d38757258b3a453e139d0e398d2c0fa0d2342` |
| `annotation-rows-preannotated.jsonl` | `16d04382668892f677410422562982f564ec70a2fc6cceba54e6cea89bb66d27` |
| `annotation-review.csv` | `aadcbb169a2c2a44fa4fd1b239f619de83c205618f42156e109c3148e4ba15ab` |
| `inference-result.json` | `b6394472bf7e1199dde91b2324f9c9546642194d081823876a8aa9df52166971` |
| `inference.stdout.log` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `inference.stderr.log` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `run-metadata.json` | `753a85b331dc3ce7ef59c2064269881e6e292ea7b4c8d1e46c7502cc2fff7957` |
| `SHA256SUMS` | `7c06b081c83117c435419c1f0ad0efe204a39a7fef3dc357744b0a94421a15fa` |

Primary `seven-class-pilot` hashes до/после совпали:

```text
candidates.jsonl       ea8631d2b1317ddba2a5efdaa146db15d3663e12414c61506c121872e96e6707
worklist.jsonl         2d1112d4d0c76eb0cc640d2d66448bf28b3fab6e09d8973b23a09a42eadcd0d0
annotation-rows.jsonl  df3a37e47d5ef56377bc26e4130155b252bf62084b5dc0a82562a6ff58f2b75c
provenance.jsonl       8b82f9ec7ff299741e37bbcffb2419b39ccfbf442240feb4abdb05cabc6a9e5b
manifest.json          2c2c30723543944b43e84ecbb635cafd9cead294f8565ef1f0dc78dd135a1780
SHA256SUMS             82abb8a8460b1a6f96712fbceb6788337484b3e302f1c745c44d13427a49055b
```

## Limitations / residual risks

1. Preannotation — review hint, не human gold. Все 84 rows требуют human verification; нулевые observed counts для sadness/surprise не доказывают отсутствие классов в корпусе.
2. Confidence не откалибрована как correctness; low-confidence flag не заменяет adjudication. Качество против CEDR/retrieval/source cues не рассчитывалось и не должно выводиться из distribution.
3. Sentence evidence использует существующий `sentence_context` approximation. Human reviewer должен проверять контекст и aggregate при нескольких mentions.
4. Determinism join относится к неизменным input/annotation/predictions; inference latency и predictions не объявляются воспроизводимым benchmark.
5. Split, training, locked eval и quality evaluation не выполнялись. Независимая review предусмотрена отдельной задачей.
