# R9 disjoint blind dev-pool и test-reserve (task-92)

## STATUS

**DONE для task-92.** Фактически созданы два независимых candidate packages по **80 документов** с пустыми human fields и blind CSV. Dev собран первым, затем reserve; reserve manifest содержит четыре dev JSONL среди references. Combined primary/dev/reserve audit и повторные deterministic builds завершились успешно.

Это **unannotated candidates**, не emotional gold и не фактический train/dev/test split. `test-reserve` — только имя candidate package; locked designation, P2/LLM inference, preannotation, quality metrics, обучение и сеть не выполнялись. Primary pilot/preannotation, production `src`, `config`, README и DELIVERY-PLAN не изменялись.

Единственный внешний test blocker: полный нефильтрованный pytest останавливается на collection незавершённого trainer task-94 (`tests/test_train_aspect_encoder.py` импортирует отсутствующий `tools.train_aspect_encoder`). Этот чужой scope не изменялся; результат полного оставшегося offline suite приведён ниже.

## Minimal implementation

- `tools/build_seven_class_pilot.py`: добавлен optional `seed=SEED` в public `build_package(...)`, deterministic rank/output order и CLI `--seed`. Default остаётся `seven-class-pilot-r9-v1`; существующие вызовы без seed совместимы.
- `tools/build_annotation_pool.py`: добавлены `export_blind(...)` и `compare_packages(...)` с CLI. Экспорт использует существующий `safe_csv_text`; comparison повторно использует NFKC normalization и character 5-gram Jaccard существующего builder.
- `tests/test_seven_class_pilot.py`: custom seed меняет selection, default seed остаётся прежним.
- `tests/test_annotation_pool.py`: synthetic blind CSV/BOM/formula guard/canonical JSONL и deterministic disjoint comparison.

Canonical JSONL не получает spreadsheet prefixes: UTF-8 без BOM, sorted keys, compact separators, LF. `annotation-blind.csv` создаётся только в двух новых packages; protected primary CSV не создавался.

## Output paths и фактические counts

| Показатель | Blind dev | Test reserve |
|---|---:|---:|
| Seed | `seven-class-blind-dev-r9-v1` | `seven-class-test-reserve-r9-v1` |
| Documents / unique IDs / unique normalized texts | 80 / 80 / 80 | 80 / 80 / 80 |
| Enriched / natural random | 60 / 20 | 60 / 20 |
| joy / sadness / fear / anger / surprise / disgust retrieval cues | 10 / 10 / 10 / 10 / 10 / 10 | 10 / 10 / 10 / 10 / 10 / 10 |
| CEDR / CABSAR / RuOpinionNE-2024 | 65 / 3 / 12 | 61 / 1 / 18 |
| Aspect candidates | 1052 | 1043 |
| Mentioned aspect candidates / mentions | 95 / 96 | 91 / 92 |
| Annotation JSONL rows / blind CSV rows | 95 / 95 | 91 / 91 |
| Documents with empty human fields | 80 | 80 |
| Annotation rows with empty human fields | 95 | 91 |
| Emotional gold documents | 0 | 0 |

Roots:

- Dev: `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-dev-pool`
- Reserve: `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-test-reserve`
- Combined audit: `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-comparison\comparison.json`

Каждый новый package содержит `candidates.jsonl`, `worklist.jsonl`, `annotation-rows.jsonl`, `provenance.jsonl`, `manifest.json`, `annotation-blind.csv`, `SHA256SUMS`.

## Blind human CSV

CSV содержит только mentioned document×aspect rows и поля:

`document_id,text,aspect_id,label,aspect_type,aspect_mentions,sentence_evidence,author_emotion_label,needs_adjudication,annotator_id,verified_at,second_annotator_id,agreed,locked,human_notes`.

Source/CEDR/retrieval/selection metadata и emotion preannotation fields отсутствуют. Во всех фактических rows `author_emotion_label`, `annotator_id`, `verified_at`, `second_annotator_id`, `agreed`, `human_notes` пустые; `needs_adjudication=false`, `locked=false`. CSV имеет UTF-8 BOM. Formula guard применяется только к свободным CSV fields (`text`, `label`, `aspect_mentions`, `sentence_evidence`, `human_notes`) и не изменяет canonical JSONL, IDs или predefined/boolean fields.

Read-only фактический audit пересериализовал все четыре JSONL каждого package и сравнил bytes, проверил CSV BOM/fields/formula cells, blank human fields/flags и checksums. Результат: canonical JSONL=true и BOM CSV=true для обоих; по **6 checksum entries** проверено в каждом (SHA256SUMS сам себя не хэширует).

## References и combined disjointness

Dev reference scan содержал 3902 document rows. После создания dev reserve scan содержал 4062 rows: увеличение ровно **160** соответствует dev candidates+worklist. Reserve `references.files` явно включает:

- `seven-class-blind-dev-pool\candidates.jsonl`
- `seven-class-blind-dev-pool\worklist.jsonl`
- `seven-class-blind-dev-pool\annotation-rows.jsonl`
- `seven-class-blind-dev-pool\provenance.jsonl`

Annotation rows без top-level text и provenance без текста участвуют в inventory, но не добавляют text reference rows.

Оба новых manifest сообщают 0 exact/normalized/available-ID/near-reference overlaps и 0 near pairs внутри package при threshold 0.85. Независимый combined audit перепроверил primary/dev/reserve:

| Pair | Pairs checked | ID | Exact | Normalized | Near ≥0.85 | Max Jaccard |
|---|---:|---:|---:|---:|---:|---:|
| primary vs dev | 6400 | 0 | 0 | 0 | 0 | 0.13829787234042554 |
| primary vs reserve | 6400 | 0 | 0 | 0 | 0 | 0.11428571428571428 |
| dev vs reserve | 6400 | 0 | 0 | 0 | 0 | 0.15555555555555556 |

Combined audit также перечитывает counts/hashes и human blanks. Его повторный запуск дал тот же SHA-256: **REPRODUCIBLE=true**.

## Deterministic rebuild evidence

Dev был пересобран до создания reserve; reserve — после создания dev. Для каждого pool сравнены before/after SHA-256 всех семи files, включая blind CSV и SHA256SUMS: **7/7 identical, REPRODUCIBLE=true**. Primary при rebuilds не использовался как output.

Combined `comparison.json` также записан дважды с одинаковым hash. Как и раньше, воспроизводимость относится к неизменным source/reference caches, builder и aspect configs; добавление новых cached JSONL позднее может детерминированно изменить reference inventory/selection.

### Dev SHA-256

| File | SHA-256 |
|---|---|
| `candidates.jsonl` | `2af86b6d266d038d300041cd3c6eee94e9a6303c200bed5dcfd2c86feebc630b` |
| `worklist.jsonl` | `be158269aeb806a090efdae8b8cb2baf9ffcd56a7ffa33b8c18c7d7258093c92` |
| `annotation-rows.jsonl` | `b386da1e5bd8b6748359223edb5b743386d41d139debadae1c7f1f253ea2eebb` |
| `provenance.jsonl` | `69accca2c8f235b29791a9f2f9bc94561fce81edfdadcac271ee66d6c25e54d2` |
| `manifest.json` | `99b4c69f7133e6bad3172f2b9f6ab952fd2717fa4c5f2ee66187a717de0f19d5` |
| `annotation-blind.csv` | `3132dc8f12a5edefd4e4afef4d5a04008ef8cc71c2b3634de4c06e716ea01f4e` |
| `SHA256SUMS` | `7098c6c04b0621d63dfe07e5b2e4832a03c73cd0ff6c6682d41ceeb32573d3b9` |

### Reserve SHA-256

| File | SHA-256 |
|---|---|
| `candidates.jsonl` | `a52de772be3fac22d5c984ae9db913563c550f1de7be16cb93ebd588e2ecee4b` |
| `worklist.jsonl` | `f4dcc322e958afc5a0c1dccffe8626f4742880ff05e52264cb8c883e6e27c8c9` |
| `annotation-rows.jsonl` | `ab73328da5cb041af2705d605ea6a3b19a15feb62ab941b56dfd2f2897f00f74` |
| `provenance.jsonl` | `dd8102d13431df704dc99ff55a8bdccb95f76c49f1d67c460663734bd49ee176` |
| `manifest.json` | `a19154bf5acd83be600b3cf01cb3022e273b007d095a369da789812706bfeb9f` |
| `annotation-blind.csv` | `314195fd07a2ce714e4a7ae97f74787c5015997bde58c4bc79fd2ddd488f6863` |
| `SHA256SUMS` | `66b816bba4b385abf8437f78cfa3136a01fcaabf58aa8be83c9d220baf3298b4` |

Combined `comparison.json`: `0612706f754ea6a8dcbd17502a4c8849b135a3f892c71d63f5d0bce1c00decd9`.

Protected audit после всех builds/comparisons: **16/16 files unchanged** — шесть primary pilot files и десять preannotation files совпали с исходными SHA-256.

## Tests / observed results

TDD red до реализации:

```text
test_custom_seed_changes_selection_without_changing_default
TypeError: build_package() got an unexpected keyword argument 'seed'

tests/test_annotation_pool.py
ModuleNotFoundError: No module named 'tools.build_annotation_pool'
затем ImportError: cannot import name 'compare_packages'
```

Focused regressions после implementation и после final comparison tweak:

```text
.\.venv\Scripts\python.exe -m pytest tests/test_seven_class_pilot.py tests/test_annotation_pool.py -q -p no:cacheprovider
6 passed in 0.37s
```

Фактические builder/export/comparison CLI завершились exit 0. Combined status=PASS; все pair overlap counts=0. Два ad-hoc запуска audit не засчитаны как verification: первый получил PowerShell quoting SyntaxError, второй запуск temporary script без PYTHONPATH получил ModuleNotFoundError. Исправленный read-only запуск с `PYTHONPATH=<workspace>` завершился PASS; temporary script удалён.

Полный offline suite был запущен без inference:

```text
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
ERROR collecting tests/test_train_aspect_encoder.py
ModuleNotFoundError: No module named 'tools.train_aspect_encoder'
```

Это внешний незавершённый task-94 scope. Полный оставшийся suite без только этого файла:

```text
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --ignore=tests/test_train_aspect_encoder.py
78 passed, 1 skipped in 1.32s
SKIPPED tests/test_real_smoke.py: set ABSA_REAL_SMOKE=1 for local q4_K_M inference
```

## BLOCKERS / residual risks

1. Нефильтрованный full suite остаётся заблокированным чужим missing trainer module; task-92 tests и весь остальной offline suite проходят. Trainer scope не изменялся и не ожидался.
2. Retrieval cues не являются ABSA/emotion gold. Требуется независимая human annotation; никакие class quality/yield выводы не делались.
3. Character 5-gram Jaccard не отсеивает все semantic paraphrases. Исключения ограничены доступными local cached JSONL rows с top-level `document_id`/`text`.
4. Aspect mentions — lexicon candidates, не gold aspects. Human reviewer должен проверять spans/evidence и при необходимости исправлять aspects.
5. Split creation, locked evaluation, preannotation, model inference и quality evaluation намеренно не выполнялись. Фоновые процессы task-92 не запускались.
