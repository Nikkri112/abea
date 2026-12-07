# task-156: поиск эмоциональных датасетов с disgust (RU/multilingual)

## STATUS: NOT_FOUND

Первичный источник, удовлетворяющий требованиям (disgust + aspect spans / новости + human labels + пригодность для author aspect emotion), не найден. GoEmotions и его RU-переводы исключены по требованию задачи; sentiment не подменяет эмоцию. Данные не скачивались.

## Проверено (только первичные карточки/репозитории)

| # | Датасет (URL) | Таксономия | disgust | Домен / метки | Сплиты / скачивание | Вердикт |
|---|----------------|------------|---------|---------------|---------------------|---------|
| 1 | RuWarBlog-EPT https://zenodo.org/records/22718930 | 12 эмоций (Pride, Contempt, Determination, Anger, Moral Outrage, Hope, Fear, Sadness/Grief, Hatred, **Disgust**, Despair, Humiliation) | Да | 9 408 постов Telegram military-блоггеров; эмоция уровня поста; происхождение меток не подтверждено как human (raw_model_output) | Сплиты не declared; JSONL по прямой ссылке на Zenodo | Отклонён: нет aspect-уровня, не новости, метки не human |
| 2 | RuOpinionNE-2024 https://github.com/dialogue-evaluation/RuOpinionNE-2024 | кортежи (holder, target, sentiment, expression); holder может быть AUTHOR | Нет | Русские новости (корпус RuSentNE); human-разметка | Codalab/GitHub; HF-сплиты не объявлены | Отклонён: тональность POS/NEG, а не эмоция; disgust отсутствует (sentiment ≠ эмоция) |
| 3 | CEDR https://huggingface.co/api/datasets/sagteam/cedr_v1 | 5 эмоций: joy, sadness, surprise, fear, anger | Нет | Lenta.ru новости + LiveJournal + Twitter | HF train/val/test | Отклонён: disgust отсутствует |
| 4 | RU GoEmotions https://huggingface.co/api/datasets/SkyWater21/ru_go_emotions_ekman , https://huggingface.co/api/datasets/seara/ru_go_emotions | 7 Ekman / 28 меток, disgust есть | Да | Reddit комментарии, machine-перевод с английского | HF parquet, splits train/val/test | Исключён задачей (повтор GoEmotions); нет aspect, нет human RU-разметки |

## RECOMMENDATION

**Primary:** NOT_FOUND — рекомендации первичного датасета нет.
**Backup:** нет подходящего. При отказе от требования aspect-уровня ближайший источник русских текстов с disgust — RuWarBlog-EPT (Zenodo, CC-BY-4.0), но требует полной повторной human-разметки aspect + эмоция: метки уровня поста, домен военные Telegram, не новости, сплиты не declared.

## RISKS

- «Не найдено» основано на проверке ≤4 первичных источников; поиск только по GitHub/HF-карточкам может пропустить корпус без карточки или с доступом по запросу.
- При fallback на RuWarBlog-EPT: эмоции уровня поста не являются aspect-аннотациями; переразметка аспектов и эмостей обязательна, домен military-Telegram может не совпадать с целевым.
- Цепочка лицензий RU-переводов GoEmotions не проверялась юристом (кандидат исключён).

## ACCEPTANCE

- Файл research/new-emotion-dataset-candidates.md создан, ≤100 строк, точные URL первичных источников.
- Явный NOT_FOUND при отсутствии подходящего датасета; primary/backup сформулированы.
- GoEmotions не предложен повторно; sentiment не подменяет эмоцию; загрузки данных не выполнялись.
