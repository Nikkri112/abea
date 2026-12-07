# Opt-in Ollama chat transport (task-158)

Дата: 2026-11-29. Статус: **DONE, offline implementation; NO QUALITY CLAIM**.

## Contract

[OllamaChatClient](src/absa_emotion/ollama_chat.py) имеет тот же constructor/`classify` seam, что `SystemOneClient`, и вызывается только при явном `--transport ollama-chat`. Production default остаётся `systemone`; model default `nimble:9b-q4_K_M`, sentence context и P2 prompt не изменены.

Для generic chat-модели команда должна явно задать её имя, например:

```powershell
.\.venv\Scripts\python.exe -m absa_emotion analyze `
  --transport ollama-chat --model qwen3.5:9b `
  --input input.jsonl --output-jsonl predictions.jsonl --output-csv mentions.csv
```

`--classification-context document` и `--prompt-profile p3-document` остаются независимыми opt-in options. Без этих флагов используются прежние sentence context и P2.

Каждый request — `POST {endpoint}/api/chat` с JSON UTF-8 body:

- `model` из CLI; `think=false`, `stream=false`, `keep_alive="5m"`;
- `options={temperature:0, seed:42, num_predict:64}`;
- `format` — object JSON schema: ровно required `emotion,confidence`, `additionalProperties=false`; `emotion` — string enum `joy,sadness,fear,anger,surprise,disgust,neutral`; `confidence` — number в `[0,1]`;
- system message содержит без изменений существующие P2/P3 instructions и семь criteria из `systemone.py`;
- user message — JSON с exact `text`, `aspect`, `aspect_type`, `author_evaluation=true` и, когда передан, exact `aspect_mentions` без span/quote reconstruction.

Response принимается только из `message.content` как самостоятельный JSON object ровно с двумя полями. Markdown fences/prose, unknown/missing/extra fields, другой label, boolean/string/non-finite/out-of-range confidence отклоняются. Никаких markdown repair, substring/label fallback или замены confidence нет.

Transport/HTTP/malformed-response errors получают прежние maximum 3 attempts и exponential backoff с jitter (`0.25s` default base), затем structured `PipelineError("ollama_chat_error")` без raw text или transport secrets. Request limit остаётся 64 KiB. Invalid prompt profile отклоняется до HTTP.

## Confidence metadata

`classify` возвращает model-reported numeric confidence и `metadata={"confidence":"model_reported_uncalibrated"}`. Это self-reported score generic LLM, **не calibrated probability** и не SystemOne/RU-JEV probability. Calibration, threshold retuning и сравнение ECE не выполнялись.

Canonical output schema v1 и pipeline намеренно не менялись: дополнительное decision metadata туда не propagates, а legacy mention `source="systemone"` сохранён. Поэтому provenance/calibration limitation для opt-in runs нужно сохранять внешним run metadata/report; нельзя принимать legacy `source` за доказательство фактического transport.

## Verification

TDD red зафиксирован на отсутствующем module, затем на retry/strict errors и отсутствующем CLI seam. Mock tests покрывают valid JSON, exact endpoint/schema/think/options/messages, P2/P3 reuse, invalid markdown/label/confidence/schema, transient retry/backoff, terminal attempts, invalid profile и CLI default/opt-in.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_ollama_chat.py tests/test_cli.py tests/test_systemone.py tests/test_pipeline.py -q -p no:cacheprovider
# 26 passed in 1.72s

Remove-Item Env:ABSA_REAL_SMOKE -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
# 278 passed, 1 skipped in 7.23s
# SKIP tests/test_real_smoke.py: требует ABSA_REAL_SMOKE=1

.\.venv\Scripts\python.exe -m py_compile src/absa_emotion/ollama_chat.py src/absa_emotion/cli.py tests/test_ollama_chat.py tests/test_cli.py
# exit 0
```

## Limits / not run

1. Этот task не запускал inference или full dev run; все новые HTTP tests mocked. Lead отдельно сообщил о завершённом download и successful `qwen3.5:9b` structured smoke; это не повторная независимая проверка coder-63.
2. Не измерялись quality, determinism, latency, throughput, VRAM/RAM, calibration или macro-F1. Transport parity не означает semantic/quality parity с SystemOne.
3. `num_predict=64` может обрезать не compliant ответ; такой ответ fail-closed после retry, без repair.
4. Generic model должен поддерживать `/api/chat`, `think=false` и JSON schema. Прежний default Nimble — decision endpoint model и не должен неявно использоваться для chat.
