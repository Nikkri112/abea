# Исследование первичных источников: независимый RU-корпус с disgust / 7 эмоциями

**Задача:** task-117. **Статус:** DONE (ресерч, без скачивания данных).  
**Метод:** только read-only чтение первичных источников — официальные README/LICENSE репозиториев, HF dataset cards, HF API. Загрузки данных не выполнялись.  
**Язык:** русский.

---

## STATUS

Требуется независимый русский корпус эмоций, содержащий **disgust (отвращение)** среди **7 эмоций**, пригодный в качестве источника текстов для будущей **human ABSA-разметки**. Источники меток — только retrieval (получение текстов); будущая человеческая ABSA-разметка обязательна, исходные метки не используются как ground truth.

Из проверенных кандидатов подходят под "disgust + 7 эмоций" два варианта на базе перевода GoEmotions:

| Кандидат | Формат эмоций | disgust | Лицензия | Источник текстов | Domain | Статус |
|---|---|---|---|---|---|---|
| **SkyWater21/ru_go_emotions_ekman** | 7 классов Ekman: anger, disgust, fear, joy, sadness, surprise, neutral | Да (класс 1) | MIT (cardData) | Перевод GoEmotions (simplified) | Reddit комментарии (соцсеть) | **Primary** |
| **seara/ru_go_emotions** | 27 эмоций + neutral (28 всего), включая disgust (#11) | Да (#11 disgust) | MIT | Перевод GoEmotions (raw + simplified) | Reddit комментарии | **Backup (расклады на 7 Ekman вручную)** |

Дополнительные альтернативы (диалоговый/разные таксономии) — см. раздел SOURCES. Ни один проверенный источник не имеет русской aspect-уровневой или ABSA-разметки; вся эмоциональная разметка — на уровне комментария/фразы,machine-translated, без привязки к аспектам.

---

## RECOMMENDATION

**Primary:** `SkyWater21/ru_go_emotions_ekman` (Hugging Face).  
**Backup:** `seara/ru_go_emotions` (Hugging Face / GitHub `searayeah/ru-goemotions`), с ручным свертыванием 28 меток в 7 классов Ekman.

Обоснование primary:
- Точно 7 классов включая `disgust` — соответствует требованию "disgust/7 emotions" без дополнительной агрегации меток.
- Официальная HF карточка + API с pin'нутыми parquet-файлами и predetermined splits train/validation/test (43 410 / 5 426 / 5 427).
- Лицензия MIT в cardData — permisive для коммерческого и исследовательского использования (цепочку лицензий см. раздел LIMITATIONS).
- Тексты уже на русском (`ru_text`), параллельно с английскими (`text`), что облегчает сквозную проверку переводов при человеческой разметке.

Обоснование backup:
- Полная таксономия GoEmotions (27 + neutral), disgust присутствует как отдельная метка; можно отфильтровать/склеить в 7 классов Ekman по таблице сеара/SkyWater21.
- Eсть и raw (все аннотации по сабреддитам/рейтерам), и simplified (консенсус ≥ 2 рейтеров).

Оба варианта требуют **обязательной повторной human ABSA-разметки** перед использованием в обучении: исходные метки эмоций — только источник текстов (source labels = retrieval), не ground truth для аспектов. Domain Reddit может не совпадать с целевым (новости/отзывы) — см. LIMITATIONS.

---

## SOURCES (проверено по первичным источникам)

### 1. SkyWater21/ru_go_emotions_ekman (primary candidate)

| Факт | Значение | Подтверждение |
|---|---|---|
| HF dataset | `SkyWater21/ru_go_emotions_ekman` | https://huggingface.co/api/datasets/SkyWater21/ru_go_emotions_ekman |
| Лицензия | MIT (cardData) | HF API, тег `license:mit` |
| Формат | parquet, конфиг `simplified_ekman` | HF API siblings: `simplified_ekman/train-*.parquet`, `validation-*.parquet`, `test-*.parquet` |
| Download URL | `https://huggingface.co/datasets/SkyWater21/ru_go_emotions_ekman/resolve/main/simplified_ekman/train-00000-of-00001.parquet` (и val/test) | HF API `siblings` + `rfilename` |
| Splits | train 43 410 / validation 5 426 / test 5 427 | HF API `dataset_info.splits` |
| Эмоции (7) | 0: anger, 1: **disgust**, 2: fear, 3: joy, 4: sadness, 5: surprise, 6: neutral | HF API `labels_ekman` class_label names |
| Поля | `ru_text`, `text`, `labels`, `labels_ekman`, `id` | HF API `dataset_info.features` |
| Происхождение | Machine-перевод GoEmotions (simplified) на русский через deep-translator / Google Translate API | HF API `description` (авторский текст карточки) |
| Базовая модель в карте модели | `seara/ru_go_emotions` | HF модель `SkyWater21/rubert-base-cased-ru-go-emotions-ekman` ссылается на `seara/ru_go_emotions` |
| Gated/private | Нет (gated: false, private: false) | HF API |

### 2. seara/ru_go_emotions (backup candidate)

| Факт | Значение | Подтверждение |
|---|---|---|
| HF dataset | `seara/ru_go_emotions` | https://huggingface.co/api/datasets/seara/ru_go_emotions |
| GitHub репозиторий | `searayeah/ru-goemotions` | https://github.com/searayeah/ru-goemotions |
| Лицензия перевода | MIT (raw LICENSE, copyright 2023 SL) | https://raw.githubusercontent.com/searayeah/ru-goemotions/main/LICENSE |
| Лицензия в HF card | mit | HF API `cardData.license` |
| Formats | parquet (HF), csv (GitHub `dataset/`) | HF API siblings; GitHub README инструкция `load_dataset("csv", ...)` |
| Download URL (HF) | `simplified/train-00000-of-00001-46692d7e0c0147a4.parquet`, `simplified/validation-...-9e6cdf9c1f2a20a4.parquet`, `simplified/test-...-0acb4be83ca6567e.parquet`; `raw/train-00000-of-00001-86de8ef1d0ae28df.parquet` | HF API `siblings` |
| Download URL (GitHub) | `dataset/ru-go-emotions-simplified-train.csv` и val/test | GitHub README |
| Splits (simplified) | train 43 410 / validation 5 426 / test 5 427 | HF API `dataset_info.splits` |
| Split (raw) | train 211 225 (одна аннотация на рейтинг) | HF API `dataset_info.splits` raw |
| Эмоции | 27 + neutral = 28, среди них `disgust` (id 11) | HF API `labels` class_label names + GitHub README id-to-label |
| Поля | `ru_text`, `text`, `id`, `author`, `subreddit`, `link_id`, `parent_id`, `created_utc`, `rater_id`, `example_very_unclear`, 28 бинарных emotion-колонок | HF API raw features |
| Перевод | Machine, deep-translator с Google engine; скрипт `ru-go-emotions-creation.ipynb` | GitHub README |
| Gated/private | Нет | HF API |

### 3. Оригинал GoEmotions (источник перевода, для контекста лицензии/домена)

| Факт | Значение | Подтверждение |
|---|---|---|
| Репозиторий | `google-research/google-research/tree/master/goemotions` | https://raw.githubusercontent.com/google-research/google-research/master/goemotions/README.md |
| HF dataset | `google-research-datasets/go_emotions` (Apache-2.0) | https://huggingface.co/api/datasets/google-research-datasets/go_emotions |
| Статьи | arxiv:2005.00547 (ACL 2020) | GoEmotions README citation |
| Аннотаторы | 3 English-speaking crowdworker в Индии (не носители русского) | GoEmotions README (раздел "Who are the annotators?") |
| Domain | Reddit комментарии, маскированные токены | GoEmotions README |
| Лицензия оригинала | Apache-2.0 | HF API + GitHub LICENSE |

### 4. Проверенные альтернативы (не под primary/backup, зафиксированы как исследованные)

| Кандидат | Эмоции | disgust | Лицензия | Domain | Причина непригодности / примечание |
|---|---|---|---|---|---|
| `Djacon/ru-izard-emotions` | 10: joy, sadness, anger, enthusiasm, surprise, disgust, fear, guilt, shame + neutral | Да | MIT (cardData) / Apache-2.0 (GitHub репозиторий — противоречие, см. NOT_VERIFIED) | Reddit | 10 классов ≠ 7; лицензия карточки и репозитория расходятся |
| `Djacon/ru_goemotions` | 9: joy, interest, surprise, sadness, anger, disgust, fear, guilt + neutral | Да | MIT (cardData) / Apache-2.0 claims на оригинал | Reddit | 9 классов ≠ 7; нет независимой верификации перевода |
| `WSHAPER/xdailydialog-ru` | 7 Ekman: neutral, anger, **disgust**, fear, happiness, sadness, surprise | Да | Apache-2.0 | Диалоги (utterance-level), GLM-5.1 перевод с human-quality review | Диалоговый домен, а не комментарии/отзывы; HF dataset viewer сломан (dataset scripts deprecated) |
| `sagteam/cedr_v1` (CEDR) | 5: joy, sadness, surprise, fear, anger | **Нет disgust** | Apache-2.0 | Lenta.ru + LiveJournal + Twitter | Не удовлетворяет требованию disgust/7 эмоций |

### 5. Соответствие требованиям description

| Требование | Primary (SkyWater21 ekman) | Backup (seara ru_go_emotions) |
|---|---|---|
| Unabhängiger RU corpus | Да (русский перевод, HF) | Да |
| disgust среди эмоций | Да (класс 1) | Да (метка #11) |
| 7 эмоций | Да (точно 7 Ekman) | Нет (28), требуется агрегация |
| Официальный репозиторий/card | Да (HF, gated: false) | Да (HF + GitHub) |
| Download URL проверен | Да (parquet siblings через API) | Да (parquet/csv через API + README) |
| Лицензия | MIT (cardData) | MIT (cardData + raw LICENSE) |
| Таксономия задокументирована | Да (labels_ekman) | Да (28 меток) |
| Domain | Reddit (соцсети) | Reddit (соцсети) |
| Author vs participant suitability | Аннотации исходных данных — английские crowdworker; перевод — машинный, без русских разметчиков | То же |
| Aspect/ABSA suitability | Нет (эмоция на уровне комментария, не aspect-conditioned) | Нет |
| Source labels = retrieval только | Да (метки не ground truth для ABSA) | Да |
| Будущая human ABSA разметка обязательна | Да | Да |

---

## LIMITATIONS (очевидные ограничения, не выдумано)

1. **Machine translation, без человеческой верификации.** Оба primary и backup — машинный перевод с английского (Google Translate API / deep-translator для seara; для SkyWater21 тот же подход). Качество перевода на русском не подтверждено первичным источником. `NOT_VERIFIED`: точное соответствие `ru_text` оригиналу, доля ошибок перевода, сохранение нюансов disgust.
2. **Нет aspect-уровневой или ABSA-разметки.** Эмоция размечена на уровне целого комментария/фразы. Для будущей human ABSA-разметки потребуется размечать аспекты и opinión spans с нуля. Источник меток — только retrieval текстов.
3. **Domain mismatch.** Тексты — Reddit комментарии (соцсеть, informal, возможно офенсивный контент per GoEmotions disclaimer). Если целевой домен — новости/отзывы (как в кэше проекта: Lenta.ru),代表ativeness не確認ена. `NOT_VERIFIED`: пригодность для целевого домена проекта.
4. **Аннотаторы исходных данных не носители русского.** GoEmotions: 3 English-speaking crowdworker в Индии. Перевод выполнен машиной, а не русскими разметчиками. Культурная адекватность меток disgust для русского языка не проверена. `NOT_VERIFIED`.
5. **Цепочка лицензий не замыкается полностью.** Перевод derivatives от GoEmotions (Apache-2.0 оригинал); seara и SkyWater21 заявляют MIT для перевода, но полная совместимость производного произведения с Apache-2.0 исходника не оценена юристом. `NOT_VERIFIED`: легальная чистота коммерческого использования перевода.
6. **Распределение классов по эмоциям в русском сплите не замерено.** `NOT_VERIFIED`: сколько примеров с disgust в train/val/test, баланс классов, доля multi-label.
7. **HF download URL стабильность.** Ссылки через `resolve/main/...` актуальны на момент проверки; версия данных не зафиксирована коммитом (sha в карточке есть, но файлы могут перезаписываться).
8. **Не скачивалось.** В соответствии с задачей загрузки данных не выполнялись; checksums, размеры файлов, точное содержимое parquet не проверялись локально.

---

## SOURCES (список ссылок на первичные источники)

1. https://huggingface.co/api/datasets/SkyWater21/ru_go_emotions_ekman — первичная карточка + API (primary candidate)
2. https://huggingface.co/datasets/SkyWater21/ru_go_emotions_ekman — HF страница датасета
3. https://huggingface.co/api/datasets/seara/ru_go_emotions — первичная карточка + API (backup)
4. https://huggingface.co/datasets/seara/ru_go_emotions — HF страница датасета
5. https://github.com/searayeah/ru-goemotions — GitHub репозиторий перевода
6. https://raw.githubusercontent.com/searayeah/ru-goemotions/main/README.md — README перевода (id-to-label, инструкции скачивания)
7. https://raw.githubusercontent.com/searayeah/ru-goemotions/main/LICENSE — MIT лицензия перевода
8. https://huggingface.co/api/datasets/google-research-datasets/go_emotions — первичная карточка оригинала GoEmotions (Apache-2.0)
9. https://raw.githubusercontent.com/google-research/google-research/master/goemotions/README.md — README оригинала (домен, аннотаторы, лицензия, дискаймеры)
10. https://huggingface.co/datasets/Djacon/ru-izard-emotions/raw/main/README.md — альтернатива (10 эмоций, лицензия не подтверждена)
11. https://huggingface.co/datasets/Djacon/ru_goemotions/raw/main/README.md — альтернатива (9 эмоций)
12. https://huggingface.co/datasets/WSHAPER/xdailydialog-ru — альтернатива (диалоги, 7 Ekman, Apache-2.0, viewer сломан)
13. https://huggingface.co/datasets/sagteam/cedr_v1 — CEDR (5 эмоций, без disgust — не подходит)

Примечание: ссылки на `huggingface.co/datasets/.../blob/...` и `raw.githubusercontent.com` являются первичными (хранят фактическое содержимое карточек/репозиториев). Страницы HTML HF (не API) использовались только для навигации, факты извлечены из API/raw.

---

## RISKS

| Риск | Вероятность | Влияние | Митигация |
|---|---|---|---|
| Качество machine-перевода منخفض (особенно для nuanced emocij вроде disgust) | Средняя | Высокое | Обязательная human ABSA-разметка с возможностью отклонения текстов; сверка `ru_text` ↔ `text` |
| Domain Reddit ≠ целевой домен (новости/отзывы) | Высокая | Среднее | Рассматривать как источник текстов для piloto, не как финальный корпоративный корпус |
| Лицензионная цепочка перевода от Apache-2.0原始 неясна | Низкая | Среднее | Юридическая проверка перед коммерческим использованием; при сомнении — вариант с чистым Apache-2.0 (xdailydialog-ru, но диалоговый домен) |
| Источниковые эмоциональные метки ≠ ABSA-метки | Гарантировано | Критично | Source labels только retrieval; будущая human ABSA-разметка обязательна (по description задачи) |
| HF файлы могут быть перезаписаны, версия не зафиксирована | Низкая | Низкое | Зафиксировать commit SHA (`0323e396...` для seara, `a139ea27...` для SkyWater21) и parquet имена при скачивании |

**Принятие решения:** primary = `SkyWater21/ru_go_emotions_ekman`, backup = `seara/ru_go_emotions`. Оба требуют обязательной будущей human ABSA-разметки; исходные метки используются только для выбора текстов (retrieval).
