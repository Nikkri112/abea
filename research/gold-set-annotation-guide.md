# Gold-set annotation guide: candidates и два LLM-прохода

**Scope:** task-18, D-R1-40/D-R1-45. **Текущий статус:** созданы только 50 неразмеченных candidates; gold labels и результаты LLM-разметки в этом task не создавались.

## 1. Фактические пути и состав

- Candidates (UTF-8 JSONL, только внешний user cache): `C:\Users\nikki\AppData\Local\absea-emotion\cache\gold\candidates.jsonl`.
- Этот guide (workspace): `C:\Users\nikki\Downloads\absea\research\gold-set-annotation-guide.md`.
- Фактический объём: **50 JSONL rows, 50 unique `document_id`, 50 unique normalized texts**.
- Размер candidates: **81 748 bytes**; SHA-256: `5d1e8ad23f206a383f719141e75e18e7569df93046fbc8ca3f37a3102174d30b`.
- `aspect_hints` есть у 35 rows, всего 41 hint. Это непроверенные source metadata, не gold aspects. Topic hints не выдумывались.
- Будущие `pass-a.jsonl`, `pass-b.jsonl`, adjudicated gold и отчёты agreement сохранять только в `C:\Users\nikki\AppData\Local\absea-emotion\cache\gold\`. В этом task эти файлы не созданы.

Каждая candidate row содержит `document_id`, `text`, `source`, `license` (`spdx_id`, pinned `url`, `cache_path`), `attribution`, `aspect_hints`, `provenance` и `selection`. `provenance` фиксирует dataset, subset, split, repository, revision, source URL, cache path/SHA-256 и исходные line/`sent_id`. Реальные тексты и производные annotations в workspace/repo не копировать.

## 2. Детерминированный отбор

Seed: **`absea-gold-candidates-v1`**. Использовались только уже скачанные файлы:

| Stratum | Quota | Cached input | SHA-256 |
|---|---:|---|---|
| CABSAR / train | 20 | `cabsar/lenta-train.jsonl` | `f5f94dc45fff024bfa0feba900c9f5361d294f8457cf09e8700d2c179704525b` |
| CABSAR / test | 5 | `cabsar/lenta-test.jsonl` | `937e0e14d0d650738adeabc14439a0164d2e05a6656d8ea02f070719187dc315` |
| RuOpinionNE-2024 / train | 15 | `ruopinionne-2024/train.jsonl` | `dc20424059ded7ce62eed8185ef0e6d4916444643c32e66a8343445e2f865fdd` |
| RuOpinionNE-2024 / validation | 5 | `ruopinionne-2024/validation.jsonl` | `02cc5acd4e35d1ad935a8480ce99339950fab2c868a184d382887615ee112b7e` |
| RuOpinionNE-2024 / test | 5 | `ruopinionne-2024/test.jsonl` | `d0a79eb3e4e785362e011da0f0168bdc617208e2769a1e2baf9b63ae5b5491ce` |

`validation_labeled.jsonl` не использовался, чтобы не дублировать validation и не читать дополнительные labels.

1. Допускаются однострочные тексты длиной 30–220 Unicode code points и 5–35 whitespace-delimited words. Доля кириллических букв среди всех букв должна быть не менее 0.60.
2. Внешние whitespace удаляются; остальное содержимое `text` сохраняется. Ключ дедупликации: Unicode NFKC → схлопывание whitespace → `casefold`.
3. Дубликаты внутри stratum объединяются с сохранением всех source locations и уникальных aspect hints. Затем выполняется глобальная exact-text дедупликация в порядке strata из таблицы.
4. Внутри stratum кандидаты ранжируются по `SHA256(seed + NUL + stratum + NUL + normalized_text)`; tie — по normalized text. Берётся ровная квота.
5. `document_id` образован из dataset/split и первых 20 hex символов SHA-256 от `stratum + NUL + text`.
6. Финальный JSONL-порядок: `SHA256(seed + NUL + "order" + NUL + document_id)`, tie — `document_id`. Номер записан в `selection.order`; оба ключа и `selection.text_sha256` сохранены.
7. Python PRNG, wall clock, source sentiment/polarity/emotion labels и ручной подбор текстов в отборе не использовались.

Для CABSAR hints — только source aspect surface и NER type; для RuOpinionNE — только Target text fragments. CABSAR `label`, RuOpinionNE `Polarity`, `Source`, `Polar_expression`, offsets opinion tuples и любые CEDR emotion labels в candidates не копировались. Перед annotation prompts все `aspect_hints` скрываются.

## 3. Единица разметки и aspect rules

Вход annotator: только `document_id`, точный `text`, этот guide и pinned dictionaries. Нельзя показывать source labels, hints, вывод другого прохода или adjudication history.

Каждый проход возвращает `document_id` и `aspects[]`. Aspect row: `aspect_id`, `label`, `aspect_type`, `status`, `mentions[]`, `emotion`, `confidence`, `low_confidence`, `dominant_emotion`, `dominant_confidence`. Mention: `mention_id`, `aspect_span`, `aspect_quote`, `opinion_span`, `opinion_quote`, `emotion`, `confidence`, `low_confidence`.

### Entity aspects (D-R1-45)

- Словарь: `config/entity_aspects.json`, version `2026-11-24`. Создаются rows только для dictionary entity instances с найденными explicit mentions; отдельной строки для каждого возможного NER type или для всех неупомянутых entities нет.
- `aspect_id`, canonical `label` и допустимые surfaces берутся из словаря. Один row — один конкретный человек/организация/entity instance. Разных людей или организации нельзя объединять по `PER`, `ORG` или generic `entity`.
- Все явные вхождения surfaces того же instance — отдельные mentions в порядке текста. Pronouns, описательные coreferences и unlisted entities не добавляются в primary fixed-dictionary gold.
- Detection: Unicode NFKC/casefold/whitespace-normalized whole-phrase matching, но offsets всегда относятся к исходному `text`. Для перекрывающих surfaces одного aspect выбирается самый длинный полный mention; дублировать одно вхождение нельзя. Одинаковый surface для разных реальных instances — конфликт для пользователя, а не повод их слить.

### Theme aspects

Всегда ровно 12 rows: `theme.economy`, `theme.politics`, `theme.government`, `theme.security`, `theme.health`, `theme.education`, `theme.science_it`, `theme.ecology`, `theme.society`, `theme.culture_media`, `theme.sport`, `theme.law`; словарь `config/aspects.json`, version `1.0`.

- `mentioned` ставится только при whole-phrase match хотя бы одного dictionary surface по тем же правилам normalization. Общей тематической догадки без lexical mention недостаточно.
- Для `not_mentioned`: `mentions=[]`, `emotion=dominant_emotion=null`, `confidence=dominant_confidence=null`, `low_confidence=false`.
- Hints не заменяют dictionary matching и не повышают приоритет кандидата при разметке.

## 4. Exact span rules

1. Offsets — zero-based, end-exclusive `[start, end)` в Unicode code points точной candidate строки (эквивалент Python `text[start:end]`). Не использовать UTF-8 byte offsets, нормализованную строку или trim после подсчёта.
2. Обязательны `0 <= aspect_start < aspect_end <= len(text)`, `aspect_quote == text[aspect_start:aspect_end]`; аналогично для opinion span/quote. Пустые spans запрещены.
3. `opinion_span` должен содержать весь соответствующий `aspect_span`: `opinion_start <= aspect_start < aspect_end <= opinion_end`.
4. Aspect span — минимальная полная explicit surface конкретного entity или целый dictionary surface темы. Не включать соседнюю пунктуацию, глагол или оценку, если они не входят в surface.
5. Opinion span — кратчайший непрерывный фрагмент, содержащий aspect и все слова, необходимые для авторской эмоции: оценочный предикат/эпитет, отрицание, модальность и при необходимости говорящего для attribution. Нельзя выкидывать отрицание или объединять unrelated clauses.
6. Если decisive evidence разнесён, выбирается кратчайший непрерывный span, охватывающий aspect и decisive evidence. Для factual/neutral mention без выделенного оценочного фрагмента opinion span — всё candidate sentence `[0, len(text)]`.
7. На один mention — один dominant emotion и один opinion span. Разные occurrences не объединяются. Не усреднять offsets двух проходов; итоговый span выбирает или исправляет пользователь и обязан пройти quote-check.

## 5. Exact emotion и attribution rules

Разрешены только `joy`, `sadness`, `fear`, `anger`, `surprise`, `disgust`, `neutral`; ровно одна эмоция на mention, multi-label нет.

| Label | Размечать только авторскую/редакционную оценку, выраженную текстом |
|---|---|
| `joy` | Радость, удовлетворение, одобрение или явно позитивное воодушевление автора. |
| `sadness` | Печаль, скорбь или сожаление автора. |
| `fear` | Страх, тревога или опасение автора перед событием/угрозой. |
| `anger` | Гнев, раздражение, возмущение или осуждение автором. |
| `surprise` | Явно выраженное удивление автора неожиданностью события. |
| `disgust` | Отвращение, брезгливость или выраженное неприятие автором. |
| `neutral` | Factual/neutral presentation либо авторская эмоция не выражена. Не является eighth label `unknown`. |

- Sentiment не маппится механически: positive ≠ автоматически joy, negative ≠ автоматически anger/sadness, source neutral ≠ автоматически emotion neutral. Негативное событие само по себе не доказывает эмоцию автора.
- Классифицируется отношение автора/редакции к событию, **связанному с этим aspect**, а не общее настроение текста и не чувства участников.
- Прямая/косвенная речь и слова об эмоциях участника принадлежат участнику. Они не становятся авторской эмоцией без самостоятельного editorial cue. Attribution phrase внутри opinion span сохраняет это различие.
- Оценочный заголовок, editorial epithet или комментарий вне цитаты считаются авторскими. Журналистский стереотип без оценочного отношения сам по себе недостаточен.
- При конкурирующих явных cues выбирается наиболее сильная и непосредственно связанная с aspect авторская эмоция. Если выбор остаётся неоднозначным, ставится review flag; нельзя разрешать спор случайно или taxonomy order. Итог решает пользователь.
- `confidence ∈ [0,1]` — уверенность annotator в выбранной разметке, не вероятность correctness и не source label. `<0.60` даёт `low_confidence=true` и обязательный review; label сохраняется.
- Aspect-level aggregate после adjudication mentions: majority count; при tie — большая сумма mention confidence среди равных; затем taxonomy `joy → sadness → fear → anger → surprise → disgust → neutral`; затем порядок первого mention в тексте. `dominant_confidence` — среднее confidence mentions победившей эмоции; alias `emotion/confidence` совпадает с dominant fields.

## 6. Два независимых LLM-прохода

1. Зафиксировать local model tag и digest, guide/dictionary hashes, prompt version, seed, decoding options (`temperature=0`, если поддерживается) и runtime version в run metadata. Network/external API запрещены.
2. **Pass A** и **Pass B** выполняют одинаковую полную задачу: aspects → spans → emotion/confidence. Используются отдельные свежие contexts; Pass B не получает output/log/rationale Pass A. Для B детерминированно обращается порядок documents, но prompt и правила не меняются.
3. В prompt входят только `document_id`, `text` и разрешённые dictionary records. Hints, source annotations, gold labels, few-shot examples из этих 50 candidates и другой проход исключены.
4. Output — только structured JSON/JSONL без prose. Сохранять его во внешний cache вместе с run metadata; raw text не писать в обычные logs.
5. До сравнения независимо валидировать enums, 12 theme rows, entity coverage, unique mention IDs, offsets/quotes, containment, confidence и aggregate/tie-break. Malformed pass не «чинить» вторым проходом: пометить ошибку и повторить тот же pass с теми же settings.
6. Не делать silent auto-merge и не вызывать третий LLM как арбитра. Два прохода — предварительные annotations, ещё не gold.

## 7. Пользовательский adjudication protocol

1. Пользователь просматривает каждый document. Сначала устраняются schema/provenance errors, затем сравниваются entity identity/coverage, aspect spans, opinion spans, emotions/confidence и aggregate.
2. Полностью совпавшие валидные annotations можно принять после review. Для различий пользователь выбирает один валидный вариант либо вручную исправляет его по guide; исходные тексты и оба варианта остаются во внешнем cache.
3. Нельзя большинством двух votes, случайным выбором, source labels или усреднением offsets создавать ответ. Нельзя молча удалять трудный mention/document.
4. Для каждого изменения записать reason code: `entity_identity`, `missing_mention`, `extra_mention`, `aspect_span`, `opinion_span`, `attribution`, `emotion`, `confidence`, `schema`, `other` и краткое текстовое пояснение без перепечатывания новости в workspace.
5. Все `<0.60`, attribution conflicts и unresolved ties требуют явного решения. Если решение невозможно, row остаётся `needs_user_decision` и не называется finished gold; фактические accepted/pending counts публикуются отдельно.
6. Финальный набор помечать честно: **`LLM-annotated / user-adjudicated`**, не «fully human gold». Сохранить guide hash, оба pass hashes, adjudicator/date и финальный SHA-256 во внешнем manifest.

## 8. Agreement metrics до adjudication

Считать на сырых валидных Pass A/B, не на уже исправленных результатах:

- **Entity/theme detection:** отдельно micro precision/recall/F1; для 12 тем дополнительно document×aspect status agreement. Не смешивать entity и theme denominators.
- **Aspect spans:** mention key = `(document_id, aspect_id, aspect_start, aspect_end)`; сообщить exact micro precision/recall/F1 в обе стороны (A→B и B→A) и число unmatched mentions.
- **Opinion spans:** среди one-to-one совпавших aspect mention keys сообщить exact match rate и character/token micro-F1 как secondary metric; unmatched aspect mentions остаются в extraction F1, а не исчезают из отчёта.
- **Mention emotion:** на aligned identical aspect-span keys сообщить `n`, raw agreement и двухклассового-by-two-annotator Cohen's kappa по 7 emotion classes: `κ=(p_o-p_e)/(1-p_e)`. Также сообщить macro-F1 в обе стороны, не называя одну LLM-разметку истиной.
- **Aspect dominant emotion:** отдельно raw agreement и kappa на document×aspect pairs, где оба прохода имеют `mentioned`; дополнительно сообщить status-disagreement count, чтобы отбор совпавших pairs не завышал результат.
- **Confidence/calibration:** не включать model confidence в agreement label. После adjudication отдельно считать macro-F1 по 7 эмоциям и ECE модели против gold; 50 documents дают только предварительные оценки.

Всегда публиковать denominators и counts по strata. Порог приемлемого inter-annotator agreement заранее не выдумывать: D-R1 его не фиксирует; конфликты всё равно проходят adjudication.

## 9. Leakage и integrity checklist

- [ ] Candidates, pass outputs, adjudicated labels и raw-text logs находятся только во внешнем user cache; workspace содержит guide, hashes и counts, но не реальные новости/labels.
- [ ] Ни source sentiment/polarity/emotion, ни opinion source/expression не попали в candidates, prompts, features или gold. Hints удалены из annotation input и не считаются gold.
- [ ] Нет ключей/побочных файлов с CABSAR `label`, RuOpinionNE `Polarity` или CEDR emotions; нет ручного преобразования sentiment → emotion.
- [ ] Exact duplicate IDs/texts отсутствуют. Перед финальным gold дополнительно провести near-duplicate review по normalized character 5-gram Jaccard; пары с `>=0.85` проверить вручную, не удалять автоматически.
- [ ] Проверить пересечения всех 50 normalized texts с train/validation/test используемых public benchmarks. Пересекающиеся rows исключить из независимого public benchmark score либо явно отметить overlap; не объединять перекрывающиеся метрики как независимые.
- [ ] Не выполнять training, prompt/few-shot selection, threshold tuning или model selection на adjudicated gold. Он остаётся held-out evaluation set.
- [ ] Не утверждать отсутствие pretraining contamination: публичные корпуса могли быть в обучающих данных модели. Сохранять provenance как ограничение интерпретации.
- [ ] Все spans восстанавливают exact quotes из candidate text; 12 themes присутствуют, entity rows относятся только к найденным instances, разные entities не агрегированы.
- [ ] Проверены unique `document_id`, deterministic rerun/byte hash, pinned input hashes, license/attribution fields и отсутствие production/config/test changes.
- [ ] При любом redistribution сохранить соответствующие license/attribution notices. Cache/license provenance не трактовать как новое разрешение на публикацию исходных новостей.

## 10. Acceptance для следующего annotation task

Этот task принимается как candidate-preparation deliverable при `count=50`, deterministic seed/order, unique IDs, полном provenance и соблюдении cache-only ограничения. Gold labels пока отсутствуют намеренно. Следующий этап считается завершённым только после двух независимых проходов, agreement report, пользовательского adjudication и внешнего финального manifest.
