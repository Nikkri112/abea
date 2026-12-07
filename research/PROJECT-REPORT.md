# Полный отчёт по проекту ABSA Emotion

Дата фиксации: **2026-12-01**.
Каталог проекта: `C:\Users\nikki\Downloads\absea`.

## 1. Итоговый статус

### Главный результат

Лучший измеренный результат по **пяти классам** на human dev-v2:

> **Q4 P3 document — macro-F1 `0.675377`, accuracy `0.721649`, поддержаны все пять классов.**

Цель `macro-F1 ≥ 0.70` на этом наборе **не достигнута**, а независимая финальная all-five acceptance не проведена. Production не продвигался.

### Что реально сделано

- Реализован локальный aspect-based emotion pipeline для русских новостей.
- Поддержаны exact aspect spans, entity/theme aspects, `not_mentioned`, rejected aspects, JSONL/CSV и benchmark reports.
- Сравнены P2 sentence, P2 document, P3 document, Q4/Q8 и offline majority.
- Подготовлены human, blind и LLM-judged datasets с leakage/dedup controls.
- Проведены реальные эксперименты с Qwen3.5, RU-JEV, sentiment auxiliary и LoRA.
- Реализован standalone NVIDIA NIM annotator с checkpoint/resume, retries, raw evidence и fail-fast validation.
- Реально обучен LoRA на RU-JEV ModernBERT; получен и задокументирован STOP по качеству.
- Найдены официальные HF-веса Nimble и подготовлен QLoRA pilot.

### Что не сделано

- **Nimble QLoRA фактически не запускался**: база Qwen3.5-9B не скачана (`0/4 safetensors shards` на момент отчёта).
- Нет независимой all-five acceptance с macro-F1 ≥ 0.70.
- Нет human-verified balanced training corpus для пяти эмоций.
- Production default не изменялся: **`nimble:9b-q4_K_M`, P2, sentence context**.

## 2. Продуктовые решения и ограничения

Первоначальная задача — классификация **авторской/редакционной эмоции к аспекту**, а не эмоций участников, цитат или просто негативности события.

Пользователь позднее изменил taxonomию с семи классов на пять:

```text
joy, sadness, fear, anger, neutral
```

`surprise` и `disgust` исключены из новых training/acceptance experiments. Исторические семиклассовые reports не переписывались.

Обязательные правила:

- Production inference остаётся локальным.
- Hosted NVIDIA NIM используется только для annotation/evaluation.
- LLM-judged labels не называются human-verified gold.
- Rejected/uncertain aspects никогда не превращаются в `neutral`.
- `rejected` → `aspect_valid=rejected`, empty emotion, not-mentioned в document gold.
- Exact spans проверяются против исходного текста.
- Старый held-out не используется для prompt/hyperparameter tuning.
- Neutral collapse не принимается как улучшение.

## 3. Runtime и архитектура

### Production runtime

- Windows, Python 3.12.
- Ollama `0.40.17`.
- Production model: `nimble:9b-q4_K_M`, Q4_K_M.
- Alternate model: `nimble:9b`, Q8_0 — не FP16.
- `/v1/systemone`, typed decisions.
- Default: P2 prompt, sentence context, max 3 attempts, structured errors.
- GPU: RTX 4050 Laptop, 6 141 MiB VRAM; обе Nimble variants используют CPU offload.

### Основные возможности

- `--classification-context document`;
- `--prompt-profile p3-document`;
- `--dedup-entities`;
- optional generic `/api/chat` transport;
- document-level benchmark: aspect exact/overlap, emotion accuracy/macro-F1/per-class, ECE, coverage, latency;
- offline majority без новых model calls.

### NIM standalone annotator

`annotate_nim.py`:

- stdlib-only, OpenAI-compatible `/chat/completions`;
- env-only `NVIDIA_API_KEY` / `NGC_API_KEY`, ключ не записывается в artifacts;
- two-stage `aspect_valid → author_emotion`;
- checkpoint после каждой успешной строки, resume без повторных запросов;
- raw responses/errors и hashes;
- retries/backoff, per-row failure isolation, `--retries`, `--fallback-model`;
- `--dry-run`, `--limit`, `--list-models`, `--timeout`, `--qps`;
- обработаны `content=null`, `reasoning_content`, text parts и timeout behavior.

Текущая NIM model для разметки: `nvidia/nemotron-3-ultra-550b-a55b`.

## 4. Данные

| Набор | Назначение | Объём / ограничения |
|---|---|---|
| Clean human pilot | Training/selection | 77 clean rows после deterministic cleaning; surprise=0 |
| Dev-v2 human blind | Main development benchmark | 80 docs, 108 mentioned aspects, 110 mentions |
| Reserve-v2 | Independent LLM-judged evaluation | 50 docs, 71 mentioned aspects |
| Natural-v3 | Independent news-only pool | 50 docs, 108 aspects; zero overlaps |
| RuOpinionNE-400 | NIM annotation/training expansion | 400 docs/400 exact aspects, POS/NEG 200/200 only for selection diversity |
| Rare-emotion pool | Fear/surprise/disgust retrieval | 64 rows: fear50, surprise13, disgust1; cue ≠ label |
| NIM 71 annotations | LLM-judged benchmark | 58 accepted, 13 rejected; fear/sadness=0 |
| NIM 400 v2 | Training expansion | 380 accepted, 20 rejected; neutral=354, joy16, sadness4, anger5, disgust1, fear/surprise=0 |

Все новые pools прошли exact-span, unique-ID и leakage checks. Для RuOpinionNE-400:

- 462 000 reference pairs: ID/exact/normalized/near overlaps = 0;
- 79 800 internal pairs: near duplicates = 0;
- deterministic rebuild: 8/8 files byte-identical;
- independent review PASS.

LLM-разметка имеет `evaluation_mode=llm_judged`, `human_verification=false`, agreement `NOT_AVAILABLE`.

## 5. Исторические benchmark-результаты

### Human dev-v2, семь классов (до смены taxonomии)

| Вариант | Macro-F1 | Accuracy | Комментарий |
|---|---:|---:|---|
| P2 sentence | 0.535488 | 0.616822 | Baseline |
| Q4 P2 document | 0.561031 | 0.644860 | Улучшение на dev |
| **Q4 P3 document** | **0.589337** | **0.672897** | Лучший семиклассовый dev |
| P2/P3 majority | 0.578024 | — | Три offline votes |

Legacy regression:

- P2 sentence: `0.512858`;
- Q4 P2 document: `0.525520`;
- P3 document: `0.508481` — P3 неустойчив между наборами.

### Независимые/LLM-judged провалы

- LLM-judged reserve: macro-F1 **`0.311099`**, all-seven support есть, но disgust recall=0/23; judge agreement 3/44.
- Natural-v3: P2 document **`0.134684`**, majority **`0.137714`**; surprise=0, judge agreement 3/70. Набор и gold ненадёжны для all-seven acceptance.

Эти результаты нельзя трактовать как достоверную оценку production quality: LLM gold сам несогласован.

## 6. Альтернативные модели и auxiliary experiments

### Qwen3.5-9B

Модель скачана, structured `/api/chat` smoke PASS.

- P2 sentence: `0.329164`;
- P3 document: `0.399440`;
- Nimble+Qwen majority: `0.560937` < Nimble P3 `0.589337`.

**STOP, production не продвигался.**

Как annotator Qwen не прошёл: macro-F1 `0.367351`, agreement с RU-JEV `4/56`.

### RU-JEV synthetic head

Старый held-out: `0.374440` против P2 `0.512858`; joy recall=0/3. Кандидат отклонён.

### Sentiment auxiliary / last-2 encoder

- no-aux: `0.162347`;
- sentiment-init: `0.168254`;
- P2: `0.535488`.

У обоих encoders zero recall для четырёх поддерживаемых классов. **STOP.**

### GoEmotions

Подготовлено 2 800 noisy comment-level rows, 400/class. Это не ABSA gold.

LLM jury:

- translation 24/24 PASS;
- overall label correctness 14/24 < 0.75;
- disgust correctness 6/12 = 0.50.

**Training NOT ALLOWED**, полноценное GoEmotions training не запускалось.

## 7. Пятиклассовый benchmark

Human dev-v2, dropped labels исключены из emotion subset по обеим сторонам; aspect metrics считаются отдельно.

| Вариант | Support | Accuracy | Supported macro-F1 | All-five |
|---|---:|---:|---:|---|
| Q4 P2 sentence | 95 | 0.673684 | 0.619221 | true |
| Q4 P2 document | 97 | 0.690722 | 0.645581 | true |
| **Q4 P3 document** | 97 | **0.721649** | **0.675377** | **true** |
| Q4 majority | 97 | 0.690722 | 0.665935 | true |
| Q8 P3 document | 96 | 0.687500 | 0.616714 | true |
| Q4 P4 document | 97 | — | 0.650510 | true |

P4 был измерен, оказался хуже P3 и **удалён из production кода**.

### Лучший Q4 P3 document по классам

| Класс | Support | F1 |
|---|---:|---:|
| joy | 8 | 0.769231 |
| sadness | 7 | 0.500000 |
| fear | 7 | 0.727273 |
| anger | 25 | 0.590909 |
| neutral | 50 | 0.789474 |

Aspect exact/overlap F1: `0.995434`.

Error analysis P3: основная проблема — `anger→neutral` (11 cases), затем `neutral→anger` (4), `sadness→neutral` (3).

### NIM-gold, только три поддерживаемых класса

| Вариант | Supported macro-F1 | Классы |
|---|---:|---|
| Q4 P2 document | 0.393720 | joy/anger/neutral |
| Q4 P3 document | 0.424113 | joy/anger/neutral |
| Q4 majority | 0.389499 | joy/anger/neutral |
| **Q8 P3 document** | **0.619048** | joy/anger/neutral |

`sadness=0`, `fear=0`, поэтому эти значения **не являются all-five acceptance**. Q8 P3 0.619048 также опирается только на joy/anger support по 1.

## 8. Фактический RU-JEV LoRA

Это был настоящий PEFT LoRA на **RU-JEV ModernBERT HF**, не Nimble и не QLoRA.

### Training contract

- Fit: 429 rows / 403 docs.
- Aux-dev: 26 rows / 11 docs, только checkpoint selection.
- Sources: 379 NIM-v2 + 50 clean77 human.
- Labels: neutral388, joy19, anger14, sadness6, **fear2**.
- Zero document/text overlap.
- LoRA r=8, alpha=16, target `Wqkv,Wo`.
- 100 optimizer steps, 2 epochs.
- Trainable parameters: 1 152 773.
- Peak reserved VRAM: **1 621 098 496 bytes**.

### Quality

- Supported aux-dev macro-F1: **`0.175`**.
- Все 12 non-neutral examples предсказаны `neutral`.
- `neutral_fpr=1.0`, min supported recall=0.
- Joy support в aux-dev = 0, поэтому all-five macro не вычислим.

**Independent verdict: STOP.** Причина — data imbalance и недостаток non-neutral examples, а не LoRA feasibility или память.

Checkpoint сохранён в:

`C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\lora-five-class-experiment\checkpoint`

Production не продвигался.

## 9. Nimble QLoRA

### Найденные официальные веса

- Adapter: [bespokelabs/Bespoke-Nimble-9B](https://huggingface.co/bespokelabs/Bespoke-Nimble-9B)
- Revision: `bd792f44ec8e265be861bfcdf4e05967ffe0e858`
- `adapter_model.safetensors`: **173 188 512 bytes**, скачан.
- LoRA r=16, alpha=32, dropout=0.05, Apache-2.0.

База:

- [Qwen/Qwen3.5-9B](https://huggingface.co/Qwen/Qwen3.5-9B/tree/c202236235762e1c871ad0ccb60c8ee5ba337b9a)
- Требуемый revision: `c202236235762e1c871ad0ccb60c8ee5ba337b9a`.
- Индекс/tokenizer/config скачаны, но **0/4 safetensors shards готовы**.

### Готовые gates

- `bitsandbytes 0.50.2` CUDA quantize/dequantize PASS.
- torch 2.8.0+cu128, CUDA/BF16 PASS.
- peft 0.22.0 PASS.
- transformers 5.22.1 Qwen3.5 support PASS.
- Released v2 contract и prompt source hashes PASS.
- Frozen 429/26 data manifest PASS.

`tools/train_nimble_qlora.py` реализует:

- NF4 + double quantization + BF16 autocast;
- released `schema_candidate_classification_v2`;
- candidate tokens A–E для пяти эмоций;
- один smoke optimizer step и memory report;
- `--fit` только после сохранённого `SMOKE_PASS`.

**Actual Nimble QLoRA smoke/fit не выполнялись, метрик нет.** Оставшиеся фоновые downloads остановлены при составлении отчёта.

## 10. Проверки и независимые reviews

Финальный offline suite:

```text
326 passed, 1 skipped
```

Skip — opt-in `tests/test_real_smoke.py`, требующий `ABSA_REAL_SMOKE=1`.

Независимые reviews подтвердили:

- RuOpinionNE-400 package PASS;
- five-class benchmark evidence PASS;
- RU-JEV LoRA STOP;
- Nimble QLoRA contract/gates PASS;
- production default unchanged;
- historical seven-class artifacts не переписаны.

## 11. Основные файлы

- Production: `src/absa_emotion/`.
- NIM annotator: `annotate_nim.py`.
- Five-class benchmark: `tools/five_class_benchmark.py`.
- Error analysis: `tools/five_class_error_analysis.py`.
- RU-JEV LoRA: `tools/train_lora_five_class.py`.
- Nimble QLoRA: `tools/train_nimble_qlora.py`.
- RuOpinionNE-400 builder: `tools/build_ruopinionne_nim_pool.py`.
- Rare-emotion builder: `tools/build_rare_emotion_nim_pool.py`.

Отчёты:

- `research/five-class-benchmarks.md`;
- `research/lora-five-class-experiment.md`;
- `research/lora-five-class-review.md`;
- `research/nimble-hf-weights-search.md`;
- `research/nimble-training-contract.md`;
- `research/nimble-qlora-experiment.md`;
- `research/nimble-weights-download.md`;
- `research/r13-five-class-and-qlora-review.md`.

## 12. Что остаётся сделать

1. Скачать 4 safetensors shards Qwen3.5-9B в `cache/models/qwen3.5-9b`.
2. Запустить один Nimble QLoRA smoke; только после PASS — bounded fit.
3. Не повторять подбор hyperparams на 26-row aux-dev.
4. Получить больше emotion-rich, document-disjoint данных, особенно fear/sadness/anger.
5. Провести новую независимую all-five evaluation; dev-v2 уже использовался для выбора P3.
6. При реальном улучшении — merge/convert HF checkpoint в GGUF и отдельно проверить SystemOne contract.
7. Не выдавать LLM-judged data за human-verified gold и не принимать neutral collapse.

## Финальная формулировка

Проект получил рабочий локальный pipeline, воспроизводимые datasets/benchmarks, standalone NIM annotator и реальные training experiments. Лучший пятиклассовый dev-результат — **Q4 P3 document `0.675377`**, но цель `0.70` не достигнута. RU-JEV LoRA технически работает, но провалился по качеству. Официальный путь для настоящего Nimble QLoRA найден и подготовлен, однако сам QLoRA ещё не запускался из-за неполной загрузки базы.
