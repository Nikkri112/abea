# absa-emotion

Минимальный локальный Python CLI для аспектно-ориентированной классификации эмоций в русских заголовках и коротких новостях через Ollama System One. Вторая LLM, генерация, GUI и REST API не используются.

## Установка

Требуются Python 3.12+, существующий `.venv` и локальный Ollama с моделью `nimble:9b-q4_K_M`. Из корня проекта:

```powershell
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip install -e '.[dev]'
```

Наблюдаемый результат: Python `3.12.10`; editable install `absa-emotion-0.1.0` успешно построен и установлен. Прямые зависимости: runtime `jsonschema 4.26.0`, dev `pytest 8.4.2`; остальные пакеты — их транзитивные зависимости и build backend.

Запуск выполняется из корня editable checkout: CLI читает `schemas/`, `config/aspects.json` и optional `config/entity_aspects.json` относительно проекта. Модели и datasets при запуске не скачиваются; endpoint обязан быть локальным.

## Вход и запуск

JSONL — один объект на строку; CSV — колонки с теми же именами. Обязательны непустые строки `document_id` и `text`; optional `source` и `language` (`"ru"`). Другие metadata допускаются на входе, но в canonical output сохраняется только `source`.

```json
{"document_id":"smoke-ru-1","text":"Экономика радует читателей."}
```

```powershell
.\.venv\Scripts\absa-emotion.exe analyze `
  --input tests\artifacts\smoke_input.jsonl `
  --output-jsonl tests\artifacts\smoke_output.jsonl `
  --output-csv tests\artifacts\smoke_mentions.csv `
  --model nimble:9b-q4_K_M `
  --timeout 180
```

Основные опции:

- `--aspects` — theme dictionary, default `config/aspects.json`; требуется ровно 12 записей.
- `--entity-aspects` — optional entity dictionary, default `config/entity_aspects.json`; отсутствующий файл означает отсутствие entity aspects.
- `--endpoint` — default `http://127.0.0.1:11434`; remote endpoint отклоняется.
- `--timeout` — положительный timeout каждой HTTP-попытки в секундах, default `120`.
- `--classification-context` — `sentence` (default) сохраняет существующий P2 payload и классифицирует только sentence context. Opt-in `document` передаёт совместимому local endpoint полный оригинальный short document и optional `state.aspect_mentions` с exact span+quote всех mentions этого aspect. Output `opinion_span`, `opinion_span_method=sentence_context`, aggregation и schema в обоих режимах одинаковы.
- `--dedup-entities` — opt-in объединение только двух entity candidates одного документа с одинаковой NFKC/whitespace/casefold-normalized mention surface: ровно один CABSAR и один RuOpinionNE. Сохраняется CABSAR aspect и объединяются все exact spans; themes, same-source и groups другой cardinality не меняются. Default выключен и сохраняет прежние rows/P2 payload. Тот же flag есть у `tools/build_seven_class_pilot.py`; он применяется только к явно новому `--output`, существующие pools автоматически не перестраиваются.
- `--debug` — metadata/debug logs с IDs и решениями; raw text не логируется даже в debug.

Текст должен быть преимущественно русским: не менее 2 букв из русского кириллического набора и доля таких букв не менее 50% от всех букв Unicode. Латинские имена (например, Yahoo или Microsoft) поэтому допустимы. Не-русский или преимущественно не-русский текст отклоняется. Ошибки fail-fast выводятся одним structured JSON в `stderr`, процесс возвращает `1`, например:

```json
{"error":{"code":"unsupported_language","message":"Only predominantly Russian text is supported.","document_id":"n1"}}
```

## Обработка и outputs

1. Mention matching — exact case-insensitive whole-phrase, NFKC/casefold, все непересекающиеся вхождения. `aspect_span=[start,end)` и quote ссылаются на исходный текст.
2. Все 12 theme aspects всегда присутствуют со `status=mentioned|not_mentioned`. Entity aspects включаются только при detected mentions; разные entity records по умолчанию не объединяются. Узкий cross-source exception действует только при явном `--dedup-entities` по правилу выше, без новых output schema fields.
3. `opinion_span` — всё предложение с mention. Это явно approximation: `opinion_span_method=sentence_context`, `opinion_span_verified=false`.
4. Каждый mention получает один System One `choice`: `joy/sadness/fear/anger/surprise/disgust/neutral`. Классифицируется авторская/редакционная оценка, не эмоции участников.
5. Aggregate — majority; tie: сумма confidence, затем фиксированный порядок taxonomy `joy → sadness → fear → anger → surprise → disgust → neutral`, затем порядок в тексте. `dominant_confidence` — среднее confidence mentions победившей эмоции. `emotion/confidence` — aliases dominant-полей.
6. `confidence < 0.60` даёт `low_confidence=true` без удаления label. Для not-mentioned emotion/confidence равны `null`, low_confidence — `false`.
7. HTTP ошибки, timeout и malformed response повторяются максимум 3 раза: backoff `0.25 * 2**attempt + uniform(0, 0.25)` секунды. После третьей ошибки — structured `systemone_error`, без silent skip или смены модели.

Canonical JSONL содержит `schema_version=1.0`, `document_id`, optional `source`, `text`, `language`, `model`, optional `elapsed_ms`, `aspects[]`, `errors=[]`. CLI записывает в `elapsed_ms` фактическое время inference+pipeline для каждого документа в миллисекундах, без чтения входа и записи batch; benchmark использует эти значения для p50/p95. Машинные контракты: `schemas/input.schema.json` и `schemas/output.schema.json`. Перед записью проверяются JSON Schema, confidence flags и provenance offsets/quotes.

CSV — одна строка на mention; not-mentioned aspects не создают строк. `doc_id` в CSV соответствует `document_id` в JSONL. CSV сохраняет оба span, quotes, span method, mention decision и aggregate decision.

## Benchmark

Benchmark offline сравнивает gold JSONL (`schemas/gold.schema.json`) с canonical prediction JSONL и не запускает inference:

```powershell
.\.venv\Scripts\absa-emotion.exe benchmark `
  --gold tests\artifacts\synthetic_gold.jsonl `
  --predictions tests\artifacts\synthetic_predictions.jsonl `
  --report "$env:TEMP\absa-emotion-synthetic-report.json"
```

Gold document содержит `document_id` и `aspects[]` с `aspect_id`, `label`, `aspect_type`, `status`, nullable `emotion` и optional legacy `aspect_span`/`opinion_span`. Guide-compatible aggregate также принимает `confidence`, `low_confidence`, `dominant_emotion`, `dominant_confidence` и `mentions[]`; каждый mention содержит `mention_id`, оба span/quote, `emotion`, `confidence`, `low_confidence`. Эмоции без spans допускаются; aspect-only annotations имеют `emotion=null`.

Report содержит отдельные `subsets.aspect` и `subsets.emotion`, `latency_ms` и плоский `aggregate` с основными метриками:

- Aspect exact/overlap (`unit="mention"`) — micro precision/recall/F1 с one-to-one matching внутри `document_id + aspect_id`. При непустом gold `mentions[]` каждый mention — отдельный item; иначе сохраняется legacy single-span/aspect-level fallback. Exact требует совпадения всех заполненных в gold spans (aspect и opinion). Overlap требует положительного пересечения `aspect_span`; для gold без span используется exact aspect-level match. Учитываются только `aspect_id`, размеченные в соответствующем gold document.
- Emotion (`unit="aspect"`) — один item на gold aspect с non-null aggregate `emotion` (alias `dominant_emotion`), не один item на mention; prediction также берётся из aspect aggregate. Accuracy, per-class precision/recall/F1 для семи классов и macro-F1 по классам с gold support. Missing prediction считается ошибкой classification.
- ECE — 10 равных confidence bins по парам с доступными prediction/emotion/confidence. `coverage` — доля не-`low_confidence` predictions среди gold emotion annotations; `low_confidence_accuracy` считается только по flagged predictions.
- Если в matched prediction documents есть `elapsed_ms` (на верхнем уровне или в `metadata`), сообщаются p50/p95 с линейной интерполяцией.
- Метрика без данных или с нулевым denominator имеет значение `"NOT_AVAILABLE"`, а не `0`; counts/support при этом остаются числовыми.

Checked-in fixtures полностью synthetic. Их проверяемые значения: exact F1 `0.4`, overlap F1 `0.8`, emotion macro-F1 `1/3`, ECE `0.3`; это тест runner, не quality baseline.

Реальный R4 baseline выполнен на adjudicated gold: 50 documents, 693 aspect rows, 101 mentioned aspect и 103 mentions. Успешно завершены Q4×3 (`nimble:9b-q4_K_M`, `Q4_K_M`) и Q8×1 (`nimble:9b`, `Q8_0`); во всех runs 50/50 documents matched, `analyze`/`benchmark` exit=`0/0`, document errors=`0`. Aspect metrics имеют support/predicted=`103/103`, emotion support=`101`.

| Run | Model | Aspect exact F1 | Aspect overlap F1 | Emotion accuracy | Emotion macro-F1 | ECE | Coverage | p50, ms | p95, ms |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `q4-post1b` | Q4 | 0.873786 | 1.000000 | 0.564356 | 0.433193 | 0.210947 | 0.712871 | 1339.421 | 3657.807 |
| `q4-post2` | Q4 | 0.873786 | 1.000000 | 0.564356 | 0.433193 | 0.210947 | 0.712871 | 1465.820 | 4639.248 |
| `q4-post3` | Q4 | 0.873786 | 1.000000 | 0.564356 | 0.433193 | 0.210947 | 0.712871 | 1441.914 | 3733.839 |
| `q8-post1` | Q8 | 0.873786 | 1.000000 | 0.594059 | 0.456696 | 0.257487 | 0.742574 | 1994.367 | 5586.578 |

После удаления только top-level `elapsed_ms` все три Q4 run совпадают по exact normalized document hash для 50/50 documents в каждой паре и при общем сравнении; status/emotion/spans также совпадают 50/50. Q8 repeat determinism не оценивался, поскольку выполнен один required run.

**SLA p95 ≤60 с/документ: PASS** для всех четырёх successful runs в этой среде. **Quality gap остаётся:** emotion macro-F1 Q4=`0.433193`, Q8=`0.456696`, то есть ниже целевого `0.70`; baseline не является quality gate PASS.

Источники: [фактический Q4/Q8 benchmark report](research/q4-q8-benchmark-report.md) и [независимая проверка артефактов](research/q4-q8-independent-review.md) (**PASS**, расхождений метрик не найдено).

### Dev-selected P2 prompt

Production использует профиль **P2**, выбранный заранее по aggregate на отдельном 20-документном dev-set с zero overlap к held-out gold: [dev prompt experiment](research/dev-prompt-experiment.md). На dev P2 дал mention accuracy `0.750` и supported-class macro-F1 `0.857` против `0.625`/`0.769` у baseline P0. Held-out gold при выборе профиля не читался.

Ограничение: все 24 mention в dev-consensus имеют класс `neutral`. Поэтому dev-эксперимент подтверждает подавление false-positive author emotions, но не доказывает качество остальных шести классов. После P2 выполняется ровно одна held-out оценка; её результат не используется для повторного prompt tuning.

Единственная held-out оценка P2 на Q4 дала: emotion accuracy `0.722772`, macro-F1 `0.512858`, ECE `0.137150`, coverage `0.851485`, p50/p95 `1280.668/3613.303` ms. Относительно baseline macro-F1 вырос на `+0.079665`, ECE снизился на `0.073797`, accuracy выросла на `0.158416`; целевой macro-F1 `≥0.70` всё ещё не достигнут. Полный расчёт и frozen-prompt protocol: [heldout P2 evaluation](research/heldout-p2-evaluation.md).

### Экспериментальный RU-JEV runtime (не production baseline)

Проверен официальный `besktech/ru-jev` v1.3 через released head и localhost `/v1/systemone`. Production Ollama/Nimble не заменён. Клиент поддерживает как Ollama `answers.emotion.confidence`, так и RU-JEV `providerMetadata.ru_jev.confidence.emotion`.

Внешний pinned snapshot: `C:\Users\nikki\AppData\Local\absea-emotion\cache\models\ru-jev\526577b4d3643b6c4796f753d76b8a197d7868b7`. Официальные веса и heads проверены по SHA-256; отдельный CPU venv находится в `C:\Users\nikki\AppData\Local\absea-emotion\runtime\ru-jev\venv`.

```powershell
$env:RU_JEV_MODEL = 'C:\Users\nikki\AppData\Local\absea-emotion\cache\models\ru-jev\526577b4d3643b6c4796f753d76b8a197d7868b7'
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$work = 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\ru-jev\sources\code-6dc3c2d2d5597b7de8e60d78ee6c4d063385fcce'
& 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\ru-jev\venv\Scripts\python.exe' -m uvicorn serve.app:app --host 127.0.0.1 --port 8765 --log-level warning
```

Запускать из `$work`. Затем текущий CLI можно направить на этот endpoint:

```powershell
.\.venv\Scripts\absa-emotion.exe analyze `
  --input tests\artifacts\smoke_input.jsonl `
  --output-jsonl "$env:TEMP\ru-jev-output.jsonl" `
  --output-csv "$env:TEMP\ru-jev-mentions.csv" `
  --endpoint http://127.0.0.1:8765 `
  --model ru-jev-v1.3 --timeout 180
```

Фактический CLI smoke: exit `0`, JSON Schema валидна. **Zero-shot quality gate не пройден:** neutral FPR `20/24=0.833333`, CEDR auxiliary accuracy `23/70=0.328571`, macro-F1 `0.165476`. Поэтому RU-JEV не является заменой P2. Новый corpus и отсутствие достаточного class coverage описаны в [итоговом отчёте](research/ru-jev-experiment-result.md).

После этого был обучен research-only decision head на 280 synthetic +20 real hard-neutral examples с temperature calibration на neutral dev. Locked regression: accuracy `0.821782` (выше P2), ECE `0.067226` (лучше P2), coverage `0.881188`, но **macro-F1 `0.374440` против P2 `0.512858`**. Candidate не принят из-за `joy=0/3` и `anger recall=1/7`; production P2 не заменён. Полный отчёт: [decision-head fit and locked regression](research/ru-jev-head-fit-report.md).

Воспроизведение successful run из external cache (из корня проекта; для Q8 задать `$runName='q8-post1'` и `$model='nimble:9b'`):

```powershell
$cache = 'C:\Users\nikki\AppData\Local\absea-emotion\cache'
$runName = 'q4-post1b' # также q4-post2 или q4-post3
$model = 'nimble:9b-q4_K_M'

& '.\.venv\Scripts\absa-emotion.exe' analyze `
  --input "$cache\gold\annotation-input.jsonl" `
  --output-jsonl "$cache\benchmark\$runName\predictions.jsonl" `
  --output-csv "$cache\benchmark\$runName\mentions.csv" `
  --model $model --timeout 180

& '.\.venv\Scripts\absa-emotion.exe' benchmark `
  --gold "$cache\gold\gold-adjudicated.jsonl" `
  --predictions "$cache\benchmark\$runName\predictions.jsonl" `
  --report "$cache\benchmark\$runName\benchmark-report.json"
```

После воспроизведения всех четырёх runs независимый aggregate пересчёт запускается без нового inference:

```powershell
& '.\.venv\Scripts\python.exe' "$cache\benchmark\aggregate_task52.py"
```

## Проверки и наблюдаемые результаты

Полный offline suite (real test явно opt-in):

```powershell
.\.venv\Scripts\python.exe -m pytest -q
# 35 passed, 1 skipped in 0.98s
```

Полный suite, включая реальный q4_K_M inference через установленный `absa-emotion.exe`:

```powershell
$env:ABSA_REAL_SMOKE='1'
.\.venv\Scripts\python.exe -m pytest -q
# 36 passed in 2.20s
```

Отдельный reproducible real smoke — команда запуска из раздела «Вход и запуск»:

```text
SMOKE_EXIT=0
SMOKE_ELAPSED_MS=1429
JSONL_SCHEMA_VALID=1 THEMES=12 CSV_ROWS=1 EMOTION=joy CONFIDENCE=0.992289
```

Это warm smoke одного короткого примера, не latency/quality benchmark. Артефакты: `tests/artifacts/smoke_input.jsonl`, `tests/artifacts/smoke_output.jsonl`, `tests/artifacts/smoke_mentions.csv`. Тест `tests/test_real_smoke.py` повторно проверяет entry point, JSON Schema, 12 themes и JSONL↔CSV consistency.

## Ограничения MVP

- Strict language check без dependency — алфавитная проверка по доле русской кириллицы, а не полноценная языковая идентификация всех Cyrillic языков; Latin proper names разрешены, а преимущественно не-русский текст отклоняется.
- Exact dictionary matching не восстанавливает неперечисленные падежные формы и неизвестные сущности.
- Sentence-context opinion span может включать шум и пропускать оценку вне предложения.
- System One confidence не откалиброван как correctness: ECE Q4=`0.210947`, Q8=`0.257487`; одна 50-doc adjudicated выборка не доказывает обобщение на другие корпуса.
- Quality gap: baseline emotion macro-F1 Q4=`0.433193`, Q8=`0.456696`; текущий dev-selected P2 Q4=`0.512858`, что всё ещё ниже целевого `0.70`. SLA p95 ≤60 с PASS относится только к этой машине, batch и последовательному режиму; Q4 baseline determinism доказан для трёх runs, Q8 repeat determinism не измерялся.
- Canonical JSONL намеренно содержит исходный `text` по утверждённому контракту; ограничение raw text относится к logs/errors.
