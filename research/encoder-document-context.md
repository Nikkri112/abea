# Opt-in full-document SystemOne context (task-98)

Дата: 2026-11-27. Статус: **DONE, backward-compatible integration only; NOT QUALITY**. Реализован устраняющий task-97 sentence/full-document mismatch opt-in без изменения default P2 request. Corpus/pools/locked/held-out и quality evaluation не использовались.

## 1. Contract и изменения

### Default остаётся `sentence`

`classification_context="sentence"` — default в pipeline и CLI. Ветка вызывает прежний `client.classify(sentence_text, aspect, aspect_type)` с тремя аргументами. `SystemOneClient` добавляет `state.aspect_mentions` только когда аргумент передан явно; default JSON state по-прежнему exactly:

```json
{"text":"...sentence...","aspect":"...","aspect_type":"...","author_evaluation":true}
```

Questions/instructions/criteria/model/keep_alive, `opinion_span`, `opinion_quote`, `opinion_span_method=sentence_context`, aggregation, confidence flags и output schema не изменены. В output не добавлено новое production label или context поле. Режим фиксируется run option `--classification-context document`.

### Opt-in `document`

- `src/absa_emotion/pipeline.py`: для каждого target aspect собирает все `find_mentions` spans исходного document в `aspect_span=[start,end]` + exact `aspect_quote`; каждый mention request получает полный оригинальный `text` и одинаковый список всех mentions. Output opinion spans по-прежнему вычисляются через `sentence_context`.
- `src/absa_emotion/systemone.py`: optional `aspect_mentions` сериализуется как `state.aspect_mentions`; default payload не содержит это поле.
- `src/absa_emotion/cli.py`: `--classification-context {sentence,document}`, default `sentence`; argparse отклоняет другие значения. Programmatic pipeline тоже отклоняет unknown mode через `PipelineError(invalid_config)`.
- `tools/serve_aspect_encoder.py`: при наличии metadata использует переданные spans вместо label recovery. Существующий `mark_mentions` проверяет non-empty exact spans/quotes, bounds и non-overlap до core. Invalid metadata даёт structured `invalid_aspect_mentions` без raw quote/text. При отсутствии metadata сохранён task-97 case-sensitive whole-word fallback и `aspect_not_found`.
- `README.md`: документирует default/opt-in и неизменность output opinion/schema.

Тесты: новый `tests/test_document_context.py`; расширен `tests/test_serve_aspect_encoder.py`.

## 2. Offline regressions

Из `C:\Users\nikki\Downloads\absea`:

```powershell
& '.\.venv\Scripts\python.exe' -m pytest tests/test_document_context.py tests/test_serve_aspect_encoder.py tests/test_systemone.py tests/test_pipeline.py tests/test_cli.py -q
# 30 passed in 1.34s

& '.\.venv\Scripts\python.exe' -m py_compile src/absa_emotion/pipeline.py src/absa_emotion/systemone.py src/absa_emotion/cli.py tools/serve_aspect_encoder.py
# exit 0

& '.\.venv\Scripts\python.exe' -m pytest -q
# 110 passed, 1 skipped in 1.64s
# SKIP tests/test_real_smoke.py без ABSA_REAL_SMOKE=1
```

Финальный post-smoke/post-docs repeat: `110 passed, 1 skipped in 2.00s`; повторный `py_compile` exit 0, `TASK98_PYTHON_SERVERS=0`, `TASK98_ENCODER_LISTENERS=0`.

Покрыто:

- default sentence pipeline не передаёт metadata и byte-level output равен document-mode output при одинаковых client decisions;
- default SystemOne state не содержит `aspect_mentions`, а document request добавляет только это optional поле;
- full original text и оба exact spans поступают в каждый document request;
- output opinion quote/method остаются sentence-based;
- CLI option доходит до существующего pipeline; invalid CLI/programmatic mode отклоняется;
- alias label, отсутствующий в тексте, работает через exact metadata;
- empty/null/wrong quote/wrong span/overlap metadata отклоняются без raw-text echo;
- fallback без metadata сохраняет прежнее поведение.

## 3. Новый invented MULTI-SENTENCE factual smoke

Использован существующий `trainer-smoke` checkpoint и isolated runtime из task-97. Новый текст, не corpus/pools/locked/old synthetic:

```text
В несуществующем городе Тихий Берег маяк освещает причал, и маяк виден издалека. Автор с искренним восхищением называет это место чудесным.
```

- Два aspect mentions находятся только в первом предложении: `маяк` `[36,40]` и `[60,64]`.
- Авторская оценка (`с искренним восхищением`) находится только во втором предложении.
- Custom aspect label намеренно alias `освещение`, которого нет в тексте; dictionary mention — `маяк`. Поэтому успешный HTTP возможен именно через переданные exact spans, не через label fallback.
- Custom config содержит ровно 12 theme aspects: target и 11 absent invented decoys; entity config пуст.

Artifacts: `C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\inference-smoke-task98\` (`direct.json`, `http-parity.json`, `analyze-document-{1,2}.{jsonl,csv}`, `smoke-summary.json`, input/custom configs).

### Direct full-document core

Direct-процесс завершился до запуска HTTP server. Выполненный isolated Python seam:

```python
core = AspectEncoderInference.load(base, checkpoint, "cuda")
first = core.predict(text, mentions)
second = core.predict(text, mentions)
assert first == second and set(first["probabilities"]) == set(LABELS)
```

PowerShell invocation:

```powershell
$env:HF_HUB_OFFLINE='1'; $env:TRANSFORMERS_OFFLINE='1'
$env:HF_HUB_DISABLE_TELEMETRY='1'; $env:TOKENIZERS_PARALLELISM='false'
$code | & 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\venv\Scripts\python.exe' -
```

`$code` также проверил две mentions и разделение aspect/evaluation по разным предложениям, сохранил `direct.json`, новый input и custom configs. Наблюдённый direct result:

```json
{
  "emotion": "anger",
  "confidence": 0.206051766872406,
  "probabilities": {
    "joy": 0.1394423395395279,
    "sadness": 0.08599215000867844,
    "fear": 0.17845696210861206,
    "anger": 0.206051766872406,
    "surprise": 0.10346726328134537,
    "disgust": 0.11426624655723572,
    "neutral": 0.17232322692871094
  }
}
```

`repeat_exact=true`. Число является только integration output одного invented smoke, не correctness/quality claim.

### Full-document HTTP parity

Server:

```powershell
$env:HF_HUB_OFFLINE='1'; $env:TRANSFORMERS_OFFLINE='1'; $env:HF_HUB_DISABLE_TELEMETRY='1'; $env:TOKENIZERS_PARALLELISM='false'
& 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\venv\Scripts\python.exe' -u tools/serve_aspect_encoder.py `
  --model-dir 'C:\Users\nikki\AppData\Local\absea-emotion\cache\models\ru-jev\526577b4d3643b6c4796f753d76b8a197d7868b7' `
  --checkpoint-dir 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\trainer-smoke' `
  --host 127.0.0.1 --port 11498 --device cuda
# {"status":"serving","host":"127.0.0.1","port":11498}
# DSH job pwsh-468711346b6044fd
```

Два production-client вызова:

```python
client = SystemOneClient("http://127.0.0.1:11498", "aspect-encoder-document-smoke", 30, backoff=0)
result = client.classify(
    document["text"], document["aspect_label_alias"], "theme",
    aspect_mentions=document["mentions"],
)
```

Оба результата и direct exactly:

```json
{"emotion":"anger","confidence":0.206051766872406}
```

`http-parity.json`: `aspect_label_alias_absent_from_text=true`, `exact_mentions_sent=2`, `label_confidence_exact=true`, `repeat_exact=true`.

### Существующий analyze в document mode

Два фактических run:

```powershell
$root='C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\inference-smoke-task98'
& '.\.venv\Scripts\absa-emotion.exe' analyze `
  --input "$root\input.jsonl" --output-jsonl "$root\analyze-document-1.jsonl" --output-csv "$root\analyze-document-1.csv" `
  --aspects "$root\aspects.json" --entity-aspects "$root\entity_aspects.json" `
  --endpoint 'http://127.0.0.1:11498' --model 'aspect-encoder-document-smoke' `
  --timeout 30 --classification-context document
# exit 0

& '.\.venv\Scripts\absa-emotion.exe' analyze `
  --input "$root\input.jsonl" --output-jsonl "$root\analyze-document-2.jsonl" --output-csv "$root\analyze-document-2.csv" `
  --aspects "$root\aspects.json" --entity-aspects "$root\entity_aspects.json" `
  --endpoint 'http://127.0.0.1:11498' --model 'aspect-encoder-document-smoke' `
  --timeout 30 --classification-context document
# exit 0
```

Существующий `validate_result` вызван для обоих outputs. Assertions проверили full original text, 12 aspects, один mentioned aspect, два exact spans, alias metadata, first-sentence opinion quotes/method, direct parity каждой mention и aggregate, deterministic JSON за исключением timing-only `elapsed_ms` и byte-identical CSV.

`smoke-summary.json`:

```json
{
  "status": "DOCUMENT_ANALYZE_PASS_NOT_QUALITY",
  "classification_context": "document",
  "schema_validated": true,
  "sentences": 2,
  "aspects_total": 12,
  "mentioned_aspects": 1,
  "mention_count": 2,
  "alias_metadata_used": true,
  "opinion_span_method_preserved": "sentence_context",
  "emotion": "anger",
  "confidence": 0.206051766872406,
  "direct_http_analyze_label_confidence_exact": true,
  "repeat_exact_except_elapsed_ms": true,
  "csv_repeat_exact": true,
  "quality_claim": false
}
```

## 4. Real q4 default backward-compatibility smoke

До запуска существующий local Ollama endpoint `127.0.0.1:11434` был доступен и сообщил `nimble:9b-q4_K_M`. Запущен существующий test без флага context, то есть default `sentence` и прежний P2 payload:

```powershell
$env:ABSA_REAL_SMOKE='1'
& '.\.venv\Scripts\python.exe' -m pytest tests/test_real_smoke.py -q
# 1 passed in 14.55s
```

Test использует только собственный smoke headline `Экономика радует читателей.`, не held-out. Проверены CLI exit 0, canonical schema, model name, 12 themes и CSV mention rows. Pre-existing Ollama process не создавался и не останавливался task-98.

## 5. Cleanup и ограничения

После document smoke:

```text
job_kill(pwsh-468711346b6044fd) -> killed
TASK98_PYTHON_SERVERS=0
TASK98_ENCODER_LISTENERS=0
GPU compute apps: none
GPU: 0 MiB used, 5920 MiB free
PREEXISTING_OLLAMA_LISTENERS=1
```

Активных DSH background jobs нет. Ограничения:

1. Это один новый invented two-sentence integration smoke с one-step trainer checkpoint; качество, macro-F1, calibration и correctness label не оценивались.
2. Full-document mode по-прежнему ограничен short document и trainer seq256/truncation. Long-document behavior не добавлялся.
3. Каждый mention по-прежнему создаёт отдельный request, хотя document mode передаёт одинаковый full text/all spans для target aspect; batching/caching не входили в minimal backward-compatible change.
4. Default remote/P2 prompt semantics не менялись. Для произвольного third-party endpoint поддержка optional metadata должна быть подтверждена отдельно; local adapter из task-97 её теперь проверяет и использует.
