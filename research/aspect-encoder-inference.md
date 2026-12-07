# Delta restore и local SystemOne inference (task-97)

Дата: 2026-11-27. Статус: **DONE, downstream integration smoke only; NOT QUALITY**. Использован существующий фактический `trainer-smoke` checkpoint из task-94; обучение, corpus/pools/locked и quality evaluation в task-97 не запускались. Production `src/`, `config/`, README, DELIVERY-PLAN и чужие tools/tests не изменялись.

## 1. Фактически прочитанный contract

### Production SystemOne

`src/absa_emotion/systemone.py` отправляет `POST {endpoint}/v1/systemone` с JSON:

- `model`;
- `state.text`, `state.aspect`, `state.aspect_type`, `state.author_evaluation=true`;
- `questions.emotion.type="choice"`, instructions и семь criteria;
- максимальный request body у клиента — 64 KiB.

Клиент принимает `answers.emotion.choice` и `answers.emotion.confidence`; fallback — `providerMetadata.ru_jev.confidence.emotion`. Adapter использует первый, явный вариант `answers.emotion.confidence`, поэтому fallback не нужен. `choice` обязан входить в семь canonical labels, confidence — finite число `[0,1]`.

`src/absa_emotion/pipeline.py` передаёт в client sentence context для каждой найденной mention и сохраняет `emotion/confidence` в canonical mention. `src/absa_emotion/cli.py` требует ровно 12 theme aspects и разрешает только local endpoint.

### Actual trainer checkpoint

Прочитаны `tools/aspect_encoder.py`, `tools/train_aspect_encoder.py`, base `config.json`, checkpoint `config.json` и `manifest.json`, а также фактические safetensors keys/shapes через isolated runtime.

- Base: `C:\Users\nikki\AppData\Local\absea-emotion\cache\models\ru-jev\526577b4d3643b6c4796f753d76b8a197d7868b7`.
- Checkpoint: `C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\trainer-smoke`.
- Base `model.safetensors` SHA256: `7e07664cf8bb677a9285a034c73920cc96853c0aebdc885e10e3b98812e3596d`.
- Format: `aspect-encoder-last2-v1`; 22-layer ModernBERT/mmBERT, hidden 768; layers `20,21`; `classifier_pooling=mean`; seq 256; FP32; labels exactly `joy,sadness,fear,anger,surprise,disgust,neutral`.
- В safetensors фактически ровно **14 tensors**: у каждого из layers 20/21 шесть tensors `attn.Wo.weight [768,768]`, `attn.Wqkv.weight [2304,768]`, `attn_norm.weight [768]`, `mlp.Wi.weight [2304,768]`, `mlp.Wo.weight [768,1152]`, `mlp_norm.weight [768]`; плюс `head.weight [7,768]` и `head.bias [7]`.
- Manifest: `INVENTED_SMOKE_PASS_NOT_QUALITY`, `corpus_training=false`, `locked_used=false`, `quality_claim=false`; это один optimizer step на invented smoke, не candidate и не quality evidence.

## 2. Изменения

- `tools/aspect_encoder_inference.py`
  - lazy torch/transformers/safetensors imports; offline/local-files-only;
  - проверка checkpoint format, base hash, exact labels/order, mean pooling, seq 256, layers 20/21, base hidden/config;
  - strict allowlist ровно 14 tensors; missing/unexpected/shape rejection до загрузки в модель;
  - restore только last-2 + head, `eval()` для backbone/head;
  - full-text `predict(text, mentions)` через существующий `mark_mentions` (все exact non-overlapping spans) и `mean_pool`, batch 1/padding 256/truncation, `torch.inference_mode()`, softmax по семи labels. Confidence — **uncalibrated softmax**, не calibrated probability.
- `tools/serve_aspect_encoder.py`
  - local-only `127.0.0.1`/`localhost`, single-process/single-thread stdlib `HTTPServer`, endpoint `/v1/systemone`;
  - bounded 64 KiB JSON, UTF-8/JSON/request validation, structured 400/404/413/422/500 errors;
  - oversized body отбрасывается chunks по 8 KiB без накопления в памяти; access logs отключены, raw text не включается в errors/logs;
  - из production `state.text/state.aspect` восстанавливаются все case-sensitive exact whole-word occurrences и передаются как exact spans в core;
  - response содержит `answers.emotion.choice`, `confidence` и probabilities ровно для семи labels.
- `tests/test_aspect_encoder_inference.py`: exact 14-key allowlist, successful restore/eval, missing/unexpected/shape rejection, wrong labels и wrong base hash до torch import.
- `tests/test_serve_aspect_encoder.py`: all-mention spans, response schema/7 labels, repeat determinism, существующий production `SystemOneClient` через реальный local HTTP, malformed contract/json, missing aspect, 64 KiB bound, no raw-text echo, remote bind rejection.

Project suite импортирует только stdlib/project modules; torch нужен исключительно isolated factual runtime.

## 3. Offline verification

Команды из `C:\Users\nikki\Downloads\absea`:

```powershell
& '.\.venv\Scripts\python.exe' -m pytest tests/test_aspect_encoder_inference.py tests/test_serve_aspect_encoder.py -q
# 15 passed in 1.14s

& '.\.venv\Scripts\python.exe' -m py_compile tools/aspect_encoder_inference.py tools/serve_aspect_encoder.py
# exit 0, no output

& '.\.venv\Scripts\python.exe' -m pytest -q
# 98 passed, 1 skipped in 2.22s
# SKIP tests/test_real_smoke.py: set ABSA_REAL_SMOKE=1 for local q4_K_M inference
```

После factual smoke и финального cleanup full suite повторён: `98 passed, 1 skipped in 1.87s`; повторный `py_compile` завершился с exit 0. В том же final check `TASK97_PYTHON_SERVERS=0`, `TASK97_LISTENERS=0`.

Во время development первый full suite выявил Windows connection reset на oversized-body test (`97 passed, 1 failed, 1 skipped`). Root cause — закрытие socket с unread oversized request body. Добавлено bounded-chunk draining; focused regression и затем полный suite выше зелёные. Опция `--count=1` не поддерживалась installed pytest и не использовалась далее. Git executable в среде отсутствует (`git: Имя ... не распознано`), поэтому git diff/status недоступны; фактические writes перечислены в разделе 2 и этот report.

## 4. Фактический direct smoke

Новый invented input, не взятый из corpus/pools/locked/old synthetic:

```text
В несуществующем городе Ровный Свет автор с восхищением замечает стеклянный маяк, и маяк вызывает у него тихую радость.
```

Aspect `маяк`, две exact mentions `[76,80]` и `[84,88]`. Marked input:

```text
В несуществующем городе Ровный Свет автор с восхищением замечает стеклянный <aspect>маяк</aspect>, и <aspect>маяк</aspect> вызывает у него тихую радость.
```

Запуск в isolated runtime, direct-процесс завершился до старта HTTP server:

```powershell
$env:HF_HUB_OFFLINE='1'
$env:TRANSFORMERS_OFFLINE='1'
$env:HF_HUB_DISABLE_TELEMETRY='1'
$env:TOKENIZERS_PARALLELISM='false'
$code = @'
import json
import re
from pathlib import Path
import torch
from safetensors.torch import load_file
from tools.aspect_encoder import LABELS, mark_mentions
from tools.aspect_encoder_inference import AspectEncoderInference, DELTA_TENSOR_NAMES

base = Path(r"C:\Users\nikki\AppData\Local\absea-emotion\cache\models\ru-jev\526577b4d3643b6c4796f753d76b8a197d7868b7")
checkpoint = Path(r"C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\trainer-smoke")
out_dir = Path(r"C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\inference-smoke-task97")
out_dir.mkdir(parents=True, exist_ok=True)
text = "В несуществующем городе Ровный Свет автор с восхищением замечает стеклянный маяк, и маяк вызывает у него тихую радость."
mentions = [
    {"aspect_span": [m.start(), m.end()], "aspect_quote": m.group()}
    for m in re.finditer(r"(?<!\w)маяк(?!\w)", text)
]
assert len(mentions) == 2
core = AspectEncoderInference.load(base, checkpoint, "cuda")
weights = load_file(str(checkpoint / "changed-weights.safetensors"), device="cpu")
backbone_state = core.backbone.state_dict()
head_state = core.head.state_dict()
for name in DELTA_TENSOR_NAMES:
    restored = backbone_state[name.removeprefix("backbone.")] if name.startswith("backbone.") else head_state[name.removeprefix("head.")]
    torch.testing.assert_close(restored.detach().cpu(), weights[name], rtol=0, atol=0)
assert not core.backbone.training and not core.head.training
grad_states = []
hook = core.head.register_forward_hook(lambda module, args, output: grad_states.append(torch.is_grad_enabled()))
first = core.predict(text, mentions)
second = core.predict(text, mentions)
hook.remove()
assert first == second
assert grad_states == [False, False]
assert set(first["probabilities"]) == set(LABELS) and len(first["probabilities"]) == 7
assert abs(sum(first["probabilities"].values()) - 1.0) < 1e-6
result = {
    "status": "DIRECT_PASS_NOT_QUALITY", "text": text, "aspect": "маяк",
    "mentions": mentions, "marked_text": mark_mentions(text, mentions),
    "restored_tensor_count": len(DELTA_TENSOR_NAMES), "all_14_exactly_restored": True,
    "eval_mode": True, "grad_enabled_during_forwards": grad_states,
    "repeat_exact": True, "direct": first,
}
(out_dir / "direct.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
print(json.dumps(result, ensure_ascii=False, allow_nan=False))
'@
$code | & 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\venv\Scripts\python.exe' -
```

Наблюдённый результат:

```text
DIRECT_PASS_NOT_QUALITY
restored_tensor_count=14
all_14_exactly_restored=true (rtol=0, atol=0)
eval_mode=true
grad_enabled_during_forwards=[false,false]
repeat_exact=true
emotion=fear
confidence=0.19780918955802917
```

Probabilities:

```json
{"joy":0.15796183049678802,"sadness":0.09250034391880035,"fear":0.19780918955802917,"anger":0.16133983433246613,"surprise":0.10863297432661057,"disgust":0.17181803286075592,"neutral":0.10993769019842148}
```

Сумма softmax отличается от 1 менее чем на `1e-6`. Этот label на одном invented input является только integration value, не оценкой правильности или качества.

Artifact: `C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\inference-smoke-task97\direct.json`.

## 5. Фактический local HTTP + production parity

Server запущен как единственный GPU process после завершения direct:

```powershell
$env:HF_HUB_OFFLINE='1'; $env:TRANSFORMERS_OFFLINE='1'; $env:HF_HUB_DISABLE_TELEMETRY='1'; $env:TOKENIZERS_PARALLELISM='false'
& 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\venv\Scripts\python.exe' -u tools/serve_aspect_encoder.py `
  --model-dir 'C:\Users\nikki\AppData\Local\absea-emotion\cache\models\ru-jev\526577b4d3643b6c4796f753d76b8a197d7868b7' `
  --checkpoint-dir 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\trainer-smoke' `
  --host 127.0.0.1 --port 11497 --device cuda
# {"status": "serving", "host": "127.0.0.1", "port": 11497}
# DSH background job: pwsh-319af0877d2241fc
```

Production client, два независимых HTTP вызова:

```powershell
$code = @'
import json
from pathlib import Path
from absa_emotion.systemone import SystemOneClient
out = Path(r"C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\inference-smoke-task97")
direct_doc = json.loads((out / "direct.json").read_text(encoding="utf-8"))
direct = direct_doc["direct"]
client = SystemOneClient("http://127.0.0.1:11497", "aspect-encoder-trainer-smoke", 30, backoff=0)
first = client.classify(direct_doc["text"], direct_doc["aspect"], "theme")
second = client.classify(direct_doc["text"], direct_doc["aspect"], "theme")
expected = {"emotion": direct["emotion"], "confidence": direct["confidence"]}
assert first == expected, (first, expected)
assert second == expected, (second, expected)
result = {"status":"HTTP_PARITY_PASS_NOT_QUALITY", "expected_from_direct":expected,
          "http_first":first, "http_repeat":second,
          "label_confidence_exact":True, "repeat_exact":True}
(out / "http-parity.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
print(json.dumps(result, ensure_ascii=False, allow_nan=False))
'@
$code | & '.\.venv\Scripts\python.exe' -
```

Оба HTTP результата точно равны direct и друг другу:

```json
{"emotion":"fear","confidence":0.19780918955802917}
```

Artifact: `...\inference-smoke-task97\http-parity.json`.

## 6. Существующий `absa-emotion analyze`

Для input использован ровно текст из раздела 4 и `document_id=task97-new-invented-local-1`. Новый custom aspects config содержит 12 theme records: `theme.task97_invented_lighthouse` (`label=mentions=маяк`) и 11 отсутствующих invented decoys; entity config пуст. Production config не менялся. Files находятся в `...\inference-smoke-task97\input.jsonl`, `aspects.json`, `entity_aspects.json`.

Команды без каких-либо production изменений:

```powershell
$root='C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\inference-smoke-task97'
& '.\.venv\Scripts\absa-emotion.exe' analyze `
  --input "$root\input.jsonl" --output-jsonl "$root\analyze-1.jsonl" --output-csv "$root\analyze-1.csv" `
  --aspects "$root\aspects.json" --entity-aspects "$root\entity_aspects.json" `
  --endpoint 'http://127.0.0.1:11497' --model 'aspect-encoder-trainer-smoke' --timeout 30
# exit 0, no output

& '.\.venv\Scripts\absa-emotion.exe' analyze `
  --input "$root\input.jsonl" --output-jsonl "$root\analyze-2.jsonl" --output-csv "$root\analyze-2.csv" `
  --aspects "$root\aspects.json" --entity-aspects "$root\entity_aspects.json" `
  --endpoint 'http://127.0.0.1:11497' --model 'aspect-encoder-trainer-smoke' --timeout 30
# exit 0, no output
```

Assertion-команда через project Python вызвала существующий `absa_emotion.validation.validate_result` для обоих JSONL и проверила: 12 aspects, ровно один mentioned, две mentions, оба `opinion_quote` равны полному invented input, каждая mention и aggregate точно равны direct expected label/confidence, JSON повторы равны после исключения timing-only `elapsed_ms`, CSV повторы byte-identical.

Наблюдённый `smoke-summary.json`:

```json
{
  "status": "ANALYZE_PASS_NOT_QUALITY",
  "schema_validated": true,
  "document_id": "task97-new-invented-local-1",
  "aspects_total": 12,
  "mentioned_aspects": 1,
  "mention_count": 2,
  "emotion": "fear",
  "confidence": 0.19780918955802917,
  "direct_http_analyze_label_confidence_exact": true,
  "repeat_exact_except_elapsed_ms": true,
  "csv_repeat_exact": true,
  "quality_claim": false
}
```

Таким образом фактическая цепочка **existing trainer checkpoint → strict delta restore → direct inference → local SystemOne HTTP → unchanged production analyze** завершилась успешно.

## 7. Остановка и отсутствие процессов

После всех smoke assertions:

```text
job_kill(job_id="pwsh-319af0877d2241fc")
job status = killed
TASK97_PYTHON_SERVERS=0
TASK97_LISTENERS=0
nvidia-smi compute apps: пусто
nvidia-smi: 0 MiB used, 5920 MiB free
```

DSH `job_list` содержит этот job только в состоянии `killed`; активных background jobs нет.

## 8. Limitations / residual risks

1. Это integration smoke существующего one-step invented trainer checkpoint, а не новое обучение и не human/corpus evaluation. Label `fear` и confidence не интерпретируются как качество; никаких F1/candidate/quality claims нет.
2. Confidence — uncalibrated softmax. Temperature/calibration не выполнялись.
3. HTTP contract не переносит original document spans или aliases. Adapter поэтому намеренно использует только case-sensitive exact whole-word occurrences `state.aspect` и возвращает structured 422 при их отсутствии. Alias/case-fold/inflection support не выдумывался. Smoke custom config специально имеет exact `маяк` дважды в одном full short sentence, поэтому production sentence context совпадает с direct full text и обе mentions маркируются.
4. Generic full-document/multi-sentence production parity, alias aspects, remote operation, concurrent GPU serving и sustained throughput не проверялись. Server исследовательский, local-only и single-process/single-thread.
5. Sequence ограничена trainer contract 256 tokens с truncation; длинные документы вне smoke не проверялись.
6. Git CLI отсутствовал, но focused/full tests, py_compile и factual artifact assertions выполнены; production files не редактировались.
