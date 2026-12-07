# R9 v2 blind dev/test-reserve candidate pools (task-107)

## STATUS

**DONE с согласованным reserve quota deviation.** Созданы два новых blind candidate package: dev-v2 на **80 документов** и test-reserve-v2 на **50 документов**. Оба не превышают лимит 80, содержат пустые human/review fields и готовы к human review. Reserve намеренно имеет **30 enriched + 20 natural (5 на каждый из 6 cues)** вместо первоначальных 60+20: после исключения dev-v2 осталось ровно **5 eligible broad-disgust documents**. Lead выбрал уменьшение всех emotion quotas до 5; keywords не расширялись и missing slots не перераспределялись.

Это **unannotated candidate pools**, не emotional gold и не фактический train/dev/test split. `test-reserve` — только имя package. Preannotation, model/LLM inference, training, split creation, locked designation/evaluation и quality evaluation не выполнялись. Raw v1, human и production defaults не изменялись.

## CHANGES

- `tools/build_seven_class_pilot.py`:
  - opt-in `build_package(..., broad_keyword_cues=False)` / CLI `--broad-keyword-cues` для joy/surprise/disgust keyword retrieval по всем источникам;
  - fear/sadness/anger остаются CEDR single-label retrieval; default disgust остаётся прежним narrow regex;
  - opt-in `aspect_review_fields=False` / `--aspect-review-fields` добавляет пустые `aspect_valid` и `aspect_review_note` только в annotation rows;
  - task-106 `dedup_entities=True` используется для обоих v2 packages; manifest содержит `dedup_removed_entity_candidates`, вычисленный против raw `entity_candidates(..., False)`;
  - broad-mode manifest записывает regex, `exhausted_broad_cues` и, при отличии от default 10, `quota_deviation_from_default`.
- `tools/build_annotation_pool.py`: opt-in `export_blind(..., aspect_review_fields=False)` / `--aspect-review-fields`; comparison принимает смешанные default/v2 CSV и проверяет новые human fields на пустоту. Default `CSV_FIELDS` не изменён.
- `tests/test_seven_class_pilot.py`: keyword selection независимо от противоречивых CEDR labels, отсутствие hints/gold labels, quota/exhaustion metadata, review fields opt-in и default compatibility.
- `tests/test_annotation_pool.py`: пустые opt-in CSV fields и смешанный v1/v2 comparison.
- `research/seven-class-v2-pools.md`: фактические counts, hashes, evidence и ограничения.

Без flags поведение обратно совместимо: default retrieval не изменён, annotation rows не получают review keys, blind CSV сохраняет прежние columns. Новые manifest metadata добавляются только при соответствующих opt-in flags. Production `src` не редактировался.

## Output paths и actual counts

| Показатель | Blind dev-v2 | Test reserve-v2 |
|---|---:|---:|
| Seed | `seven-class-blind-dev-r9-v2` | `seven-class-test-reserve-r9-v2` |
| Documents / unique IDs / unique normalized texts | 80 / 80 / 80 | 50 / 50 / 50 |
| Enriched / natural random | 60 / 20 | 30 / 20 |
| joy / sadness / fear / anger / surprise / disgust | 10 / 10 / 10 / 10 / 10 / 10 | 5 / 5 / 5 / 5 / 5 / 5 |
| CEDR / CABSAR / RuOpinionNE-2024 | 44 / 5 / 31 | 24 / 7 / 19 |
| Aspect candidates | 1065 | 667 |
| Mentioned aspect candidates / mentions | 108 / 110 | 71 / 72 |
| Annotation JSONL rows / blind CSV rows | 108 / 108 | 71 / 71 |
| Raw entity candidates | 112 | 72 |
| Deduped entity candidates | 105 | 67 |
| Removed cross-source duplicate candidates | **7** | **5** |
| Residual cross-source duplicate groups | **0** | **0** |
| Documents with empty human fields | 80 | 50 |
| Rows with empty `aspect_valid` / `aspect_review_note` | 108 | 71 |
| Emotional gold documents | 0 | 0 |

Roots и blind worklists:

- Dev: `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-dev-v2`
  - `worklist.jsonl`, `annotation-blind.csv`
- Reserve: `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-test-reserve-v2`
  - `worklist.jsonl`, `annotation-blind.csv`
- Combined audit: `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-v2-comparison\comparison.json`
- Dedup/blank/checksum/protected-file verification: `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-v2-comparison\verification.json`

Каждый package содержит `candidates.jsonl`, `worklist.jsonl`, `annotation-rows.jsonl`, `provenance.jsonl`, `manifest.json`, `annotation-blind.csv`, `SHA256SUMS`. CSV имеет UTF-8 BOM и trailing пустые `aspect_valid,aspect_review_note`; source/dataset/CEDR/selection/retrieval/emotion-preannotation columns отсутствуют. `needs_adjudication=false`, `locked=false`, остальные human fields пустые.

## Broad cues и reserve exhaustion

Opt-in cues используются только для retrieval:

- surprise: `неожиданн*`, `внезапн*`, `вдруг`, `удивлени*`, `поразительн*`, `шок*`, `сенсаци*`;
- joy: `радост*`, `порадовал*`, `успешн*`, `побед*`, `рекорд*`, `впервые`, `удалось`, `наград*`, `праздник*`, `восхищени*`;
- disgust: весь прежний narrow regex плюс `безобрази*`, `позор*`, `вопиющ*`, `скандальн*`.

| Cue | Dev eligible / selected | Reserve eligible / selected |
|---|---:|---:|
| joy | 384 / 10 | 371 / 5 |
| sadness | 43 / 10 | 33 / 5 |
| fear | 69 / 10 | 58 / 5 |
| anger | 67 / 10 | 57 / 5 |
| surprise | 32 / 10 | 22 / 5 |
| disgust | 15 / 10 | **5 / 5** |
| natural random | 8692 / 20 | 8612 / 20 |

Первая попытка reserve с quota 10 остановилась до записи output: `ValueError: insufficient candidates for disgust: 5 < 10`. Read-only pool check показал **5 broad-disgust eligible против 1 narrow-disgust eligible**; это исчерпание eligible pool, а не near-dedup rejection. Финальный reserve manifest явно содержит `exhausted_broad_cues=["disgust"]` и `quota_deviation_from_default={default:10, actual:5}`. Новые keywords и перераспределение квот не применялись.

Broad keywords допускают false positives: например, `шок`, `победа`, `рекорд` или `скандальное` не доказывают соответствующую авторскую эмоцию. CEDR labels и retrieval methods остаются только в provenance/manifest; worklist/CSV не содержат эти hints. Требуется независимая human annotation.

## Dedup, references и five-pool disjointness

Независимый audit повторно вызвал raw/dedup helper для каждого фактического документа и сравнил IDs/spans с candidates. Manifest removal counts совпали: dev **112−105=7**, reserve **72−67=5**. После dedup не осталось mergeable two-row CABSAR/RuOpinionNE same-normalized-surface groups: **0 в каждом package**. Exact spans сохранены.

Dev reference scan содержал 4390 document rows, reserve — 4550 (+160 от dev candidates+worklist). Reserve references явно включают dev `candidates.jsonl` и `worklist.jsonl` (а также остальные dev JSONL в inventory). Внутренние reference leakage counts обоих manifests: 0 exact/normalized/ID/near overlaps.

Combined comparison охватывает primary, v1 dev, v1 reserve, v2 dev, v2 reserve. Все **10 пар** имеют **0 ID / exact / normalized / near overlaps** при character 5-gram Jaccard threshold 0.85:

| Pair | Pairs checked | Max Jaccard |
|---|---:|---:|
| primary / v1 dev | 6400 | 0.138298 |
| primary / v1 reserve | 6400 | 0.114286 |
| primary / v2 dev | 6400 | 0.094650 |
| primary / v2 reserve | 4000 | 0.115385 |
| v1 dev / v1 reserve | 6400 | 0.155556 |
| v1 dev / v2 dev | 6400 | 0.096045 |
| v1 dev / v2 reserve | 4000 | 0.137931 |
| v1 reserve / v2 dev | 6400 | 0.090278 |
| v1 reserve / v2 reserve | 4000 | 0.113208 |
| v2 dev / v2 reserve | 4000 | 0.103030 |

Comparison был записан дважды с одинаковыми bytes/SHA-256. Verification дополнительно проверил blank fields/flags, CSV headers/BOM, selection methods, manifest counts, все checksum entries и protected files.

## Deterministic rebuilds и SHA-256

Dev и reserve были пересобраны с теми же inputs/flags и повторным blind export. Результат: **7/7 files identical для каждого package**. Воспроизводимость относится к неизменным source/reference caches, builder и aspect configs; добавление cached JSONL позднее может детерминированно изменить references/selection.

### Dev-v2

| File | SHA-256 |
|---|---|
| `candidates.jsonl` | `4ae5386d53bdc7137c3d3beecdf4096243c1b1282f791a02ccca2052aaa3defe` |
| `worklist.jsonl` | `abd3911bd242873508192d35a595fb00653db2fd3a4a92f7260cd823892e0634` |
| `annotation-rows.jsonl` | `eacbcf7046e1429212439915a1ef63e2b6f9e9a1ae7df70ff2ea41642c9c34b2` |
| `provenance.jsonl` | `ac335fc583c636e6bebe795c856da3f0ccf866a035806cb0cccb123d60e89fc5` |
| `manifest.json` | `a6831aa1a0b0f93c3793f2da27496c3876969a81bba582c7d1234ce1c16d6a5a` |
| `annotation-blind.csv` | `bb373aea9a736b77f970c1f259b75773ce075e10bfa5f765662138a49e761de9` |
| `SHA256SUMS` | `1cc8b33e4dd9ca3b1d868e5fcc41d52f63399f9117a067f509de8d1493f42a59` |

### Reserve-v2

| File | SHA-256 |
|---|---|
| `candidates.jsonl` | `c831bdb470b2f97ae94ade1dd8f5cdd5dba32eefbb291b5cc1eb14a99e1f52e6` |
| `worklist.jsonl` | `9410aec1e712efb5eebd5af2db9deaa19b4a368966b9c0bb5ce906d305aa5117` |
| `annotation-rows.jsonl` | `9f6c30de1ace3c00f42e7bc381a18cfd9deb2d00461b9ed2db3c0c939a5432c6` |
| `provenance.jsonl` | `4414c3650b8f07b02d31cde18f9a219c7870b431d269b34a2c3fd514837394d9` |
| `manifest.json` | `dd41308cf30a9509f5663187865b780b657da150f12b33db299ccc8d3264884e` |
| `annotation-blind.csv` | `4f3c767edd219ffbd4247f0633579541111bd1df283a4bb648879df57c3c4029` |
| `SHA256SUMS` | `29d605f0f3c168f577ef53416a7a07435b74b7c80efa9cf48598bef4775a5af4` |

Combined `comparison.json`: `9c264734a764ca1583e93a49078d805839327907b8cedcf07012b43731064ad0`.

`verification.json`: `c7285ec78333c71433186caeabd269df87703e61368e6aaa3778897e9a4a504c`.

## TESTS / RESULTS

TDD red был зафиксирован для `broad_keyword_cues`, `aspect_review_fields`, CSV export и quota metadata (`TypeError`/`KeyError` до реализации). После каждого minimal implementation slice соответствующий regression стал зелёным.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_seven_class_pilot.py tests/test_annotation_pool.py tests/test_entity_dedup.py -q -p no:cacheprovider
# 18 passed in 0.63s

.\.venv\Scripts\python.exe -m py_compile tools/build_seven_class_pilot.py tools/build_annotation_pool.py tests/test_seven_class_pilot.py tests/test_annotation_pool.py
# exit 0

.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
# 136 passed, 1 skipped in 2.44s
# SKIPPED tests/test_real_smoke.py: set ABSA_REAL_SMOKE=1 for local q4_K_M inference
```

Skip — ожидаемый opt-in real-inference test; он специально не включался. Два ad-hoc direct-script запуска (blind exporter и audit) завершились `ModuleNotFoundError: tools`; они не засчитаны как verification. Исправленные вызовы через `python -m tools.build_annotation_pool` и `PYTHONPATH=<workspace>` прошли. Начальный reserve quota-10 run также не засчитан как финальный build; его exhaustion evidence зафиксирован выше.

Protected audit после всех операций: **40/40 files unchanged** в primary pilot, v1 dev, v1 reserve, human-pilot, human-clean и preannotation roots. Production hashes остались равны task-106 report:

- `src/absa_emotion/aspects.py`: `bf24f7e78fcc6f7b6daee2d7586dc5a006c18a83e925c6acc031e891e7778214`
- `src/absa_emotion/pipeline.py`: `acd143cf029da6dc7eb8b16e4e000e4eaaeaa729cf2f7ae558d3d2f588a230b2`
- `src/absa_emotion/cli.py`: `ba0c10f10c97ad8d9cfc8a9375e442ad7f8574c7f07d690426d4601f3ee11242`

## BLOCKERS / residual risks

- **Blockers: нет.** Reserve quota deviation согласован и задокументирован; для будущего 80-doc reserve при текущих references/cues потребуется отдельное решение о новых источниках или правилах.
- Broad keyword retrieval не является emotion/ABSA gold и имеет false positives. Class balance/quality не оценивались до human review.
- Aspect candidates и spans — lexicon/helper output, не gold aspects. `aspect_valid` и `aspect_review_note` предназначены для последующей человеческой проверки.
- Character 5-gram Jaccard не отсеивает все semantic paraphrases. Исключения ограничены доступными local cached JSONL rows с top-level `document_id`/`text`.
- Git executable недоступен, поэтому `git status/diff` не выполнялись. Финальный scoped source review, hashes и tests выполнены напрямую; незапрошенные production/pool changes не обнаружены.
