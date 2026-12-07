# Nimble QLoRA five-class experiment (task-177)

Дата: 2026-12-01. Production не изменялся.

## STATUS

**IN PROGRESS — contract gates PASS, base weights download incomplete.**

Это настоящая попытка продолжить обучение официального **Bespoke-Nimble-9B** PEFT adapter, а не generic Qwen. Released adapter и base уже скачаны/скачиваются в external cache; обучение не стартовало, потому что base shards ещё не на диске.

## Артефакты и pins

- Base: `Qwen/Qwen3.5-9B` @ `c202236235762e1c871ad0ccb60c8ee5ba337b9a` → `cache/models/qwen3.5-9b`.
- Adapter: `bespokelabs/Bespoke-Nimble-9B` @ `bd792f44ec8e265be861bfcdf4e05967ffe0e858` → `cache/models/bespoke-nimble-9b` (скачан, 20 файлов, 193 281 514 байт).
- Released adapter: LoRA r=16, alpha=32, dropout=0.05, 12 target modules, `task_type=CAUSAL_LM`, `inference_mode=true`, Apache-2.0.
- Released contract: `schema_candidate_classification_v2`, base revision зафиксирован в `adapter_config.json`.

## Проверенные гейты

| Gate | Результат |
|---|---|
| `bitsandbytes 0.50.2` CUDA quantize/dequantize | PASS (mean abs error 0.0082) |
| torch 2.8.0+cu128, CUDA + BF16 | PASS (RTX 4050 6 141 MiB) |
| peft 0.22.0 | PASS |
| transformers 5.22.1 `Qwen3_5ForConditionalGeneration` | PASS (32 text layers) |
| Released v2 contract + prompt source hashes | PASS (`validate_release`) |
| Base shard completeness | **FAIL — 4 shards still downloading** |
| Frozen 429/26 five-class data manifest | PASS |

## Реализация

`tools/train_nimble_qlora.py`:

- `validate_release` — проверяет v2 contract, base revision, LoRA config, target modules и SHA256 prompt sources.
- `validate_model_files` — требует все shards из `model.safetensors.index.json`.
- `validate_data_manifest` — блокирует любые 429/26 drift, reserve и old locked.
- `make_row` — сохраняет released candidate order и gold index; проверяет candidate token IDs против codebook.
- Smoke: один forward/backward/optimizer step с NF4 + double quantization + BF16 autocast, затем сохранение adapter и memory report.
- `--fit` запускается **только** после сохранённого `SMOKE_PASS`; иначе structured `BLOCKED`.

Тесты: `tests/test_train_nimble_qlora.py` — **5 passed** (contract, shards, manifest, row, CLI gates).

## Training contract

Released Nimble — candidate-token classification, не свободный JSON. Пять эмоций кодируются однобуквенными candidate tokens A–E в порядке `joy,sadness,fear,anger,neutral`; loss считается по logits только этих tokens. Prompt строится released `parallel_schema.prepare_prompts` с `enable_thinking=False`.

`surprise` и `disgust` не добавляются как скрытые классы.

## Текущий блокер

Base `model.safetensors-0000{1..4}-of-00004.safetensors` не скачаны. Фоновый загрузчик остановлен: пользователь скачивает вручную, чтобы обойти проблемы с лимитами и ресемплингом CDN. Инструкция с прямыми ссылками, путями, ожидаемыми размерами и SHA256-проверкой: `research/nimble-weights-download.md`.

Докачано частично: 3.4 GB из 18.4 GB в `.part`-файлах; их можно удалить.

После завершения загрузки выполняется один smoke step. Только при memory PASS допускается bounded fit.

## Риски

- NF4 QLoRA training не тождественен Ollama Q4_K_M GGUF inference; результат нельзя напрямую перенести в production SystemOne без merge+конвертации и отдельной проверки.
- Данные те же, что у RU-JEV LoRA: `fear` всего 2 в fit, 388/429 — neutral. Даже успешный технический запуск не даёт права ожидать quality.
- Released adapter обучен на английских schema-classification данных; русская aspect-conditioned эмоция требует фактического дообучения.
- Public `schema_train.py` пишет contract `v1`, released adapter — `v2`; источником истины служит released v2 code.

## Ограничения

Actual training, fit и quality evaluation ещё не выполнялись. Production default (`nimble:9b-q4_K_M`, P2, sentence) не изменён.
