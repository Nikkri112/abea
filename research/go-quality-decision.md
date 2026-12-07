# Go auxiliary stop/go quality decision (task-126)

Дата: 2026-11-28.

## STATUS

**DONE — deterministic decision CLI и trainer gate реализованы и проверены synthetic/actual gate-only запусками. FULL TRAINING НЕ ЗАПУСКАЛОСЬ.**

Фактический `quality-review-human.csv` отсутствует. Поэтому фактический `quality-decision.json` не создавался, `training_allowed=true` для реальных данных не выдавалось, model/trainer не загружались. Dataset, pools, production `src/` и существующие auxiliary artifacts не изменялись.

## CONTRACT

### Предрегистрированные пороги

Пороги являются фиксированными константами CLI и не выводятся из человеческих ответов:

| Gate | PASS condition |
|---|---:|
| Overall `label_correct` | `yes / 24 >= 0.75` |
| Overall `translation_ok` | `yes / 24 >= 0.75` |
| `disgust.label_correct` | `yes / reviewed disgust rows >= 0.50` |
| Каждый другой reviewed class `label_correct` | `yes / reviewed class rows >= 0.50` |

Текущий стратифицированный review: 24 rows — `disgust=12`, `surprise=4`, `anger=4`, `neutral=4`. Для overall порогов это минимум 18/24 `yes`; для per-class — 6/12 и 2/4 соответственно. Пороги inclusive: значение ровно на границе проходит.

### Входная валидация

`tools/evaluate_go_quality_review.py` повторно использует существующий `validate_quality_review`:

- ровно 24 unique `source_id`, каждый обязан существовать в `train.jsonl`;
- `ru_text` и `source_label` обязаны точно совпадать с source row;
- `human_label_correct` и `human_translation_ok` обязаны быть explicit `yes`/`no` в каждой row;
- missing/short/duplicate/unknown/mismatched/blank/invalid review даёт structured error и не создаёт decision.

Команда (paths можно переопределить):

```powershell
.\.venv\Scripts\python.exe tools/evaluate_go_quality_review.py `
  --train 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary\train.jsonl' `
  --quality-review 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary\quality-review-human.csv' `
  --output 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary\quality-decision.json'
```

Defaults: `quality-review-human.csv` и `quality-decision.json` рядом с `--train`.

### Deterministic decision

`quality-decision.json` имеет `schema_version=go-quality-decision-v1` и содержит:

- `status=PASS|FAIL`, boolean `training_allowed`, `failed_gates` и человекочитаемые `reasons` для каждого failed gate;
- overall/per-class yes/no counts и rates для обоих review fields, reviewed/unique row counts;
- все thresholds, SHA-256 и resolved paths обоих inputs;
- `decision_sha256`: SHA-256 canonical UTF-8 JSON всего decision без самого поля `decision_sha256`, с `sort_keys=true`, compact separators, `ensure_ascii=false`, `allow_nan=false`;
- `training_run=false`, `quality_claim=false`, `statistical_corpus_estimate=false`, `model_quality=false`.

Одинаковые input bytes и paths дают byte-identical pretty JSON при повторном запуске. Валидно вычисленный FAIL — успешная генерация decision (exit 0), но не разрешение обучения. Невалидный review — exit 1 без output.

### Trainer enforcement

`tools/train_go_auxiliary.py` принимает `--quality-decision`; default — `quality-decision.json` рядом с `--train`. Full mode теперь требует все условия:

1. явный `--allow-training`;
2. complete matching 24-row human review;
3. decision, равный по JSON value заново вычисленному deterministic decision для текущих train/review inputs;
4. `status=PASS` и `training_allowed=true`.

Это проверяется до lazy import model trainer. Ошибки:

| Состояние | Code |
|---|---|
| Missing review | `QUALITY_REVIEW_INCOMPLETE` |
| Missing decision | `QUALITY_DECISION_REQUIRED` |
| Unreadable decision | `QUALITY_DECISION_INVALID` |
| Stale/edited decision, changed inputs или contract mismatch | `QUALITY_DECISION_MISMATCH` |
| Корректный deterministic FAIL | `QUALITY_DECISION_FAILED` |

Полный PASS decision сохраняется в training manifest `quality_gate.decision`. Dry-run по-прежнему не требует review/decision и всегда имеет `training_run=false`, `training_allowed=false`.

## TESTS / OBSERVED RESULTS

TDD RED: первый actual-CLI test завершился ожидаемым `exit 2`, потому что `tools/evaluate_go_quality_review.py` отсутствовал. После реализации добавлены pass/fail/mismatch/determinism и trainer regressions.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_go_quality_decision.py tests/test_train_go_auxiliary.py -q -p no:cacheprovider
# 38 passed in 0.88s

.\.venv\Scripts\python.exe -m py_compile tools/evaluate_go_quality_review.py tools/train_go_auxiliary.py tests/test_go_quality_decision.py tests/test_train_go_auxiliary.py
# exit 0, no output

.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
# 221 passed, 1 skipped in 4.08s
# SKIP tests/test_real_smoke.py: set ABSA_REAL_SMOKE=1 for local q4_K_M inference
```

Synthetic observations:

- actual subprocess CLI PASS на inclusive boundaries: overall label/translation `18/24=0.75`, `disgust=6/12=0.50`; повторный run дал identical bytes и корректный recomputed hash;
- каждый reviewed class отдельно прошёл на ровно `0.50` при overall `0.75`;
- overall-only FAIL использует 7 `no` (`17/24=0.708333 < 0.75`); per-class FAIL, одновременный all-gates FAIL и reasons проверены;
- missing/short/duplicate/unknown/text-mismatch/blank/invalid review блокируются без decision file;
- trainer missing/FAIL/stale decision блокируется с указанными codes до model trainer и без output directory;
- PASS integration дошёл до существующего trainer seam с 2 450 fit и 350 aux-dev rows, но trainer был monkeypatched: **real fitting/optimizer/model loading не выполнялись**;
- existing dry-run, split, validation и invented-smoke unit regressions входят в focused/full PASS.

Фактический dry-run после изменений: exit 0, `DRY_RUN_PASS_NOT_TRAINING`, `training_run=false`, review `PENDING`, `training_allowed=false`, fit/aux-dev `2450/350`, train SHA-256 `da80f459a6819961a55ede78e6ab86b6a23fc570f1e63a252f9eeb3795b9b415`.

Фактические calculator и trainer `--allow-training` gate checks на actual `train.jsonl`: оба ожидаемо exit 1 с `QUALITY_REVIEW_INCOMPLETE` из-за missing `quality-review-human.csv`; decision и training output не созданы. Protected hashes до/после совпали:

```text
train.jsonl         da80f459a6819961a55ede78e6ab86b6a23fc570f1e63a252f9eeb3795b9b415
quality-review.csv  def8cb1c475d774ef0d9575827340ca4079b8f5fbbc0abc2ab838ccb00f81510
manifest.json       16ef7eb620b1f1ae26e5c92c490fbd7f839620781b3e30d2cfceb6b9419ad6b5
```

Changed source/test SHA-256:

```text
941889915f22c20c47295c0a9d80672339b18ee563c934203b3d4503ca2e1063  tools/evaluate_go_quality_review.py
b6e97d2a4de79e16a0deafd8467111fc64d161d661c1203f2c6463dd91471249  tools/train_go_auxiliary.py
c3e4c64f33bb05eb21aee10f7af1e44c85a81dffa5ee1dcf26a6c78ee101e1fc  tests/test_go_quality_decision.py
5abe28a21cdddffb15132e014ad95dcf96e3fbbceea8725b6f026296c3cdf087  tests/test_train_go_auxiliary.py
```

## LIMITATIONS / BLOCKERS

1. **Actual blocker:** человек ещё не заполнил 24-row `quality-review-human.csv`; фактического PASS/FAIL decision нет и full training остаётся запрещённым.
2. Это stop/go по малому stratified sample noisy auxiliary translations/labels, а не statistical corpus estimate и не model quality. Оно не доказывает ABSA/news transfer, macro-F1, calibration или per-class model quality.
3. Full fitting, sustained memory, resume и реальный aux-dev checkpoint selection не запускались. PASS synthetic integration использовал mocked trainer; новый real-model smoke также не запускался.
4. Изменение train/review bytes, paths или decision contract требует заново сгенерировать decision; stale decision намеренно блокируется.
