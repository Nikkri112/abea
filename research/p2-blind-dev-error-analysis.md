# p2-blind-dev: error analysis (7 классов, blind dev)

Источники (только): `seven-class-dev-p2-baseline/predictions.jsonl` (80 doc), `seven-class-blind-dev-gold/gold.jsonl` (80 doc), `seven-class-blind-dev-evaluation/benchmark-report.json`. Сопоставление по `document_id` + `aspect_id` — все 80 пар и все 107 эмоциональных аспектов сопоставлены по `aspect_id`. Единица оценки эмоций — aspect (как в benchmark-report.json). Raw-текст новостей не копируется; примеры — только идентификаторы.

## 1. Confusion matrix (строки = gold, столбцы = pred,	countы)

| gold\pred | joy | sadness | fear | anger | surprise | disgust | neutral |
|-----------|-----|---------|------|-------|----------|---------|---------|
| joy       | 5   | 0       | 0    | 0     | 0        | 0       | 3       |
| sadness   | 0   | 3       | 0    | 1     | 0        | 0       | 3       |
| fear      | 1   | 0       | 3    | 1     | 0        | 0       | 2       |
| anger     | 0   | 0       | 0    | 12    | 0        | 1       | 12      |
| surprise  | 2   | 0       | 1    | 1     | 2        | 0       | 1       |
| disgust   | 0   | 0       | 0    | 0     | 0        | 0       | 0       |
| neutral   | 0   | 1       | 1    | 6     | 4        | 0       | 41      |

disgust: support = 0 — золотых примеров нет. Единственный pred=disgust — FP с золота anger (строка anger, столбец disgust = 1). recall disgust = NOT_AVAILABLE (NOT_RUN). Все остальные ячейки disgust — 0.

## 2. Per-class: support / precision / recall / F1 (benchmark-report.json, пересчитано — совпадает)

| класс   | support | predicted | tp | fp | fn | P     | R     | F1    |
|---------|---------|-----------|----|----|----|-------|-------|-------|
| joy     | 8       | 8         | 5  | 3  | 3  | 0.625 | 0.625 | 0.625 |
| sadness | 7       | 4         | 3  | 1  | 4  | 0.750 | 0.429 | 0.545 |
| fear    | 7       | 5         | 3  | 2  | 4  | 0.600 | 0.429 | 0.500 |
| anger   | 25      | 21        | 12 | 9  | 13 | 0.571 | 0.480 | 0.522 |
| surprise| 7       | 6         | 2  | 4  | 5  | 0.333 | 0.286 | 0.308 |
| disgust | 0       | 1         | 0  | 1  | 0  | 0.000 | NOT_AVAILABLE | 0.000 |
| neutral | 53      | 62        | 41 | 21 | 12 | 0.661 | 0.774 | 0.713 |

Micro accuracy = 66/107 = 0.617; macro-F1 = 0.535 (benchmark).

## 3. Нейтральные ошибки в обе стороны

gold = neutral → pred ≠ neutral (FN neutral, 12): anger 6, surprise 4, sadness 1, fear 1, joy 0, disgust 0.
gold ≠ neutral → pred = neutral (FP neutral, 21): anger 12, joy 3, sadness 3, fear 2, surprise 1, disgust 0.

Вывод: neutral чаще ложно срабатывает на anger (12 FP), чем наоборот (6 FN). Система «поглощает» выраженный гнев в neutral.

## 4. Entity vs theme

| aspect_type | support | correct | accuracy |
|-------------|---------|---------|----------|
| entity      | 104     | 64      | 0.615    |
| theme       | 3       | 2       | 0.667    |

104/107 эмоциональных аспектов — сущности. Theme-support = 3 — недостаточно для сравнительного суждения (NOT_RUN для выводов entity vs theme).

## 5. Confidence bins (пересчитано; совпадает с benchmark-report.json)

| bin        | support | accuracy | mean_confidence |
|------------|---------|----------|-----------------|
| 0.0–0.1    | 0       | NOT_AVAILABLE | NOT_AVAILABLE |
| 0.1–0.2    | 0       | NOT_AVAILABLE | NOT_AVAILABLE |
| 0.2–0.3    | 1       | 0.00     | 0.296           |
| 0.3–0.4    | 5       | 0.40     | 0.311           |
| 0.4–0.5    | 9       | 0.44     | 0.464           |
| 0.5–0.6    | 12      | 0.67     | 0.538           |
| 0.6–0.7    | 10      | 0.80     | 0.656           |
| 0.7–0.8    | 17      | 0.47     | 0.744           |
| 0.8–0.9    | 21      | 0.67     | 0.860           |
| 0.9–1.0    | 32      | 0.69     | 0.945           |

ECE = 0.195 (benchmark). Калибровка нарушена на высоких бинах: точность 0.47–0.80 при confidence 0.74–0.95. low_confidence-флаг: support = 27, accuracy = 0.519 (benchmark).

## 6. Sentiment pretrain: что адресует, а что нет (суждение, не цифра)

Потенциально адресует sentiment pretrain: ошибки на явно окрашенной лексике (anger: "злился", "приводит в ярость", confidence до 0.99), часть ошибок neutral↔polarity в тонально насыщенных текстах.

Требуют другого подхода: привязка эмоции к конкретной сущности (entity-level, 104/107 аспектов); грань fear/surprise/sadness vs anger (спутаны симметрично); немаркированный/ироничный тон; disgust (в поддержке отсутствует — нужен ин-домен датасет, all-7 claim недопустим при support=0); калибровка confidence (ECE 0.195, завышенная конфидентность на бинах 0.7–1.0).

NOT_RUN: theme-уровневое сравнение (support = 3); recall disgust; обобщения вне dev-blind.

Примеры ошибок (doc | aspect | тип | gold→pred | confidence, без raw-текста):
r9-0083340c2042e085aec086f8 | ruopinionne-a161c46b482a82de | entity | anger→neutral | 0.898
r9-50cfb26a4137d040e508649c | ruopinionne-3e2af3db069adca7 | entity | anger→neutral | 0.962
r9-6bc57fa59cfca89787b56624 | ruopinionne-2b7b9b69a7fea824 | entity | neutral→anger | 0.984
r9-1ff943514854bbd52c3960c0 | ruopinionne-9c9c872d602734d3 | entity | neutral→surprise | 0.951
r9-0f660744f407c62a49c8cf47 | ruopinionne-a02426e6a2934aab | entity | surprise→fear | 0.849
r9-51503e560470face0e2db3db | cabsar-e9720e9fbc457f60 | entity | sadness→neutral | 0.753