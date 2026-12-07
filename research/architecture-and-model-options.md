# Архитектурный brief: hybrid ABSA-эмоции (MVP)

**Статус:** финальный brief для lead. Источник: DELIVERY-PLAN.md v0.6 + task-9. Production-код не менялся; датасеты не повторно исследуются.

## 1. Решённые контракты (CONFIRMED)

| Решение | Значение |
|---|---|
| Aspect semantics | Гибрид: entity aspects (PERSON/ORGANIZATION/… из датасета) + theme aspects (тематические; `aspect_type` отличает) |
| Emotions | 7: joy, sadness, fear, anger, surprise, disgust, neutral |
| Emotion bearer | Оценка события автором/редакцией; не эмоция участника |
| Dominance | Ровно одна доминирующая эмоция на аспект; multi-label нет |
| Aggregation | Правило большинства по mentions одного аспекта |
| Threshold | confidence < 0.60 → `low_confidence=true`, label сохраняется, не удаляется |
| Evidence | label + aspect span + opinion span (offsets + quote) |
| Coverage | Все аспекты словаря: `mentioned | not_mentioned`; null-поля для отсутствующих |
| Outputs | JSONL aspect-aggregate со списками spans + CSV flattened mention row |
| Interface | CLI + batch; вход JSONL/CSV, выход JSONL/CSV |
| Runtime | Python-only, строгий офлайн после setup, Ollama `/v1/systemone` |
| Models | RuOpinionNE + CABSAR primary, CEDR auxiliary; nimble:9b baseline (Q8_0/q4_K_M) |
| Gold | 50–100 новостей, два разметчика; macro-F1 + ECE предварительные |
| SLA | p95 ≤ 60 с/документ (warm); cold start отдельно |
| Failure | fail-fast + retry/backoff; без silent skip, без подмены модели |
| Language | не-RU → ошибка `unsupported_language` |

## 2. Минимальный entity-span extractor (без второй LLM)

Принцип: фиксированный словарь аспектов (label + вариант mention-строк) → точный поиск в нормализованном тексте (case-insensitive, Unicode NFKC, пробелы) → все не-overlap вхождения → span `[start, end)` по символам исходного текста + quote. Entity — по NER-типу словаря, theme — по тематической строке. Opinion span не извлекается отдельным вызовом: берётся ближайшее оценочное выражение из вывода модели (choice/score) или фиксированное окно ±N токенов вокруг aspect span с флагом `verified=false`. Нет второй LLM, нет генерации, детерминизм полный. Недостаток: пропускает паренормативные упоминания — компенсируется откалиброванной на golden set проверкой.

## 3. Exact JSON schema

Input item (JSONL/CSV row):
```json
{
  "id": "string",
  "text": "string",
  "language": "ru",
  "aspects": [{"id": "string", "label": "string", "type": "entity|theme", "dictionary": "string"}]
}
```

Output per document (JSONL aggregate):
```json
{
  "doc_id": "string",
  "language": "ru",
  "schema_version": "1.0",
  "aspects": [
    {
      "aspect_id": "string",
      "label": "string",
      "aspect_type": "entity|theme",
      "status": "mentioned|not_mentioned",
      "emotion": "string|null",
      "confidence": "number|null",
      "low_confidence": "boolean",
      "mentions": [
        {"mention_id": "string", "aspect_span": [n, n], "aspect_quote": "string",
         "opinion_span": [n, n] | null, "opinion_quote": "string | null",
         "emotion": "string", "confidence": "number", "source": "systemone"}
      ],
      "dominant_emotion": "string|null",
      "dominant_confidence": "number|null",
      "aggregation_rule": "majority",
      "tie_break": "string"
    }
  ],
  "errors": []
}
```

CSV mention view: строка на mention (`doc_id, aspect_id, label, aspect_type, status, mention_id, aspect_start, aspect_end, aspect_quote, opinion_start, opinion_end, opinion_quote, emotion, confidence, low_confidence, dominant_emotion`).

## 4. Module boundaries (Python-only)

- `io/loader` — JSONL/CSV в, валидация схемы входа, язык.
- `normalize` — Unicode NFKC, переносы/trim, язык (не ru → `unsupported_language`).
- `candidates` — entity-span extractor по словарю + theme-строки.
- `jev_client` — POST `/v1/systemone`, один вызов на (аспект, mention), retry/backoff, fail-fast, парсинг `answers.{id}`.
- `emotion_questions` — 7-эмоциональная анкета (раздел 5).
- `validator` — типы, диапазоны, перечисления, provenance, обязательные поля.
- `aggregator` — majority, tie-break, `dominant_emotion`, `low_confidence`.
- `sink` — JSONL aggregate + CSV mention view, одна внутренняя структура.
- `cli/batch` — вход, прогон, явный exit на ошибках; без silent skip.

## 5. System One вопросы (7 эмоций)

На каждый mentioned-аспект: `state = {text, aspect, aspect_type, author_evaluation: true}`. Вопросы (typed `choice`, без генерации):
- `emotion`: choice `{joy, sadness, fear, anger, surprise, disgust, neutral}`, инструкция — оценка автора/редакции события, связанного с аспектом, `confidence`.
- `dominant`: одна доминирующая эмоция из выборки (или напрямую из `emotion`).
- `confidence`: число [0,1]; < 0.60 → `low_confidence`.

Ограничения nimble: вопросы независимы, тело ≤ 64 KiB, контекст 8192, probability ≠ correctness.

## 6. Majority tie-break

Победитель — эмоция с наибольшим числом mentions. При равенстве — детерминированно: 1) наибольшая сумма confidence среди равных; 2) первый в фиксированном порядке таксономии (joy → sadness → fear → anger → surprise → disgust → neutral); 3) первый mention по порядку в тексте. Правило фиксируется в `tie_break`.

## 7. Retry / fail-fast

Ollama недоступен / timeout / malformed JSON → retry с экспоненциальным backoff (N=3), затем structured error, fail-fast (остальные документы не теряются). Подмена модели запрещена; silent skip запрещён; полный текст не логгируется (только debug-опция).

## 8. Три оставшихся product decision для lead

1. Состав и порядок фиксированного словаря аспектов (какие entity-типы и theme-строки, версия словаря, правило wildcard/out-of-taxonomy).
2. Числовой pass/fail порог качества (macro-F1 + ECE) и приемлемая вариативность при фиксированном seed/digest.
3. Допустима ли отдельная генеративная модель для каскада extractor → classifier (Q34 DELIVERY-PLAN), или фиксированный словарь достаточен без второй модели.

## 9. Acceptance contract (кратко)

- `POST /v1/systemone` на nimble, state на русском, 7-эмоциональный `choice` → HTTP 200, `answers` с вероятностями и confidence.
- Выход валиден по JSON-схеме: 7 эмоций, одна доминирующая, confidence ∈ [0,1], `low_confidence` при < 0.60, все аспекты словаря со статусом.
- JSONL и CSV консистентны (одна внутренняя структура).
- Офлайн после setup: без внешних API/телеметрии.
- p95 ≤ 60 с/документ (warm); cold start измеряется отдельно.
- fail-fast + retry/backoff; `unsupported_language` для не-RU.

## 10. Confirmed vs Open

CONFIRMED: раздел 1 (все контракты), модули, схема, retry, tie-break, SLA, модели primary/auxiliary.
OPEN: состав словаря аспектов (Q7), числовой quality threshold (Q20), каскад extractor-модель (Q34), поддержка русского nimble — эмпирически, точный digest/manifest тегов.
