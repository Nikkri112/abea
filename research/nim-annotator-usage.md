# Standalone NVIDIA NIM annotator (task-163)

Дата: 2026-11-29.

## STATUS

**DONE — отдельный stdlib-only CLI и полностью mock-проверенный двухэтапный контракт.** Production-код не изменён. Hosted NVIDIA API не вызывался, реальные метки не создавались.

## Простой запуск из PowerShell

Нужен Python 3.12+; устанавливать пакеты не требуется. Из корня проекта:

```powershell
$env:NVIDIA_API_KEY = Read-Host 'NVIDIA API key'
.\.venv\Scripts\python.exe .\annotate_nim.py --input .\annotation-blind.csv --output-dir .\nim-annotations --qps 1
```

Ключ существует только в переменной окружения текущего процесса. Вместо `NVIDIA_API_KEY` допускается `NGC_API_KEY`. CLI-option, файл или аргумент для ключа отсутствуют. Не публикуйте значение переменной и не записывайте его в скрипт.

Перед платным/сетевым запуском можно проверить один payload без key и без HTTP:

```powershell
.\.venv\Scripts\python.exe .\annotate_nim.py --input .\annotation-blind.csv --dry-run --limit 1
```

Dry-run печатает оба request payload в stdout и не создаёт output directory. Список доступных моделей после установки env key:

```powershell
.\.venv\Scripts\python.exe .\annotate_nim.py --list-models
```

## Input и model

Обязательные input fields: `document_id,text,aspect_id,label,aspect_type`, а также aliases `mentions` **или** `aspect_mentions`, `evidence` **или** `sentence_evidence` (UTF-8/UTF-8 BOM допускаются). Минимальный header:

```text
document_id,text,aspect_id,label,aspect_type,mentions,evidence
```

Реальный v2-like header с `aspect_mentions`, `sentence_evidence`, существующими annotation columns и любыми дополнительными columns также поддерживается. Если присутствуют оба alias, для prompt используется canonical `mentions`/`evidence`.

`document_id`, `aspect_id`, `text` обязаны быть непустыми; пара `(document_id, aspect_id)` уникальна, duplicate header fields запрещены. Input открывается read-only и не перезаписывается. В prompt попадают только пять base fields и нормализованные `mentions`/`evidence` как CSV strings; preexisting annotation hints и прочие extra fields в prompt не передаются. Все original columns сохраняются в outputs.

- Chat endpoint: `https://integrate.api.nvidia.com/v1/chat/completions`.
- Default model: `nvidia/nemotron-3-ultra-550b-a55b` (подтверждён в фактическом `/models` пользователя).
- Reasoning отключается по умолчанию: в payload передаётся `chat_template_kwargs={"enable_thinking": false}` и `max_tokens=1024`. Это убирает главный источник timeout у reasoning-моделей. Включить reasoning можно флагом `--enable-thinking`.
- Если основная модель не отвечает для конкретной строки, можно указать `--fallback-model <id>`: такая строка будет размечена резервной моделью, а её `annotator_id` запишет фактически использованную модель.
- Одна неуспешная строка **не прерывает весь прогон**: остальные строки обрабатываются, неуспешная попадает в `failed-rows.jsonl`, а финальный статус становится `INCOMPLETE`. Повторный запуск той же команды повторяет только неуспешные строки (успешные пропускаются через checkpoint).
- Override: `--model <id>` имеет приоритет над env `NVIDIA_MODEL`.
- `--limit N` выбирает только первые N input rows; N обязано быть положительным.
- `--workers 1` — единственный поддерживаемый режим; `--qps` ограничивает частоту HTTP-попыток, `--qps 0` отключает pacing. Default timeout — 120 секунд. `--retries` принимает 1..10, default 3; при нестабильной сети можно увеличить, например `--timeout 300 --retries 5`.

## Two-stage JSON contract

Для каждой selected aspect row последовательно отправляются **два** OpenAI chat-completions requests с `response_format={"type":"json_object"}` и `temperature=0`:

1. `aspect_valid`: exact JSON object `{"aspect_valid":"accepted|rejected|needs_review","review_notes":"..."}`.
2. `author_emotion`: exact JSON object `{"author_emotion_label":"joy|sadness|fear|anger|surprise|disgust|neutral|", "needs_review":false, "review_notes":"..."}`.

Markdown fences, prose вокруг JSON, missing/extra fields, неверные types и неизвестные labels отклоняются. Пустой emotion label допустим только с `needs_review=true`.

Поддерживаются также NIM responses с `content=null`: parser извлекает итоговый JSON из `reasoning_content` после закрытия reasoning, а не сам reasoning. Дополнительно поддержаны `content` как список text parts. Если итогового JSON нет, запуск завершается ошибкой без выдуманной разметки.

- `aspect_valid=rejected` → `author_emotion_label=""`, `needs_adjudication=false` (невалидный аспект не является neutral-аспектом).
- `aspect_valid=needs_review` или emotion `needs_review=true` → `needs_adjudication=true`, emotion label остаётся пустым.
- **Текст без явной авторской эмоции — это метка `neutral`, а не отказ.** Prompt прямо требует `neutral` + `needs_review=false` для фактических новостей; `needs_review` используется только при невалидном аспекте или реальном противоречии между двумя эмоциями.
- Ни один error/uncertain/rejected path не заменяется на `neutral` или другую выдуманную метку.
- `429`, `5xx` и network errors получают до трёх попыток с exponential backoff `1,2,4...` секунды плюс jitter `0..0.25`; `400/401/403` fail-fast. Invalid JSON/schema также fail-fast.

## Checkpoint, resume и outputs

После успешного smoke на первой строке полный запуск с `--limit 1` больше не нужен. Для возобновления полного набора используйте увеличенный timeout/retry:

```powershell
.\.venv\Scripts\python.exe .\annotate_nim.py `
  --input ".\nim-input\annotation-blind.csv" `
  --output-dir ".\nim-annotations" `
  --timeout 300 --retries 5 --qps 1
```

Checkpointed строки повторно не вызывают API; старые ошибки сохраняются, новые дописываются.

Повторный запуск той же команды с теми же input/output/model возобновляет работу. `checkpoint.json` атомарно обновляется **после каждой успешно завершённой row**. Уже checkpointed rows не вызывают API повторно. Изменение input SHA-256, model или base URL отклоняется вместо смешивания runs. При `--limit` resume относится к выбранному input prefix.

Output directory содержит:

- `annotated.csv` — все исходные fieldnames в исходном порядке плюс только отсутствующие `author_emotion_label`, `aspect_valid`, `aspect_review_note`, `annotator_id`, `verified_at`, `needs_adjudication`, `locked=false`, `second_annotator_id`, `agreed`, `human_notes`; существующие columns не дублируются. Review notes двух stages объединяются в `aspect_review_note`.
- `annotations.jsonl` — те же completed rows с boolean `needs_adjudication`/`locked`.
- `raw-responses.jsonl` — payload и raw response/error для каждой попытки, без Authorization headers.
- `errors.jsonl` — structured records всех failed attempts; сохраняется между resume runs.
- `checkpoint.json` — input hash/model/base URL и completed annotations.
- `manifest.json` — model/base URL, input SHA-256, output SHA-256, counts, seven-class distribution, `evaluation_mode=llm_judged`, `human_verification=false`, `agreement=NOT_AVAILABLE`.

Manifest и stdout не содержат API key. Секрет также redact-ится из raw HTTP/error records, если endpoint или transport echo-ит его. `annotator_id` имеет вид `nim:<model>`; это LLM judgment, не human verification и не inter-annotator agreement.

## TESTS / RESULTS

Все HTTP tests используют `monkeypatch`-ed `urllib.request.urlopen`; реальная сеть не нужна. Публичный seam — `annotate_nim.main([...])`.

Покрыты success, exact request/JSON contracts, input immutability, `429/5xx/network` retry/backoff/jitter, `400/401/403` fail-fast, invalid/markdown/prose JSON, checkpoint resume после interruption, все aspect states и emotion review, no-key/no-secret-leakage, dry-run/limit/model precedence, list-models через `NGC_API_KEY`, а также v2 aliases и value preservation всех extra columns без prompt leakage.

Фактические команды:

```text
.\.venv\Scripts\python.exe -m pytest tests/test_annotate_nim.py -q -p no:cacheprovider
20 passed in 0.40s

.\.venv\Scripts\python.exe -m py_compile annotate_nim.py tests/test_annotate_nim.py
exit 0

.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
306 passed, 1 skipped in 8.09s
SKIPPED tests/test_real_smoke.py: set ABSA_REAL_SMOKE=1 for local q4_K_M inference
```

Skip — существующий opt-in local-inference test, не failure. Hosted API и real smoke не запускались.

## BLOCKERS / residual risks

- Блокеров для tooling acceptance нет. Реальное качество модели и фактические annotation outputs не оценивались: для hosted run нужен пользовательский env key и явный запуск команды выше.
- Это single-LLM annotation evidence, не human-verified gold. Перед clean train/evaluation нужны независимая проверка и adjudication `needs_review` rows.
- Whole-state JSON checkpoint перезаписывается после каждой row; для очень больших inputs можно заменить его append-only checkpoint без изменения CLI contract.
