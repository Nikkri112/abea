# R9 seven-class pilot candidate package (task-83)

## Статус и назначение

Фактически собран новый deterministic candidate package из **80 русских новостных документов**. Это **unannotated candidates**, а не emotional gold и не train/dev/test split. Human annotation ещё не выполнялась; locked evaluation, обучение, массовый LLM inference и сеть не использовались.

Seed: `seven-class-pilot-r9-v1`. Builder: `tools/build_seven_class_pilot.py`. Тексты и worklist находятся только во внешнем cache:

`C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-pilot`

## Источники и отбор

Использованы локальные JSONL caches CEDR Lenta train/test, CABSAR Lenta train/test и RuOpinionNE-2024 train/validation/test. `validation_labeled.jsonl` не добавлялся как дубликат validation. Для каждого источника в manifest/provenance сохранены cache path, SHA-256, split и source line; для RuOpinionNE также сохранён доступный `sent_id` как `source_record_id`.

- Пять enriched strata (`joy`, `sadness`, `fear`, `anger`, `surprise`) используют **single-label CEDR retrieval только для отбора**.
- `disgust` использует отдельные lexical cues (`отвращение`, `отвратительно`, `омерзение`, `мерзко`, `брезгливо`, `тошнота` и другие формы; полный regex записан в manifest). CEDR не имеет класса disgust.
- Natural random slice — **20 документов без emotion/keyword фильтра**, выбранных deterministic SHA-256 rank из оставшегося eligible pool. Он не объявляется neutral.
- Eligibility: 30–320 codepoints, Cyrillic letters / all Unicode letters ≥ 0.60. Нормализация для dedup: NFKC + whitespace collapse + casefold.
- Документы ранних gold/dev/locked/training/eval/candidate caches консервативно исключались сканированием **всех non-dataset JSONL** вне output directory. Учтены доступные `document_id`, exact text и normalized text.
- Reference input: **277 files**, **3498 document rows**, **750 available document IDs**, **655 unique normalized texts**.
- Exact/near-dedup также выполнен внутри нового пакета. Near duplicate: character 5-gram Jaccard `< 0.85`.

Retrieval/source emotion hints не копируются в worklist и не считаются ABSA labels. В provenance поле `selection.selection_only_not_gold=true`.

## Фактические counts

| Показатель | Наблюдено |
|---|---:|
| Documents / unique IDs / unique normalized texts | 80 / 80 / 80 |
| Enriched / natural random | 60 / 20 |
| joy / sadness / fear / anger / surprise / disgust retrieval cues | 10 / 10 / 10 / 10 / 10 / 10 |
| CEDR / CABSAR / RuOpinionNE-2024 | 63 / 11 / 6 |
| Aspect candidates | 1039 |
| Mentioned aspect candidates | 84 |
| Aspect mentions | 86 |
| Mentioned document×aspect annotation rows | 84 |
| Theme candidates per document | 12 |
| Documents with empty human fields | 80 |
| Annotation rows with empty `author_emotion_label` | 84 |
| Emotional gold documents | **0** |

Eligible pools после ID/exact-text exclusions, до near-dedup: joy 165, sadness 74, fear 100, anger 100, surprise 170, disgust 35. Общий unique eligible pool для natural slice: 8932.

Aspect candidates созданы существующим `absa_emotion.aspects.find_mentions` + `sentence_context`, без нового extractor и без LLM. Использованы 12 themes и словарь из 4090 entities; entities добавляются только при mention. Extractor SHA-256: `1d2db070ad8893e3abb6b7e16d4a4a8e6bda737d188e4a0909885b040cd67298`; themes `16e24bf3ff6bde9b08c7fc41ed10bcb91cf4466d91876e8fd5b2835e25e4662f`; entities `a570a3223d01a3978c2d2f569ebfdedece5756e928c55b2bd714b3b833a39a14`.

## Overlap и integrity checks

| Check | Результат |
|---|---:|
| Exact overlap с references | 0 |
| Normalized-text overlap с references | 0 |
| Available-ID overlap с references | 0 |
| Near-reference overlap при threshold 0.85 | 0 |
| Selected pairs checked | 3160 |
| Max selected-to-reference Jaccard | 0.1323529411764706 |
| Max selected pair Jaccard | 0.1056338028169014 |

`candidates.jsonl` содержит `document_id`, `text`, `aspect_candidates`. Полный `worklist.jsonl` содержит те же данные и пустые `human_labels: []`, `human_notes: ""`; cue/source/retrieval labels в нём отсутствуют. Он сохраняет все not-mentioned statuses для validation.

`annotation-rows.jsonl` содержит ровно **84** строки — по одной на каждый mentioned document×aspect, без not-mentioned строк. Поля: `document_id`, `aspect_id`, `label`, `aspect_type`, `mentions` (включая sentence evidence), пустой `author_emotion_label`, `needs_adjudication: false`, пустые `annotator_id`/`verified_at`/`second_annotator_id`/`agreed`/`human_notes`, `locked: false`. Preannotation отсутствует. Canonical taxonomy для последующей human разметки: `joy,sadness,fear,anger,surprise,disgust,neutral`; mixed cases требуют adjudication, а не восьмого класса.

`provenance.jsonl` не содержит тексты, но содержит text hashes, source locations и selection-only retrieval metadata.

## Воспроизведение и наблюдаемая проверка

Команда:

```powershell
.\.venv\Scripts\python.exe tools/build_seven_class_pilot.py
```

Два фактических запуска подряд дали одинаковые SHA-256 для candidates, full worklist, annotation rows, provenance, manifest и SHA256SUMS (`REPRODUCIBLE=True`). Builder не использует wall clock или Python PRNG. Результат второго запуска: `status=PASS`, 80 documents, 84 annotation rows.

Независимый offline audit заново прочитал cached references, проверил все JSON offsets/quotes/containment, row-to-mentioned-aspect соответствие, пустые human fields, отсутствие hints/preannotation, совпадение ID/hash/provenance и пересчитал Jaccard:

```text
status=PASS documents=80 human_fields_empty=80 annotation_rows=84
annotation_emotion_labels_empty=84 checksums_verified=5
reference_normalized_texts=655 aspect_candidates=1039 aspect_mentions=86
max_reference_jaccard=0.1323529411764706 max_selected_pair_jaccard=0.1056338028169014
```

Tests:

```text
.\.venv\Scripts\python.exe -m pytest tests/test_seven_class_pilot.py -q
3 passed in 0.27s

.\.venv\Scripts\python.exe -m pytest -q
38 passed, 1 skipped in 0.92s
SKIPPED tests/test_real_smoke.py: set ABSA_REAL_SMOKE=1 for local q4_K_M inference
```

TDD red перед реализацией: `ModuleNotFoundError: No module named 'tools'`; перед добавлением aspect rows: `KeyError: 'annotation_rows'`. Synthetic tests проверяют deterministic rebuild, exact/normalized/available-ID/near-reference exclusions, natural+enriched counts, mentioned-only annotation rows, пустые human fields, отсутствие retrieval hints/preannotation и реальные aspect offsets через публичный `build_package(...)`. В repo находятся только synthetic test texts.

## Output hashes

| File | SHA-256 |
|---|---|
| `candidates.jsonl` | `ea8631d2b1317ddba2a5efdaa146db15d3663e12414c61506c121872e96e6707` |
| `worklist.jsonl` | `2d1112d4d0c76eb0cc640d2d66448bf28b3fab6e09d8973b23a09a42eadcd0d0` |
| `annotation-rows.jsonl` | `df3a37e47d5ef56377bc26e4130155b252bf62084b5dc0a82562a6ff58f2b75c` |
| `provenance.jsonl` | `8b82f9ec7ff299741e37bbcffb2419b39ccfbf442240feb4abdb05cabc6a9e5b` |
| `manifest.json` | `2c2c30723543944b43e84ecbb635cafd9cead294f8565ef1f0dc78dd135a1780` |
| `SHA256SUMS` | `82abb8a8460b1a6f96712fbceb6788337484b3e302f1c745c44d13427a49055b` |

## Limitations / residual risks

1. **Retrieval cues не являются классовой разметкой.** Нет оснований заявлять 10 gold positives на класс, наличие neutral gold или баланс семи классов. CEDR labels и disgust words могут описывать участников/цитаты, а не author emotion; нужна независимая human ABSA annotation.
2. Natural slice отражает только eligible cached pool и не гарантирует neutral prevalence. Пакет смещён к CEDR (63/80) и коротким Lenta-like текстам; это не репрезентативная выборка всех русских новостей.
3. Disgust pool небольшой (35 eligible). Regex пропускает косвенные описания и может захватывать отрицание, цитату или нерелевантную лексическую форму.
4. 5-gram Jaccard не отсеивает все семантические paraphrases. Исключения ограничены доступными local cached JSONL rows с top-level `document_id`/`text`; неизвестные использования вне cache проверить нельзя. Разные legacy ID schemes делают normalized-text guard основным cross-corpus барьером.
5. Lexicon extractor создаёт candidates, не gold aspects: возможны пропущенные entities/фразы и ложные surface matches. Human annotator должен уметь добавлять/исправлять aspects.
6. Повторяемость гарантирована при неизменных source/reference caches, builder и aspect configs. Изменение любого cached reference может детерминированно изменить отбор и hashes.
7. Это отдельный pilot candidate package, а не locked eval. Split, training и оценка качества модели не выполнялись.
