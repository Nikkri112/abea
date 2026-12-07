# Seven-Class Human Aspect Cleaning (task-104)

## STATUS

**DONE.** Реализован deterministic cleaner `tools/clean_human_aspects.py` и выполнен фактический export 84 human-verified rows в новый external package `seven-class-human-clean`. Получено **77 clean train-pool rows**, 5 collapsed duplicate rows, 1 rejected row и 1 needs_review row. Все counts и class distribution вычислены из фактических outputs и независимо перепроверены.

Raw user CSV, canonical preannotation rows, `seven-class-human-pilot/human-verified.jsonl`, production, config и существующие dev/test-reserve pools не изменялись. Training, inference, dev/locked split/evaluation и сетевые операции не выполнялись. Назначение результата: **train-pool only**.

## Ограниченные deterministic rules

Public seam synthetic tests и CLI: `clean_human_aspects(human_verified_path, output_dir)`.

1. **Cross-source entity duplicates.** Кандидатом является только двухстрочный cluster `(document_id, normalized mention surface)` с ровно одним CABSAR и одним RuOpinionNE `aspect_type=entity`. Surface нормализуется через Unicode NFKC, whitespace collapse и `casefold`; rows без единого однозначного normalized surface не объединяются.
   - При одинаковом `author_emotion_label` сохраняется CABSAR row; RuOpinionNE row выносится в `duplicate-collapsed.jsonl` с `aspect_valid=duplicate` и `canonical_aspect_id`.
   - Preferred CABSAR и collapsed row сохраняют `duplicate_aspect_ids`, `source_aspect_ids` и `normalized_surface`. Все исходные fields, включая human label, text, mentions, spans, notes и preannotation, остаются неизменными.
   - При разных human labels обе rows получают `aspect_valid=needs_review`, `review_reason=conflicting_duplicate_labels` и отправляются в review. `canonical_aspect_id` не создаётся: CABSAR автоматически не выбирается. В actual input таких conflicts **0**; поведение проверено synthetic test.
   - Theme rows не участвуют в entity clustering. Theme/entity с одинаковым surface сохраняются раздельно. Same-source groups, groups другого cardinality и все остальные generic aspects автоматически не удаляются и не объединяются.
2. **Human-rejected Bwin.** Только `cabsar-860c8e536eff289a`, при проверенных evidence `label=Bwin` и note «это не аспект…», получает `aspect_valid=rejected`, `rejection_reason=human_note_not_an_aspect`; row исключена из clean и сохранена в `rejected-aspects.jsonl`.
3. **Label/mention mismatch «шоу».** Только `cabsar-d7d959c15799fcb9`, при проверенном normalized mention surface `шоу`, получает `aspect_valid=needs_review`, `review_reason=label_mention_mismatch`; row вынесена в `aspect-review-queue.jsonl`. Label, aspect_id, mentions и spans не исправляются автоматически.
4. Все остальные rows сохраняются в исходном порядке с добавленным `aspect_valid=clean`. JSON/JSONL: UTF-8 без BOM, sorted keys, compact separators, LF. Counts, distribution и SHA-256 вычисляются из данных; expected `77` и ожидаемое distribution в cleaner не зашиты.

## Actual evidence

### Duplicate clusters

| document_id | Surface | Preferred CABSAR | Collapsed RuOpinionNE | Human label |
|---|---|---|---|---|
| `r9-06ab8fdab0de6cfa511fce35` | Гордон | `cabsar-d00d8c1502cf08de` | `ruopinionne-fb86aaef3c11a545` | neutral |
| `r9-c96828a6393bbf5ec24de091` | Вашингтон | `cabsar-4cdf46729095d763` | `ruopinionne-40b6aa8b9dd98e01` | fear |
| `r9-c96828a6393bbf5ec24de091` | Трампа | `cabsar-7ba12c8553284056` | `ruopinionne-0d176026815e7d10` | neutral |
| `r9-c96828a6393bbf5ec24de091` | Путина | `cabsar-819adc95f674b4b1` | `ruopinionne-8ff9392bf9eac9f1` | neutral |
| `r9-b716f788fa34f70e236ebc46` | Трампа | `cabsar-7ba12c8553284056` | `ruopinionne-0d176026815e7d10` | neutral |

Actual theme/entity same-surface pairs в документах `r9-fa222537ea10f8822a714206` и `r9-032d5b578d8f8c81a1d6e388` сохранены: обе rows `theme.law` и `ruopinionne-66424e2605aad9c7` присутствуют в clean для каждого документа.

### Counts и фактическое clean distribution

| Показатель | Actual |
|---|---:|
| Raw human-verified | 84 |
| Collapsed duplicate rows | 5 |
| Rejected | 1 |
| Needs review | 1 |
| **Clean train-pool** | **77** |

| Class | Clean rows |
|---|---:|
| joy | 3 |
| sadness | 7 |
| fear | 5 |
| anger | 13 |
| surprise | 0 |
| disgust | 1 |
| neutral | 48 |
| **Total** | **77** |

Независимый audit заново прочитал raw и все outputs, проверил: 84 уникальных raw keys разделены ровно один раз между clean/collapsed/rejected/review; каждый исходный field сохранён во всех 84 partitioned rows; five exact duplicate mappings и CABSAR preference совпадают с таблицей; labels внутри каждого actual duplicate cluster одинаковы; clean key set равен raw минус только разрешённые exclusions; две theme/entity pairs сохранены; hashes совпадают. Итог audit: **PASS**.

Из raw distribution удалены duplicate contributions neutral=4/fear=1, rejected joy=1 и review anger=1, что фактически даёт указанные clean totals. Нулевой observed surprise не доказывает отсутствие класса вне этого pilot.

## Output paths и SHA-256

External root:

`C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-human-clean`

| File | Rows | SHA-256 |
|---|---:|---|
| `canonical-human-train.jsonl` | 77 | `d6bf6367ded0b64730c6956b75241bbbd5053e167507e3edf47e4732161aeefd` |
| `duplicate-collapsed.jsonl` | 5 | `ce4d3d78f3e8b14b2326c4e43fef3984558908096dee160c3c61a36e198b3268` |
| `rejected-aspects.jsonl` | 1 | `9d71c61f241597e6fa73cf80f3c87da212c1ed88a096e6818afd5285b40972d3` |
| `aspect-review-queue.jsonl` | 1 | `35b3ebebb899ef372d4f3170a9ef8d3223d1a3428f8669028ab239da257c8463` |
| `manifest.json` | — | `dbb36ab35bbfa01ecfd6d6556d376ad978551c5cb83a3acc8fa2882e6df41ad9` |

Manifest содержит hashes четырёх JSONL artifacts и source hash; собственный hash приведён выше. Повторный фактический CLI run дал byte-identical все пять files (`DeterministicRerun=true`).

## Tests / results

TDD red до implementation:

```text
ModuleNotFoundError: No module named 'tools.clean_human_aspects'
```

Второй red slice для conflicting duplicate labels:

```text
ValueError: conflicting duplicate human labels: doc-conflict, гордон
```

После реализации:

```text
.\.venv\Scripts\python.exe -m pytest tests/test_clean_human_aspects.py -q -p no:cacheprovider
2 passed in 0.06s
```

Synthetic coverage использует только временные выдуманные rows: normalized cross-source collapse, CABSAR preference, duplicate/source provenance, deterministic rerun, theme/entity preservation, same-source preservation, generic note/mismatch preservation, targeted Bwin rejection, targeted «шоу» review, conflicting labels → две review rows без canonical choice, actual source/hash immutability.

Фактический export:

```powershell
.\.venv\Scripts\python.exe tools/clean_human_aspects.py `
  --human-verified 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-human-pilot\human-verified.jsonl' `
  --output-dir 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-human-clean'
```

Результат: exit `0`, `status=PASS`, counts/distribution как выше. Первый ad-hoc audit assertion ошибочно сравнил `Counter` без zero key с литералом `surprise=0`; после исправления audit-only comparison все assertions прошли. Production cleaner при этом не менялся.

Full offline suite:

```text
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
124 passed, 1 skipped in 2.72s
SKIPPED tests/test_real_smoke.py: set ABSA_REAL_SMOKE=1 for local q4_K_M inference
```

Skip является ожидаемым opt-in real-inference smoke. Git executable в среде отсутствует, поэтому `git status` не выполнялся; это не блокирует file-scoped tests/export. Final source/test files и outputs перечитаны напрямую.

### Protected evidence после export/rerun

| Protected file | SHA-256 | Result |
|---|---|---|
| Original user CSV | `5605ebdccbf17c18f1d197afd74b794cc6378f79318c018853d23a3af952dd61` | unchanged |
| Canonical preannotation JSONL | `16d04382668892f677410422562982f564ec70a2fc6cceba54e6cea89bb66d27` | unchanged |
| Raw human-verified JSONL | `009c09d8a452f26c33564f0f83fa401eb21867130100b854228ce56507724e2f` | unchanged |
| Blind dev-pool manifest | `99b4c69f7133e6bad3172f2b9f6ab952fd2717fa4c5f2ee66187a717de0f19d5` | unchanged |
| Test-reserve manifest | `a19154bf5acd83be600b3cf01cb3022e273b007d095a369da789812706bfeb9f` | unchanged |

## Limitations / residual risks / blockers

- `single_annotator=true`; второго annotator нет, `inter_annotator_agreement=NOT_AVAILABLE`. Пустые `agreed` не означают согласие.
- `assisted=true` / `assisted_preannotation_review=true`: reviewer видел P2 prelabels. Это не blind independent annotation; prelabel agreement нельзя считать unbiased model quality или calibration.
- Пакет предназначен только для последующего train-pool использования. Он не является dev/test/locked evaluation set и не доказывает macro-F1 или качество aspect extraction за пределами 84 raw rows.
- Clean distribution остаётся neutral-dominated (48/77), surprise=0 и disgust=1; это маленькая несбалансированная выборка, а не corpus-level class yield.
- `aspect-review-queue.jsonl` требует человеческого разрешения. Conflicting-label routing доказан synthetic test, но actual conflicting duplicate clusters отсутствуют.
- Cleaner намеренно не исправляет другие generic/nested/mismatched aspects и не создаёт новые identity/label решения; расширение правил требует отдельного human review.
- **Blockers: нет.** Acceptance task-104 выполнен; независимая reviewer приёмка этим audit не подменяется.

## Changed files

- `tools/clean_human_aspects.py` — new deterministic cleaning/export CLI.
- `tests/test_clean_human_aspects.py` — new synthetic regression tests.
- `research/seven-class-human-cleaning.md` — this evidence report.
- External only: five files under `seven-class-human-clean` listed above.
