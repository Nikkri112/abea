# R9 blind aspect acceptance importer (task-109)

## STATUS

**DONE: tooling + synthetic verification + read-only empty dev-v2 validation.** Создан отдельный stdlib importer для v2 `annotation-blind.csv`, canonical `annotation-rows.jsonl` и `candidates.jsonl`. Существующий assisted importer, production и raw candidate pools не изменялись. Фактический human import не выполнялся: dev-v2 пока не размечен, поэтому реальные accepted labels/class yield отсутствуют и не выдумывались.

## Public seam / CLI

```python
import_annotations(blind_csv_path, annotation_rows_path, candidates_path, output_dir)
```

```powershell
& '.\.venv\Scripts\python.exe' tools/import_blind_annotations.py `
  --blind-csv '<path>\annotation-blind.csv' `
  --annotation-rows '<path>\annotation-rows.jsonl' `
  --candidates '<path>\candidates.jsonl' `
  --output-dir '<empty-output-dir>'
```

Success: exit `0`, manifest JSON в stdout и пять deterministic files. Validation failure: exit `1`, один structured JSON object в stderr и никаких новых outputs. Незаполненные human fields дают `status=INCOMPLETE`, `error.code=annotation_import_incomplete`; остальные validation errors дают `ERROR/annotation_import_error`.

## Contract

1. `(document_id, aspect_id)` уникален в blind CSV и canonical JSONL. Их key sets должны совпадать точно. Candidate `document_id` уникален; каждый canonical document обязан существовать в candidates; canonical key set обязан точно совпадать с candidate aspects со `status=mentioned`. Duplicate candidate aspect keys, changed/missing/unexpected keys и missing documents отклоняются до записи.
2. Output `text` берётся только из joined candidate document. CSV `text`/spreadsheet escaping не используется. `mentions`, aspect/sentence spans и quotes сохраняются из canonical annotation row.
3. `aspect_valid`: пустое значение означает `accepted`; поддерживаются `accepted`, `rejected`, `needs_review`. Любое другое значение отклоняется. `locked=true` запрещено; output всегда содержит `locked=false`.
4. Для **каждой** raw row обязательны непустые `annotator_id` и `verified_at`, включая rejected/review/adjudication. Accepted без adjudication дополнительно требует canonical `author_emotion_label`. Accepted с `needs_adjudication=true` допускает пустой label; любой непустой label обязан быть одним из `joy/sadness/fear/anger/surprise/disgust/neutral`. Rejected/review не требуют emotion.
5. Каждый raw key маршрутизируется ровно в одну партицию: accepted+no adjudication → `human-verified.jsonl`; accepted+adjudication → `adjudication-queue.jsonl`; rejected → `rejected-aspects.jsonl`; needs_review → `aspect-review-queue.jsonl`. Silent drop и cross-partition duplication нет.
6. Human/review fields переносятся из CSV поверх копии canonical row; `aspect_valid` нормализуется, `needs_adjudication` становится boolean. Retrieval/source/preannotation hints никогда не подставляются как human labels и не участвуют в agreement/yield.
7. `class_yield` считается только по accepted rows в `human-verified.jsonl`. Adjudication/rejected/review labels в yield не входят. При нуле verified rows создаются zero counts для всех семи классов и пустой verified JSONL.

## Outputs / determinism

- `human-verified.jsonl`
- `adjudication-queue.jsonl`
- `rejected-aspects.jsonl`
- `aspect-review-queue.jsonl`
- `manifest.json`

JSONL rows сортируются по `(document_id, aspect_id)`. JSON object keys сортируются; UTF-8 без BOM, compact separators, LF, `ensure_ascii=false`. Повторный импорт тех же inputs даёт byte-identical все пять files. Manifest содержит raw/canonical/partition counts, source SHA-256 для трёх inputs, SHA-256 четырёх JSONL, `single_annotator=true`, `agreement=NOT_AVAILABLE`, `prelabel_agreement={status: NOT_AVAILABLE, reason: blind}`, `train_pool_only=true`, `splits_created=false` и отдельные false flags для dev/test/locked splits.

## TESTS / RESULTS

TDD red до создания module:

```text
ModuleNotFoundError: No module named 'tools.import_blind_annotations'
```

Synthetic tests используют только temporary documents/annotator/timestamp. Покрыты все четыре партиции, exactly-once key preservation, exact candidate text/canonical mentions, metadata во всех партициях, accepted label requirements, optional adjudication label, invalid status/emotion/lock, duplicate/missing/changed joins, missing documents, zero yield, no-prelabel/no-retrieval fallback, structured CLI и deterministic rerun.

Наблюдаемые команды:

```text
.\.venv\Scripts\python.exe -m pytest tests/test_import_blind_annotations.py -q -p no:cacheprovider
24 passed in 0.42s

.\.venv\Scripts\python.exe -m py_compile tools/import_blind_annotations.py tests/test_import_blind_annotations.py
exit 0

.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
160 passed, 1 skipped in 2.97s
SKIPPED tests/test_real_smoke.py: set ABSA_REAL_SMOKE=1 for local q4_K_M inference
```

Skip — ожидаемый opt-in real-inference test; сеть/inference не запускались.

## Фактический empty dev-v2 — read-only evidence

Inputs:

- `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-dev-v2\annotation-blind.csv`
- `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-dev-v2\annotation-rows.jsonl`
- `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-dev-v2\candidates.jsonl`

CLI фактически завершился exit `1` с structured stderr:

```json
{"error":{"code":"annotation_import_incomplete","message":"incomplete blind annotation at ('r9-0083340c2042e085aec086f8', 'ruopinionne-a161c46b482a82de'); missing=['author_emotion_label', 'annotator_id', 'verified_at']"},"status":"INCOMPLETE"}
```

Validation output path `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-dev-v2-import-validation-task-109` не существовал до запуска и не был создан после него. Следовательно, фактические human/adjudication/rejected/review/manifest outputs отсутствуют.

| Input | SHA-256 before = after |
|---|---|
| `annotation-blind.csv` | `bb373aea9a736b77f970c1f259b75773ce075e10bfa5f765662138a49e761de9` |
| `annotation-rows.jsonl` | `eacbcf7046e1429212439915a1ef63e2b6f9e9a1ae7df70ff2ea41642c9c34b2` |
| `candidates.jsonl` | `4ae5386d53bdc7137c3d3beecdf4096243c1b1282f791a02ccca2052aaa3defe` |

## BLOCKERS / residual risks

1. **Фактический import заблокирован только отсутствием human annotations** в dev-v2. Tooling acceptance выполнен; реальные class yield и дальнейшие data decisions требуют заполненного CSV.
2. `annotator_id`/`verified_at` проверяются на непустоту; identity registry и timestamp format вне scope.
3. Все validation завершается до первой записи, но несколько file writes не образуют транзакцию при внешнем I/O failure. Для реального import следует использовать пустой output directory; failed validation не удаляет ранее существовавшие files.
4. Это single-annotator train-pool importer, не agreement calculator, не P2 benchmark и не split/locked-evaluation/training инструмент.
