# Research: opinion/evaluation span и entity matching (MVP, офлайн, без второй LLM)

**Задача:** task-14. **Статус:** TECHNICAL_ADVISORY. **Зависимости:** DELIVERY-PLAN.md v0.8, research/architecture-and-model-options.md (раздел 2 — минимальный entity-span extractor), задача task-12 (config/entity_aspects.json).
**Ограничения:** офлайн после setup, без второй LLM, детерминизм, только verified source facts отделены от рекомендаций.

## 1. Primary source facts (верified)

| Факт | Источник |
|------|----------|
| RuOpinionNE-2024: кортеж мнения = (источник, объект/сущность, тональность POS/NEG, языковое выражение — подстроки исходного текста). сущности не параметры задачи, размечены визуально. | https://raw.githubusercontent.com/dialogue-evaluation/RuOpinionNE-2024/master/README.md |
| RuOpinionNE-2024 протокол оценки: совпадение по holder+target+polarity, взвешенное перекрытие spans (holder/target/exp) через token-интерсект, F1. | https://raw.githubusercontent.com/dialogue-evaluation/RuOpinionNE-2024/master/codalab/evaluation.py |
| CABSAR: aspect-специфичный сентимент (3 класса), aspect_loc `pos_start`/`pos_end` по символам исходного предложения, NER={PER, ORG}, 5 552 уникальных предложения, 6 705 aspect–sentiment pairs, Lenta.ru подмножество 2 050 предложений. | https://raw.githubusercontent.com/sag111/CABSAR/main/README.md |
| CEDR: multi-label sentence emotion (5 эмоций, без disgust), 9 668 предложений, Lenta.ru + LiveJournal + Twitter, не aspect-conditioned. | https://raw.githubusercontent.com/sag111/CEDR/main/README.md |
| spaCy ru_core_news_sm v3.7.0, лицензия MIT, компоненты NER (LOC/ORG/PER), токенизация, сентагментация, лемматизация; ENTS_F ≈ 0.95; ресурс нечисленный в репозитории проекта (скачивается отдельно). | https://huggingface.co/spacy/ru_core_news_sm/raw/main/README.md |
| Natasha: точечная сегментация/сентагментация/морфология/лемматизация/NER (PER/LOC/ORG) через slovnet, CPU, Numpy; оптимизировано для новостей; API может меняться. | https://raw.githubusercontent.com/natasha/natasha/master/README.md |
| pymorphy2: лемматизация/нормальная форма через OpenCorpora, эвристика для неизвестных слов; Python 3.7+. | https://pymorphy2.readthedocs.io/en/0.3.5/misc/api_reference.html |
| RuSentiLex: оценочный лексикон русского языка (прямая оценка, эмоция, коннотация), источник тональности по трем категориям. | https://www.labinform.ru/pub/rusentilex/index.htm |

## 2. Сравнение подходов

| Подход | Precision | Recall | Размер офлайн | Лицензия | Сложность | Оценка |
|--------|-----------|--------|---------------|----------|-----------|--------|
| sentence_context (целое предложение mention как opinion span approximation) | низкая (шум всего предложения) | высокая | ноль | n/a | trivial | дешёвый базовый флаг `verified=false` |
| Small curated emotion-cue lexicon (RuSentiLex-подобный, handful cue-слов) | средняя | средняя | KB | строго проверить (ручной) | low | MVP-плюс, ручная подборка cue для 7 эмоций |
| Morphology-aware mention matching (лемма + case-insensitive whole-phrase) | высокая для словаря | средняя (паренорматив) | KB | MIT (pymorphy2) | low | базовый для entity mentions |
| spaCy/NER auxiliary (ru_core_news_sm) | высокая для NER-типов | высокая | ~100–300 МБ модель | MIT | средняя (зависимость, скачивание setup) | не для MVP (второй компонент, размер) |

## 3. Рекомендуемый MVP-алгоритм

1. **Entity-mention matching:** точное case-insensitive whole-phrase совпадение mention-строк из `config/entity_aspects.json` по нормализованному тексту (Unicode NFKC, схлопывание пробелов); все не-overlap вхождения; span `[start, end)` по символам исходного текста + quote. Лемматизация (pymorphy2) только как опциональный fallback для пропущенных падежных форм.
2. **Theme aspects:** точный поиск тематических строк того же словаря, всегда выводятся со статусом `mentioned|not_mentioned`.
3. **Opinion span:** предложение, содержащее mention (`sentence_context`) — детерминированное приближение, флаг `opinion_span_method=sentence_context`, `verified=false`. Вторая модель не вызывается.
4. **Emotion-cue уточнение:** внутри opinion span ищутся cue-слова из малого ручного эмоционального лексикона (7 эмоций); если найден — сужает opinion span до ближайшего cue-окна ±N токенов, иначе оставляет предложение. Cue-словарь отдельный小型 JSON, версия+checksum.
5. **Сопоставление hybrid dictionary:** entity-mentions привязываются к aspect по `aspect_id` и NER-типу словаря; разные люди/организации не агрегируются по типу (D-R1-45); entity-aspect rows только для найденных mentions, 12 тем всегда.

## 4. Форматы словарей

`config/entity_aspects.json` (task-12): `{version, source, license, checksum, records: [{aspect_id, label, type: entity|theme, mentions: string[], ner_type?}]}`.
`config/opinion_cues.json` (новый, MVP): `{version, cues: [{emotion, lemmas: string[], weight}]}`.

## 5. Exact implementation contract

- Вход: `document_id`, `text`, язык `ru` (не-ru → `unsupported_language`, fail-fast).
- Нормализация: Unicode NFKC, trim, схлопывание переносов/пробелов; offsets считаются по исходному `text`.
- Мention matching: case-insensitive, whole-phrase, все не-overlap вхождения, `aspect_span=[start,end)`, `aspect_quote` из исходного текста.
- Opinion span: sentence boundary через razdel-подобную сентагментацию (stdlib/регексп MVP), содержащая mention; `opinion_span=[s_start,s_end)`, `opinion_quote`, `opinion_span_method="sentence_context"`, `verified=false`.
- Cue-сужение: опционально, детерминировано, не меняет `aspect_span`.
- Выход совпадает со схемой `architecture-and-model-options.md` §3: `mentions[].{mention_id, aspect_span, aspect_quote, opinion_span, opinion_quote, emotion, confidence, source}`.
- Никакой генерации, второй LLM, сетевых вызовов; детерминист при фиксированном словаре.

## 6. Failure cases

- Паренормативные/склоняемые упоминания вне точного лемматизированного fallback → пропуск (FN).
- Несколько сущностей в одном предложении → одно предложение как opinion span для всех (шум).
- Отрицание и перенос оценки («не стоит своих денег») → cue-лексикон не ловит инверсию, эмоция от модели, span остаётся приближённым.
- Оценка вне предложения mention (долгая дистанция) → sentence_context не покрывает (FN на опорном выражении).
- ambivalent тональность в одном предложении → одна доминирующая эмоция по правилу большинства, конфликт не разрешается на уровне span.

## 7. Risks

- Cue-лексикон ручной: покрытие и калибровка не проверены автоматически; требуется golden set.
- spaCy/NER отложен: добавляет зависимость и размер, не нужен для MVP.
- Confidence модели ≠ correctness (R-12); `low_confidence` при < 0.60 не гарантирует качество span.
- Лицензия RuSentiLex при ручном копировании cue требует проверки (разрешение на целевое использование).

## 8. Acceptance test (30–50 размеченных примеров)

- Набор: 30–50 русских новостных предложений/заголовков с разметкой: `aspect_id`, `aspect_span`, `opinion_span`, `emotion` (две независимые разметки + арбитраж, как D-R1-23).
- Метрики: mention-level exact span match (aspect + opinion), эмоция совпадает с доминирующей, `low_confidence` флаг при confidence < 0.60.
- Pass criterion: aspect-span F1 ≥ 0.80, opinion-span F1 ≥ 0.65 (приближение, флаг `verified=false` документировано), 100% выводов валидны по схеме, детерминизм при 3 прогонах (одинаковый hash), офлайн (сетевых вызовов нет).
- Negative примеры: не-RU текст → `unsupported_language`; текст без mentions → все темы `not_mentioned`, entity aspects отсутствуют.
- Результат фиксируется: команды, версии словарей/чексумм, наблюдаемые метрики.
