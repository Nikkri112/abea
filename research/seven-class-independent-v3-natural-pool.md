# R10 independent natural-random dev-v3 pool (task-152)

## STATUS

**DONE — PASS.** После structured STOP cue-enriched v3 создан новый **natural-random 50-document candidate pool** из оставшихся CABSAR/RuOpinionNE/CEDR news. Все 50 документов выбраны только методом `unfiltered_deterministic_sha256_slice`; emotion/lexical cue quota отключена (`per_cue=0`), seed `r10-independent-v3-natural`, `dedup_entities=true`.

Это independent dev-v3 candidate pool, **не reserve и не emotional gold**. Class support и class distribution не требовались и не оценивались; они должны быть определены только после независимой RU-JEV разметки. Artificial labels, inference, judge, training, split creation и locked evaluation не выполнялись. Production и previous pools не изменялись.

## Build / deterministic rebuild

Фактический builder: `tools/build_seven_class_pilot.py`, SHA-256 `ba7ffd18cca0efc3eaf6bccd7134dd2b16ce7fe075b57ec7541fe34864ba5379`.

```powershell
& '.\.venv\Scripts\python.exe' 'tools/build_seven_class_pilot.py' `
  --cache 'C:\Users\nikki\AppData\Local\absea-emotion\cache' `
  --workspace 'C:\Users\nikki\Downloads\absea' `
  --output 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-independent-v3-natural' `
  --per-cue 0 --natural 50 --seed 'r10-independent-v3-natural' --dedup-entities

& '.\.venv\Scripts\python.exe' -m tools.build_annotation_pool `
  --package 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-independent-v3-natural'
```

Initial build и blind export завершились с `status=PASS`. Затем та же пара команд была повторена; сравнение SHA-256 до/после дало **7/7 byte-identical files**: candidates, worklist, annotation rows, provenance, manifest, blind CSV и SHA256SUMS. Воспроизводимость относится к неизменным source/reference caches, builder и aspect configs.

## Counts / sources / selection

| Показатель | Результат |
|---|---:|
| Documents / unique IDs / unique normalized texts | **50 / 50 / 50** |
| Natural-random / emotion-cue selected | **50 / 0** |
| CABSAR / CEDR / RuOpinionNE-2024 | **11 / 14 / 25** |
| Aspect candidates | 699 |
| Mentioned aspect candidates | 108 |
| Mentioned theme / entity aspects | 9 / 99 |
| Aspect mentions | 108 |
| Annotation JSONL rows / blind CSV rows | **108 / 108** |
| Documents with empty `human_labels` and `human_notes` | 50 |
| Annotation/CSV rows with empty human fields | 108 / 108 |

Provenance для всех 50 документов содержит только `bucket=natural_random`, `method=unfiltered_deterministic_sha256_slice`, `selection_only_not_gold=true`. Manifest подтверждает `per_emotion_cue_quota=0`, `natural_random_quota=50`, `seed=r10-independent-v3-natural`. CEDR labels и emotion/lexical cues не использовались для выбора документов; worklist/CSV не содержат source, dataset, CEDR, selection, retrieval или preannotation hint columns.

GoEmotions не входит в candidate `SOURCE_SPECS` и не использовался как source/label/training data. Общий conservative reference scan может читать cached non-dataset JSONL только для исключения overlaps; это не candidate retrieval.

## Zero-overlap audit

Независимый read-only audit повторно загрузил actual candidates и references через `load_references(cache, output)` и пересчитал exact/normalized/ID и character 5-gram Jaccard. Reference scope: **336 files, 6098 document rows, 1105 unique normalized texts**; inventory SHA-256 `90835837dbe092a105924f64e7c4e35217fcd20f145955f8157dc36cb3ef05f5`.

| Проверка | Результат |
|---|---:|
| ID / exact / normalized overlaps против всех cached references | **0 / 0 / 0** |
| Near-overlap pairs при Jaccard `>=0.85` | **0 / 55250 checked** |
| Max new-to-reference Jaccard | 0.40476190476190477 |
| Internal near-overlap pairs | **0 / 1225 checked** |
| Max internal selected-pair Jaccard | 0.4732824427480916 |

Дополнительный pairwise audit против designated pools:

| Previous pool | Docs | Pairs checked | ID / exact / normalized / near overlaps | Max Jaccard |
|---|---:|---:|---:|---:|
| Legacy gold | 50 | 2500 | 0 / 0 / 0 / 0 | 0.05909090909090909 |
| Primary pilot | 80 | 4000 | 0 / 0 / 0 / 0 | 0.07317073170731707 |
| v1 dev | 80 | 4000 | 0 / 0 / 0 / 0 | 0.1292517006802721 |
| v1 reserve | 80 | 4000 | 0 / 0 / 0 / 0 | 0.08333333333333333 |
| v2 dev | 80 | 4000 | 0 / 0 / 0 / 0 | 0.40476190476190477 |
| v2 reserve | 50 | 2500 | 0 / 0 / 0 / 0 | 0.10775862068965517 |
| Train expansion v3 | 80 | 4000 | 0 / 0 / 0 / 0 | 0.050724637681159424 |
| Human clean | 77 | 3850 | 0 / 0 / 0 / 0 | 0.07317073170731707 |

Global reference check также охватывает остальные cached train/dev/reserve/human-clean/evaluation JSONL rows с top-level `document_id`/`text`, а не только перечисленные pairwise packages.

## Aspects / exact spans / blind fields / hashes

- Для каждого документа candidates полностью пересчитаны через текущие `load_aspects`, `entity_candidates(..., dedup_entities=True)` и `aspect_candidate`; все aspect records совпали exactly.
- Raw entity candidates: **102**; после dedup: **99**; удалены **3** cross-source duplicate candidates. Residual mergeable CABSAR/RuOpinionNE same-surface groups: **0**.
- Проверены все **108** aspect и sentence spans: offsets находятся в text, `aspect_quote`/`sentence_quote` exactly равны slices, sentence содержит aspect span. Invalid spans: **0**.
- Annotation keys exactly совпадают с mentioned candidate aspects; duplicates отсутствуют.
- Blind CSV: UTF-8 BOM, **108 rows**, стандартные 15 columns; human text fields пустые, `needs_adjudication=False`, `locked=False`. Forbidden source/retrieval/preannotation columns: **0**.
- Все 6 entries в `SHA256SUMS` повторно вычислены и совпали с файлами.

## Output paths / SHA-256

Root: `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-independent-v3-natural`.

| File | SHA-256 |
|---|---|
| `candidates.jsonl` | `fe0bedc90cc309a38589435821f83b30720447821cd778ed49ce9816535f823c` |
| `worklist.jsonl` | `e8c0956ba253255d653138dbbaacedbb207c6d3eab5e4f2cb26fb8b1b556a16e` |
| `annotation-rows.jsonl` | `ae0ab1ff989a1842949ea8445a90e74070059028919680186c13bda9d634d085` |
| `provenance.jsonl` | `c459ec99e0f688d19397846537c3f7f71447374a2b93874b75a972bf304cc336` |
| `manifest.json` | `34aecffc8d019981d89e4cb8d2714467c4ab576fa55798bd4ec38266d0a45cca` |
| `annotation-blind.csv` | `3be223b9ec5aead71330126324a4e52abda8d73def11f5671839f67534497ab4` |
| `SHA256SUMS` | `15934fb2d6dc1499ae569abb9ec7dc82deaf281eda84d9fa69d80f755933b6ff` |

Единственный новый repo artifact — `research/seven-class-independent-v3-natural-pool.md`. External package содержит все 7 запрошенных files.

## TESTS / RESULTS

- Initial deterministic build: **PASS**, 50/50 natural-random docs, zero manifest leakage counts.
- Blind export: **PASS**, 50 documents / 108 rows, human fields empty.
- Deterministic rebuild + repeated blind export: **PASS**, **7/7 hashes identical**.
- Independent read-only audit: **PASS** — global и named-pool zero overlaps, source/selection/count checks, exact aspect recomputation, dedup, spans, CSV fields и checksum entries.
- Pytest: **NOT RUN**. Code не менялся; focused/full tests по условию «если код менялся» не требуются.
- Inference/RU-JEV annotation, judge, training, quality evaluation и class-support gate: **NOT RUN** по протоколу.

## BLOCKERS / limits

- **Blockers: нет** для создания и проверки candidate package.
- Это deterministic sample из eligible local cached news после exclusions, а не статистическое представительство всех русских новостей. Эмоциональная поддержка классов неизвестна до независимой RU-JEV разметки; никаких labels заранее не назначалось.
- Aspect candidates и sentence evidence — deterministic lexicon/helper output, не gold aspects/opinion spans. Требуется последующая проверка разметки.
- Character 5-gram Jaccard `<0.85` не гарантирует удаление semantic paraphrases. Reference exclusions ограничены доступными cached non-dataset JSONL rows с top-level `text`/`document_id`.
- Snapshot соответствует reference inventory SHA-256 выше. Добавление cached references или изменение source/config/builder требует нового build и overlap/determinism audit.
