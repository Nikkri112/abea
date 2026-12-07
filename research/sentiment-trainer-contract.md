# Sentiment pretrain → emotion fine-tune trainer contract (task-134)

Дата: 2026-11-28.

## STATUS

**DONE — research trainer contract и synthetic/offline verification.** Corpus training, sentiment pretraining, emotion fine-tuning, model/GPU smoke и quality evaluation **не запускались**. Новых model checkpoints не создано. Dataset/pools, `src/`, production config и существующие data artifacts не изменялись.

## CHANGES

- `tools/train_aspect_encoder.py`
  - Необязательный ordered `labels` contract; поддержаны default seven emotions и `SENTIMENT_LABELS=("positive","negative","neutral")`.
  - Sentiment rows используют `sentiment_label`; emotion rows по-прежнему используют `author_emotion_label`. Отдельный `load_sentiment_examples()` проверяет exact mentions через существующий `mark_mentions`, labels, duplicate/cross-split keys, locked/adjudication; polarity не преобразуется в эмоции.
  - Head size, target indices, predicted labels, per-class metrics и train-only class weights следуют активному label order.
  - Добавлены `init_checkpoint` и строгий explicit-boolean `allow_partial_classes` в Python API; CLI получил `--labels`, `--init-checkpoint`, `--allow-partial-classes`.
  - Aux-only и partial manifests явно отделены от default all-seven candidate contract.
- `tools/aspect_encoder_inference.py`
  - `_checkpoint_config(..., labels=...)` может проверить sentiment checkpoint для backbone initialization.
  - `restore_backbone_delta()` принимает полный last-2+head pretrain delta, но загружает только 12 backbone tensors. Source head не передаётся в новую head и не копируется.
  - Default `AspectEncoderInference` остаётся seven-class emotion-only и отклоняет sentiment checkpoint как emotion model.
- `tests/test_train_aspect_encoder.py`, `tests/test_aspect_encoder_inference.py`: synthetic tests для 3-class head/order/metrics/weights/loader/CLI, backbone-only delta init, aux/partial/default gates и claim metadata.

## CONTRACT

### 1. Default emotion — обратная совместимость

`labels=LABELS`, `label_field="author_emotion_label"`, `allow_partial_classes=False`.

- Как и прежде, non-smoke run без gold support всех семи canonical classes в dev отклоняется до torch/model loading: `candidate gate requires all seven ...`.
- Default head остаётся `nn.Linear(hidden_size, 7)`; checkpoint format, last-2+head weights и default inference label order не меняются.
- Full-support default candidate eligibility сохраняется. Существующий Go auxiliary wrapper проходит regression tests без изменений.

### 2. Aux-only sentiment pretrain

CLI label set: `--labels positive,negative,neutral`. В этом режиме `--train` означает auxiliary fit, а `--dev` — **только `aux_dev`**, не news dev/test-reserve/locked.

- Вход содержит `sentiment_label`; `author_emotion_label` не требуется и не создаётся.
- `aux_dev` обязан содержать все три sentiment classes. `allow_partial_classes` для sentiment запрещён.
- Head имеет три outputs в порядке `positive,negative,neutral`; target index — index в этом же tuple. Никакого sentiment→emotion mapping нет.
- Best checkpoint выбирается только по `aux_dev` supported-class macro-F1, затем min supported recall. CLI не принимает отдельный news dev/reserve путь.
- Сохраняется тот же bounded delta format: 12 changed tensors из backbone layers 20/21 + `head.weight`/`head.bias` трёхклассовой sentiment head. Config содержит sentiment labels.
- Manifest: `status=AUX_ONLY_PRETRAIN_NOT_EMOTION`, `checkpoint.aux_only=true`, `aux_dev_metrics`/history `aux_dev`, `early_selection_data="aux_dev only; no news dev/reserve"`, `candidate_gate_eligible=false`, `all_7_claim=false`, `quality_claim=false`.
- Такой checkpoint — auxiliary input для следующего этапа, не emotion candidate и не доказательство переноса на новости/эмоции.

### 3. Backbone-only delta init для emotion fine-tune

`init_checkpoint=<sentiment checkpoint>` разрешён только с default seven-class emotion label set.

1. Проверяются base SHA-256, delta format, layers 20/21, pooling, max length, hidden size и exact sentiment labels.
2. Safetensors обязан содержать exact 14-key allowlist полного pretrain delta.
3. В base backbone загружаются только 12 `backbone.layers.20/21.*` tensors; embeddings и остальные layers отсутствуют в delta.
4. После restore создаётся **новая** `nn.Linear(hidden_size, 7)`. Sentiment `head.weight`/`head.bias` игнорируются; новая head не получает их значения.
5. Дальше работает прежний last-2+new-head emotion fine-tune. Manifest фиксирует `pretrain_head_copied=false` и `head_initialization="new seven-class emotion head"`.

Итоговый emotion delta самодостаточен в установленном base+changed-weights формате; pretrain checkpoint для последующего emotion inference не нужен.

### 4. Explicit partial emotion experiment

Partial dev разрешён только при Python `allow_partial_classes=True` (именно boolean) или CLI `--allow-partial-classes` и только для seven-class emotion labels.

- `status=PARTIAL_EXPERIMENT_NOT_ALL_7`.
- `checkpoint.partial_classes=true`, `all_classes_supported=false`, `candidate_gate_eligible=false`, `all_7_claim=false`.
- Supported-class macro-F1 остаётся descriptive только для classes с gold support; zero-support classes сохраняют null metrics. Это не all-seven evaluation, candidate gate или quality claim.
- Без explicit flag прежний all-seven gate отклоняет partial dev.

## TESTS / RESULTS

Команды выполнялись из `C:\Users\nikki\Downloads\absea`; real-smoke env flags не устанавливались.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_train_aspect_encoder.py tests/test_aspect_encoder_inference.py tests/test_train_go_auxiliary.py -q -p no:cacheprovider
# 41 passed in 0.55s

.\.venv\Scripts\python.exe -m py_compile tools/train_aspect_encoder.py tools/aspect_encoder_inference.py tests/test_train_aspect_encoder.py tests/test_aspect_encoder_inference.py
# exit 0, no output

.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
# 254 passed, 1 skipped in 6.47s
# SKIP tests/test_real_smoke.py: set ABSA_REAL_SMOKE=1 for local q4_K_M inference
```

Наблюдаемые RED→GREEN seams: отсутствующий `labels` у metrics; отсутствующие 3-class head/weights helpers; отсутствующие partial args и claim metadata; отсутствующие backbone-only restore/config labels; отсутствующие `init_checkpoint` и sentiment loader/CLI; non-boolean partial value сначала ошибочно проходил opt-in. После минимальных реализаций все focused и full offline tests выше зелёные.

Synthetic delta test использует source head shapes `(3,3)/(3,)` и неизменённую новую seven-class head: загружены ровно 12 backbone tensors, `new_emotion_head.loaded is None`, state новой head не изменился. CLI test подменяет только фактический `train()` после загрузки synthetic JSONL и подтверждает `labels`, `sentiment_label`, `fit_train`/`aux_dev` source roles; training не выполняется.

## LIMITATIONS / BLOCKERS

- Blockers для tooling contract: **нет**.
- Не запускались реальные forward/backward, GPU, sustained training или фактическая цепочка двух checkpoints. Поэтому sustained memory/stability и физическая совместимость с реальным mmBERT здесь не переизмерялись; прежний last-2 memory contract не является новым quality evidence.
- Не создавался и не оценивался sentiment pretrain checkpoint; backbone-only restore проверен fake modules/shape contract, не реальным обученным checkpoint.
- Не оценивались auxiliary macro-F1 на реальном `aux_dev`, news transfer, emotion macro-F1/recall, calibration или all-seven quality. Synthetic числа проверяют только независимо рассчитанную metric logic.
- Partial experiment намеренно не candidate eligible. Отсутствующие classes нельзя интерпретировать как нулевые или успешно решённые; для all-seven вывода нужен отдельный dev с support всех семи classes.
- News dev/reserve/locked не использовались. Датасет task-133 и существующие pools не перестраивались и не модифицировались.
