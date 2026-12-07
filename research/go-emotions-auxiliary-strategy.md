# GoEmotions RU: A/B/C auxiliary silver стратегия (task-120)

**Задача:** task-120. **Дата:** 2026-11-28. **Статус:** DONE (ресерч-рекомендация, без обучения).  
**Источники фактов:** research/ru-go-emotions-bootstrap.md, research/seven-class-blind-dev-evaluation.md, research/seven-class-local-expansion-audit.md, research/rare-emotion-datasets.md, DELIVERY-PLAN.md.

## STATUS (факты)

- Source: `SkyWater21/ru_go_emotions_ekman`, config `simplified_ekman`, revision `a139ea27...`, только train split скачан и верифицирован: 43 410 rows, поля `ru_text,text,labels,labels_ekman,id`; val/test не скачивались и не используются.
- 7 классов Ekman: anger, **disgust**, fear, joy, sadness, surprise, neutral. `disgust` — класс 1.
- Disgust: 793 rows с классом; eligible (30–320 cp, cyrillic ≥0.60) 669; **eligible single-label 411**. Single-label всего 39 555, multi-label 3 855.
- Machine-перевод GoEmotions (Google Translate / deep-translator), без человеческой верификации; 11 rows с `ru_text == text`. Domain: Reddit комментарии, не новости/отзывы. MIT (cardData), цепочка прав не аудирована.
- Labels — comment-level, не aspect/ABSA gold. Использовать их можно только как noisy auxiliary train signal после human quality eval, либо как retrieval текстов для будущей human разметки.
- P2 blind dev (80 docs, 107 accepted aspects): macro-F1 **0.535488** по 6 классам с support; **disgust support = 0** (1 predicted FP, TP=0). accuracy 0.616822, ECE 0.195.
- Локальный 80-doc pilot (7 эмоций × 10 + 20 natural): **disgust eligible_pool = 0/10** — piloto заблокирован на disgust без нового source.
- Цель R9: macro-F1 ≥0.70 по всем 7 классам на новом human gold; strict train/dev, нет val/test, single-label, без neutral collapse, без all-7 claim; future disgust human eval обязателен.

## RECOMMENDATION

| Стратегия | Суть | Плюсы | Минусы | Вердикт |
|---|---|---|---|---|
| **A Reject / direct annotation** | GoEmotions не используется; новый независимый human-train corpus, blind dev остаётся только для оценки | Нет MT/domain/label риска; границы train/dev тривиальны | Disgust редок в естественных новостях (0 в локальном pool); дорого; не даёт scale для обучения | **Fallback** при стоп-режиме |
| **B Auxiliary comment-level silver** (выбрано) | Ограниченный silver из single-label eligible строк GoEmotions train только как auxiliarный train-сигнал; 80-doc blind dev строго held-out, никогда не в silver; нет val/test; без neutral collapse; без all-7 claim | Масштаб disgust (411 eligible single-label) без ручной разметки всего корпуса; строгое разделение train/dev | MT и Reddit риски остаются на текстах; исходные метки не gold; требуется human disgust eval перед go | **Рекомендуется** (bounded) |
| **C Hybrid retrieval-only** | Тексты GoEmotions только как retrieval-пул; всё размечается человеком | Метки не доверяются | Текстовый MT/domain риск остаётся; стоимость разметкиclose к A, мало выигрыша vs B | Отклонён как промежуточный |

**Решение:** запустить **минимальный bounded auxiliary comment-level silver эксперимент (B)** против варианта «reject / direct annotation (A)»:
- Silver строится **только** из single-label eligible строк train split: все 7 классов, включая neutral, с capped квотами, чтобы избежать neutral collapse. Multi-label records исключены.
- Dev = 80-doc blind set, **held-out, никогда не в silver/train**; validation/test не используются; strict train/dev граница фиксируется до отбора.
- Silver — **auxiliary только**: не substitutes human gold, не выдаётся за P2 качество, не используется для held-out настройки.
- **Stop/go:** go только после **обязательной human eval disgust** на silver + пересчёта dev baseline macro-F1 (дисгust support в dev = 0 — не claim). Иначе — fallback на A (прямая разметка 80 docs без GoEmotions).
- last-2 memory: обучаются только последние 2 слоя backbone + head по уже проверенному seq256 memory gate; full-all не используется.
- Training не запускается в этом решении; experiment — только протокол отбора и stop/go критерии.

## TRADE_OFFS

- B даёт единственный доступный источник disgust-текстов (411 eligible single-label) без разметки, но метки MT+Reddit — шум; без human disgust eval нельзя судить о качестве.
- A чист по границам и рискам, но не решает проблему дефицита disgust и не даёт сигнала до разметки всех 80 docs.
- C не добавляет почти ничего над A при сохранении текстового риска MT; отвергнут.
- Любой single-label отсекает 3 855 multi-label rows (8.9% train), уменьшая выборку, но соблюдает requirement single-label.

## RISKS

1. Machine-перевод disgust: нюансы отвращения могут теряться — human disgust eval обязателен перед go.
2. Domain Reddit ≠ целевые новости/отзывы — тексты могут не переноситься; silver не претендует на domain representativeness.
3. disgusted support 0 в текущем dev — макро-F1 0.535488 считается по 6 классам; all-7 claim запрещён до human disgust evidence.
4. Цепочка лицензий MIT перевода от Apache-2.0 оригинала не аудирована — research-only, без коммерческих претензий.
5. Strict train/dev граница: любое попадание dev-документов в silver портит протокол — фиксировать ID до отбора.
6. 411 eligible single-label disgust — малая выборка для обучения; отсутствие результата обучения не является выводом о непригодности.

## ACCEPTANCE (stop/go)

Go к использованию silver только если выполнено ВСЁ:
- [ ] Silver отобран строго из single-label eligible train rows; dev (80 docs) и test-резерв не пересекаются с silver по `id` и normalized тексту (Jaccard < 0.85).
- [ ] Используется только train split; validation/test не скачиваются и не в протоколе.
- [ ] Single-label только; все 7 классов, включая neutral, имеют capped support; multi-label исключён. Neutral FPR и распределение predictions оцениваются на blind dev, чтобы обнаружить neutral collapse.
- [ ] Conducted **human disgust eval** на отобранных silver строках (человек подтверждает/отклоняет disgust метку); результат зафиксирован, без выдуманных метрик обучения.
- [ ] Пересчитан dev baseline P2 (macro-F1 0.535488, disgust support 0); никаких all-7 качественных claim.
- [ ] last-2 memory: только последние 2 слоя backbone + head, batch1/seq256 по observed memory gate.

Иначе — fallback A: новый независимый human-train corpus без GoEmotions; текущий blind dev не превращается в train. GoEmotions остаётся retrieval-only текстов (стратегия C отменена).

## Evidence locations

- `research/ru-go-emotions-bootstrap.md` — 43 410 rows, disgust eligible single-label 411, gate, MT/Reddit caveats, только train.
- `research/seven-class-blind-dev-evaluation.md` — P2 blind dev macro 0.535488, disgust support 0, 80 docs/107 aspects.
- `research/seven-class-local-expansion-audit.md` — disgust 0/10 в локальном 80-doc pilot, блокер.
- `research/rare-emotion-datasets.md` — primary/backup/source-label=retrieval only.
- `DELIVERY-PLAN.md` — D-R9-01…D-R9-08: 7-class gold, single annotator, P2 preannotation не baseline, strict boundaries.

Тренинг не запускался; новые данные или результаты обучения не выдуманы.
