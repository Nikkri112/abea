# QLoRA feasibility on Nimble/Qwen3.5-9B

Дата: 2026-11-30. Read-only audit; training/download не запускались.

## STATUS

**Точный QLoRA на Nimble — сейчас NO-GO без дополнительной загрузки весов и зависимостей.** Условный QLoRA на официальном Qwen3.5-9B HF возможен только как отдельный эксперимент, но это не тождественно bespoke Nimble decision model.

## Observed evidence

- В `cache/models` найдены только HF-веса RU-JEV: `model.safetensors`, `head.safetensors`. Локальных HF-весов Nimble/Qwen3.5-9B нет.
- Nimble в Ollama — GGUF decision model с `/v1/systemone`; наличие GGUF не предоставляет готовый HF training checkpoint.
- Root `.venv`: `torch`, `transformers`, `peft`, `bitsandbytes`, `accelerate`, `datasets` отсутствуют.
- Isolated encoder runtime: `torch` и `transformers` есть; `peft`, `bitsandbytes`, `accelerate`, `datasets` отсутствуют.
- GPU: RTX 4050 Laptop, 6 141 MiB VRAM. Полный FP32 training ранее измерен на 6.64 GB и не прошёл memory gate; last-2 использует 1.46 GB.

## Conditional QLoRA path (не запускался)

Если пользователь согласен на официальный Qwen3.5-9B HF вместо bespoke Nimble:

1. Закрепить точный HF revision и hash весов; установить `peft`, `bitsandbytes`, `accelerate` в отдельный runtime, не меняя production.
2. Проверить совместимость `transformers` с Qwen3.5 архитектурой до скачивания полного набора весов.
3. Smoke config: 4-bit NF4, CPU offload, LoRA `r=8`, `alpha=16`, `dropout=0.05`, только `q_proj,v_proj`, batch 1, seq256, gradient accumulation 8, gradient checkpointing, один optimizer step.
4. Измерить peak reserved RAM/VRAM. Без измеренного memory PASS нельзя переходить к corpus training.
5. Для evaluation использовать прямой HF inference. Конвертация обратно в GGUF/SystemOne отдельно не требуется для исследовательского эксперимента.

**Не доказано:** memory fit, quality transfer, совместимость Qwen3.5 с installed Transformers и обратная GGUF conversion.

## Data gate before QLoRA

Сначала завершить 400-row RuOpinionNE NIM annotation и проверить фактическое покрытие всех семи классов. Если `fear/sadness/disgust` отсутствуют или разметка несбалансирована/недостоверна, QLoRA не запускать. Document-group train/dev/test split обязателен; evaluation reserve нельзя использовать для fitting.

## Alternative

Для локального 6GB GPU уже существует проверенный **last-2 encoder** с delta checkpoint и peak reserved 1.46 GB. Это не QLoRA, но требует меньше ресурсов и не требует конвертации весов. Предыдущие last-2 experiments failed по качеству, поэтому data-quality gate и один bounded experiment обязательны.
