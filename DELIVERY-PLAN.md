# DELIVERY PLAN — ABSA-EMOTION-RU

> **Статус документа:** ACTIVE / APPROVED BASELINE. Текущий раунд R9 направлен на новый человеком проверенный 7-class gold и macro-F1 ≥ 0.70; старый locked-test не используется для настройки.

## 1. Metadata

- Task ID: `goal-6075b7b8-2698-49ec-97d0-c6f6525a5796`
- Previous Task ID: `goal-24ae0680-92dc-45a2-b802-23fee48260b3`
- Title: Достижение 7-class emotion macro-F1 ≥ 0.70 на новом человеком проверенном gold
- Status: `READY_R13_RU_JEV_ZERO_SHOT_EVALUATED`
- Plan Version: `0.76`
- Last Updated: `2026-11-27`
- Workspace: `C:\Users\nikki\Downloads\absea`

## 2. Objective

- **User goal:** построить локально воспроизводимый пайплайн, который принимает русскоязычные новостные тексты, определяет аспекты и связанные с ними эмоции/оценочные отношения, валидирует результат и сохраняет его в согласованном структурированном формате.
- **Expected outcomes:**
  1. Проверенный локальный runtime Ollama и доступная модель `nimble:9b` либо согласованная замена.
  2. Согласованный входной/выходной контракт и словарь аспектов.
  3. Работающий пайплайн с воспроизводимыми результатами и проверками качества.
  4. Набор эталонных русскоязычных примеров, воспроизводимый benchmark и отчёт о качестве.
  5. Документация запуска, конфигурации, ограничений и известных рисков.
  6. Воспроизводимая оценка альтернативных JEV-весов и, при обосновании, дообученной decision head/LoRA без tuning на текущем held-out.

## 3. Текущее понимание и предварительная архитектура

### 3.1. Что уже установлено

- Целевая среда — локальная Windows; пользователь подтвердил, что Ollama не установлен, и разрешил его установку вместе с моделями.
- Локальный read-only аудит (23.11.2026) показал: Windows 10 Pro, i5-12450H, 15.74 GiB RAM, RTX 4050 Laptop с 6141 MiB VRAM. `ollama`, `python` и `git` не обнаружены в `PATH`, стандартных путях, uninstall-реестре, службах/процессах Ollama и на порту 11434.
- Базовый decision-model baseline — Ollama `nimble:9b`; пользователь также согласовал сравнение с русскоязычными JEV-кандидатами.
- Целевая таксономия — базовые 7 эмоций, ровно одна доминирующая эмоция на аспект; отдельная sentiment-полярность не запрошена.
- Носитель эмоции — авторская/редакционная оценка новостного события, а не приписывание чувств участникам.
- Аспекты MVP — гибрид: entity aspects из публичных наборов (PERSON/ORGANIZATION/…) плюс тематические аспекты с отдельным `aspect_type`; для каждого аспекта нужны label, span аспекта и span выражения оценки.
- Канонический JSONL хранит агрегат по аспекту со списком spans; flattened CSV хранит строку на mention. Для обоих форматов используется одна внутренняя структура результата.
- Confidence всегда сохраняется; фиксированный порог `0.60` помечает результат `low_confidence`, но не удаляет его и не добавляет восьмую эмоцию.
- Несколько mentions одного аспекта агрегируются правилом большинства; tie-break должен быть детерминированным.
- Public benchmarks: RuOpinionNE-2024 + CABSAR (Lenta.ru subset) как основные, CEDR Lenta как вспомогательный; скачивание разрешено на этапе setup с фиксацией license/checksum, runtime остаётся офлайн.
- SLA — p95 не более 60 секунд на документ; cold start измеряется отдельно от warm latency.
- Реализация — Python без Git; требуется установить поддерживаемый Python и использовать `pyproject`/CLI.
- Собственный gold set — 50–100 новостей суммарно, два разметчика; при такой выборке macro-F1/ECE будут предварительными, а не строгим industrial gate.
- Не-русский текст — явная ошибка `unsupported_language`, без silent processing.
- Стартовый hybrid-словарь: 12 тем — экономика, политика, госуправление, безопасность, здравоохранение, образование, наука/IT, экология, общество, культура/медиа, спорт, право/суды; entity types — union RuOpinionNE + CABSAR.
- Каноническая JSON-схема утверждена: `document_id`, `source?`, `text`, `language`, `model`, `aspects[]`; в аспекте — id/type/label/status/emotion/confidence/low_confidence и списки aspect/opinion spans.
- Обязательный вход — `document_id` + `text`; остальные metadata опциональны. CLI: `absa-emotion analyze ...`.
- Retry: максимум 3 попытки с exponential backoff и jitter; timeout на попытку задаётся конфигом.
- Annotation gold set выполняется двумя независимыми LLM-проходами с разными контекстами, затем пользователь проверяет/adjudicates расхождения; из-за этого набор не считается независимым human gold без пользовательской верификации.
- Каскад `extractor → classifier`: вторая LLM-модель не нужна; entity/theme candidates извлекаются детерминированно по версионированному словарю mention-строк.
- Quality gate: baseline измерен; dev-selected P2 улучшил held-out macro-F1 с 0.4332 до 0.5129, но целевые `≥0.70` всё ещё не достигнуты; ECE обязательна.
- Coverage entity-aspects: в результат попадают только реально найденные entity mentions; все 12 тем выводятся всегда со status. Это исключает десятки тысяч `not_mentioned` entity-строк и не смешивает разных сущностей.
- Первый пользовательский интерфейс — CLI + batch; вход JSONL/CSV, выход JSONL/CSV; REST API, Python-библиотека и UI пока не подтверждены.
- MVP рассчитан на заголовки и короткие новости; длинные статьи, chunking и document-level aggregation пока не входят.
- Для сравнения качества/скорости выбран `nimble:9b` Q8_0 и `nimble:9b-q4_K_M`; точное сравнение будет зависеть от доступной VRAM и фактической latency.
- Эталон качества — применимый публичный датасет как независимый benchmark плюс собственный золотой набор из 50–100 русских новостей; золотой набор размечают два разметчика с разрешением расхождений.
- Quality metrics — macro-F1 по 7 эмоциям и ECE; числовой pass/fail threshold пока не зафиксирован.
- Публичный датасет используется только как независимый benchmark; тексты и fixtures из него не копируются в проект — в репозитории остаются синтетические/ручные fixtures и ссылки.
- После первичной установки действует строгий офлайн-режим: никаких внешних API, телеметрии или runtime-загрузок.
- Ожидаемый объём — до 100 коротких новостей в день; отдельный latency SLA пока не выбран.
- Политика сбоев — fail-fast с retry/backoff; очередь, silent skip и подмена модели не разрешены.
- Логи по умолчанию минимальны (без полного текста); полный текст допускается только как явно включаемая debug-опция.
- Целевой режим — личное исследование; строгая commercial/public лицензионная проверка не является обязательным gate MVP.
- Runtime уже bootstrapped: Ollama 0.40.17, оба nimble-тега скачаны и прошли минимальный русский `/v1/systemone` smoke; production-кода ещё нет.

### 3.2. Предварительный поток данных

```text
Новостной текст
  → загрузка/нормализация (Unicode, переносы, язык)
  → выделение текста на предложения/чанки
  → кандидаты аспектов (по согласованной стратегии)
  → JEV-решения по каждому аспекту (тип/интенсивность/эмоция)
  → нормализация и валидация результата
  → агрегация без потери provenance
  → JSONL/CSV/Parquet/API-ответ (формат уточняется)
```

### 3.3. Два принципиально разных варианта

| Вариант | Когда подходит | Основной риск |
|---|---|---|
| **A. Фиксированный инвентарь аспектов** | Новости имеют заранее известные рубрики/объекты (например, «ВВП», «выборы», «компания X») | Не охватывает новые/редкие аспекты; нужна версия словаря |
| **B. Открытое извлечение аспектов** | Нужно находить произвольные аспекты и, возможно, их спаны | Typed decision model сам по себе не гарантирует свободное извлечение спана; нужен отдельный извлекатель/каскад и строгая валидация |

**Предварительная рекомендация:** начать с A как с минимально проверяемого ядра, а B добавлять отдельным измеримым этапом. Это техническая гипотеза до решения пользователя по открытым вопросам Q3–Q5.

### 3.4. Кандидаты моделей и ограничения текущего железа

| Кандидат | Что это | Russian/News fit | Ollama path | Ограничения для текущей машины |
|---|---|---|---|---|
| `nimble:9b` | Bespoke Labs decision model, Qwen3.5-9B base; Apache-2.0 | Русский quality официально не подтверждён; нужен свой benchmark | Нативно, `/v1/systemone`, Ollama ≥ 0.35.0 | Точный `9b` manifest: Q8_0, ~9.53 GB; больше доступных 6.14 GiB VRAM, потребуется CPU offload/меньший тег. Context ~8192 |
| `autotrust-jev` | JEV-9B student TypeSafe Jev 1.13 | Корпус English-centric, multilingual не измерен | Нативно Ollama | 9B около 11 GB; не «то же самое», что `nimble:9b` |
| `JevStyle-0.8B` | multilingual decision model, есть ru | Перспективен по языку, но ABSA/новости не валидированы | GGUF-карточка прямо предупреждает: обычный Ollama chat не выдаёт decision-ответы; нужен отдельный scorer/adapter | Не plug-and-play; требуется license/data-terms audit |
| `ru-jev` | Russian-first 307M typed decision model, MIT | Русский sentiment 0.774 на rureviews; новостной ABSA не проверен | Custom runtime, не native Ollama | Нужен собственный encoder runtime; стандартный zero-shot pipeline заявлен как сломанный |
| `N-Q-26M-JEV` | 26M ru/en decision baseline | Sentiment baseline; 6-way emotion reported near chance | Custom Transformers, не native Ollama | Слишком мал/не пригоден как основной эмоциональный классификатор без проверки; version-specific license risks |
| TypeSafe Jev 1.13/1.14 | Hosted closed model | Лучше поддержка неанглийского, но пороги переносить нельзя | Внешний API, не локальный Ollama | Зависимость, стоимость, privacy; веса закрыты |

**Предварительное решение для R2:** использовать `nimble:9b` как инфраструктурный baseline для проверки `/v1/systemone`, но не считать его русскоязычным эмоциональным baseline. Параллельно выбрать один русскоязычный кандидат для сравнения и лицензионную проверку. Если пользователь настаивает именно на теге `9b` (Q8_0, ~9.5 GB), нужно отдельно измерить CPU-offload; альтернативный q4_K_M (~5.6 GB по официальному registry) может поместиться в VRAM, но это другой тег/точность.

### 3.5. Решения пользователя в R1

| ID | Решение | Влияние на план | Статус |
|---|---|---|---|
| D-R1-01 | `nimble:9b` — основной baseline; дополнительно сравнить RU-кандидатов | Нужны два runtime-пути: native Ollama и отдельные adapter/runtime для RU-моделей | `CONFIRMED` |
| D-R1-02 | Базовые 7 эмоций как таксономия | Фиксируем `joy/sadness/fear/anger/surprise/disgust/neutral`; multi-label и attribution ещё уточняются | `PARTIAL` |
| D-R1-03 | Фиксированный словарь аспектов | MVP не требует свободного извлечения названий; словарь и правило mention-span остаются открытыми | `PARTIAL` |
| D-R1-04 | Первый интерфейс — CLI + batch | В GUI/REST/Python package не входим без отдельного решения | `CONFIRMED` |
| D-R1-05 | Ollama отсутствует — установить | Runtime bootstrap можно выполнять независимо от оставшихся продуктовых вопросов | `CONFIRMED` |
| D-R1-06 | Сравнить `nimble:9b` Q8_0 и `nimble:9b-q4_K_M` | Нужны одинаковые prompts/seed и раздельный отчёт VRAM/latency/quality | `CONFIRMED` |
| D-R1-07 | Эталон = публичный датасет + собственный золотой набор | Нужны license check, протокол разметки и отдельные train/dev/test правила | `CONFIRMED` |
| D-R1-08 | Личное исследование | Приоритет — воспроизводимость и локальность; внешний hosted API не нужен | `CONFIRMED` |
| D-R1-09 | Носитель — оценка события автором | Не смешивать с эмоциями участников; при наличии цитаты сохранять различие | `CONFIRMED` |
| D-R1-10 | Ровно одна доминирующая эмоция из 7 | Multi-label и отдельная sentiment-полярность не входят в MVP | `CONFIRMED` |
| D-R1-11 | Словарь аспектов берётся из публичного датасета | Конкретный dataset/taxonomy выбирается после license/релевантности проверки | `PARTIAL` |
| D-R1-12 | Evidence = label + span аспекта + span оценки | Нужны offsets/quote и правила сопоставления с исходным текстом | `CONFIRMED` |
| D-R1-13 | Вход JSONL/CSV, выход JSONL/CSV | CLI/batch; определить точные колонки и error sidecar | `CONFIRMED` |
| D-R1-14 | Только заголовки и короткие новости | Не проектировать chunking и article-level aggregation в MVP | `CONFIRMED` |
| D-R1-15 | Золотой набор 50–100 новостей | Первичная разметка; double annotation и quality threshold ещё не согласованы | `PARTIAL` |
| D-R1-16 | Fail-fast + retry/backoff | Не подменять модель и не терять item; ошибка должна быть явной | `CONFIRMED` |
| D-R1-17 | Минимум логов; полный текст только в debug | Разделить production logging и opt-in diagnostic mode | `CONFIRMED` |
| D-R1-18 | CSV: строка на aspect occurrence | JSONL может хранить aspect-level aggregate; CSV-shape требует согласования с агрегацией | `PARTIAL` |
| D-R1-19 | Для каждого аспекта словаря выводить `mentioned/not_mentioned` | Output будет большим; определить null-поля для отсутствующих аспектов | `CONFIRMED` |
| D-R1-20 | Confidence всегда хранится; ниже порога — low_confidence | Нужен численный порог и отдельная метка статуса, не `unknown` emotion | `PARTIAL` |
| D-R1-21 | Несколько occurrences одного аспекта агрегируются | Требуется правило emotion aggregation и формат сохранения всех spans | `CONFIRMED` |
| D-R1-22 | Quality gate: macro-F1 + ECE | Числовой threshold выбрать после baseline | `PARTIAL` |
| D-R1-23 | Gold set: два разметчика + arbitration | Добавить agreement metric и правила конфликтов | `CONFIRMED` |
| D-R1-24 | Публичный датасет — только независимый benchmark | Не использовать для подстройки собственного gold set | `CONFIRMED` |
| D-R1-25 | В проекте — синтетические fixtures + ссылки | Реальные новости/тексты датасета не копировать | `CONFIRMED` |
| D-R1-26 | Строгий офлайн после setup | Runtime не обращается к сети; cloud/remote fallback запрещён | `CONFIRMED` |
| D-R1-27 | Гибридная семантика аспекта | `aspect_type` различает entity и theme; нужны два источника словаря | `CONFIRMED` |
| D-R1-28 | Benchmarks: RuOpinionNE + CABSAR + CEDR auxiliary | Не включать RuSentNE, чтобы уменьшить corpus overlap | `CONFIRMED` |
| D-R1-29 | Два выходных views | JSONL — aspect aggregate со span lists; CSV — flattened mention rows | `CONFIRMED` |
| D-R1-30 | Confidence threshold = 0.60 | `low_confidence=true` при `< 0.60`, label сохраняется | `CONFIRMED` |
| D-R1-31 | Aggregation = majority | При tie — детерминированный documented tie-break | `CONFIRMED` |
| D-R1-32 | Latency p95 ≤ 60 s/document | Cold start — отдельная метрика | `CONFIRMED` |
| D-R1-33 | Python-only implementation | Установить Python; Git не ставить; проект без VCS | `CONFIRMED` |
| D-R1-34 | Gold set = 50–100 total | Два разметчика; интерпретировать метрики как предварительные | `CONFIRMED` |
| D-R1-35 | Setup-time dataset download разрешён | Сохранить license/checksum/cache; runtime без сети | `CONFIRMED` |
| D-R1-36 | Не-русный вход → structured error | `unsupported_language`, fail-fast/retry semantics | `CONFIRMED` |
| D-R1-37 | 12 базовых тем | Экономика, политика, госуправление, безопасность, здравоохранение, образование, наука/IT, экология, общество, культура/медиа, спорт, право/суды | `CONFIRMED` |
| D-R1-38 | Entity types = union RuOpinionNE + CABSAR | Нужны mention-лексикон и версия словаря из setup dataset cache | `CONFIRMED` |
| D-R1-39 | Утверждена exact JSON schema + dual views | Зафиксировать schema_version и nullability | `CONFIRMED` |
| D-R1-40 | Два LLM-annotation прохода + пользовательский adjudication | Набор помечать `LLM-annotated / user-adjudicated`, не полностью human gold | `CONFIRMED` |
| D-R1-41 | Обязательный вход: document_id + text | Другие поля optional; при отсутствии id — stable hash | `CONFIRMED` |
| D-R1-42 | Retry N=3, exponential backoff + jitter | Timeout configurable | `CONFIRMED` |
| D-R1-43 | CLI name `absa-emotion` | Основная команда `absa-emotion analyze` | `CONFIRMED` |
| D-R1-44 | Quality: baseline first, then macro-F1 ≥ 0.70 | ECE обязателен; маленький gold set → метрики предварительные | `CONFIRMED` |
| D-R1-45 | Entity-aspect rows только для найденных mentions | 12 тем всегда; entity instances — только detected; не агрегировать разных людей по типу | `CONFIRMED` |
| D-Q1 | Production prompt = P2, выбранный только на disjoint 20-doc dev-set | Held-out не использовался для выбора; единственная held-out eval выполнена после freeze | `CONFIRMED_BY_PROTOCOL` |
| D-Q2 | После held-out P2 prompt не меняется по результату этой выборки | Любая следующая iteration требует нового independent dev/eval protocol | `CONFIRMED_BY_PROTOCOL` |
| D-Q3 | Зафиксировать текущий P2 MVP с документированным quality gap | Пользователь выбрал «Зафиксировать MVP» вместо дальнейшей оптимизации | **CONFIRMED_BY_USER** | Текущий held-out больше не используется для настройки; следующий research — новая protocol |
| D-R9-01 | Цель — macro-F1 ≥ 0.70 ровно по всем 7 классам на новом репрезентативном gold | Старый locked имеет gold support только neutral/anger/joy и не измеряет полную таксономию | **CONFIRMED_BY_USER** | Все 7 классов обязаны иметь заранее обеспеченный support; исключение классов после просмотра результатов запрещено |
| D-R9-02 | Основной benchmark обогащён редкими эмоциями; natural-news slice сохраняется отдельно | Случайные новости дают слишком мало авторских эмоций для обучения и оценки | **CONFIRMED_BY_USER** | Macro-F1 на emotion-stratified locked; natural-distribution false-emotion/neutral metrics отчитываются отдельно |
| D-R9-03 | LLM — только preannotation; dev/test проверяет человек | Консенсус LLM не является независимым human gold | **CONFIRMED_BY_USER** | Чисто LLM-размеченные данные допускаются только как явно маркированный silver/train, не human locked gold |
| D-R9-04 | Приоритет: data pilot → full-context/few-shot baseline → реальный encoder fine-tune → optional ensemble; Nimble QLoRA последний | Synthetic frozen-head v4 не принят; 9B full FT не подходит железу | **CONFIRMED_BY_USER** | Выбор кандидата только на новом train/dev; одна финальная locked evaluation P2 и кандидата |
| D-R9-05 | Стартовый ориентир — 100–200 train + 50–100 dev + 50–100 locked aspect-примеров на класс | Единица метрики — aspect, а не документ; документы могут содержать несколько аспектов | **APPROVED_PLANNING_RANGE** | Точный объём и feasibility определяет пилот 50–100 документов; это не гарантия достижения 0.70 |
| D-R9-06 | Первый 80-doc pilot после P2 preannotation используется только как annotation/train pool, не как будущий dev/locked | P2 уже выполнил inference на всех 80; assisted human review не является независимым baseline protocol | **CONFIRMED_BY_PROTOCOL** | Fresh dev получает blind human annotation; fresh locked не получает preannotation/inference до финальной оценки. Preannotation distribution не называется P2 quality/class yield |
| D-R9-07 | Пользователь выполнил разметку одиночно; второго annotator нет | Нужно продолжить personal research без выдумывания agreement или остановки | **CONFIRMED_BY_USER** | `single_annotator=true`, agreement=`NOT_AVAILABLE`; assisted prelabel match не unbiased P2 quality; future dev/locked размечаются вслепую тем же пользователем |
| D-R9-08 | Перед обучением нужен отдельный aspect-cleaning слой | Пользователь указал сомнительное извлечение; audit нашёл 5 entity duplicate clusters, 1 rejected aspect и 1 label/mention mismatch | **CONFIRMED_BY_USER_FINDINGS** | Raw 84 labels сохраняются; duplicates/rejected/review queues явные; clean train-pool не используется как dev/locked |
| D-R9-09 | Временная цель заменена на LLM-judged macro-F1 ≥ 0.70; позже пользователь создаст ручной benchmark | Пользователь выбрал автономный протокол без ручной работы | **CONFIRMED_BY_USER** | Не называть LLM-judged human-verified gold; фиксировать model jury/provenance и ограничение независимости |
| D-R9-10 | GoEmotions используется только как noisy comment-level auxiliary, не как ABSA dataset | Пользователь спросил, как выполняется aspect analysis на GoEmotions | **CONFIRMED_BY_USER** | Не извлекать фиктивные аспекты; аспектный анализ выполняется только на новостных exact spans, независимый manual benchmark остаётся возможным |
| D-R9-11 | GoEmotions full training остановлен по overall FAIL; следующий bounded эксперимент — aspect-sentiment auxiliary | LLM jury дало overall label 14/24 < 0.75, translation PASS, disgust boundary PASS; v3 yield 7/80 | **CONFIRMED_BY_PROTOCOL** | Не запускать GoEmotions training; CABSAR/RuOpinionNE polarity только auxiliary, без sentiment→emotion mapping и без all-7 claims при dev disgust=0 |
| D-R9-12 | Sentiment-init encoder отклонён после одного bounded blind comparison | Aux macro-F1 `0.168254` vs no-aux `0.162347` vs P2 `0.535488`; 4 supported classes zero recall | **CONFIRMED_BY_INDEPENDENT_REVIEW** | Не продвигать checkpoint, не менять P2 production, не подбирать hyperparams на этом dev; all-7 claim запрещён при disgust=0 |
| D-R9-13 | Провести одну LLM-judged оценку неизменённого P2 на untouched reserve | Нужна новая all-7 оценка без ручной работы и без P2 self-evaluation | **ACTIVE_PROTOCOL** | Primary RU-JEV не видит predictions; Q8 только audit/needs_review fallback; no training/tuning на reserve; all7 support обязателен |
| D-R10-01 | Пользователь просит продолжить и превзойти 0.53; проверить P2 document-context и Q8 до новых моделей | Нужен быстрый измеримый прирост без ручной работы | **ACTIVE_PROTOCOL** | Только dev-v2 для ablation; reserve/old locked не использовать; prompt/hyperparams не менять; результат подтвердить на новом independent наборе |

### 3.6. Публичные RU-news кандидаты, найденные в R3

| Dataset | Новостной домен | Что размечает | Лицензия/объём | Роль в MVP |
|---|---|---|---|---|
| **RuOpinionNE-2024** | Русские новости, 4 676 предложений | Opinion tuples: holder, target/NER type, polarity, expression | MIT (repo/card); 5 688 tuples | Основной независимый ABSA benchmark |
| **CABSAR (Lenta.ru subset)** | Русские новости, 2 050 предложений | Aspect span (named entity) + 3-class sentiment | Apache-2.0 (repo); 2 603 aspect–sentiment pairs | Второй независимый aspect-conditioned benchmark |
| **RuSentNE-2023** | Русские новости | Named entity + sentiment | MIT; 11 429 rows | Дополнительный entity-sentiment benchmark; corpus пересекается с RuOpinionNE |
| **CEDR (Lenta.ru subset)** | Русские новости | Multi-label sentence emotion: 5 emotions, без disgust | Apache-2.0; 2 851 Lenta sentences | Только вспомогательный emotion benchmark, не aspect-conditioned |
| **RuSentRel** | Аналитические переводные статьи | Manual object/subject attitude | MIT; 73 docs | Не включать в основной benchmark |

**Проверяемый вывод:** публичного RU-news набора одновременно с aspect-conditioned sentiment и полными 7 эмоциями не найдено. Поэтому публичные наборы используются как независимые benchmarks, а собственный gold set 50–100+ остаётся главной оценкой фиксированного словаря + 7 эмоций.

**Важное расхождение с D-R1-11:** taxonomy публичных наборов построена вокруг named entities/target types (PERSON, ORGANIZATION, …), а не произвольных тематических аспектов («энергетика», «эффективность мер»). Нужно решение пользователя: считать ли аспектом entity mention/type или тематический аспект. Источники: [RuOpinionNE-2024](https://github.com/dialogue-evaluation/RuOpinionNE-2024), [CABSAR](https://github.com/sag111/CABSAR), [RuSentNE](https://github.com/dialogue-evaluation/RuSentNE-evaluation), [CEDR](https://github.com/sag111/CEDR).

## 4. Rolling Roadmap

| Round | Goal | Deliverables | Dependencies | Planning Detail | Status |
|---|---|---|---|---|---|
| **R1** | Уточнить требования и проверить среду | `DELIVERY-PLAN.md`, аудит среды, обзор Ollama/JEV, test/acceptance strategy | Ответы пользователя | Baseline утверждён пользователем | `COMPLETED` |
| **R2** | Зафиксировать базу и подготовить runtime | Утверждённый контракт, JSON Schema, config, проверенные Ollama/модель и их версии/digest, референсные примеры | R1 | Ollama/Python/models/datasets/lexicon готовы; schema/config реализованы | `COMPLETED` |
| **R3** | Реализовать минимальный вертикальный срез | Loader → aspect candidates → JEV client → schema validation → JSONL/CSV output; unit tests | R2 | Python CLI реализован; offline 17 pass + real smoke 18/18 pass | `COMPLETED` |
| **R4** | Измерить качество и надёжность | Эталонный набор, benchmark runner, отчёт по метрикам, детерминизм/оффлайн/error-path tests | R2–R3 | Gold adjudicated; Q4×3 + Q8×1 + P2 single held-out eval выполнены; target unmet, gap принят пользователем | `COMPLETE_WITH_ACCEPTED_GAP` |
| **R5** | Подготовить эксплуатационный контур | CLI/API/batch по решению пользователя, retry/timeouts, логирование, конфигурация, документация | R3–R4 | Python CLI+batch, schemas, retry, local-only, docs реализованы | `COMPLETED` |
| **R6** | Независимая приёмка | Независимый review, воспроизведение команд, checklist доказательств, остаточные риски | R3–R5 | Benchmark review PASS; final acceptance PASS для personal-research scope с явным quality gap | `COMPLETED` |
| **R7** | Проверить альтернативные JEV-веса и дообучение | RU-JEV scorer, независимый dev/eval protocol, baseline, при обосновании head/LoRA, единственная locked evaluation | Пользователь продолжил после P2; цель — macro-F1 ≥0.70 без tuning на текущем held-out | Runtime+CLI PASS; zero-shot хуже P2; corpus class coverage gate FAIL; training и locked evaluation не запускались | `STOPPED_CLASS_COVERAGE_GATE` |
| **R8** | Целевой набор author-emotion данных и head training | 350 synthetic accepted + real hard-neutral, frozen RU-JEV head, calibration и единственная locked regression | Пользователь продолжил после class coverage stop | Candidate v4: accuracy/ECE лучше P2, macro-F1 `0.374440` хуже `0.512858`; production P2 не заменён | `COMPLETED_MIXED_RESULT_NOT_ACCEPTED` |
| **R9** | Новый 7-class real-data pilot и честный путь к macro-F1 ≥ 0.70 | Human-ready annotation package, class-yield/agreement report, leakage-safe splits, новый dev baseline, затем обучение и одна locked evaluation | Пользователь утвердил стратегию и поручил выполнение 2026-11-26 | Первый раунд: 50–100 документов, реальные aspect-кандидаты, preannotation без выдачи её за human gold, независимая проверка | `IN_PROGRESS` |

## 5. Предлагаемый план реализации

### Этап 0. Согласование (завершён)

1. Уточнить термин «JEV», целевую таксономию эмоций, аспекты, формат результата и пользовательский сценарий.
2. Зафиксировать критерий качества, допустимые издержки и ограничения данных.
3. Утвердить эту базу; неоднозначности, влияющие на результат, снять до реализации.

### Этап 1. Окружение и воспроизводимость

1. Обнаружить/установить Ollama; зафиксировать версию.
2. Проверить `nimble:9b`; при отсутствии скачать точную версию и зафиксировать digest/manifest.
3. Зафиксировать совместимость API (`/v1/systemone` или `/api/chat`), версию модели, seed/temperature/context и hardware profile.
4. Добавить preflight и понятную диагностику, без «магического» скачивания на каждом запуске.

### Этап 2. Контракты и данные

1. Согласовать JSON Schema результата и версионировать её.
2. Определить инвентарь аспектов либо стратегию открытого извлечения.
3. Определить золотой набор: источник, лицензия, формат, разметка, правила для неоднозначностей.
4. Зафиксировать минимальные примеры (включая отрицание, перенос оценки, несколько аспектов, отсутствие аспекта).

### Этап 3. Минимальный пайплайн

1. Разделить независимые части: input/normalize, aspect candidates, JEV adapter, validator, sink.
2. Реализовать один локальный вызов на аспект без свободной генерации, если выбран System One.
3. Валидировать типы, диапазоны, перечисления, provenance и обязательные поля.
4. Добавить unit-тесты на границы схемы и безопасные mock-тесты HTTP-клиента.

### Этап 4. Качество и эксплуатация

1. Собрать benchmark и отдельно измерить extraction и classification.
2. Проверить детерминизм, оффлайн-режим, недоступность Ollama, timeout/retry, malformed output.
3. Проверить prompt injection, отсутствие утечки исходного текста в логах/ошибках.
4. Измерить latency/throughput на целевой машине и реальном объёме.
5. Добавить только нужный пользовательский интерфейс: CLI, batch или HTTP API.

### Этап 5. Независимая приёмка

1. Tester повторяет проверки из clean state и сверяет с acceptance checklist.
2. Фиксируются точные команды, наблюдаемые результаты, версии и артефакты.
3. Остаточные риски и непроверенные области перечисляются явно.

## 6. Предварительный Acceptance Checklist

| ID | Acceptance Item | Status | Evidence | Notes |
|---|---|---|---|---|
| AC-01 | Локальный Ollama установлен/доступен, версия зафиксирована | `COMPLETED` | `research/runtime-bootstrap.md`: Ollama 0.40.17, `/api/version`, подпись Valid | Официальный установщик; сервер отвечает |
| AC-02 | `nimble:9b` доступен и воспроизводимо идентифицирован | `COMPLETED` | `research/runtime-bootstrap.md`: list/show/tags, оба digest | Q8_0 и Q4_K_M скачаны и прошли русский `/v1/systemone` smoke |
| AC-03 | Вход и выход имеют версионированные машинные схемы | `COMPLETED` | `schemas/input.schema.json`, `schemas/output.schema.json`; schema_version=1.0 | Валидация подтверждена unit/real smoke |
| AC-04 | Пайплайн проходит вертикальный срез на русских новостях | `COMPLETED` | `README.md`, `tests/artifacts/smoke_*`; direct q4 CLI EXIT=0 | Реальный локальный inference и оба output views |
| AC-05 | Все принятые ответы валидны по схеме | `COMPLETED` | `validation.py`; `SCHEMA_VALID=1 DOCS=2 CSV_ROWS=2`; schema tests | 100% проверенных outputs; quality set ещё R4 |
| AC-06 | Результат воспроизводим при фиксированных model digest/seed/options | `PARTIAL` | Q4 3-run normalized exact hashes: 50/50; status/emotion/spans 50/50 | Q8 выполнен один раз; repeat determinism не измерен |
| AC-07 | Пайплайн работает без интернета после подготовки среды | `PARTIAL` | Endpoint только local; runtime downloads/telemetry отсутствуют; offline unit suite PASS | Нужен отдельный network-blocked process test; fail-fast выбран |
| AC-08 | Ошибки/таймауты не приводят к тихой потере или порче результата | `COMPLETED` | `tests/test_systemone.py`, `tests/test_cli.py`; retry=3 и structured fail-fast | No silent skip; outputs не пишутся при fatal error |
| AC-09 | Качество на эталоне достигает согласованного порога | `INCOMPLETE` | Baseline Q4 macro-F1 0.4332; dev-selected P2 single held-out eval 0.5129, ECE 0.1372 | Улучшение +0.0797 macro-F1, но всё ещё ниже ≥0.70; prompt после held-out заморожен |
| AC-10 | Latency/throughput соответствуют целевой нагрузке | `COMPLETED` | Q4 p95 3.66–4.64 s, Q8 p95 5.59 s на 50 docs; wall 79.9–127.5 s | Существенно ниже p95 ≤60 s |
| AC-11 | Prompt injection и утечки в логах проверены | `PARTIAL` | Russian instruction injection: normal=injection=joy 0.9922886, EXIT=0; errors/logs без raw text | Нужны дополнительные injection patterns и отдельный captured-log audit |
| AC-12 | Документация позволяет воспроизвести установку и запуск | `COMPLETED` | `README.md`: exact install/CLI/test commands и observed output | Independent reviewer воспроизвёл ключевые команды |
| AC-13 | Лицензии выбранной модели и используемых данных/корпусов допускают целевой использование | `PARTIAL` | `research/runtime-bootstrap.md`: nimble Apache-2.0; dataset research — заявленные MIT/Apache | Для личного research достаточно tech-check, но source-news license chain требует проверки |
| AC-14 | Выбранный тег/квантование работает на целевой машине с приемлемой latency | `COMPLETED` | Q4×3 и Q8×1: 50/50 docs, exit 0; p95 <6 s | Оба тега используют CPU/GPU offload; это operational risk, не failure |
| AC-15 | Python 3.12+ и изолированный project runtime доступны | `COMPLETED` | `research/python-bootstrap.md`: Python 3.12.10, pip 25.0.1, `.venv` | Git не устанавливался по решению пользователя |
| AC-16 | Версионированный aspect dictionary построен из утверждённых entity/theme источников | `COMPLETED` | `config/aspects.json` + `config/entity_aspects.json`; 4 090 entity records; checksum manifest | Datasets cache вне workspace; source texts не скопированы |

**Текущая статистика:** Completed `11`; Partial `4`; Incomplete `1`.

## 7. Зафиксированная база и оставшиеся технические вопросы

### 7.1. Подтверждено пользователем

| Область | Утверждённый контракт |
|---|---|
| Модель | `nimble:9b` baseline; сравнить Q8_0 и Q4_K_M; RU JEV-кандидаты — отдельный эксперимент |
| Эмоции | 7 базовых; одна доминирующая; носитель — оценка события автором; без отдельного sentiment |
| Аспекты | Hybrid entity + theme; 12 тем; entity types = union RuOpinionNE + CABSAR; versioned dictionary |
| Evidence | Label, aspect span, opinion span; все aspects имеют `mentioned/not_mentioned`; null для отсутствующих |
| Aggregation | Majority; deterministic tie-break; `low_confidence` при confidence < 0.60, label не удаляется |
| Вход/выход | Вход JSONL/CSV, обязательны `document_id` + `text`; JSONL aggregate + CSV mention views |
| Интерфейс | Python-only CLI `absa-emotion analyze`; batch до 100/день; без chunking длинных статей |
| Среда | Локальная Windows, strict offline после setup; Ollama + оба nimble-тега; p95 ≤ 60 s/document |
| Ошибки | Fail-fast, retry N=3 + exponential backoff/jitter; не-русный → `unsupported_language` |
| Оценка | RuOpinionNE + CABSAR primary, CEDR auxiliary; gold 50–100; два LLM-прохода + user adjudication; macro-F1 + ECE, затем threshold ≥ 0.70 |
| Данные/privacy | Public datasets только benchmark и setup cache с checksum/license; runtime без сети; в проекте только synthetic fixtures + ссылки; production-логи без полного текста |

### 7.2. Оставшиеся решения команды/эксперимента

| ID | Вопрос | Owner | Статус | Когда закрыть |
|---|---|---|---|---|
| TX-01 | Как построить и версионировать entity mention-лексикон из RuOpinionNE + CABSAR и morphology/lexicon правила | coder + analyst | `RESOLVED` | 4 090 records/4 115 mentions, version+provenance+checksums; exact matching; parenormatives остаются риском |
| TX-02 | Как получить opinion span без второй LLM | analyst + tester | `RESOLVED_APPROX` | `sentence_context`, `opinion_span_verified=false`; optional cue lexicon — R4 improvement |
| TX-03 | Точная JSON Schema/nullability и error-sidecar contract | coder + tester | `RESOLVED` | input/output schema v1.0; fatal errors structured JSON, no partial sink |
| TX-04 | Warm latency baseline и фактический p95 для Q8_0/Q4_K_M | tester | `OPEN` | R4 |
| TX-05 | Итоговый quality threshold после первого baseline; ECE acceptance band | tester + captain | `OPEN` | R4; target macro-F1 ≥ 0.70 после baseline |
| TX-06 | Source-level license chain публичных новостных текстов | analyst | `OPEN_LOW` | R4; не блокирует личный research |

## 8. Open Risks and Questions

| ID | Risk/Question | Severity | Current Handling |
|---|---|---|---|
| R-01 | Неоднозначность «JEV» | Low (resolved) | Пользователь выбрал nimble baseline + сравнение RU-кандидатов |
| R-02 | `nimble` может плохо работать на русских новостях; официальных RU-метрик нет | High | Baseline на собственном gold + RuOpinionNE/CABSAR; не переносить чужие цифры |
| R-03 | Typed decisions не извлекают свободные span-аспекты | High | Детерминированный versioned dictionary/mention extractor; opinion span — TX-02 |
| R-04 | Несовместимость версии Ollama/API | Low | Ollama 0.40.17, `/v1/systemone` smoke PASS, digest зафиксированы |
| R-05 | Gold set/метрики | Medium | Определены 50–100, два LLM-прохода + adjudication, macro-F1+ECE; baseline впереди |
| R-06 | Latency/нагрузка/железо | Medium | ≤100/день, p95≤60s; измерить warm latency с CPU offload |
| R-07 | Смешение sentiment и emotion | Low (resolved) | Только 7 эмоций, sentiment отдельно не выводится |
| R-08 | Побочные изменения системы | Low | Установки выполнены отдельными проверяемыми шагами; versions/digests зафиксированы |
| R-09 | Q8_0 (~9.5 GB) не помещается в 6.14 GiB VRAM | Medium | Оба тега работают с CPU/GPU offload; warm benchmark обязателен |
| R-10 | Лицензии weights/training data | Low для личного research | nimble Apache-2.0; source-news license chain остаётся TX-06 |
| R-11 | Локальный аудит не нашёл заявленную модель | Low (resolved) | Пользователь подтвердил отсутствие; Ollama/models установлены |
| R-12 | `confidence` Nimble не означает correctness | High | ECE/Brier и low_confidence threshold 0.60; калибровать на gold |
| R-13 | Entity-vs-theme semantics публичных данных | Medium (resolved) | Утверждён hybrid dictionary с `aspect_type` |
| R-14 | License chain/overlap публичных корпусов | Medium | Benchmark-only, checksum/license manifest, near-duplicate check |
| R-15 | Flash attention CUDA init failure | Low (mitigated) | Persistent user env `OLLAMA_FLASH_ATTENTION=0`; cold-start smoke PASS; retest после обновления |

## 9. Round Records

### R1 — Discovery, environment audit and alignment

- **Results:** сформирован первичный roadmap; исследован JEV/System One и русскоязычные альтернативы; проведён локальный аудит Windows/Ollama; подготовлена и независимо проверена risk-oriented test strategy.
- **Verification:** выполнены read-only команды локального аудита и проверка первичных источников Ollama/моделей; 24 тестовых сценария только спроектированы, production-тесты не выполнялись. Tester исправил четыре дефекта тест-плана; отдельные проверки вызова модели не проводились.
- **Risks:** см. R-01…R-12.
- **Next round updates:** после ответов пользователя зафиксировать approved baseline, точные acceptance criteria и первые атомарные work items; затем установить/найти Ollama и подтвердить выбранный model tag.

### R2 — Approved baseline and runtime bootstrap

- **Results:** продуктовая база утверждена; Ollama 0.40.17 и оба nimble-тега установлены/проверены; persistent CUDA workaround; Python 3.12.10 + `.venv`; финальный архитектурный brief и обновлённый test plan.
- **Verification:** runtime-bootstrap — list/show/tags, digest, HTTP 200 `/v1/systemone` для обоих тегов, persistent cold start PASS; python-bootstrap — version/pip/venv assertions PASS. Production pipeline ещё не существует; его реальные тесты NOT RUN.
- **Risks:** R-02/R-03/R-09/R-12/R-13/R-14 остаются предметом R3–R4.
- **Next round updates:** построить versioned aspect dictionary (TX-01), реализовать вертикальный срез R3 и получить первый baseline.

### R3 — Python MVP vertical slice and dataset lexicon

- **Results:** реализованы package/CLI `absa-emotion analyze`, JSONL/CSV loaders/sinks, strict RU gate, exact hybrid mention matching, sentence-context evidence, System One client, retry/fail-fast, majority/tie-break, schema validation и 12-theme dictionary; отдельно bootstrapped RuOpinionNE/CABSAR/CEDR cache и 4 090 entity records.
- **Verification:** captain + independent tester: offline `17 passed, 1 skipped`; real q4 `18 passed`; `pip check` clean; direct CLI EXIT=0; schema+CSV consistency `SCHEMA_VALID=1 DOCS=2 CSV_ROWS=2`; Russian instruction injection не изменил joy/confidence. Independent verdict: PASS.
- **Risks:** остаются warm p95, 3-run determinism, macro-F1/ECE на own gold, network-block test, exact dictionary recall и opinion-span approximation.
- **Next round updates:** подготовить benchmark/annotation workflow, получить first baseline, затем закрыть R4 и решить, нужен ли R5 packaging/docs polish.

### R4 — Annotation passes, agreement and recovery audit (частично)

- **Results:** 50 sanitized candidates; 10 независимых batch-pass для A и B; merged Pass A/B (50+50 docs); agreement report; corrected independent validation; 9-unit user-adjudication queue.
- **Verification:** captain observed offline `23 passed, 1 skipped` и real `24 passed`; independently recomputed hashes/counts: entity detection 93/93, mention emotion 103/103 (κ=1.0), theme status 594/600, opinion spans 100/103 exact.
- **Process deviations:** несколько субагентов завершились failure без closing report; их артефакты отделены от agent attribution в `research/subagent-recovery-audit.md`. Первые версии tester-5/task-48 содержали ложные claims и были исправлены. B batch-06 содержит documented formatting-only cross-read; Pass A batch-07 содержит 8 дополнительных mentions, связанных с 6 status conflicts.
- **Next:** user adjudication 9 conflict units → final LLM-annotated/user-adjudicated gold → Q4/Q8 predictions → macro-F1/ECE/p95/determinism.

### R4 — Adjudicated gold, Q4/Q8 benchmark и независимая проверка

- **Gold:** 9/9 пользовательских решений применены; 50 docs, 693 aspects, 103 mentions; schema/semantic errors = 0; manifest hash `7a531d10…`.
- **Runtime fix:** language gate расширен до predominantly-Cyrillic текстов (≥2 русские буквы, ≥50% alphabetic chars), чтобы русские новости с Yahoo/Microsoft проходили; English-only/mostly-English по-прежнему отклоняются.
- **Verification:** offline `33 passed, 1 skipped`; real q4 `34 passed`; corpus language gate 50/50 PASS.
- **Benchmark:** Q4×3 и Q8×1, каждый 50/50 docs и exit 0. Q4 normalized determinism = 50/50 exact docs. Q4 p95 3.66–4.64 s, Q8 p95 5.59 s — SLA p95 ≤60 s PASS. Emotion macro-F1: Q4 0.4332, Q8 0.4567; ECE 0.2109/0.2575 — целевой ≥0.70 НЕ достигнут.
- **Dev-selected iteration:** отдельный 20-doc dev-set с zero overlap; два annotation pass; consensus 261/270 aspects; P2 выбран по dev (accuracy 0.750, macro-F1 0.857 на all-neutral dev mentions). Единственная held-out P2 Q4 eval: accuracy 0.7228, macro-F1 0.5129, ECE 0.1372, coverage 0.8515, p95 3.61 s — улучшение против baseline, но target всё ещё не достигнут; prompt после eval заморожен.
- **Independent review:** benchmark artifacts, hashes, metrics, latency и determinism пересчитаны; verdict PASS. Quality gap остаётся отдельным product finding, а не ошибкой отчёта.
- **Next:** quality target требует нового независимого protocol/eval, а не дальнейшей настройки по текущему held-out: расширить dev с положительными emotion classes, сравнить RU JEV candidates или иной decision front-end, затем заранее зафиксировать единственную evaluation.

### R5/R6 — Freeze, final acceptance и пользовательское решение

- **Delivery:** Python CLI+batch, schemas, configs, retry/fail-fast, local-only inference, JSONL/CSV sinks, benchmark runner, README и research evidence завершены.
- **Verification:** offline `33 passed, 1 skipped`; real q4 `34 passed`; `pip check` clean; Q4×3 determinism 50/50; benchmark independent review PASS; final acceptance PASS для personal-research scope.
- **Quality:** baseline Q4 macro-F1 0.4332; P2 после disjoint-dev selection 0.5129; ECE 0.2109→0.1372. Target ≥0.70 не достигнут.
- **User decision:** пользователь выбрал зафиксировать текущий P2 MVP с документированным gap; дальнейшая настройка по текущему held-out запрещена и вынесена в новый research protocol.
- **Final status:** `COMPLETED_USER_ACCEPTED_WITH_QUALITY_GAP`.

### R9 — Новый 7-class data pilot и путь к 0.70

- **User approval:** пользователь выбрал новый репрезентативный gold как целевой критерий, затем поручил выполнить предложенную стратегию («Делай, верю в тебя»).
- **Scope первого раунда:** подготовить 50–100 новых реальных новостных документов с эмоционально обогащённым и natural sampling, human-ready aspect-level разметку, provenance/dedup/manifest и независимую проверку. Не объявлять LLM preannotation human gold.
- **Protocol:** старый held-out и RU-JEV locked regression остаются legacy evidence; они не используются для prompt, threshold, ensemble или candidate selection. Старые численные ECE/F1 gates не переносятся на новый корпус.
- **Pilot evidence:** 80 новых документов, 60 enriched + 20 natural, 84 mentioned document×aspect; exact/normalized/ID/near-reference overlaps = 0. Независимый pilot review PASS. P2 Q4 preannotation выполнен 80/80, exit 0 за 90.82 s; join 84/84, independent preannotation review PASS; полный offline suite `41 passed, 1 skipped`.
- **Protocol boundary:** эти 80 документов — только annotation/train pool (D-R9-06), потому что P2 уже сделал inference; fresh dev/locked будут отдельными. Preannotation counts не являются quality или class yield.
- **Tooling round 1:** fail-fast human CSV importer и independent review PASS; synthetic import `15 passed`, полный suite на момент review `60 passed, 1 skipped`. Пустой реальный CSV возвращает structured `INCOMPLETE` без outputs. Isolated CUDA runtime: torch `2.8.0+cu128`, transformers `5.22.1`, pip check clean; project/RU-JEV venv не изменены.
- **Observed GPU gate (batch1, seq256, FP32, AdamW):** frozen head reserved `1,277,165,568 B`; last-2 reserved `1,457,520,640 B`, independent rerun PASS; full all 306,945,031 params + gradient checkpointing завершил step, но reserved `6,641,680,384 B` превысил device total на `202,899,456 B` — operational NO-GO для routine full training. Primary future candidate — last-2 + head, не full.
- **Round 2 blind pools:** созданы disjoint `seven-class-blind-dev-pool` (80 docs/95 aspects) и `seven-class-test-reserve` (80 docs/91 aspects), без inference/preannotation/split designation. Primary/dev/reserve ID/exact/normalized/near overlaps = 0; blind CSV и deterministic builds independent review PASS. Это candidate pools, ещё не gold и не locked.
- **Round 2 trainer:** minimal last-2+head trainer реализован по contract: all-mention markers, mean pooling, train-only class weights, strict loader, supported-only macro с null zero-support и all-seven candidate gate. Bounded invented smoke: 1 step, 14 delta tensors только layers20/21+head, `candidate_gate_eligible=false`; independent artifact review PASS. Lead full suite после интеграции: `83 passed, 1 skipped` без ignore.
- **Round 3 downstream:** safe 14-tensor restore → direct inference → local SystemOne HTTP → unchanged `analyze` доказан на invented smoke. Добавлен backward-compatible opt-in `--classification-context document` с full text + exact all-mention spans/aliases; default `sentence` и P2 payload не изменены. Multi-sentence direct/HTTP/analyze parity PASS, real default Q4 smoke `1 passed in 14.55s`; lead full suite `110 passed, 1 skipped`. Independent implementation PASS после повторного review и исправления документационных противоречий.
- **Round 4 acceptance tooling:** seven-class locked CLI реализован и independent PASS: support >=50/class, point macro>=0.70, per-class F1>=0.50, full latency coverage, paired document bootstrap absolute/delta CI, optional strict CI. Synthetic deterministic CLI воспроизведён; full suite `122 passed, 1 skipped`. Real acceptance НЕ выполнялся.
- **Human pilot received:** пользователь предоставил 84 human-labeled rows/37 docs; metadata нормализованы по user report (`single_user`, `2026-11-27`), actual import `84/84/0`, original hash unchanged. Raw class yield: neutral52, anger14, sadness7, fear6, joy4, disgust1, surprise0. Single annotator accepted; agreement `NOT_AVAILABLE`; assisted prelabel match `55/84` не является unbiased P2 quality.
- **Aspect audit:** доказаны 5 cross-source entity duplicate clusters, 1 human-rejected Bwin и 1 label/mention mismatch. Они требуют отдельного cleaning и review queue, не скрытого удаления. Neutral majority и zero surprise означают, что текущий pool недостаточен для 7-class training; нужен targeted collection, не простое удаление neutral.
- **Clean human pilot:** deterministic cleaning и independent review PASS: raw84 → clean77 + collapsed5 + rejected1 + needs_review1. Clean distribution: neutral48, anger13, sadness7, fear5, joy3, disgust1, surprise0. Все 84 raw keys сохранены ровно один раз across artifacts; theme/entity boundaries и protected hashes подтверждены. Full suite `124 passed, 1 skipped`.
- **Dedup production/builder:** opt-in `entity_candidates(..., dedup_entities=True)` и CLI `--dedup-entities`; default P2 не изменён. Mock default=2 entity rows, dedup=1 CABSAR+2 exact spans, schema PASS. Только two-row CABSAR/RuOpinionNE same-surface; theme/entity/same-source/generic сохраняются.
- **V2 candidate pools:** dev-v2 80 docs/108 aspects, removed duplicates7; reserve-v2 50 docs/71 aspects, removed5; residual duplicate groups=0. Все 10 pairwise primary/v1/v2 overlap checks=0. Reserve quota снижена lead до 5/cue+20 natural из-за фактического disgust exhaustion, без подмены классов. Blind rows имеют пустые `aspect_valid/aspect_review_note`, без retrieval/prelabels. Independent review PASS; lead full suite `136 passed, 1 skipped`.
- **Blind importer:** отдельный stdlib importer принят independent review: accepted/rejected/needs_review/adjudication partitions, exactly-once raw keys, exact text из candidates, class yield только accepted, prelabel/agreement `NOT_AVAILABLE`, metadata required. Empty dev-v2 даёт structured `INCOMPLETE` без outputs. Full suite `160 passed, 1 skipped`.
- **P2 dev baseline prepared:** один Q4 analyze на dev-v2 с dedup и default sentence, 80/80 schema-valid, 108 mentioned keys=candidates=annotation rows, 110 mentions, wall `105.583s`, exit 0. Protected dev-v2/production hashes unchanged; operational independent review PASS после исправления reviewer count 103→108. Quality/emotion distribution/class yield не раскрываются до blind labels; test-reserve/encoder/training не запускались.
- **Blind gold builder:** document-level gold converter принят independent review: exact candidate-key partition, accepted/rejected/not_mentioned, canonical evidence/schema, unresolved INCOMPLETE без outputs, deterministic hashes. Rejected entity/theme сохраняются not_mentioned; existing benchmark regression `FP=1`. Full suite `179 passed, 1 skipped`. Actual gold ещё не создан — human labels отсутствуют.
- **Blind dev received and evaluated:** пользователь предоставил 108 rows/47 docs with aspects among 80 candidates. `NULL` у `ruopinionne-b528c741eeb24107` нормализован как rejected+empty emotion, не neutral; один disclosed typo `amger`→`anger`; original CSV/predictions hashes unchanged. Accepted107/rejected1/other0. Single annotator, agreement NOT_AVAILABLE.
- **Observed P2 dev baseline:** accuracy `0.616822`, supported-class macro-F1 `0.535488`, ECE `0.195027`, aspect exact F1 `0.995434`, p95 `3102.022 ms`. Per class: joy `0.625`, sadness `0.545`, fear `0.500`, anger `0.522`, surprise `0.308`, neutral `0.713`; disgust gold support=0. Rejected entity учтён как FP=1. Это descriptive blind dev, не all-seven acceptance и не сопоставимый старый locked.
- **Local/new-source expansion:** local broad disgust=0 подтверждён; скачан pinned RU GoEmotions train 43 410 rows (revision `a139ea27…`, MIT), eligible single-label disgust411. Direct v3 pool дал только 7/80 lexicon aspects и отклонён как ABSA gold. Выбран bounded auxiliary comment-level experiment.
- **Auxiliary dataset ready:** 2 800 rows, 400/class включая neutral, unique IDs/texts, single-label, zero combined/internal near overlaps, deterministic rebuilds и independent PASS. Полный suite `183 passed, 1 skipped`. Validation/test source splits не использовались. Quality-review 24 rows (disgust12,surprise4,anger4,neutral4) с RU/EN parallel evidence.
- **Auxiliary trainer ready:** deterministic split 350 fit +50 aux_dev per class, dry-run 2 450/350 PASS. Missing review вызывает `QUALITY_REVIEW_INCOMPLETE` до model loading. Best epoch только aux_dev; 14 delta tensors загружаются существующим inference. Bounded 7-class CUDA smoke: 1 step, 10 035 463 trainable, peak reserved 1 457 520 640 B, no quality. Independent trainer review PASS; full suite `200 passed, 1 skipped`.
- **Stop/go decision gate:** deterministic `quality-decision.json` с overall label/translation>=0.75, disgust>=0.50 и остальными classes>=0.50, failed reasons и input hashes. Trainer требует complete review + current recomputed PASS decision; stale/edited/mismatch блокируются до model loading. Independent review PASS, full suite `221 passed, 1 skipped`. Фактический decision ещё не создан — human answers отсутствуют.
- **LLM jury outcome:** Q4+RU-JEV+Q8 завершили 60 valid responses и 12 arbitrations; needs_review=0, translation 24/24 PASS, disgust boundary PASS, но overall label 14/24 < 0.75 → deterministic FAIL, GoEmotions training NOT ALLOWED. Dominant semantics исправлен на emotion-present по официальной multi-label карточке; independent review PASS.
- **Aspect-sentiment pilot STOP:** pretrain max-100 видел 800/3 740 fit examples (явный truncation, не полная эпоха), затем paired no-aux/aux emotion training 4 epochs. Blind-dev: P2 macro-F1 `0.535488`, no-aux `0.162347`, sentiment-init `0.168254`; aux−no-aux только `+0.005907`, оба encoder имеют zero recall для joy/sadness/fear/surprise. Independent review подтвердил STOP, повторного подбора hyperparams нет.
- **LLM-judged reserve FAIL:** P2 default sentence на 50 docs/71 aspects, primary RU-JEV + Q8 audit, sequence seal и hashes подтверждены. Все 7 классов имеют support, включая disgust23, но macro-F1 `0.311099` < 0.70, accuracy `0.408451`, disgust recall `0/23`, ECE `0.359071`, neutral false-emotion `0.222222`, aspect F1 `1.0`, latency p95 `3190.942ms`. Bootstrap 95% CI `[0.228510, 0.406578]`, valid348/1000. Acceptance FAIL по macro/per-class; independent review подтверждён.
- **Gold limitation:** primary RU-JEV resolved 44, Q8 fallback 27, unresolved 0; emotion agreement только 3/44=`0.06818`. Это LLM-judged, не human gold, и низкая согласованность ограничивает выводы. Q8 и P2 одна base family, но Q8 не был primary.
- **R10 observed improvements:** Q4 document на dev-v2 macro-F1 `0.561031` против P2 sentence `0.535488`, accuracy `0.644860`, ECE `0.166034`; на legacy regression macro-F1 `0.525520` против `0.512858`, accuracy `0.772277`, ECE `0.070217`. Q8 sentence `0.481205`, majority/confidence ensembles `0.528045`, document→sentence cascade `0.549880/0.513712` — отклонены. Это dev/regression evidence, не final independent/all-7 claim.
- **P3 and majority outcomes:** P3 document dev `0.589337`/accuracy `0.672897`, но legacy `0.508481` → single P3 не устойчив. Offline majority P2 document+P3 document+P2 sentence: dev `0.578024`, legacy `0.525520`, ECE `0.150516/0.055175`; реальная стоимость 3 calls/aspect. Q4 P2 document остаётся single-call candidate `0.561031/0.525520`.
- **Natural-v3 independent evaluation FAIL:** 50 новых news docs/108 aspects, zero overlaps; P2 document macro-F1 `0.134684`, majority `0.137714`, accuracy `0.324074`, aspect F1 `1.0`. Gold support: surprise=0, disgust=38, joy=27, neutral=39, поэтому all-seven gate FAIL и paired CI `null` (valid=0/1000). Primary RU-JEV 70 + Q8 fallback 38, unresolved0; emotion agreement только 3/70=`0.042857`. Это ненадёжный LLM gold, не доказательство реального качества/некачества модели.
- **Qwen3.5 evaluation STOP:** `qwen3.5:9b` скачан (digest `56671c2a…`, 6 550 825 550 B), structured `/api/chat` smoke PASS, opt-in transport реализован. Dev-v2: P2 sentence macro `0.329164`, P3 document `0.399440`, lead-created Nimble+Qwen majority `0.560937` — всё ниже Nimble P3 `0.589337`. Legacy/reserve не использовались, promotion нет. Full suite `278 passed, 1 skipped`.
- **Dataset search:** в проверенных primary sources не найден подходящий RU/multilingual corpus с `disgust + aspect spans + news + human labels`; RuWarBlog-EPT не соответствует требованиям ABSA gold.
- **Qwen annotator FAIL:** macro-F1 `0.367351`, Qwen↔RU-JEV agreement `4/56`; primary gold не создан, production default не изменён.
- **Status:** `READY_R12_Q8_P3_BEST_SUPPORTED`; Q8_0 Nimble прогнан на NIM-gold. Q8 P3 document дал лучший supported macro-F1 `0.496232` при accuracy `0.741379`; это лучше Q4 P3 `0.412632`, но ниже цели 0.70. `fear=0`, `sadness=0`, all-seven gate FAIL. Natural-v3 input для NIM-разметки готов.

## 10. Change History

| Version | Change | Reason | Approval | Impact |
|---|---|---|---|---|
| 0.1 | Создан первичный план и большой список вопросов | Пользователь попросил сначала подготовить план и уточнить требования | Не утверждён | Все технические решения пока предварительные |
| 0.2 | Добавлены локальный аудит, матрица моделей/VRAM, официальные API-факты и независимое ревью test plan | Уточнение технических и продуктовых рисков до пользовательских решений | Не утверждён | Уточнены Q1/Q31–Q35, AC-01/02/13/14 и R-09–R-12 |
| 0.3 | Зафиксированы 8 ответов пользователя; разрешён runtime bootstrap Ollama и сравнение двух nimble-тегов | Пользователь выбрал baseline, таксономию, аспекты, интерфейс, среду и режим использования | Частично подтверждено пользователем | R2 переведён в runtime-only; остальные продуктовые вопросы остаются ALIGNMENT |
| 0.4 | Зафиксированы ответы по attribution, cardinality, evidence spans, форматам, длине текста, gold set, сбоям и логам | Второй структурированный раунд уточнений | Частично подтверждено пользователем | Добавлены D-R1-09…D-R1-17; осталось закрыть dataset, SLA, metric gate и schema details |
| 0.5 | Зафиксированы CSV/occurrence policy, all-aspect statuses, confidence handling, majority aggregation, dual annotators, strict offline и объём | Третий раунд уточнений | Частично подтверждено пользователем | Добавлены D-R1-18…D-R1-26; добавлен dataset shortlist |
| 0.6 | Утверждены hybrid semantics, benchmarks, dual output views, threshold 0.60, SLA, Python-only, gold size, dataset download и non-RU error | Четвёртый раунд уточнений | Частично подтверждено пользователем | Добавлены D-R1-27…D-R1-36; runtime bootstrap завершён |
| 0.7 | Утверждены 12 тем, entity union, exact schema, LLM-annotation/adjudication, input contract, retry N=3, CLI name и quality gate | Финальный раунд продуктовых уточнений | **Утверждено пользователем** | Baseline APPROVED; D-R1-37…D-R1-44; остались только технические TX-01…TX-06 |
| 0.8 | Entity-aspect coverage ограничена найденными mentions; 12 тем остаются always-present | Устранение неограниченного not_mentioned entity-лексикона | **Утверждено пользователем** | D-R1-45; TX-01 получает однозначную семантику |
| 0.9 | Реализован Python vertical slice; datasets/entity lexicon bootstrapped; независимое review PASS | Переход к исполнению после утверждения baseline | Baseline ранее утверждён пользователем | R2/R3 COMPLETED; R4 IN_PROGRESS; 9 acceptance items completed, 6 partial, 1 incomplete |
| 0.10 | Завершены два LLM annotation pass, merge, agreement, independent validation и recovery-аудит субагентов | Пользователь потребовал перепроверку failed/AFK субагентов | Артефакты проверены actual files; baseline не изменён | Исправлены ложные agent-attribution/test-count claims; 9-unit user adjudication queue готов |
| 0.11 | Применены 9 решений, собран final gold, исправлен mixed-language gate, выполнены Q4×3/Q8×1 benchmark и независимый review | Завершение R4 | Пользовательские решения подтверждены; benchmark — фактический | 11 acceptance items completed, 4 partial, 1 incomplete; quality macro-F1 0.433/0.457 ниже целевого 0.70 |
| 0.12 | Создан disjoint dev-set, два annotation pass, prompt profiles P0/P1/P2; P2 выбран на dev и применён к production; выполнена единственная held-out evaluation | Методически корректная prompt iteration без tuning на held-out | Pre-registered selection; prompt frozen после eval | Held-out macro-F1 0.4332→0.5129, ECE 0.2109→0.1372; target ≥0.70 остаётся unmet |
| 0.13 | Пользователь принял текущий P2 MVP с известным quality gap и заморозил baseline | Явный выбор «Зафиксировать MVP» | **Подтверждено пользователем** | R4/R5/R6 закрыты; AC-09 остаётся documented gap/backlog, не скрытым PASS |
| 0.18 | Утверждён новый 7-class real-data/human-verified protocol и запущен R9 | Пользователь выбрал новый репрезентативный gold и поручил достичь macro-F1 ≥ 0.70 | **Подтверждено пользователем** | Старый locked — только legacy; цель включает все 7 классов, natural slice, human verification и одну финальную оценку |
| 0.19 | Pilot 80 docs/84 aspects и P2 preannotation собраны и независимо приняты; pilot ограничен train pool | Завершён первый data round; P2 увидел pilot для preannotation | **Protocol/factual update** | Ждём human verification 84 rows; fresh dev/locked отделены; `41 passed, 1 skipped`; quality target пока не измерялся |
| 0.20 | Human importer и isolated CUDA memory gate независимо приняты | Подготовка к real-data training без ожидания annotation | **Factual update** | Last-2 seq256 безопасен по observed smoke; full-all operational NO-GO; corpus training ещё не запускался |
| 0.21 | Созданы disjoint blind dev/test-reserve pools и проверен last-2 trainer | Round 2 parallel data+training preparation | **Factual update** | 80+80 docs, 95+91 aspect rows, zero overlaps; invented trainer smoke не quality; full suite `83 passed, 1 skipped`; human labels всё ещё нужны |
| 0.22 | Доказан delta restore/inference и добавлен opt-in document context | Round 3 downstream integration | **Factual update** | Default P2 backward-compatible, real Q4 smoke PASS; multi-sentence encoder parity PASS; `110 passed, 1 skipped`; quality target ещё не измерялась |
| 0.23 | Seven-class acceptance и paired CI готовы; цель переведена в human-data blocker | Round 4 завершил необходимый tooling; human CSV отсутствует rounds 1–4 | **Factual/blocker update** | `122 passed, 1 skipped`; real train/dev/locked и macro-F1 остаются NOT RUN до человеческой разметки |
| 0.24 | Пользователь вернул 84 single-annotator labels; goal resumed; начат aspect cleaning | Human data получена, audit подтвердил extraction defects и neutral imbalance | **CONFIRMED_BY_USER** | `single_annotator=true`, agreement=`NOT_AVAILABLE`; raw import 84/84; clean train/dev/locked и training ещё впереди |
| 0.25 | Clean train-pool 77 и aspect queues независимо приняты | Доказанные duplicates/rejected/mismatch очищены без потери raw evidence | **Factual update** | `124 passed, 1 skipped`; clean distribution всё ещё недостаточна для training; нужны rare classes и blind dev |
| 0.26 | Opt-in dedup и v2 blind dev/test-reserve приняты | Устранение причины cross-source duplicates и расширение rare retrieval | **Factual update** | 12 duplicates предотвращены до разметки; 10/10 overlap pairs zero; reserve quota 5/cue; `136 passed, 1 skipped` |
| 0.27 | Blind aspect acceptance importer независимо принят | Нужен корректный импорт v2 human labels без prelabels | **Factual update** | `160 passed, 1 skipped`; empty dev-v2 INCOMPLETE без outputs; ждём human annotation |
| 0.28 | P2 dev-v2 baseline artifacts подготовлены и проверены | Baseline готов к оценке после blind labels | **Factual update** | 80/80 docs, exact108 keys, 110 mentions, 105.6s; quality пока NOT RUN; `160 passed, 1 skipped` |
| 0.29 | Blind document-level gold builder независимо принят | Нужен benchmark-compatible gold без скрытия rejected aspects | **Factual update** | Rejected prediction учитывается FP=1; `179 passed, 1 skipped`; actual gold ждёт human labels |
| 0.30 | Goal остановлен на отсутствии blind human labels | Файл отсутствует в rounds 7–9; дальнейшая работа зависит от пользователя | **Blocker update** | Вся подготовка завершена; actual blind gold/training/locked не запускались до возврата `annotation-blind-human.csv` |
| 0.31 | Пользователь вернул blind-разметку; P2 dev baseline завершён | NULL rejected + disclosed typo; actual gold and benchmark verified | **Factual update** | Macro-F1 `0.535488`, accuracy `0.616822`, disgust=0; нужна независимая data expansion перед training |
| 0.32 | Pinned GoEmotions auxiliary dataset готов; ждём human quality review | Local disgust=0 и v3 low ABSA yield привели к bounded auxiliary path | **Factual update** | 2 800 rows/400 class, zero overlaps, `183 passed, 1 skipped`; full training NOT RUN до 24-row review |
| 0.33 | Auxiliary trainer и quality gate независимо приняты | Подготовка bounded experiment без full run | **Factual update** | Dry-run/split/checkpoint/inference PASS; `200 passed, 1 skipped`; full training ждёт 24-row human review |
| 0.34 | Stop/go quality decision и stale-decision enforcement независимо приняты | Нужна объективная блокировка full training по качеству auxiliary labels/translation | **Factual update** | `221 passed, 1 skipped`; actual decision/training не создавались до human answers |
| 0.35 | Goal остановлен на отсутствии auxiliary quality review | `quality-review-human.csv` отсутствует в rounds 11–13 | **Blocker update** | Dataset/trainer/decision готовы; actual review, training и locked evaluation не выполнялись |
| 0.36 | Пользователь выбрал LLM-judged protocol и уточнил GoEmotions ≠ ABSA | Нужен автономный путь без ручной работы; будущий manual benchmark остаётся опциональным | **CONFIRMED_BY_USER** | Goal resumed; Q4+RU-JEV+Q8 jury, `evaluation_mode=llm_judged`, no human-verified claims |
| 0.37 | LLM jury завершено с overall FAIL; выбран aspect-sentiment auxiliary | GoEmotions overall 14/24 < 0.75, translation PASS, disgust boundary PASS; official multi-label semantics подтверждены | **Protocol update** | GoEmotions training NOT ALLOWED; CABSAR/RuOpinionNE polarity только auxiliary, без sentiment→emotion mapping |
| 0.38 | Bounded sentiment→emotion experiment завершён с STOP | Aux `0.168254` и no-aux `0.162347` существенно ниже P2 `0.535488`; 4 classes zero recall | **Independent STOP** | Не продвигать encoder и не настраиваться на этом dev; P2 production unchanged; full suite `254 passed, 1 skipped` |
| 0.39 | Запущена одна LLM-judged оценка P2 на untouched reserve | Нужна новая all-7 оценка без ручной работы и P2 self-evaluation | **Protocol update** | Primary RU-JEV + Q8 audit; no training/tuning на reserve; acceptance ещё не получен |
| 0.40 | LLM-judged reserve завершён с FAIL | Macro-F1 `0.311099` < 0.70 при all7 support; audit emotion agreement только `3/44` | **Independent FAIL / blocker** | Цель не достигнута; production P2 unchanged; без новых данных/протокола дальнейший перебор остановлен; `261 passed, 1 skipped` |
| 0.41 | Пользователь продолжил улучшение >0.53; Q4 document превзошёл baseline на двух human наборах | Dev `0.561031` vs `0.535488`; legacy `0.525520` vs `0.512858`; Q8/ensemble хуже | **Observed dev/regression improvement** | Лучший candidate — opt-in Q4 document; production default не изменён; independent confirmation ещё нужно |
| 0.42 | Запущен opt-in P3 document prompt | Нужно устранить unconditional «при сомнении neutral» без потери attribution | **Active protocol** | Default P2 unchanged; reserve не используется; legacy только regression; результат P3 ещё не получен |
| 0.43 | P3 и majority измерены; перебор остановлен | P3 dev `0.589337`, legacy `0.508481`; majority `0.578024/0.525520` | **Candidate freeze** | Production default P2 unchanged; P3 opt-in; majority требует 3 calls; нужна новая independent validation; `264 passed, 1 skipped` |
| 0.44 | Запущен новый independent news-only dev-v3 | Нужна проверка candidates вне dev-v2/legacy/reserve | **Active protocol** | 50 docs, rare cues+natural, zero overlaps; no GoEmotions/training; результат ещё не получен |
| 0.45 | Natural-v3 evaluation завершён с FAIL | P2 doc `0.134684`, majority `0.137714`; surprise support=0, judge agreement 3/70 | **Independent validation blocker** | Цель не подтверждена; LLM gold ненадёжен; production default unchanged; `264 passed, 1 skipped` |
| 0.46 | Пользователь разрешил новую модель и поиск datasets | Qwen3.5 9B официально доступен; новый generic `/api/chat` path | **Active protocol** | `qwen3.5:9b` pull запущен полным Ollama path; opt-in adapter, default P2 unchanged; dataset research в работе |
| 0.47 | Qwen3.5 и ensemble измерены с STOP | P2 `0.329164`, P3 `0.399440`, ensemble `0.560937` < Nimble P3 `0.589337`; suitable dataset not found | **STOP / no promotion** | Model installed, transport opt-in, production default unchanged; `278 passed, 1 skipped` |
| 0.48 | Пользователь уточнил Qwen как annotator | Нужна judge-оценка против human gold, не production benchmark | **Active protocol** | Qwen primary + RU-JEV audit на dev-v2; judge macro>=0.70 gate для нового LLM gold |
| 0.49 | Qwen-as-annotator завершён с FAIL | Judge macro `0.367351` <0.70, agreement 4/56; новый primary gold не создан | **STOP / no annotator promotion** | Qwen только weak supplementary vote после отдельной оценки; production default unchanged; `286 passed, 1 skipped` |
| 0.50 | Пользователь разрешил NVIDIA NIM API для разметки | Нужен standalone «вставь ключ и запусти» без production changes | **CONFIRMED_BY_USER** | Отдельный `annotate_nim.py`, env key, two-stage JSON, retry/checkpoint/resume; hosted API без key не вызывается |
| 0.51 | Standalone NIM annotator готов и независимо принят | Реальная v2 schema и extra columns проверены, dry-run без HTTP | **READY** | `306 passed, 1 skipped`; env key required for actual hosted run; quality not measured |
| 0.52 | Подготовлен готовый `nim-input` package | Пользователю не нужно искать CSV вручную | **READY** | 50 docs/71 aspects, hash verified, dry-run PASS; key still absent |
| 0.53 | Goal остановлен на отсутствии NIM API key | Ключ отсутствует в rounds 16–18, hosted run невозможен | **Blocker update** | Annotator/input ready; actual annotation/evaluation NOT RUN |
| 0.54 | `/models` получен; default model исправлен на доступный | Старый default 404, затем 451; endpoint работает | **Active protocol** | Default `moonshotai/kimi-k3.1-pro`; нужен повторный smoke в пользовательской shell с env key |
| 0.55 | Smoke 1 row успешен; full run упал на второй строке после 3 timeouts | Kimi работает, нужен configurable retry + resume | **Active protocol** | Добавить `--retries`; full command `--timeout 300 --retries 5`, первая строка checkpointed |
| 0.56 | Configurable retries реализован и проверен | Теперь можно продолжить после read timeout без повторной первой строки | **READY** | `--retries 1..10`, default3; full suite `307 passed, 1 skipped`; resume command `--timeout 300 --retries 5` |
| 0.57 | NIM `content:null` + `reasoning_content` parser исправлен | Kimi возвращает итоговый JSON в reasoning channel; text parts также поддержаны | **READY** | Parser не падает на `content:null`; checkpoint resume сохраняется; `309 passed, 1 skipped` |
| 0.58 | Первая NIM-разметка завершена, gold и benchmark построены | 71/71 rows, 33 resumed; P3 document лучший `0.412632`; support fear/sadness=0 | **READY** | P3 accuracy `0.758621`; all-seven acceptance FAIL; natural-v3 input подготовлен для полного покрытия |
| 0.59 | Q8_0 Nimble прогнан на NIM-gold | Q8 P3 document macro-F1 `0.496232`, лучший текущий supported результат | **READY** | Q8 P3 accuracy `0.741379`; all-seven gate всё ещё FAIL из-за fear/sadness=0 и macro<0.70 |
| 0.60 | Пользователь запросил QLoRA или dataset expansion | Начат read-only feasibility audit и выбор нового training pool | **Active protocol** | Точный QLoRA на Nimble NO-GO без HF weights/dependencies; выбран 400-row RuOpinionNE pool |
| 0.61 | RuOpinionNE-400 package готов | 400 docs/400 exact aspects, POS/NEG 200/200, zero overlaps | **READY** | Dry-run PASS; `311 passed, 1 skipped`; следующий шаг NIM-разметка и class coverage audit |
| 0.62 | RuOpinionNE-400 независимо принят | Independent review подтвердил counts/spans/zero overlaps/determinism/hashes | **READY** | `311 passed, 1 skipped`; independent PASS; запускать NIM на готовом CSV |
| 0.63 | NIM annotator переведён на Nemotron 550B и перестал падать целиком | Kimi упирался в timeout из-за reasoning; добавлены thinking-off, max_tokens, per-row isolation и fallback-model | **READY** | `314 passed, 1 skipped`; dry-run PASS; 5-row smoke с Nemotron 550B |
| 0.64 | Nemotron 550B разметил 400/400, но 262 строки получили needs_review | Prompt трактовал «нет эмоции» как отказ вместо метки neutral | **Fixed contract** | `neutral` теперь явная метка для фактических новостей; rejected не adjudication; `316 passed, 1 skipped`; нужна переразметка 400 rows |
| 0.65 | NIM-v2 400 rows завершён, но покрытие неполное | neutral=354, joy16, sadness4, anger5, disgust1, fear0, surprise0, rejected20 | **Data gate update** | Нужны label/polarity audit и targeted rare-emotion expansion; QLoRA пока не запускать |
| 0.66 | Targeted rare-emotion pool готов | 64 exact-aspect rows: fear50, surprise13, disgust1; zero overlaps | **READY** | Dry-run PASS; `318 passed, 1 skipped`; нужна NIM-разметка для фактического class coverage |
| 0.67 | Пользователь изменил базу на пять классов и запросил LoRA | `surprise` и `disgust` исключены из training и acceptance | **CONFIRMED_BY_USER** | Labels: joy,sadness,fear,anger,neutral; 5-class benchmarks + bounded LoRA; historical 7-class artifacts не переписывать |
| 0.68 | Bounded five-class LoRA завершён с STOP | Настоящий PEFT LoRA на RU-JEV HF, 100 steps, но macro-F1 0.175 и neutral collapse | **STOP / no promotion** | 429 fit, 26 aux-dev; fear train2; peak 1.621GB; production unchanged; `321 passed, 1 skipped` |
| 0.69 | Five-class benchmarks и независимые reviews завершены | Q4 P3 dev-v2 `0.675377` при all-five; Q8 P3 `0.616714`; LoRA STOP | **READY** | Лучший Q4 P3 ниже 0.70; NIM scores не all-five; `321 passed, 1 skipped`; independent PASS/STOP зафиксированы |
| 0.71 | Найдены официальные HF-веса Nimble | `bespokelabs/Bespoke-Nimble-9B` — PEFT adapter 173 188 512 B + pinned Qwen3.5-9B | **READY** | Можно готовить настоящий Nimble QLoRA; base ~16.8GB нужно скачать, memory smoke обязателен; веса пока не скачаны |
| 0.73 | Nimble QLoRA пилот: контракты и gates готовы | adapter скачан, base shards качаются; v2 candidate-token contract подтверждён | **Active protocol** | bnb CUDA PASS, BF16 PASS, contract tests 5 passed; блокер — 4 safetensors shards base; fit только после SMOKE_PASS |
| 0.74 | P4 prompt failed и удалён; QLoRA ждёт ручную докачку base | P4 dev-v2 `0.650510` < P3 `0.675377`; error analysis показал anger→neutral=11 | **Active protocol** | P4 откачен, `326 passed, 1 skipped`; independent review PASS; пользователь скачивает 4 shards вручную |
| 0.75 | Составлен полный отчёт по проекту | Зафиксированы фактические metrics, failures, datasets, LoRA STOP и QLoRA blocker | **READY** | Лучший Q4 P3 `0.675377`; QLoRA не запущен (`0/4` base shards); `326 passed, 1 skipped` |
| 0.76 | Stock RU-JEV zero-shot прогнан с пятью классами | 80 docs/108 aspects, all-five support, macro-F1 `0.164851` | **STOP / no promotion** | Сильный bias к sadness, fear/joy recall=0; Nimble P3 `0.675377` значительно лучше; `327 passed, 1 skipped` |

## 11. Supporting Research

- `research/architecture-and-model-options.md` — финальный архитектурный brief MVP, exact schema, модули, tie-break и acceptance contract.
- `research/acceptance-and-test-plan.md` — test/quality/security/performance strategy; обновлена под финальную базу; реальные прогоны пока NOT RUN.
- `research/environment-audit.md` — исходный наблюдаемый аудит Windows/Ollama/Python/Git/GPU.
- `research/runtime-bootstrap.md` — установка Ollama, оба nimble-тега, digests, smoke и persistent CUDA workaround.
- `research/python-bootstrap.md` — установка Python 3.12.10, `.venv` и проверки.
- `research/dataset-bootstrap.md` — RuOpinionNE/CABSAR/CEDR cache, licenses, checksums, counts и provenance entity lexicon.
- `research/opinion-span-and-entity-matching.md` — offline matching/evidence-span research, trade-offs и acceptance criteria.
- `research/implementation-review.md` — независимое ревью фактической реализации; verdict PASS, residual risks перечислены.
- `research/gold-pass-merge-report.md` — merged Pass A/B, counts, hashes и три явных pre-adjudication deviation.
- `research/gold-pass-agreement.md` — pre-adjudication agreement: 6 theme-status и 3 opinion-span конфликта; entity/emotion agreement 1.000.
- `research/gold-pass-validation.md` — исправленная независимая проверка actual external files.
- `research/gold-adjudication-queue-summary.md` — 9 conflict units / 8 documents для user adjudication; без auto-merge.
- `research/subagent-recovery-audit.md` — recovery-аудит failed/superseded агентов с разделением agent outcome и artifact validity.
- `research/gold-adjudicated-summary.md` — 9/9 user decisions, финальный gold hash/counts без raw labels.
- `research/q4-q8-benchmark-report.md` — фактические Q4×3/Q8×1 metrics, latency, determinism и quality gap.
- `research/q4-q8-independent-review.md` — независимый пересчёт benchmark artifacts; verdict PASS.
- `research/dev-set-selection.md` — disjoint 20-doc dev-set, quotas/hash/zero-overlap evidence.
- `research/dev-annotation-agreement.md` — A/B dev agreement, 9 конфликтных aspects и conservative consensus.
- `research/dev-prompt-experiment.md` — P0/P1/P2 experiment; P2 выбран только по dev.
- `research/heldout-p2-evaluation.md` — единственная held-out P2 evaluation и deltas; target 0.70 не достигнут.
- `research/seven-class-annotation-guide.md` — R9 canonical 7-class human annotation rules.
- `research/seven-class-pilot.md` и `research/seven-class-pilot-review.md` — 80-doc/84-aspect candidate package и независимый PASS.
- `research/seven-class-preannotation.md` и `research/seven-class-preannotation-review.md` — P2 80/80 preannotation, human CSV и независимый PASS; не quality benchmark.
- `research/seven-class-annotation-import.md` и `research/seven-class-annotation-import-review.md` — fail-fast human import и независимый PASS.
- `research/encoder-finetune-feasibility.md` — CPU contract evidence и исходный CPU-only blocker.
- `research/encoder-gpu-memory-smoke.md` и `research/encoder-gpu-memory-smoke-review.md` — isolated CUDA setup, observed seq256 memory gate и независимый last-2 rerun; full-all operational NO-GO.
- `research/seven-class-blind-pools.md` и `research/seven-class-blind-pools-review.md` — disjoint blind dev/test-reserve candidate pools и independent PASS; не gold/split.
- `research/aspect-encoder-training-contract.md` — minimal real-data last-2 training contract и strict data boundaries.
- `research/aspect-encoder-trainer.md` и `research/aspect-encoder-trainer-review.md` — bounded invented smoke, 14 delta tensors и independent PASS; downstream real-data quality ещё NOT RUN.
- `research/aspect-encoder-inference.md` — strict delta restore, direct/SystemOne/analyze integration smoke; не quality.
- `research/encoder-document-context.md` и `research/encoder-inference-and-document-context-review.md` — opt-in full-document metadata, multi-sentence parity, default Q4 compatibility и independent implementation PASS.
- `research/seven-class-locked-acceptance.md` и `research/seven-class-locked-acceptance-review.md` — all-seven support/quality/latency gates и paired document bootstrap CI; synthetic verification только.
- `research/seven-class-human-pilot.md` — actual single-annotator import 84/84, metadata provenance и raw class yield.
- `research/seven-class-human-data-audit.md` — доказанные aspect extraction defects, neutral distribution и single-annotator limitations.
- `research/seven-class-human-cleaning.md` и `research/seven-class-human-cleaning-review.md` — deterministic clean77, duplicate/rejected/review artifacts и independent PASS.
- `research/entity-dedup.md` — opt-in production/builder dedup и backward compatibility evidence.
- `research/seven-class-v2-pools.md` и `research/entity-dedup-v2-review.md` — v2 blind worklists, rare-cue quotas, dedup/overlap evidence и independent PASS.
- `research/blind-annotation-import.md` и `research/blind-annotation-import-review.md` — blind aspect acceptance importer, exactly-once partitions и independent PASS.
- `research/seven-class-dev-p2-baseline.md` и `research/seven-class-dev-p2-baseline-review.md` — P2 dev-v2 operational predictions и independent PASS; quality ещё NOT RUN.
- `research/blind-dev-gold-builder.md` и `research/blind-dev-gold-builder-review.md` — benchmark-compatible blind gold, rejected FP semantics и independent PASS.
- `research/seven-class-blind-dev-evaluation.md` — actual single-annotator blind gold и P2 dev baseline `0.535488`; disgust=0, не all-seven acceptance.
- `research/seven-class-local-expansion-audit.md` — local disgust exhaustion `0/10` и необходимость нового источника.
- `research/rare-emotion-datasets.md` — primary/backup источники disgust, license/domain caveats.
- `research/ru-go-emotions-bootstrap.md` — pinned train parquet integrity, class distributions и language eligibility.
- `research/seven-class-train-expansion-v3.md` и `research/seven-class-train-expansion-v3-review.md` — 80 candidates и low ABSA yield 7/80, не training gold.
- `research/go-emotions-auxiliary-strategy.md` — bounded auxiliary-vs-no-auxiliary protocol и stop/go.
- `research/go-auxiliary-data.md` и `research/go-auxiliary-data-review.md` — 2 800 balanced rows, 24-row human quality gate и independent PASS.
- `research/go-auxiliary-trainer.md` и `research/go-auxiliary-trainer-review.md` — deterministic split, quality gate, bounded smoke и inference compatibility; full training NOT RUN.
- `research/go-quality-decision.md` и `research/go-quality-decision-review.md` — pre-registered stop/go thresholds, deterministic decision hashes и trainer enforcement.
- `research/go-llm-jury-review.md` — `/api/chat` blocker и fail-closed historical evidence.
- `research/go-llm-jury-systemone-run.md` — supported SystemOne transport, bounded retries и dominant FAIL.
- `research/go-llm-jury-present-run.md` и `research/go-llm-jury-present-review.md` — corrected emotion-present semantics, actual FAIL только overall label и independent PASS.
- `research/aspect-sentiment-auxiliary-strategy.md` — CABSAR/RuOpinionNE auxiliary alternative, exact aspect spans и no sentiment→emotion mapping.
- `research/aspect-sentiment-data.md` и `research/aspect-sentiment-contract-review.md` — 3 740 fit + 1 629 aux-dev, zero overlaps и accepted trainer contract.
- `research/sentiment-emotion-experiment.md` — точный max-500 validator stop, без training outputs.
- `research/sentiment-emotion-max100-experiment.md` и `research/sentiment-emotion-max100-review.md` — фактический bounded pilot, metrics и independent STOP.
- `research/p2-blind-dev-error-analysis.md` — confusion/per-class/aspect/confidence facts и границы sentiment approach.
- `research/llm-judged-reserve-evaluation.md` и `research/llm-judged-reserve-review.md` — одна LLM-judged P2 оценка на untouched reserve, all7 support, acceptance FAIL и низкое audit agreement.
- `research/p2-improvement-options.md` — приоритеты document context, Q8 и ensemble/calibration без leakage.
- `research/p2-context-quantization-ablation.md` и `research/p2-context-quantization-review.md` — Q4 document `0.561031`, Q8 sentence `0.481205` на dev-v2.
- `research/q4-document-legacy-regression.md` и `research/q4-document-legacy-review.md` — Q4 document `0.525520` против P2 `0.512858` на legacy regression.
- `research/p2-context-ensemble.md` — Q4/Q8 majority и confidence-weighted `0.528045`, отклонены.
- `research/q4-document-sentence-cascade.md` — fixed neutral fallback cascade, ухудшение на обоих наборах.
- `research/p3-document-prompt.md` — opt-in P3 dev `0.589337`, legacy `0.508481`, backward compatibility.
- `research/p2-p3-majority.md` и `research/p3-majority-independent-review.md` — offline majority `0.578024/0.525520`, 3-call cost и independent verification.
- `research/seven-class-independent-v3-pool.md` — structured STOP cue-enriched pool: disgust eligible=0 после exclusions.
- `research/seven-class-independent-v3-natural-pool.md` — natural-random 50 docs/108 aspects, zero overlaps и deterministic hashes.
- `research/seven-class-independent-v3-evaluation.md` и `research/seven-class-independent-v3-review.md` — independent v3 candidate evaluation FAIL, support gap и низкое LLM judge agreement.
- `research/local-model-candidates.md` — official Qwen3.5/Qwen3 model availability, resources и structured transport.
- `research/local-runtime-preflight.md` — local models/digests, RAM/VRAM/disk и full-path pull evidence.
- `research/new-emotion-dataset-candidates.md` — primary-source dataset search: suitable all-7 aspect news corpus not found.
- `research/ollama-chat-transport.md` — opt-in generic `/api/chat` adapter, strict schema/retry и confidence caveat.
- `research/qwen35-dev-evaluation.md` и `research/qwen35-dev-independent-review.md` — Qwen3.5 P2/P3/ensemble metrics и STOP.
- `research/qwen35-as-annotator.md` и `research/qwen35-as-annotator-review.md` — two-stage Qwen primary judge против human gold, gate FAIL и независимая проверка.
- `research/nim-annotator-usage.md` и `research/nim-annotator-review.md` — standalone NVIDIA NIM annotator, usage, mock/resume/security и independent PASS.
