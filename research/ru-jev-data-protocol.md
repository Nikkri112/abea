# RU-JEV data/eval protocol (independent dev/eval)

**Задача:** task-63 (подготовка независимого JEV dev/eval protocol).
**Статус:** TECHNICAL_ADVISORY (только описание протокола, geen изменений production/config/tests/gold).
**Автор:** analyst-13, NVIDIA Orchestra.
**Рабочая директория:** `C:\Users\nikki\Downloads\absea`.

---

## 1. Назначение и границы

Этот документ фиксирует воспроизводимый data/eval protocol для RU-JEV baseline и последующего head/LoRA обучения (франция `besktech/ru-jev`, 307M custom scorer + released `head.safetensors`), а также запасного пути LoRA на 9B (см. `research/jev-weight-architecture-options.md`).

Protocol describes:

- независимый dev/eval контур, который не подгоняется под held-out;
- состав нового ABSA корпуса: source candidates, минимальные per-class counts, hard-neutral план;
- split train/dev/locked test и leakage checks;
- два LLM-прогона + adjudication;
- разделение auxiliary vs target метрик;
- stop/go критерии и acceptance.

**Что этот документ НЕ делает:** не меняет production/config/tests/gold; не скачивает новые datasets; не пишет production-код; не запускает training/inference. Все пути к данным — пути к будущим external artifacts в user cache (`C:\Users\nikki\AppData\Local\absea-emotion\cache\...`), вне workspace.

---

## 2. Таксономия и контракт решения

| Элемент | Значение (фиксировано, см. `research/jev-weight-architecture-options.md`) |
|---|---|
| Emotion taxonomy | 7 классов: `joy`, `sadness`, `fear`, `anger`, `surprise`, `disgust`, `neutral` |
|_LABEL на аспект| Один доминирующий эмоциональный лейбл на aspect |
| Объект классификации | Aspect-conditioned **author emotion** (оценка автора новости), не эмоция участников события |
| Confidence | Всегда хранится, диапазон [0,1]; `low_confidence=true` при `< 0.60`, лейбл не удаляется, восьмого класса не добавляется |
| Sentiment taxonomy | `{positive, negative, neutral}` — отдельная, не эмоции (auxiliary только) |
| Output views | JSONL aspect aggregate со span lists + CSV flattened mention rows (dual-view consistency) |

---

## 3. Независимый dev/eval протокол

### 3.1 Контуры данных (три независимых набора)

| Контур | Назначение | Может ли использоваться для подбора модели/промпта/порогов |
|---|---|---|
| **Train** | Обучение head/LoRA, fit enrichment | Да (только train) |
| **Dev (neutral FPR slice + positive/hard-neutral)** | Подбор thresholds/calibration, выбор архитектуры и промпта, ранние stop/go | Да, но только внутри dev |
| **Locked test** | Финальная оценка выбранного кандидата — один раз | Нет. До вскрытия locked test никаких метрик на нем не считается |

Правило independence:

1. Held-out Q4 50-документный набор (P2, `benchmark-report.json` hash `6ea1f40c...`, gold SHA `7a531d10...`, см. `research/heldout-p2-evaluation.md`) — **не используется для настройки**. Он остаётся legacy regression точкой сравнения (P2 macro-F1 `0.512858`).
2. Текущий 20-документный dev-consensus (CABSAR 10 + RuOpinionNE 10, seed `absea-dev-selection-v1`, внешний манифест `C:\Users\nikki\AppData\Local\absea-emotion\cache\dev\dev-manifest.json`) используется **только как neutral FPR slice** — все 23 mentioned aspects / 24 mentions имеют лейбл `neutral` (см. `research/dev-annotation-agreement.md`). Он не даёт положительных примеров по классам и не используется для обучения или подбора классовых порогов.
3. Новый независимый dev (подробно в §4–§5) собирается **до** любого обучения и **без использования held-out метрик** для подбора. Held-out результаты не влияют на split, thresholds или prompt выбор.

### 3.2 Сколько раз вызывается baseline

| Вызов | Набор | Цель | Ограничение |
|---|---|---|---|
| Baseline run #1 | Neutral FPR dev (20-док consensus + новые hard-neutral) | Измерить neutral false-positive rate и auxiliary emotion diagnostic до обучения | Один раз; повторный вызов только после изменения модели/промпта с нового dev, не как подбор |
| Auxiliary emotion diagnostic | CEDR samples (emotion-only, не ABSA target) | Диагностика эмоционального классификатора без aspect-условия | Только auxiliary, не целевой metric |
| Target locked evaluation | Новый locked test | Финальное решение go/nogo для выпуска кандидата | Один раз, после выбора архитектуры и порогов на dev |

Никаких повторных прогонов на held-out или locked test для "подправки" профиля/промпта. Любая итерация prompt требует нового независимого protocol и не подгоняется под уже просмотренный held-out.

---

## 4. Состав нового ABSA корпуса

### 4.1 Source candidates и роль каждого источника

| Источник | Что даёт | Роль в новом корпусе | Лицензия / статус |
|---|---|---|---|
| Новые русские новостные тексты (Lenta-like, из существующего кэша setup-time) | Aspect-conditioned author emotion, 7 классов, negation, quotes, ambiguous attribution, entity-aspects с латинскими именами | **Target** (разметка под этот protocol) | Уже скачано при setup (`cache\datasets`), новые downloads не требуются |
| CABSAR (Lenta subset, 2 603 rows, sentiment `neutral/positive/negative`) | Aspect polarity, aux pretraining | **Auxiliary только** — не эмоции, не target labels | Apache-2.0, downloaded, revision `8623f9a9...` |
| RuOpinionNE-2024 (train + validation_labeled, 4 516 labeled tuples) | `POS/NEG` aspect polarity | **Auxiliary только** — не 7 эмоций, не target | MIT, downloaded, revision `d0c70f15...` |
| CEDR (Lenta, 2 851 rows, emotion `joy/sadness/surprise/fear/anger` + `No emotion`) | Эмоциональные лейблы без disgust, без aspect-conditioning | **Emotion-only auxiliary diagnostic**, **не ABSA target** | Apache-2.0, downloaded, revision `a35edfe7...` |

Никакие public CEDR samples не входят в ABSA target: у CEDR нет классов `disgust`, нет aspect-conditioned авторской эмоции, нет neutral-as-author-judgment в том смысле, который нужен target. CEDR допустим только для emotion-only диагностики (качество эмоционального головки без aspect-условия).

Разметка новых текстов ведётся под target: авторская оценка, не эмоции участников; entity-aspects с латинскими именами; отрицание, цитаты, неоднозначная атрибуция.

### 4.2 Минимальные per-class counts

Ориентиры на ошибку recall ±10 п.п. ≈ 97 независимых positives на класс; ±5 п.п. ≈ 385 (см. `research/jev-weight-architecture-options.md`, §"Данные: обязательное условие дообучения"). Несколько mentions одного документа не являются независимыми наблюдениями — считаются документы, а не mentions.

| Класс | Минимум positives (documents) | Комментарий |
|---|---|---|
| joy | 50 (старт), ориентир 97 | Целевой класс, в P2 zero support на held-out |
| sadness | 50 (старт), ориентир 97 | Целевой класс, в P2 zero support |
| fear | 50 (старт), ориентир 97 | Целевой класс, в P2 zero support |
| anger | 50 (старт), ориентир 97 | P2 support 7, частая путаница neutral→anger |
| surprise | 50 (старт), ориентир 97 | Целевой класс, в P2 zero support |
| disgust | 50 (старт), ориентир 97 | Целевой класс, в P2 zero support, нет в CEDR |
| neutral | ≥ 200 hard-neutral документов | Neutral FPR slice; 20-док consensus — только slice, не полноценный neutral набор |

Practical minimum для старта обучения: по 50 positives на каждый из 6 ненулевых классов + ≥200 hard-neutral. Полноценный этап evaluation требует ориентиров 97/класс (±10 п.п.) или 385/класс (±5 п.п.) — фиксируется перед запуском training как отдельное решение.

Все классы должны быть представлены в train, dev и locked test пропорционально (stratified по классу + группе документа).

### 4.3 Hard-neutral план

Hard-neutral — документы, где модель склонна ошибиться neutral → anger/joy (в P2: 13+13 таких ошибок из 28, `research/jev-weight-architecture-options.md`):

- Новости о негативных событиях без авторской оценки (конфликт, катастрофа, crítica действий третьих лиц) — эмоция участников ≠ эмоция автора;
- Цитаты и чужой direct speech с эмоциональной окраской;
- Смешанная тональность по разным аспектам в одном документе;
- Все 23 mentioned aspects из 20-док dev-consensus (все neutral) — включаются в neutral FPR slice, но не в train positives.

Hard-neutral набирается не менее 200 документов и входит в dev и locked test strata neutral. Neutral FPR измеряется отдельно и не должен расти относительно P2/baseline.

---

## 5. Split train/dev/locked test и leakage checks

### 5.1 Правила split

1. Split делается **до augmentation**, до любого просмотра метрик моделей.
2. Группировка: по документам, near-duplicate группам и source-источникам — mentions одного документа и дубликаты не попадают в разные контуры.
3. Метод: `GroupShuffleSplit` (sklearn) по `document_id` / near-duplicate group / source. Детерминированный seed фиксируется в протоколе и записывается в manifest.
4. Примерное соотношение: train 60–70 %, dev 15–20 %, locked test 15–20 %; точные доли фиксируются перед split и не меняются после вскрытия dev-метрик.
5. Locked test замораживается (manifest + SHA-256 всех файлов) до выбора кандидата. На locked test не считается ни одна метрика до финального единственного запуска.

### 5.2 Leakage checks (обязательны перед использованием любого контура)

- **Exact normalized overlap** между любыми двумя контурами (train/dev/test, dev/held-out, train/held-out) = 0. Нормализация: Unicode NFKC, trim, схлопывание whitespace, casefold.
- **Near-duplicate rule:** character 5-gram Jaccard `< 0.85` внутри и между контурами; пары с Jaccard ≥ 0.85 заносятся в одну near-duplicate группу и детерминированно попадают в один контур.
- **Источник-разделение:** документы из одного источника и одной near-duplicate группы не размазываются по разным контурам.
- **20-док dev-consensus** исключается из train/dev/locked target и используется только как neutral FPR slice (вне split целевого корпуса).
- **CEDR** исключается из ABSA target полностью (эмоция-only auxiliary).

Все проверки фиксируются в `dev-manifest.json`-аналоге для нового корпуса (`cache\dev\<new-dev-manifest>.json`) с перечислением SHA-256 файлов и результатами проверок.

---

## 6. Два LLM-прогона + adjudication

### 6.1 Процедура разметки target корпуса

Каждый документ×аспект прогоняется дважды независимо:

- **Pass A** — прогон №1 (prompt профиля A, фиксированный seed/temperature/quantization).
- **Pass B** — прогон №2 (независимый: другой prompt профиль и/или другое seed/квантование; та же таксономия и контракт §2).

Оба прогона пишутся в external artifacts `pass-a.jsonl` / `pass-b.jsonl` с SHA-256, как в существующем `dev-annotation-agreement.md`.

### 6.2 Консенсус и конфликты

- **Консервативный консенсус:** aspect принимается только при совпадении Pass A и Pass B по `status` (mentioned/not_mentioned), `emotion` и mention spans.
- Конфликтные aspect units **не разрешаются автоматически** — попадают в очередь adjudication.
- Фиксируются счетчики: сравнено document×aspect, status conflicts, emotion conflicts, opinion/span conflicts, уникальных конфликтных aspect units, оставлено в консенсусе, исключено из консенсуса.

### 6.3 Adjudication

- Третий независимый проход (эксперт или альтернативный prompt/модель) рассматривает только конфликтные единицы.
- Решение фиксируется документально: правило tie-break (детерминировано, см. контракт §2), кто принимал решение, дата.
- Итог — adjudicated gold с SHA-256 (`cache\adjudicated\...`), который становится ground truth для dev и locked test.
- Agreement отчёт: pass-to-pass agreement (dokument×aspect level), эмоциональное agreement, Cohen's kappa или доля совпадений по emotion — фиксируется перед обучением.

---

## 7. Метрики: auxiliary vs target

### 7.1 Target метрики (решение go/nogo выпускается только по ним)

| Метрика | Определение | Gate |
|---|---|---|
| Target macro-F1 | emotion macro-F1 на locked test, усредняется только по классам с gold support; zero-support классы не подменяются нулями | ≥ 0.70 |
| Neutral FPR | доля hard-neutral документов/аспектов, предсказанных как ненулевая эмоция | не расти относительно базового измерения на dev |
| ECE | Expected Calibration Error, 10 equal-width confidence bins, support по упомянутым аспектам | не хуже P2 `0.137150` |
| Brier score | на locked test | не хуже базового измерения на dev |
| Aspect exact F1 | точное совпадение spans аспектов | не падать относительно базового |
| Coverage | доля предсказаний без `low_confidence` | отчитывается, не является gate |
| Latency p95 | на документе, последовательный режим, эта машина | ≤ 60 с/документ |

### 7.2 Auxiliary метрики (диагностика, не целевые)

| Метрика | Данные | Использование |
|---|---|---|
| Emotion-only accuracy / macro-F1 | CEDR samples (emotion-only, без aspect-условия) | Диагностика эмоциональной головки; не влияет на release решение |
| Sentiment polarity macro-F1 / accuracy | CABSAR, RuOpinionNE (полярность, не эмоции) | Auxiliary pretraining диагностика; не цель выпуска |
| Neutral FPR на 20-док consensus | Dev-consensus neutral slice | Проверка на author-vs-participant привязку и false-positive эмоции |

**Разделение:** target = aspect-conditioned 7-классовая эмоция на русском новостном корпусе (новый locked test). Auxiliary = CEDR эмоции без aspect и CABSAR/RuOpinionNE полярность. Никакая auxiliary метрика не может компенсировать провал target gate.

---

## 8. Stop/go критерии

### GO (выпуск кандидата/переход к следующему этапу)

Все условия одновременно:

1. Target macro-F1 ≥ 0.70 на **новом locked test**, измеренном один раз.
2. Улучшение устойчиво по 3 seeds и по paired document bootstrap CI (CI не пересекает ноль).
3. Neutral FPR не растёт относительно базового dev-измерения.
4. ECE/Brier не ухудшается относительно P2 `0.137150`.
5. Aspect exact F1 не падает.
6. p95 ≤ 60 с/документ.
7. Есть reproducible checkpoint/digest и отчёт.

### STOP (остановить или выбрать более простой метод)

Любое из:

- OOM после ограничений r4/seq512 (8-bit optimizer, ограниченные targets, gradient checkpointing) — при пилоте LoRA на 9B;
- Paired bootstrap CI пересекает ноль;
- Прирост получен в основном за счёт neutral predictions (neutral FPR растёт);
- RU-JEV custom scorer/head не уступает 9B варианту — выбрать более простой метод (RU-JEV head вместо LoRA 9B);
- Target macro-F1 < 0.70 на locked test — не выпускать, вернуться к данным (§4) или более простой модели.

---

## 9. Acceptance criteria (фиксировано для task-63)

1. **Baseline вызывается один раз** на neutral FPR dev (20-док consensus + новые hard-neutral) + один auxiliary emotion diagnostic на CEDR samples.
2. **Target locked evaluation — один раз**, после выбора кандидата, на новом locked test; held-out не используется для настройки.
3. Пороги: target macro-F1 ≥ 0.70; P2 baseline reference `0.512858` (held-out Q4); neutral FPR gate; ECE gate не хуже `0.137150`; latency p95 ≤ 60 с/документ.
4. Документ содержит конкретные пути к будущим external artifacts (`cache\datasets`, `cache\dev\pass-a/b/consensus`, `cache\adjudicated`, `cache\benchmark\heldout-p2`), stop/go критерии и разделение auxiliary vs target метрик.
5. LIMITS соблюдены: production/config/tests/gold не менялись; новые datasets не скачивались; production-код не писался.

---

## 10. Пути к external artifacts (вне workspace, user cache)

Все ниже — **будущие** внешние артефакты, paths only, не создавались этим документом:

- Кэш датасетов: `C:\Users\nikki\AppData\Local\absea-emotion\cache\datasets\` (manifest `checksum-manifest.json`, SHA `38e65d2a...`, см. `research/dataset-bootstrap.md`)
- Dev контур: `C:\Users\nikki\AppData\Local\absea-emotion\cache\dev\dev-manifest.json` (существующий 20-док)
- Существующие пассы: `cache\dev\pass-a.jsonl` (`506c0453...`), `pass-b.jsonl` (`427b91a6...`), `dev-consensus.jsonl` (`2b95d363...`, см. `research/dev-annotation-agreement.md`)
- Новый целевой корпус и его manifest: `cache\dev\<new-corpus-manifest>.json` (с результатами leakage checks)
- Adjudicated gold: `cache\adjudicated\adjudicated-gold.jsonl` + SHA-256
- Locked test: `cache\locked\locked-test.jsonl` + SHA-256, заморожен до вскрытия
- Held-out P2 evidence: `cache\benchmark\heldout-p2\` (см. `research/heldout-p2-evaluation.md`, артефакты с хешами в §8 того документа)
- Сырой тексты и лейблы restent во внешнем кэше только; workspace содержит только aggregate evidence и хеши.

---

## 11. Evidence-границы и LIMITS

- Работа выполнена в режиме read-only research: прочитаны `research/dev-set-selection.md`, `research/dev-annotation-agreement.md`, `research/heldout-p2-evaluation.md`, `research/dataset-bootstrap.md`, `research/acceptance-and-test-plan.md`, `research/jev-weight-architecture-options.md`.
- Production/config/tests/gold не изменялись. Новые datasets не скачивались. Production-код не писался.
- Цифры P2 (macro-F1 `0.512858`, ECE `0.137150`, ошибки `neutral→anger` 13, `neutral→joy` 13, 27/28 ошибок — entity-aspects) взяты из `research/heldout-p2-evaluation.md` и `research/jev-weight-architecture-options.md`.
- Цифры 20-док dev-consensus (все neutral, 277 сравнений, 9 status + 2 emotion + 7 span конфликтов) — из `research/dev-annotation-agreement.md`.
- Цифры источников (CABSAR/CEDR/RuOpinionNE counts, эмоции CEDR) — из `research/dataset-bootstrap.md`.

**Отчёт:** TECHNICAL_ADVISORY. Дальнейший шаг — сбор нового корпуса и запуск RU-JEV baseline без дообучения на независимом dev (см. `research/jev-weight-architecture-options.md`, протокол эксперимента пункты 1–5).
