# Explicit max-100 sentiment→emotion pilot (task-138)

Дата: 2026-11-28.

## STATUS

**DONE — фактические training и один blind-dev comparison выполнены; quality decision: STOP.**

Aux показывает только небольшой наблюдаемый прирост supported macro-F1 относительно no-aux: `0.1682539683` против `0.1623471558` (`+0.0059068125`), при одинаковой accuracy `0.5233644860`. Оба варианта существенно ниже frozen P2: macro-F1 `0.5354882436`, accuracy `0.6168224299`. Никакого общего improvement или all-7 claim это не подтверждает. Hyperparameters и checkpoints после просмотра blind-dev не менялись; повторных runs не было.

**Явный truncation caveat:** sentiment pretrain остановлен на `max_steps=100` и gradient accumulation 8, то есть увидел **800 из 3 740 shuffled fit examples (21.390374%)**, а 2 940 examples не увидел. Это **не полная эпоха** и не silent fallback. Trainer history содержит epoch marker `1`, но stop произошёл внутри первого shuffled pass. Emotion variants, напротив, завершили все 4 epochs по 28 optimizer steps; max-100 там не был достигнут.

Blind-dev содержит 107 emotion aspects; supported classes: joy, sadness, fear, anger, surprise, neutral. **disgust support=0**, поэтому macro-F1 рассчитан только по шести supported classes; all-seven evaluation/claim отсутствует.

## CHANGES

Production source, tools, tests, configs, clean77 source, dev-v2, frozen gold/P2, test-reserve и old locked не изменялись. Repo change ограничен этим report. Созданы external checkpoints и self-contained evidence package:

`C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\sentiment-emotion-max100-experiment`

- `experiment-config.json` — фактические train/eval contracts, paths и explicit truncation;
- `manifest.json` — итоговый STOP, split/training/blind metrics и claim boundaries;
- `runtime.json` — isolated runtime, observed peak memory, exit codes и wall times;
- `training-validation.json` — exact 14-tensor checks, checkpoint hashes и paired-training assertions;
- `clean77-split/` — frozen fit/aux-dev JSONL, config, manifest и checksums;
- `blind-dev-comparison/` — input/run config, predictions/CSV, per-model reports, comparison, operational validation и run metadata;
- train stdout/stderr/exit logs;
- `SHA256SUMS` — 42 verified entries, включая evidence и все три checkpoint packages.

## TRAINING / SPLIT RESULTS

### 1. Explicit bounded sentiment pretrain

Actual CLI использовал existing isolated CUDA runtime и `tools/train_aspect_encoder.py`:

```text
--labels positive,negative,neutral --epochs 1 --max-steps 100
--gradient-accumulation 8 --seed 94
--train .../aspect-sentiment/sentiment-fit.jsonl
--dev .../aspect-sentiment/sentiment-dev.jsonl
--output-dir .../encoder/sentiment-pretrain-max100
```

Fixed contract: last-2+head, batch 1, seq256, padding=max_length, truncation, FP32 без autocast, AdamW lr=`1e-4`, foreach=false. Best checkpoint выбран только по sentiment aux_dev. Exit=`0`, optimizer steps=`100`, best epoch=`1`, full aux-dev rows=`1 629`.

| Sentiment aux-dev | Actual |
|---|---:|
| Supported macro-F1 | `0.5451260528111622` |
| Positive precision / recall / F1 | `0.683230 / 0.507692 / 0.582524` |
| Negative precision / recall / F1 | `0.666667 / 0.586357 / 0.623938` |
| Neutral precision / recall / F1 | `0.329630 / 0.613793 / 0.428916` |
| Peak reserved | `1 457 520 640 bytes` |
| Weights SHA-256 | `fbeb2ce846344ecfcd73615512036138b7934ffd359f6ed83f465c147dac15ab` |

Checkpoint имеет 12 backbone tensors layers20/21 и новую трёхклассовую head. Это auxiliary input, не emotion candidate и не доказательство transfer.

### 2. Один deterministic clean77 document-group split

До emotion training уникальные `document_id` отсортированы, перемешаны `random.Random(94)`; первые `floor(0.70*N)` groups назначены fit, остальные — aux_dev. Labels/metrics в assignment не использовались. Порядок rows внутри source сохранён.

| Check | fit | aux_dev | Total |
|---|---:|---:|---:|
| Documents | 25 | 11 | 36 |
| Rows | 51 | 26 | 77 |
| Fraction | 69.4444% docs / 66.2338% rows | 30.5556% docs / 33.7662% rows | 100% |

Document overlap=`0`, document×aspect overlap=`0`, deterministic reconstruction=PASS, exact trainer loader validation=PASS. Class counts:

| Split | joy | sadness | fear | anger | surprise | disgust | neutral |
|---|---:|---:|---:|---:|---:|---:|---:|
| fit | 3 | 2 | 2 | 9 | 0 | 1 | 34 |
| aux_dev | 0 | 5 | 3 | 4 | 0 | 0 | 14 |

Hashes: fit `09751202d615ea45774706fdc10011a16b95e8b40ca72f8af8af99a37c3e2075`; aux-dev `30af7be68ab502135020c2007688d26fb05b3a5c22cbd99604f77a6cb940b83f`; config `855694cda9f996ae0c837a507e94e9b19aba473e048729aa1d134ad6a2526a60`.

### 3. Paired no-aux / aux emotion fine-tune

Оба варианта использовали одинаковые fit/aux-dev hashes, seed=`94`, epochs=`4`, max_steps=`100`, accumulation=`8`, `allow_partial_classes=true` и тот же last-2+head contract. Aux дополнительно получил `init_checkpoint=.../sentiment-pretrain-max100`; загружена только backbone delta, sentiment head не копировалась, новая seven-class head создана отдельно.

| Result | no-aux | aux |
|---|---:|---:|
| Exit | 0 | 0 |
| Epochs / optimizer steps | 4 / 28 | 4 / 28 |
| Best epoch только по clean77 aux_dev | 3 | 3 |
| Best aux-dev supported macro-F1 | `0.3508771929824561` | `0.3508771929824561` |
| Supported aux-dev classes | sadness,fear,anger,neutral | sadness,fear,anger,neutral |
| Peak reserved, bytes | 1 457 520 640 | 1 457 520 640 |
| Weights SHA-256 | `e8b5e664e419537c290578d3c0bd262b6a717057826dcb845e27a1648694e26b` | `22d5fba3b2a269450ad93b80b95c320d85ece106f783febd4df12d017fd85449` |

Оба manifests: `PARTIAL_EXPERIMENT_NOT_ALL_7`, `candidate_gate_eligible=false`, `all_7_claim=false`. Exact safetensors validation подтвердила 14 tensors и head shape `[7,768]` у каждого emotion checkpoint.

## BLIND-DEV COMPARISON

### Protocol / operational evidence

Выполнен ровно один `analyze` для каждого checkpoint на одном frozen 80-document input через existing local `serve_aspect_encoder.py` и production CLI:

```text
--classification-context document --dedup-entities --timeout 180
no-aux: endpoint 127.0.0.1:11538, exit 0, wall 38 171.6007 ms
aux:    endpoint 127.0.0.1:11539, exit 0, wall 37 721.3952 ms
```

P2 не переинферился: использованы frozen saved P2 predictions с прежним sentence context. Один offline evaluation пересчитал no-aux, aux и P2 против frozen human gold; повторный P2 результат до enrichment точно совпал с ранее accepted baseline report.

Каждый encoder output: 80/80 schema-valid documents, 0 errors, 1 065 aspect keys, 108 mentioned aspect keys, 110 mentions; IDs/order совпадают с input и P2 candidate protocol. 11 protected input/source files сохранили before=after SHA-256. Test-reserve/old locked не использовались.

### Aggregate metrics

| Metric | no-aux | aux | frozen P2 |
|---|---:|---:|---:|
| Accuracy | `56/107 = 0.5233644860` | `56/107 = 0.5233644860` | `66/107 = 0.6168224299` |
| Supported macro-F1 (6 classes) | `0.1623471558` | `0.1682539683` | `0.5354882436` |
| ECE, 10 bins | `0.0968100576` | `0.1293158350` | `0.1950274180` |
| Neutral→false emotion | `2/53 = 0.0377358491` | `3/53 = 0.0566037736` | `12/53 = 0.2264150943` |
| Aspect exact F1 | `0.9954337900` | `0.9954337900` | `0.9954337900` |
| Aspect overlap F1 | `0.9954337900` | `0.9954337900` | `0.9954337900` |
| Latency p50, ms | `429.1774` | `433.4038` | `909.0223` |
| Latency p95, ms | `824.9781` | `751.8816` | `3102.0220` |

Aux−no-aux: accuracy `0`, macro-F1 `+0.0059068125`, ECE `+0.0325057774`, neutral false-emotion `+0.0188679245`. Aux−P2 macro-F1: `−0.3672342754`; no-aux−P2: `−0.3731410879`. Небольшие различия latency/calibration не отменяют STOP. Latency descriptive: P2 — сохранённый другой runtime и sentence context, encoder — новый local server и document context.

### Per-class precision / recall / F1

`N/A` означает undefined metric, а не ноль. Zero-support disgust исключён из macro average.

| Class | Gold support | no-aux P/R/F1 | aux P/R/F1 | P2 P/R/F1 |
|---|---:|---|---|---|
| joy | 8 | N/A / 0 / 0 | N/A / 0 / 0 | 0.625000 / 0.625000 / 0.625000 |
| sadness | 7 | N/A / 0 / 0 | N/A / 0 / 0 | 0.750000 / 0.428571 / 0.545455 |
| fear | 7 | N/A / 0 / 0 | N/A / 0 / 0 | 0.600000 / 0.428571 / 0.500000 |
| anger | 25 | 0.625000 / 0.200000 / 0.303030 | 0.600000 / 0.240000 / 0.342857 | 0.571429 / 0.480000 / 0.521739 |
| surprise | 7 | N/A / 0 / 0 | N/A / 0 / 0 | 0.333333 / 0.285714 / 0.307692 |
| disgust | **0** | N/A / N/A / N/A | N/A / N/A / N/A | 0 / N/A / 0 |
| neutral | 53 | 0.515152 / 0.962264 / 0.671053 | 0.515464 / 0.943396 / 0.666667 | 0.661290 / 0.773585 / 0.713043 |

Оба encoder варианта предсказывают только anger и neutral; joy/sadness/fear/surprise recall=`0`. Aux добавляет один anger TP, но также увеличивает anger FP и neutral FN; accuracy не меняется.

### Stop/go

Предварительно зафиксированное operational правило в `comparison.json`: GO требует macro-F1 выше P2, ненулевой recall у каждого gold-supported class и neutral false-emotion не хуже P2; aux дополнительно должен превзойти no-aux macro-F1 и не ухудшить его neutral false-emotion.

- `no_aux_go=false`: macro-F1 намного ниже P2 и четыре supported classes имеют zero recall.
- `aux_go=false`: несмотря на `+0.0059068125` к no-aux, macro-F1 намного ниже P2, четыре supported classes имеют zero recall, neutral false-emotion хуже no-aux.
- **Decision: STOP.** Нет оснований для candidate promotion, all-7 claim или дальнейшей настройки на этом dev.

## TESTS / RESULTS

```powershell
Remove-Item Env:ABSA_REAL_SMOKE -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
# 254 passed, 1 skipped in 6.91s
# FULL_OFFLINE_SUITE_EXIT=0
# SKIPPED tests/test_real_smoke.py: set ABSA_REAL_SMOKE=1 for local q4_K_M inference
```

Дополнительно: 15 evidence JSON parsed successfully; все три train exit files=`0`; exact checkpoint tensors/shapes и paired split/seed assertions PASS; P2 recomputation PASS; 42/42 `SHA256SUMS` entries повторно проверены.

Key evidence hashes:

| Artifact | SHA-256 |
|---|---|
| no-aux predictions | `c06d041ee0980175788dc96d728ceb4ee7dca8007f2063a23ee29068a244fd84` |
| aux predictions | `e39912acac0601fa224234d25553f8e3efe56981c7119c3e754cc263e70b780e` |
| frozen P2 predictions | `e090412c2b1e3f6b79bf660558066c3cd0fc88d8d68fdb2ad575ec0d41133663` |
| frozen gold | `578cc18a6c27398517eccaffd3a07adc6093e9639a0f2b1ad890e06ac7b31caf` |
| comparison.json | `a7b55e4b8f4a27c5ccdb9e81e983cef5f37f72509d15123ea054aab3dfe232cb` |
| experiment manifest.json | `5ad47791b3e3aceabd59bb2adb90800bf9af99f98261486127001b2ddc11f048` |
| SHA256SUMS | `2d41733771b69ee77216e4f620612aefe3fda8702311a5e7aab38f4683eb94aa` |

Runtime: Python `3.12.10`, torch `2.8.0+cu128`, transformers `5.22.1`, NVIDIA GeForce RTX 4050 Laptop GPU, 6 438 780 928 bytes total. Offline/local-files-only использовались для всех encoder runs.

После evaluation и full suite:

```text
PYTHON_PROCESS_COUNT=0
EXPERIMENT_LISTENER_COUNT=0 (ports 11538/11539)
NVIDIA compute apps: пусто
GPU memory: 0 MiB used, 5920 MiB free
DSH jobs: train/runtime completed; both servers killed; no running jobs
```

## OUTPUT PATHS

- Report: `research/sentiment-emotion-max100-experiment.md`.
- Evidence root: `C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\sentiment-emotion-max100-experiment`.
- Sentiment checkpoint: `C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\sentiment-pretrain-max100`.
- No-aux checkpoint: `C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\no-aux-emotion`.
- Aux checkpoint: `C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\sentiment-plus-emotion`.
- Final metrics: `...\sentiment-emotion-max100-experiment\blind-dev-comparison\{no_aux-report.json,aux-report.json,p2-report.json,comparison.json}`.
- Predictions: `...\blind-dev-comparison\{no-aux-predictions.jsonl,aux-predictions.jsonl}`.

## BLOCKERS / LIMITATIONS

**Runtime blockers: нет.** Все запрошенные training/inference/evaluation stages выполнены; quality verdict — STOP, а не operational blocker.

1. Sentiment pretrain намеренно усечён до 800/3 740 fit examples; результат нельзя сравнивать как полную эпоху или max-500 protocol.
2. Clean77 мал и несбалансирован; fit не содержит surprise, aux_dev не содержит joy/surprise/disgust. Это explicit partial experiment.
3. Blind-dev disgust support=`0`; четыре supported classes имеют zero recall у обоих encoder variants. Supported macro-F1 не является all-seven quality estimate.
4. Одно descriptive blind сравнение без нового independent dev/statistical acceptance; небольшая aux−no-aux разница не обобщается как improvement.
5. P2 sentence context отличается от encoder document context; cross-runtime latency/calibration — descriptive observations.
6. Seq256 truncation и candidate-based aspect protocol сохраняются; aspect F1 не измеряет open extraction recall.
