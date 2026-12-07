# Go auxiliary trainer (task-124)

Дата: 2026-11-28.

## STATUS

**DONE — trainer tooling, actual-data dry-run и bounded invented smoke только. FULL TRAINING НА 2 800 ROWS НЕ ЗАПУСКАЛОСЬ.**

Human `quality-review-human.csv` отсутствует, поэтому full training остаётся заблокированным. News dev/test-reserve/locked не читались и не использовались для fitting, early selection или evaluation. Production `src/`, config, существующие pools и исходный auxiliary package не изменялись.

## CHANGES / CONTRACT

- `tools/train_go_auxiliary.py` — research-only CLI и минимальная обёртка над существующим `tools/train_aspect_encoder.py`; существующие last-2, mean-pool, checkpoint и inference/server модули не редактировались.
- `tests/test_train_go_auxiliary.py` — 17 synthetic tests для public data/split/quality-gate/CLI/smoke seams, без torch в project `.venv`.
- Входной gate: ровно семь canonical labels, 400 rows/class, nonempty unique IDs, unique NFKC/whitespace/casefold-normalized texts, locked rows отклоняются. JSONL и CSV ошибки не молча пропускаются.
- Deterministic split: SHA-256 rank `(seed, class, id)`, seed `go-auxiliary-r9-v1`; первые 50/class идут в `aux_dev`, остальные 350/class — в `fit_train`. Порядок исходного JSONL на результат не влияет; split IDs disjoint.
- Full mode требует одновременно явный `--allow-training` и `quality-review-human.csv`: ровно 24 matching unique source rows, оба поля `human_label_correct` и `human_translation_ok` заполнены `yes` или `no` в каждой row. `yes/no` — решения человека, не автоматическая quality PASS. Missing/blank/invalid/unknown/duplicate/mismatched review блокируется structured JSON error до import trainer/model.
- Best epoch выбирается существующим trainer только по `aux_dev` macro-F1, затем minimum supported-class recall. CLI не принимает news dev/reserve путь.
- Model contract reuse: cached mmBERT, layers 20/21 + head, mean pool по `attention_mask`, batch 1, seq 256, `padding=max_length`, FP32 без autocast, AdamW `lr=1e-4, foreach=False`, gradient accumulation, fixed seed. Checkpoint format остаётся `aspect-encoder-last2-v1`.

Source/test SHA-256:

```text
83d043afd2e0c8bc3940dd3d44559145bde6dcfade64155a20d5357323f73a9a  tools/train_go_auxiliary.py
17596554113ca4bcd46665880477c682bfd3575b68150d784a0939b34bbfbc62  tests/test_train_go_auxiliary.py
```

## ACTUAL TRAIN.JSONL DRY-RUN — NO TRAINING

Команда:

```powershell
.\.venv\Scripts\python.exe tools/train_go_auxiliary.py `
  --train 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary\train.jsonl' `
  --dry-run
```

Exit `0`, `status=DRY_RUN_PASS_NOT_TRAINING`, `training_run=false`, `quality_claim=false`, `news_dev_or_reserve_used=false`.

| Проверка | Фактический результат |
|---|---|
| Input | 2 800 rows, ровно 400 для каждого из 7 классов |
| Input SHA-256 | `da80f459a6819961a55ede78e6ab86b6a23fc570f1e63a252f9eeb3795b9b415` |
| fit_train | **2 450 = 7 × 350** |
| aux_dev | **350 = 7 × 50** |
| fit_train canonical-rows SHA-256 | `36de5d9893cf23e851a97c325bbebc62d0a868a88fe0e0d72f90aab67bff2b2a` |
| aux_dev canonical-rows SHA-256 | `78f7f91ec04b440ce8c93bf1b132bd514019d5e61fb20751904d12bfadb3257c` |
| Human review | `PENDING`, `training_allowed=false` |

Dry-run только читает input и печатает JSON; split files и model artifacts не создаются.

## QUALITY GATE — ACTUAL MISSING REVIEW

Тот же actual input запускался с `--allow-training`, cached model path и отдельным output path `runtime\encoder\go-auxiliary-full-training-NOT-RUN`. Результат: **ожидаемый exit 1**, model не загружалась, output directory не создана:

```json
{"status":"ERROR","error":{"code":"QUALITY_REVIEW_INCOMPLETE","message":"quality review is incomplete: missing C:\\Users\\nikki\\AppData\\Local\\absea-emotion\\runtime\\encoder\\go-auxiliary\\quality-review-human.csv"}}
```

Отсутствие `--allow-training` также покрыто test и даёт `TRAINING_ALLOW_FLAG_REQUIRED`. Это были gate checks, не training runs.

Protected auxiliary hashes после всех проверок совпали с task-122/123:

```text
train.jsonl         da80f459a6819961a55ede78e6ab86b6a23fc570f1e63a252f9eeb3795b9b415
quality-review.csv  def8cb1c475d774ef0d9575827340ca4079b8f5fbbc0abc2ab838ccb00f81510
manifest.json       16ef7eb620b1f1ae26e5c92c490fbd7f839620781b3e30d2cfceb6b9419ad6b5
```

## BOUNDED INVENTED SEVEN-CLASS SMOKE

Использованы ровно **7 новых invented examples, по одному каждого canonical класса**: 6 fit + 1 invented dev (`neutral`). Это не corpus/human gold. Gradient accumulation 7 позволил обработать все 6 fit rows перед единственным optimizer step; один dev forward проверил eval seam. Neutral train weight равен нулю из-за deliberately held-out neutral — существующий safe zero-support path.

```powershell
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
$env:HF_HUB_DISABLE_TELEMETRY='1'
$env:TOKENIZERS_PARALLELISM='false'
& 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\venv\Scripts\python.exe' tools/train_go_auxiliary.py `
  --smoke `
  --model-dir 'C:\Users\nikki\AppData\Local\absea-emotion\cache\models\ru-jev\526577b4d3643b6c4796f753d76b8a197d7868b7' `
  --output-dir 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary-trainer-smoke' `
  --epochs 1 --max-steps 1 --gradient-accumulation 7 --seed 124
```

Exit `0`; наблюдения:

- `status=INVENTED_SMOKE_PASS_NOT_QUALITY`, `quality_claim=false`, `corpus_training=false`, `locked_used=false`, `news_dev_or_reserve_used=false`;
- **1 epoch, 1 optimizer step**, last-2+head, **10 035 463 trainable parameters**;
- torch `2.8.0+cu128`, transformers `5.22.1`, NVIDIA GeForce RTX 4050 Laptop GPU;
- peak reserved **1 457 520 640 bytes**;
- base model SHA-256 `7e07664cf8bb677a9285a034c73920cc96853c0aebdc885e10e3b98812e3596d`;
- `candidate_gate_eligible=false`; one-example invented dev не является quality estimate или model-selection evidence.

### Smoke artifacts / existing inference compatibility

```text
C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary-trainer-smoke\changed-weights.safetensors
C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary-trainer-smoke\config.json
C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary-trainer-smoke\manifest.json
```

| Artifact | SHA-256 |
|---|---|
| changed-weights.safetensors | `3636725579c31b04e279f857bf5ae3b3828babf7073f1e24eaff8e87c4bc9dab` |
| config.json | `022864775b3096a1d6c39aa60814fe27ca37bb786a51dff6ccb19558a4a5f64e` |
| manifest.json | `9906de4ca04d3841540432ebd4fcb27bc21b6664af7bfe505a89bad9bf6eadfd` |

Isolated assertion/load command проверила exact 3 files, hashes, manifest bounds, **14 tensors = 12 backbone tensors только layers 20/21 + 2 head tensors**, затем загрузила checkpoint через неизменённый `AspectEncoderInference.load` и выполнила one-new-invented-input prediction. Результат: `ARTIFACT_AND_EXISTING_INFERENCE_PASS_NOT_QUALITY`; probability sum корректна. Adapter/server code не потребовался и не изменялся. Prediction label не является качеством.

После run: DSH background jobs — none; NVIDIA compute apps — пусто; `nvidia-smi` — **0 MiB / 6141 MiB**. Процессы/servers не оставлены.

## TESTS / RESULTS

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_train_go_auxiliary.py -q -p no:cacheprovider
# 17 passed in 0.20s

.\.venv\Scripts\python.exe -m py_compile tools/train_go_auxiliary.py tests/test_train_go_auxiliary.py
# exit 0, no output

.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
# 200 passed, 1 skipped in 3.21s
# SKIP tests/test_real_smoke.py: set ABSA_REAL_SMOKE=1 for local q4_K_M inference
```

TDD RED evidence: initial collection получил expected `ModuleNotFoundError`; quality-gate и smoke seams также начинались с missing-import RED. CLI gate RED выявил отсутствующий `run_training`; реализация поставила review validation до lazy trainer import, после чего missing-review test стал PASS. Все финальные команды выше выполнены после последнего code change.

## LIMITATIONS / BLOCKERS

1. **Blocker full training:** человек ещё не заполнил 24-row `quality-review-human.csv`. Для tooling/dry-run/smoke blockers нет.
2. Full 2 800-row fitting, sustained memory, resume и реальное aux_dev checkpoint selection намеренно **NOT RUN**; реализация проверена synthetic gates и одним optimizer step, но это не доказательство sustained full-run stability.
3. Noisy machine-translated comment labels не стали ABSA/human gold. News transfer, macro-F1, per-class quality, calibration, P2 comparison и auxiliary/no-auxiliary comparison не оценивались.
4. Smoke проверяет только mechanics; его один invented dev и любое predicted label нельзя использовать как quality claim или candidate selection.
5. Будущая оценка на blind news dev должна быть отдельным разрешённым этапом после training decision; она не использовалась здесь для early selection.
