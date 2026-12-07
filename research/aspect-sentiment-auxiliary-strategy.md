# Aspect-sentiment auxiliary стратегия после GoEmotions FAIL (task-132)

**Задача:** task-132. **Дата:** 2026-11-28. **Статус:** research-рекомендация; обучение не запускалось, training-артефактов нет.  
**Источники фактов:** research/dataset-bootstrap.md (SHA-256 верифицированный кэш), research/go-emotions-auxiliary-strategy.md, research/go-auxiliary-data.md, research/seven-class-train-expansion-v3.md (+review), research/seven-class-blind-dev-evaluation.md, DELIVERY-PLAN.md (D-R9-01…D-R9-10, D-R1-28, D-Q1..Q2), config/entity_aspects.json.

## STATUS (факты)

### GoEmotions FAIL (контекст task-119)
- train-expansion-v3: 80-doc unannotated pool из pinned single-label RU GoEmotions train (SkyWater21/ru_go_emotions_ekman, rev a139ea27…, 43 410 rows, только train); **7/80 документов с mentioned aspects** → domain mismatch (Reddit комментарии ≠ русские новости/ABSA); extractor не менялся, artificial aspects не добавлялись, разметка и обучение не запускались. GoEmotions не ABSA gold (DELIVERY-PLAN D-R9-10).
- Готовый balanced auxiliary dataset (task-122): 2 800 rows, 400/класс (в т.ч. disgust 400/411 eligible single-label); review пользователем заменён на LLM-judged протокол (Q4+RU-JEV+Q8, 60 valid responses); deterministic decision **FAIL**: overall label 14/24 < 0.75, translation 24/24 PASS, disgust 6/12 = 0.50 PASS, needs_review=0; метки noisy comment-level, не ABSA gold; **GoEmotions training NOT ALLOWED**. Баланс искусственный, disgust почти весь eligible source израсходован.

### CABSAR / RuOpinionNE: реальные схемы, сплиты, aspect-метки (проверено firsthand в кэше)
| Датасет | Source / лицензия / рев. | Сплиты | Aspect схема | Метки |
|---|---|---|---|---|
| CABSAR (sag111/CABSAR) | cloud.mail.ru archive v0.0.1 / Apache-2.0 / 8623f9a9… | train 5 364, test 1 341; Lenta 2 603 aspect–sentiment pairs | `context.text`, `aspect.text`, `aspect_loc[pos_start/pos_end]` char offsets, `ner` PER/ORG, `source` lenta | sentiment 3 класса: neutral(0)=1 653, positive(1)=478, negative(2)=472 |
| RuOpinionNE-2024 (dialogue-evaluation/RuOpinionNE-2024) | GitHub raw JSONL / MIT / d0c70f15… | train 2 556 / 2 904 tuples; validation_labeled 1 316 / 1 612; validation+test unlabeled | opinion tuple `(Source, Target, Polar_expression, Polarity)`, `Target[0]` strings | polarity POS/NEG (не эмоции, не 7 классов) |

- Измеренное итого RuOpinionNE: 4 675 rows / 4 516 labeled tuples (в DELIVERY-PLAN предварительно 4 676/5 688 — измеренное авторитетно).
- CABSAR distinct `context.text` 1 996 vs README 2 050 предложений — расхождение сохранено как evidence.
- config/entity_aspects.json v2026-11-24: 4 090 records / 4 115 surfaces (RuOpinionNE 2 190 `entity` без ner_type; CABSAR 1 900, PER=1 312 / ORG=588); поля только `aspect_id/label/type/mentions/ner_type`, текстов и span-меток нет.

### Overlap риски
- D-R1-28: RuSentNE исключён из-за corpus overlap с RuOpinionNE.
- CABSAR/RuOpinionNE/CEDR — все Lenta.ru новости: общий издатель, потенциальный текстовый перекрёст overlap между независимыми бенчмарками; opt-in dedup покрывает только two-row CABSAR/RuOpinionNE с одинаковой нормализованной mention surface (preference CABSAR).
- CEDR: 5 эмоций + No emotion, **disgust отсутствует**, sentence-level, не aspect-conditioned — вспомогательный только.
- GoEmotions (Reddit, machine-перевод, без human верификации) — другой домен; 7/80 yield подтверждает низкий перенос.

### Dev граница (blind dev-v2, 80 doc: CEDR 44 / CABSAR 5 / RuOpinionNE 31)
- accepted 107 aspects; macro-F1 0.535488 по 6 классам с support; accuracy 0.616822; ECE 0.195; **disgust support = 0** (1 FP, TP=0). joy=8, sadness=7, fear=7, surprise=7, anger=25, neutral=53.
- agreement NOT_AVAILABLE; descriptive dev, не locked/test-reserve, не для подбора порогов.

## RECOMMENDATION

Bounded pretrain→last-2 emotion эксперимент (протокол только, обучение не запускать):
1. Auxiliary pretrain только aspect-encoder: CABSAR 3-class sentiment + RuOpinionNE POS/NEG polarity как auxiliary сигнал. **Без sentiment→emotion mapping:** полярность никогда не становится эмоцией целевой задачи.
2. Emotion fine-tune: только последние 2 слоя backbone + head (last-2 memory gate, batch1/seq256), full-all не используется.
3. Dedup: opt-in entity dedup CABSAR↔RuOpinionNE (ровно две строки, одна нормализованная surface, preference CABSAR); только новый explicit output; существующие pools не перестраиваются.
4. Сравнение: ровно **одно** blind dev сравнение (aux vs no-aux) на frozen 80-doc dev; корректировок по результату не делать (D-Q1/D-Q2).
5. Ограничения claim: disgust support = 0 → **нет all-7 claim**; макро-F1 только по 6 классам с support, neutral FPR отдельно.

## TRADE_OFFS
- CABSAR/RuOpinionNE ближе к целевому домену (новости Lenta), чем GoEmotions Reddit, но auxiliary sentiment≠emotion gold; перенос на 7-эмоционную цель не доказан, особенно disgust.
- Pretrain→last-2 дешёв и безопасен для железа, но слабее сигнал vs full fine-tune; disgust не имеет dev-противоречия.
- Одно blind dev сравнение честно, но без статистической силы; любая итерация требует нового independent dev (D-Q2).
- Dedup убирает только точные cross-source дубли entity; семические парафрази и theme overlap остаются.

## RISKS
1. Полярность CABSAR/RuOpinionNE не проверялась как эмоция — только auxiliary pretrain signal, не цель.
2. disgust support = 0 в dev → выводы по disgust ненадёжны; GoEmotions training NOT ALLOWED (LLM jury FAIL), человеческий disgust review больше не требуется пользователем.
3. Lenta shared publisher: перекрёст overlap между публичными бенчмарками может завысить независимую оценку — проверять zero-overlap по ID/тексту перед релизом.
4. GoEmotions 2 800-row silver без human review не основание для обучения или claim.
5. Цепочка прав GoEmotions (MIT перевод от Apache-2.0 оригинала) не аудирована — research-only.

## ACCEPTANCE (stop/go)
Go к pretrain→last-2 эксперименту только если ВСЁ:
- [ ] CABSAR/RuOpinionNE схемы/сплиты/метки свежены к dataset-bootstrap.md (SHA-256 кэша); sentiment polarity не отображается в эмоции.
- [ ] Dedup opt-in, только two-row CABSAR/RuOpinionNE same surface, preference CABSAR; существующие pools не перестроены.
- [ ] Ровно одно blind dev сравнение aux vs no-aux; dev не попадает в auxiliary train; ID фиксированы до отбора.
- [ ] disgust support = 0 → макро-F1 по 6 классам, all-7 claim запрещён, neutral FPR отчитан.
- [ ] last-2 только: 2 слоя backbone + head, batch1/seq256; full-all не используется.
- [ ] GoEmotions training NOT ALLOWED: LLM jury decisione FAIL зафиксирован (overall label 14/24 < 0.75); обучение на GoEmotions silver запрещено без нового independent протокола.
- [ ] Sentiment alternative (CABSAR/RuOpinionNE auxiliary pretrain) может продолжаться без GoEmotions review, но только как auxiliary signal, без sentiment→emotion mapping и без all-7 claims при dev disgust=0.
Иначе — без обучения, фиксируем протокол и ждём review.

## Evidence locations
- research/dataset-bootstrap.md — CABSAR/RuOpinionNE counts, splits, licenses, SHA-256, lexicon 4 090 records.
- research/seven-class-train-expansion-v3.md — GoEmotions FAIL: 7/80 yield, 80-doc pool, hashes.
- research/seven-class-blind-dev-evaluation.md — dev macro-F1 0.535488, disgust support 0, 107 aspects.
- research/go-auxiliary-data.md — 2 800-row silver, 400/class; review заменён на LLM-judged протокол пользователем, training not run.
- DELIVERY-PLAN.md D-R9-01…D-R9-10, D-R1-28, D-Q1..Q2 — границы claim и протокола.
