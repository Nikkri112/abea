# Seven-Class Annotation Guide (R9 Pilot, research only)

## 1. Назначение и статусы данных
Цель: разметить доминирующую эмоцию автора/редакции к конкретному аспекту из семи canonical меток: joy, sadness, fear, anger, surprise, disgust, neutral. Эмоция участника, автора цитаты или самого события — не цель.
Статусы документа: raw → preannotated (подсказка модели, не gold) → in_worklist → verified (один человек) → adjudicated (второй разметчик при спорах) → locked (финал, только с человеческой проверкой). Никакая метка не становится locked без участия человека. Старый locked не используется для примеров, правил или порогов.

## 2. Правила авторской эмоции
- Цель: доминирующая эмоция автора/редакции к аспекту, а не факт события.
- Эмоция участника, автора цитаты или события игнорируется, если не совпадает с эмоцией автора/редакции.
- Отрицание не задаёт автоматически эмоцию ("не радует" не означает sadness/anger; оценивается фактическая авторская эмоция к аспекту).
- При отсутствии авторской оценки к аспекту — neutral.
- Чужая эмоция сама по себе не становится авторской.
- При противоречивых авторских оценках одного аспекта — needs_adjudication (флаг, не метка).

## 3. Семь canonical классов
1. joy — радость/удовлетворение по аспекту.
2. sadness — грусть/опечаленность по аспекту.
3. fear — страх/тревога за последствия аспекта.
4. anger — гнев/раздражение по аспекту.
5. surprise — удивление/неожиданность по аспекту.
6. disgust — отвращение/брезгливость автора к аспекту, действиям или последствиям; моральное осуждение без отвращения может быть anger.
7. neutral — фактическая подача без авторской оценки.
needs_adjudication — флаг, никогда не production/gold метка; восьмого production лейбла нет.

## 4. Примеры (синтетические)
1. «Какое радостное событие: парк наконец открыли», — отмечает автор. → joy (парк)
2. «Печально, что школу закрывают», — пишет автор. → sadness (школа)
3. «Решение вступит в силу завтра», — сообщили в ведомстве. → neutral (решение)
4. Автор выражает опасения за лес из-за вырубки. → fear (лес)
5. Редакция раздражена задержками ремонта школы. → anger (ремонт)
6. Автор удивлён неожиданным поворотом дела. → surprise (дело)
7. Автор называет фальсификацию отчётности «отвратительной». → disgust (фальсификация)

## 5. Attribution / quote / negation / mixed
- Attribution: оценка принадлежит чужому источнику (цитата, эксперт) — не авторская, neutral если автор не выразил свою.
- Quote: цитаты участников не перекрывают оценку автора/редакции.
- Negation: не инвертирует автоматически в эмоцию; оценивается фактическая авторская эмоция к аспекту.
- Mixed: противоположные авторские оценки одного аспекта → needs_adjudication, не production метка.

## 6. Агрегация document × aspect
Один канонический лейбл (joy/sadness/fear/anger/surprise/disgust/neutral) на пару document×aspect, даже при нескольких mentions. Доминирующая авторская эмоция всех mentions; при отсутствии ясной авторской оценки — neutral; при противоречии — needs_adjudication. Span аспекта внутри текста, указывает на конкретный объект (span validation).

## 7. Поля human worklist
Worklist содержит `document_id`, `aspect`, `span_offsets`, `snippet`. Assisted-версия может содержать `preannotation_label` только как подсказку; blind-версия не содержит model emotion hints. Поля `author_emotion_label`, `annotator_id`, `verified_at`, `second_annotator_id`, `agreed`, `human_notes` изначально пусты; `needs_adjudication=false`, `locked=false`.
Для v2 дополнительно есть `aspect_valid` и `aspect_review_note`. Пустой `aspect_valid` означает `accepted`; `rejected` и `needs_review` выводят строку из clean train и не требуют emotion. Для accepted строки нужна одна из семи canonical меток, кроме явного adjudication. Для **каждой** строки, включая rejected/review, заполняются `annotator_id` и `verified_at`.

## 8. Процесс optional preannotation → human verify → adjudication
1. Если есть, модель делает preannotation — только подсказку, никогда не gold. Blind-разметка выполняется без неё.
2. Человек проверяет аспект и эмоцию автора; ошибочный аспект помечает `rejected`/`needs_review`, а не пытается присвоить ему эмоцию ради формы.
3. При неуверенности — `needs_adjudication`; второй разметчик используется только если доступен.

## 9. Agreement и single-annotator protocol
Если второй annotator доступен, на выборке ≥10% документов или минимум 10 выполняется blind review; целевой ориентир ≥80% совпадения или κ ≥ 0.60. Если второго annotator нет, это фиксируется как `single_annotator=true` и `inter_annotator_agreement=NOT_AVAILABLE`, без выдуманных `agreed=true`. Это принятое ограничение personal research, а не основание считать пустые agreement поля совпадением.

## 10. Split / dedup / locked (после пилота)
- Dedup: точные и почти точные дубли удаляются до сплита; документы об одном событии — в одном сплите.
- Splits: ориентир 100–200 train + 50–100 dev + 50–100 locked aspect examples/class; уточняется после пилота. Документ не попадает в два сплита; стратификация по аспекту и классу.
- Locked: замораживается только после пилота и проверки; чистый LLM locked gold запрещён; все locked метки прошли human verify; старый locked не используется.

## 11. Pilot acceptance checklist
Design checks (могут быть проверены до разметки):
[ ] Семь canonical меток точно: joy, sadness, fear, anger, surprise, disgust, neutral; восьмого production лейбла нет.
[ ] needs_adjudication — флаг, не production/gold метка.
[ ] Примеры только синтетические, без чужеродных слов; старый locked не использован.
[ ] Worklist создаётся с пустыми полями меток; author_emotion_label пусто до разметки.
[ ] Preannotation размечена как подсказка, не gold.
[ ] Процесс preannotation → verify → adjudication описан.
[ ] Отрицание не задаёт автоматически эмоцию; отсутствие авторской оценки → neutral.
[ ] production/DELIVERY-PLAN не менялись.

Post-annotation checks (только после разметки пилота):
[ ] Если второй annotator есть, agreement измерен на выборке ≥10%; иначе явно записано `NOT_AVAILABLE` и `single_annotator=true`.
[ ] Dedup и group-split выполнены; документы не дублируются между сплитами.
[ ] Запрет чистого LLM locked gold соблюдён; все locked метки прошли human verify.
