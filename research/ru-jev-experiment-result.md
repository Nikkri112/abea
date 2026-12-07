# RU-JEV experiment result

**Status:** `COMPLETED_NEGATIVE_RESULT_NO_TRAINING`  
**Date:** 2026-11-26  
**Goal:** проверить, можно ли улучшить текущий RU ABSA emotion pipeline через альтернативные JEV-веса и дообучение decision head.

## Executive result

Официальный RU-JEV runtime успешно интегрирован и проверен end-to-end, но **zero-shot качество хуже P2**, а новые корпуса не обеспечивают достаточного покрытия классов для честного fine-tuning.

**Обучение и locked evaluation не запускались. Текущий P2 остаётся лучшим production baseline. Улучшения macro-F1 не получено и не заявляется.**

## 1. Runtime и интеграция

- Официальный `besktech/ru-jev` v1.3, revision `526577b4d3643b6c4796f753d76b8a197d7868b7`.
- Официальные веса и heads проверены по SHA-256.
- Отдельный CPU venv; production `.venv` не менялся.
- Direct released-head smoke PASS; official localhost `/v1/systemone` smoke PASS.
- Обнаружен и исправлен contract mismatch: RU-JEV confidence находится в `providerMetadata.ru_jev.confidence.emotion`, а не в `answers.emotion.confidence`.
- `src/absa_emotion/systemone.py` теперь поддерживает оба shape без изменения Ollama contract.
- Реальный `absa-emotion` CLI через RU-JEV: **exit 0**, JSON Schema valid, JSONL/CSV созданы.

Доказательства: [runtime bootstrap](ru-jev-runtime-bootstrap.md).

## 2. Zero-shot baseline

### Neutral-FPR slice

| Метрика | RU-JEV | P2 reference |
|---|---:|---:|
| Neutral accuracy/recall | 4/24 = 0.166667 | 18/24 = 0.750 |
| Neutral FPR | 20/24 = 0.833333 | 6/24 = 0.250 |

RU-JEV выбрал `sadness` в 20/24 случаев.

### CEDR emotion-only auxiliary

- Accuracy: 23/70 = **0.328571**.
- Macro-F1 по 6 представленным классам: **0.165476**.
- ECE: 0.173720.
- Predictions: `neutral=60`, `fear=6`, `sadness=4`.

CEDR не является ABSA target и не используется как доказательство aspect-conditioned качества.

Полные метрики: [baseline report](ru-jev-baseline-report.md).

## 3. Новые данные

### Основной 100-document corpus

- 100 unique documents: 50 CABSAR + 50 RuOpinionNE.
- Split quotas: CABSAR 25 train/25 test; RuOpinionNE 20 train/15 validation/15 test.
- Held-out и текущий dev-set исключены; near-duplicate threshold `<0.85`.
- 20 batches ×5 documents для каждого независимого pass.
- 1 419 аспектов на pass.

| Pass | neutral | joy | anger | Другие классы |
|---|---:|---:|---:|---:|
| A | 235 | 3 | 2 | 0 |
| B | 230 | 4 | 1 | 0 |

Conservative agreement: **1 398 / 1 419 = 98.52%**. Конфликтов: **21**. `consensus.jsonl` содержит только совпадающие аспекты и **не является adjudicated gold**; конфликты сохранены отдельно.

### Emotion-rich 70-document corpus

70 CEDR texts использованы только как новые text candidates; исходные CEDR labels не являются target labels.

- 14 batches ×5 documents.
- 899 аспектов, 65 emotion-bearing aspects.
- `neutral=61`, `fear=3`, `anger=1`; остальные классы 0.

Даже emotion-rich новости в строгом правиле «эмоция автора, не участника» почти полностью нейтральны.

## 4. Stop/go decision

**STOP перед fitting.** Объединённые данные не обеспечивают support для всех 7 классов; в частности, `sadness`, `surprise`, `disgust` отсутствуют. Обучение decision head сейчас преимущественно выучило бы `neutral` и не дало честного измерения улучшения.

Поэтому:

- не запускался full/head/LoRA training;
- не подбирались thresholds на held-out;
- не запускалась locked evaluation;
- текущий held-out остаётся legacy regression benchmark;
- P2 `macro-F1=0.512858` остаётся лучшим подтверждённым результатом.

Это не evidence того, что fine-tuning принципиально бесполезен. Это evidence того, что **zero-shot RU-JEV не подходит, а текущие данные недостаточны для честного supervised улучшения**.

## 5. Фактические проверки

- Offline suite: **35 passed, 1 skipped**.
- Real q4 suite: **36 passed**.
- `pip check`: **No broken requirements found**.
- RU-JEV CLI smoke: exit `0`, schema valid.
- Независимый reviewer пересчитал baseline metrics, emotion counts, batches и agreement: **PASS**.

См. [independent review](ru-jev-independent-review.md).

## 6. Следующее решение

Для продолжения именно supervised улучшения нужны **целевые примеры авторской оценки**, а не просто больше новостей:

1. Найти/отобрать тексты с прямыми editorial emotion signals для отсутствующих классов, особенно `sadness`, `surprise`, `disgust`.
2. Разметить author/aspect spans независимо от source emotion labels.
3. Минимум 50 positives/class для раннего pilot; ориентир ~97/class для оценки recall с ошибкой порядка ±10 п.п.
4. Только после этого сравнить frozen encoder+head, LoRA и P2 на новом dev-set, а затем один раз на новом locked test.

Альтернатива — изменить задачу на **эмоции участников/document-level emotion**, но это другой продуктовый контракт и требует отдельного решения пользователя. Переход к Nimble LoRA без решения class coverage проблему не устранит.

## 7. Основные артефакты

- [RU-JEV data protocol](ru-jev-data-protocol.md)
- [Runtime bootstrap](ru-jev-runtime-bootstrap.md)
- [Baseline report](ru-jev-baseline-report.md)
- [Train corpus](ru-jev-train-corpus.md)
- [Pass A](ru-jev-train-pass-a.md)
- [Pass B and agreement](ru-jev-train-pass-b.md)
- [Emotion-rich corpus](ru-jev-emotion-rich-corpus.md)
- [Emotion-rich Pass A](ru-jev-emotion-rich-pass-a.md)
- [Independent review](ru-jev-independent-review.md)

External root: `C:\Users\nikki\AppData\Local\absea-emotion\cache`.
