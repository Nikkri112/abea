# Bounded sentiment→emotion experiment (task-136)

Дата: 2026-11-28.

## STATUS

**BLOCKED — operational STOP on the exact first sentiment-pretrain command.** Isolated CLI завершился exit `1` с contract error до загрузки torch/модели и до создания checkpoint:

```json
{"status":"ERROR","message":"epochs must be in [1,20] and max_steps in [1,100]"}
```

Заданный протокол требует `--max-steps 500`, но `tools/train_aspect_encoder.py:246-247` принимает только `max_steps` в `[1,100]`. Эксперимент не повторялся; hyperparameters, trainer и experiment protocol не изменялись; fallback не использовался.

Фактического обучения не было. Sentiment checkpoint, clean77 split, no-aux/aux emotion checkpoints и blind-dev predictions не созданы. Accuracy, supported macro/per-class F1, ECE, neutral false-emotion, aspect F1 и latency для no-aux/aux: **NOT_AVAILABLE**. Quality stop/go и improvement не заявляются; operational decision — **STOP** по явному условию задачи. All-7 claim не делается.

## CHANGES

Production, tools, tests, datasets, clean77, dev-v2, frozen gold/P2, test-reserve и old locked не изменялись и не запускались. Repo change ограничен этим report. Создан новый external evidence package:

`C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\sentiment-emotion-experiment`

- `run-config.json` — точные argv, offline env и зафиксированный training contract первой команды;
- `failure.json` — exit code, exact stderr, source location и подтверждение отсутствия retry/fallback/downstream runs;
- `runtime.json` — фактические Python/torch/transformers/CUDA/device и SHA-256 trainer, base model/config, sentiment fit/dev/manifest;
- `manifest.json` — blocked status, не выполненные stages и фактический full-suite result;
- `SHA256SUMS` — hashes четырёх evidence JSON files.

### Exact attempted command

```powershell
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
$env:HF_HUB_DISABLE_TELEMETRY='1'
$env:TOKENIZERS_PARALLELISM='false'
& 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\venv\Scripts\python.exe' tools/train_aspect_encoder.py `
  --model-dir 'C:\Users\nikki\AppData\Local\absea-emotion\cache\models\ru-jev\526577b4d3643b6c4796f753d76b8a197d7868b7' `
  --output-dir 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\sentiment-pretrain' `
  --train 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\aspect-sentiment\sentiment-fit.jsonl' `
  --dev 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\aspect-sentiment\sentiment-dev.jsonl' `
  --labels 'positive,negative,neutral' `
  --epochs 1 --gradient-accumulation 8 --max-steps 500 --seed 94
# SENTIMENT_PRETRAIN_EXIT=1
```

Trainer fixed contract в команде/коде: labels `positive,negative,neutral`, last-2+head, batch 1, seq 256, `padding=max_length`, truncation, FP32 без autocast, AdamW lr `1e-4`, gradient accumulation 8, one epoch, best epoch только по `aux_dev`. Ошибка возникает в начале `train()` на bounds validation, раньше runtime imports на строках 269-273; поэтому это не OOM и не частично выполненное обучение.

## TESTS / RESULTS

### Full offline suite

```powershell
Remove-Item Env:ABSA_REAL_SMOKE -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
# 254 passed, 1 skipped in 6.46s
# FULL_OFFLINE_SUITE_EXIT=0
# SKIPPED tests/test_real_smoke.py: set ABSA_REAL_SMOKE=1 for local q4_K_M inference
```

Skip — ожидаемый opt-in real-inference smoke; flag не включался. Дополнительно четыре evidence JSON успешно распарсены (`EVIDENCE_JSON_VALID=4`), все четыре entries из `SHA256SUMS` повторно проверены (`EVIDENCE_HASHES_MATCH=True`).

### Immutable inputs / runtime evidence

| Input | SHA-256 |
|---|---|
| `tools/train_aspect_encoder.py` | `cb68035bc9efbd994c76fbdc098c93c478fcd2083774613108c0f5cd2926b340` |
| sentiment-fit, 3 888 338 bytes | `b480da60303a375573a88fecb244a3f93363899b1d988fae81bde24d2705a461` |
| sentiment-dev, 1 732 098 bytes | `e3c56ef36997320ab3e09f1738551ec341ad91dc0f95c1cea4eaff77430e58c5` |
| sentiment dataset manifest | `e8c70c6d8607bfa4254c20cc0e209432dea9b18f7436055553b7ee52aa3771a7` |
| base `model.safetensors` | `7e07664cf8bb677a9285a034c73920cc96853c0aebdc885e10e3b98812e3596d` |
| base `config.json` | `6d5db4dab8e3d786011d3a32bcc82fee8e2536b7408dea420430f065f2d5cc50` |

Runtime inventory: Python `3.12.10`, torch `2.8.0+cu128`, transformers `5.22.1`, CUDA available, один NVIDIA GeForce RTX 4050 Laptop GPU, total memory `6 438 780 928` bytes. Inventory не является training run.

### Evidence package hashes

| File | SHA-256 |
|---|---|
| `run-config.json` | `81ab41db26e3268752d0b87b2a125c0d713f2e64aebb92a7c570ecb777012fde` |
| `failure.json` | `472a5ebc7c3eeb7f2344d43e32e797aa851b98731562fbd7fe175eb0af83d9e3` |
| `runtime.json` | `52a76b74100c8246e9a4a2f0d6c760fdd7be94f9e1dbd12965df101ccb84a644` |
| `manifest.json` | `f58e46c9a89258d3d2a891bb99f3fc4f8f52767b8f94dcbc79f253ab80e27868` |

### Process/artifact cleanup

Финальная проверка после suite и evidence validation:

```text
CHECKPOINT_DIR_sentiment-pretrain=False
CHECKPOINT_DIR_no-aux-emotion=False
CHECKPOINT_DIR_sentiment-plus-emotion=False
PYTHON_PROCESS_COUNT=0
EXPERIMENT_LISTENER_COUNT=0
NVIDIA compute apps: пусто
GPU memory: 0 MiB used, 5920 MiB free
DSH background jobs: none
```

Никакие процессы не оставлены; останавливать experiment processes не потребовалось, поскольку CLI завершился сам на validation.

## OUTPUT PATHS

- Report: `research/sentiment-emotion-experiment.md`.
- Evidence: `C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\sentiment-emotion-experiment\{run-config.json,failure.json,runtime.json,manifest.json,SHA256SUMS}`.
- Запрошенный checkpoint path `...\runtime\encoder\sentiment-pretrain` отсутствует; это подтверждённый результат ошибки, а не потерянный artifact.

## BLOCKERS

**Единственный конкретный blocker:** несовместимость утверждённого `max_steps=500` с действующим trainer guard `max_steps in [1,100]` (`tools/train_aspect_encoder.py:246-247`). Для продолжения нужен отдельно санкционированный contract/code change; он намеренно не выполнен в рамках stop-on-contract-error. До его принятия нельзя получить sentiment checkpoint, запустить два emotion variants или выполнить одно blind-dev сравнение без нарушения заданного протокола.
