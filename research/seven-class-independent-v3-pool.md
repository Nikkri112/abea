# R10 independent news-only dev-v3 pool (task-151)

## STATUS

**DONE — structured STOP: insufficient candidates.** Запрошенный pool **не создан**. Существующий deterministic builder остановился с `ValueError: insufficient candidates for disgust: 0 < 5` до записи artifacts. Это исчерпание eligible pool **до near-duplicate Jaccard filtering**, а не сбой aspect extraction, dedup или CSV export.

Quotas, keywords и источники не изменялись; недостающие документы не заменялись natural/other-cue rows, GoEmotions, synthetic texts или artificial labels. Candidate freeze, production, previous pools и human annotations не изменялись.

Запрошенная конфигурация: 50 documents = 6 cues × 5 (`joy,sadness,fear,anger,surprise,disgust`) + 20 natural, seed `r10-independent-v3`, `dedup_entities=true`, существующие broad rare-cue rules и aspect review fields, news-only CABSAR/RuOpinionNE/CEDR. Output должен был быть independent dev-v3, не reserve.

## Actual builder result

Команда из workspace `C:\Users\nikki\Downloads\absea`:

```powershell
& '.\.venv\Scripts\python.exe' 'tools/build_seven_class_pilot.py' `
  --cache 'C:\Users\nikki\AppData\Local\absea-emotion\cache' `
  --workspace 'C:\Users\nikki\Downloads\absea' `
  --output 'C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-independent-v3' `
  --per-cue 5 --natural 20 --seed 'r10-independent-v3' `
  --dedup-entities --broad-keyword-cues --aspect-review-fields
```

Observed result: exit `1`, final exception:

```text
ValueError: insufficient candidates for disgust: 0 < 5
```

Builder SHA-256: `ba7ffd18cca0efc3eaf6bccd7134dd2b16ce7fe075b57ec7541fe34864ba5379`.

После команды и последующего read-only audit `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-independent-v3` отсутствует. Builder выполняет selection до первой записи output, поэтому partial candidates/worklist/manifest также не появились.

## Read-only eligibility facts

Snapshot повторно получен через фактические `load_references(...)` и `load_pool(...)` из `tools/build_seven_class_pilot.py`, без записи pool artifacts:

| Показатель | Наблюдено |
|---|---:|
| Cached non-dataset JSONL reference files | 336 |
| Reference document rows с nonempty `text` | 6098 |
| Unique reference `document_id` | 1200 |
| Unique normalized reference texts / near-dedup rows | 1105 / 1105 |
| Reference inventory SHA-256 | `90835837dbe092a105924f64e7c4e35217fcd20f145955f8157dc36cb3ef05f5` |
| Eligible unique news pool после ID/exact/normalized exclusions, до near Jaccard | 8562 |
| CABSAR / CEDR / RuOpinionNE-2024 в eligible pool | 1745 / 2439 / 4378 |

`eligible_pool` ниже имеет точный builder meaning: length `[30,320]`, Cyrillic ratio `>=0.60`, internal normalized-pool dedup и exact/normalized/ID reference exclusions уже применены; character 5-gram Jaccard ещё не применялся.

| Bucket | Existing retrieval | Required | Eligible pool | Shortfall до near-dedup |
|---|---|---:|---:|---:|
| joy | broad keyword cues | 5 | 364 | 0 |
| sadness | CEDR `labels == ["sadness"]`, retrieval only | 5 | 27 | 0 |
| fear | CEDR `labels == ["fear"]`, retrieval only | 5 | 53 | 0 |
| anger | CEDR `labels == ["anger"]`, retrieval only | 5 | 52 | 0 |
| surprise | broad keyword cues | 5 | 17 | 0 |
| disgust | existing broad keyword cues | 5 | **0** | **5** |
| natural random | deterministic SHA-256 slice | 20 | 8562 whole-pool eligibility | NOT REACHED |

Дополнительно narrow-disgust regex также даёт `0` eligible documents. Фактический selector дошёл до disgust после пяти предыдущих cue quotas и остановился; natural slice не запускался. Diagnostic counts не являются alternate selection и не использовались для подмены документов.

Reference inventory подтверждённо включает `candidates.jsonl` из `gold`, primary `seven-class-pilot`, v1 dev/reserve, v2 dev/reserve и `seven-class-train-expansion-v3`, а также `seven-class-human-clean/canonical-human-train.jsonl`. Общий builder reference policy сканирует все cached non-dataset JSONL вне prospective output; это conservative exclusion scope для previous train/dev/reserve/human-clean/evaluation rows, а не источник новых candidates.

## News source integrity

Только эти source files участвовали в `load_pool`; GoEmotions не входит в `SOURCE_SPECS` и не использовался как candidate/label/training source:

| Source | Rows | SHA-256 |
|---|---:|---|
| CEDR `lenta-train.jsonl` | 2295 | `6c941b1231c0ab91970b226908a1ede41e313e57d32e0ec3e79f5a686f91e7a3` |
| CEDR `lenta-test.jsonl` | 556 | `7568b0a135b347bc415760f3a3e8a51b4ab61fbd42dd9452360ab7f525e44287` |
| CABSAR `lenta-train.jsonl` | 2103 | `f5f94dc45fff024bfa0feba900c9f5361d294f8457cf09e8700d2c179704525b` |
| CABSAR `lenta-test.jsonl` | 500 | `937e0e14d0d650738adeabc14439a0164d2e05a6656d8ea02f070719187dc315` |
| RuOpinionNE-2024 `train.jsonl` | 2556 | `dc20424059ded7ce62eed8185ef0e6d4916444643c32e66a8343445e2f865fdd` |
| RuOpinionNE-2024 `validation.jsonl` | 1316 | `02cc5acd4e35d1ad935a8480ce99339950fab2c868a184d382887615ee112b7e` |
| RuOpinionNE-2024 `test.jsonl` | 803 | `d0a79eb3e4e785362e011da0f0168bdc617208e2769a1e2baf9b63ae5b5491ce` |

CEDR labels допускались существующим протоколом только для candidate retrieval. Никакие source/retrieval labels не копировались в human/gold labels; worklist и annotation rows не созданы.

## CHANGES / output paths

Единственный новый repo artifact — `research/seven-class-independent-v3-pool.md`.

Planned external root: `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-independent-v3`.

| Requested artifact | Result |
|---|---|
| `candidates.jsonl` | **NOT CREATED — structured STOP** |
| `worklist.jsonl` | **NOT CREATED — structured STOP** |
| `annotation-rows.jsonl` | **NOT CREATED — structured STOP** |
| `provenance.jsonl` | **NOT CREATED — structured STOP** |
| `manifest.json` | **NOT CREATED — structured STOP** |
| `SHA256SUMS` | **NOT CREATED — structured STOP** |
| `annotation-blind.csv` | **NOT CREATED — structured STOP** |

Поэтому final zero-overlap audit, counts/sources/aspects/dedup checks, exact-span validation, blind-field validation и deterministic rebuild для 50-document package имеют статус **NOT APPLICABLE / NOT RUN**, а не PASS. Pre-selection exact/normalized/ID exclusions действительно применялись; утверждения о zero overlaps несуществующего final pool не делается.

Production/tooling source, builder, keywords, tests, previous pools, labels и configs не редактировались. Inference, judge, benchmark/evaluation, training, split creation и locked operations не запускались.

## TESTS / RESULTS

- Actual deterministic build: **expected feasibility FAIL / structured STOP**, exit `1`, `disgust 0 < 5`.
- Read-only actual-helper audit: exit `0`; reference/source/eligibility facts выше.
- Output absence check: output root, candidates, manifest и blind CSV отсутствуют.
- Pytest: **NOT RUN**. Code не менялся; verification состоит из фактического builder invocation и read-only actual-helper audit. Full/focused tests по условию «если код менялся» не требуются.

## BLOCKERS / limits

1. **Blocker:** `disgust 0 eligible / 5 required` при текущих news source caches, существующих cue rules и всех current references. Для выполнения 50-document pool нужен новый допустимый news source/candidates либо явное новое решение вне этой задачи. Никакое расширение keywords, снижение quotas или slot redistribution не выполнялось.
2. Snapshot относится строго к reference inventory SHA-256 выше. Добавление cached JSONL другими задачами меняет exclusion set; перед повторной попыткой нужен новый builder run.
3. Недостаток disgust установлен до near-dedup. Даже при будущем успешном pool character 5-gram Jaccard `<0.85` не гарантирует отсутствие semantic paraphrases.
4. Cue matches и CEDR single-label retrieval не доказывают author emotion/ABSA gold. Любой будущий package останется unannotated candidate pool и потребует human review; artificial labels не добавлялись.
