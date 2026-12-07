# Nimble HF training/inference contract

Дата: 2026-12-01. Read-only audit; production не менялся.

## STATUS

Для дообучения нужно сохранить **released v2 candidate-classification contract**. Нельзя заменять его обычным instruction-tuning со свободным JSON и затем называть результат совместимым Nimble.

## Released v2 facts

Источники в локально скачанном pinned adapter `bespokelabs/Bespoke-Nimble-9B` @ `bd792f44ec8e265be861bfcdf4e05967ffe0e858`:

- `schema_config.json`: `task=schema_candidate_classification_v2`, base `Qwen/Qwen3.5-9B` @ `c202236235762e1c871ad0ccb60c8ee5ba337b9a`, `max_length=8192`, `lora_rank=16`, `learning_rate=5e-05`, `candidate_encoding=uppercase_single_token_v1`.
- `parallel_schema.py`: строит chat через `tokenizer.apply_chat_template(..., add_generation_prompt=True, enable_thinking=False)`; schema choices получают однобуквенные коды A, B, C…; каждый код обязан быть одним обычным token на answer boundary.
- `inference.py`: `candidate_logits` берёт logits последней позиции, `gather` только candidate IDs, затем masked softmax. Для training gold — индекс candidate, loss = cross-entropy/NLL по этим candidate logits.
- `adapter_config.json`: released PEFT LoRA r=16, alpha=32, dropout=0.05, 12 target modules, `inference_mode=true`. Для продолжения training нужен training mode (`is_trainable=True` / `inference_mode=false`), не перезапись released adapter.

## Five-class example contract

```text
context = document text with exact aspect mentions marked
schema = {
  "emotion": {
    "type": "enum",
    "description": "Author/editor emotion toward the marked aspect, not a participant's emotion.",
    "choices": ["joy", "sadness", "fear", "anger", "neutral"],
    "choice_descriptions": { ... }
  }
}
gold = index of the label in the same choices order
```

Candidate codes: joy=A, sadness=B, fear=C, anger=D, neutral=E. Нельзя менять порядок между fit/eval. Surprise/disgust отсутствуют и не добавляются как скрытые классы.

Prompt construction должна повторно использовать released `parallel_schema.prepare_prompts`, чтобы сохранить BPE boundary, chat controls и candidate token IDs. Все 5 candidate IDs должны быть distinct, ordinary, non-special single tokens.

## Optimizer/quantization boundary

- Released adapter обучался в BF16; текущий RTX4050 6GB не может загрузить полный BF16 9B.
- Эксперимент использует **NF4 QLoRA + CPU offload + BF16 compute**, gradient checkpointing и bounded sequence/batch.
- NF4 training quantization не тождественен Ollama Q4_K_M GGUF. GGUF остаётся inference-only.
- Перед corpus fit обязателен один forward/backward/optimizer step, adapter save и memory report. Нет memory PASS — нет training.

## Contract risk

Primary-source audit `research/nimble-hf-weights-search.md` отметил: public `schema_train.py` пишет contract `v1`, тогда как released adapter использует `v2`. Поэтому нельзя без проверки подменять released prompt/loss публичным v1 trainer. Для этого пилота источником истины является released v2 code/config.

## Acceptance for actual experiment

1. Base/adapter revisions и SHA256 закреплены.
2. `PeftModel.from_pretrained(..., is_trainable=True)` загружает released adapter; прежние веса используются как initialization.
3. Один v2 prompt проходит token/candidate validation для всех пяти labels.
4. Один optimizer step изменяет только LoRA parameters; base остаётся замороженной/quantized.
5. Adapter/head/config/hashes сохраняются отдельно; production Ollama не перезаписывается.
6. Quality сообщается отдельно от operational PASS; neutral collapse блокирует promotion.

## Sources

- https://huggingface.co/bespokelabs/Bespoke-Nimble-9B/blob/bd792f44ec8e265be861bfcdf4e05967ffe0e858/parallel_schema.py
- https://huggingface.co/bespokelabs/Bespoke-Nimble-9B/blob/bd792f44ec8e265be861bfcdf4e05967ffe0e858/inference.py
- https://huggingface.co/bespokelabs/Bespoke-Nimble-9B/blob/bd792f44ec8e265be861bfcdf4e05967ffe0e858/schema_config.json
- https://huggingface.co/bespokelabs/Bespoke-Nimble-9B/blob/bd792f44ec8e265be861bfcdf4e05967ffe0e858/adapter_config.json
- https://github.com/bespokelabsai/nimble/blob/main/nimble/training/schema_train.py
