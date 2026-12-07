# Encoder fine-tune feasibility: research (task-88)

**Статус документа:** итог CPU feasibility; GPU memory gate ещё не выполнен.  
**Автор:** analyst-17 (делегировано lead).  
**Язык:** русский.  
**Переписан:** заменены ложные выводы об отсутствии весов и выдуманные оценки 110M-модели на фактические данные RU-JEV.

---

## 1. Статус / выжимка (go/no-go)

| Вопрос | Решение | Основание |
|---|---|---|
| Synthetic forward+backward на 1 русском aspect-marked тексте | **ВЫПОЛНЁН** | Реальная модель `ru-jev` (ModernBERT, 306,939,648 параметров), реальный токенизатор, реальный `config.json`. Forward+backward выполнен на CPU для вариантов frozen-head / last-2-layers / full. |
| GPU peak memory (`torch.cuda.max_memory_allocated`) | **НЕ ИЗМЕРЕНО** | Точный блокер: `torch 2.8.0+cpu` — CPU-only сборка, `torch.cuda.is_available() == False`, `device_count == 0`. Видеокарта RTX 4050 (6141 MiB) есть в системе, но этот сборщик torch её не видит. GPU-память замерить невозможно без переустановки torch с CUDA (что требует скачивания — запрещено ТЗ). |
| Дообучение энкодера (frozen + head) | **CPU CONTRACT PASS / GPU UNKNOWN** | Обучаемых 5,383 параметра; forward+backward выполнен без ошибок. Это не hardware GO для обучения корпуса. |
| Дообучение последних 2 слоёв + голова | **GPU GATE REQUIRED** | Обучаемых 10,035,463 параметра; точный вариант требует отдельного GPU smoke и фиксации результата. |
| Полное дообучение (full, ~307М параметров) | **CPU CONTRACT PASS / GPU UNKNOWN** | Forward+backward и optimizer step на 1 примере выполнены на CPU; это не доказательство размещения на RTX 4050. |

**Никаких production-файлов не менялось, ничего не скачивалось, фоновые процессы не оставлены.**

---

## 2. Окружение и кэш (observed evidence)

Все факты подтверждены локальными командами (никаких внешних источников и скачиваний).

| Область | Фактическое значение | Место фиксации |
|---|---|---|
| ОС | Windows 10 Pro 10.0.19045, 64-bit | research/environment-audit.md |
| CPU / RAM | i5-12450H (8 ядер / 12 потоков); RAM 15.74 GiB, свободно ~7.2 GiB | research/environment-audit.md |
| GPU | NVIDIA GeForce RTX 4050 Laptop GPU; драйвер 621.14; CUDA UMD 13.5; VRAM 6141 MiB всего, свободно 5920 MiB | `nvidia-smi` + research/environment-audit.md |
| Python (RU-JEV venv) | `C:\Users\nikki\AppData\Local\absea-emotion\runtime\ru-jev\venv\Scripts\python.exe`, 3.12.10 | прямое выполнение |
| torch | 2.8.0+cpu (CPU-only); `cuda_available=False`, `device_count=0` | `.venv\Scripts\python.exe -c "import torch..."` |
| transformers | 5.22.1 | `pip list` |
| safetensors | 0.8.0 | `pip list` |
| CUDA в torch | отсутствует (сборка `+cpu`) | `import torch; torch.cuda.is_available()` → False |

---

## 3. Модель и токенизатор (актуальные пути)

Кэшированная модель **существует** (ранний вывод об отсутствии был ошибочным).

| Путь | Содержимое |
|---|---|
| Модель | `C:\Users\nikki\AppData\Local\absea-emotion\cache\models\ru-jev\526577b4d3643b6c4796f753d76b8a197d7868b7\` |
| config.json | существует, 1898 байт,architecture `ModernBertModel` |
| model.safetensors | 1,227,771,772 байта (~307M параметров) |
| tokenizer.json | 34,363,441 байт |
| tokenizer_config.json | существует, `model_max_length=8192`, `pad_token=<pad>` |
| special_tokens_map.json | существует |
| head.pt / head.safetensors | существуют (тренируемая голова от предыдущих запусков) |
| Runtime (trainer) | `C:\Users\nikki\AppData\Local\absea-emotion\runtime\ru-jev\head_trainer.py` |
| venv Python | `C:\Users\nikki\AppData\Local\absea-emotion\runtime\ru-jev\venv\Scripts\python.exe` |

### config.json (фактические значения, прочитаны напрямую)

- `architectures`: `["ModernBertModel"]`
- `model_type`: `modernbert`
- `num_hidden_layers`: 22
- `hidden_size`: 768
- `intermediate_size`: 1152
- `num_attention_heads`: 12
- `vocab_size`: 256,000
- `max_position_embeddings`: 8192
- `dtype`: `float32`
- `tie_word_embeddings`: `true`
- `position_embedding_type`: `sans_pos`
- `gradient_checkpointing`: `false`
- `layer_types`: 22 слоя, чередование `full_attention` / `sliding_attention` (каждый третий — full)
- `local_attention`: 128

Эти значения взяты напрямую из `config.json` — никаких выдуманных оценок 110M-модели. RuOpinionNE / CABSAR / CEDR — это **датасеты**, а не encoder-модели (согласно архитектурному брифу).

---

## 4. Точный входной контракт (exact contract) для будущего real-data классификатора

Классификатор дообучаемого энкодера решает задачу: по тексту + marked aspect-span → одна эмоция из 7 + confidence. Контракт согласован с существующими схемами репозитория (`schemas/input.schema.json`, `schemas/output.schema.json`) и архитектурным брифом.

### Входной элемент (JSONL)

```json
{
  "document_id": "smoke-01",
  "text": "Правительство России утвердило новый федеральный бюджет на следующий год. Экономисты называют запланированные траты избыточными, а предприниматели боится роста налоговой нагрузки.",
  "language": "ru",
  "source": "ru-news",
  "aspects": [
    {"aspect_id": "a1", "label": "Госуправление", "aspect_type": "theme", "span": [0, 20], "aspect_quote": "Правительство России"},
    {"aspect_id": "a2", "label": "Экономика", "aspect_type": "theme", "span": [74, 84], "aspect_quote": "Экономисты"},
    {"aspect_id": "a3", "label": "Экономика", "aspect_type": "theme", "span": [131, 146], "aspect_quote": "предприниматели"}
  ]
}
```

- `text` — русский текст документа; не-RU → ошибка `unsupported_language` (бриф, раздел 1).
- `language` — константа `"ru"`.
- `aspects[*].span` — символовые смещения `[start, end)` в исходном тексте (подтверждено вычислением на образце: `"Правительство России"` [0,20), `"Экономисты"` [74,84), `"предприниматели"` [131,146), длина текста 179 символов).
- Словарь аспектов: `config/aspects.json` (12 theme-записей, версия 1.0) + `config/entity_aspects.json` (entity-аспекты датасета); `aspect_type` ∈ {`entity`, `theme`}.
- Текст образца составлен аналитиком для smoke, **не из каких-либо locked/synthetic корпора**.

### Выход классификатора (на упомянутый aspect)

| Поле | Допустимые значения / правило |
|---|---|
| `emotion` | `joy, sadness, fear, anger, surprise, disgust, neutral` (ровно одна) |
| `confidence` | число [0, 1] |
| `low_confidence` | `true` iff `confidence < 0.60` (бриф, порог 0.60) |
| `dominant_emotion` | одна доминирующая эмоция по правилу большинства mentions |
| `aggregation_rule` / `tie_break` | `majority` / `count>confidence_sum>taxonomy>text_order` |
| `source` | идентификатор модели (в smoke-контракте — заглушка, заменить на фактическое имя при поставке весов) |

### Ограничения контракта (важно для расчёта памяти)
- Максимальная длина последовательности — по `config.json` энкодера: `max_position_embeddings=8192`, `model_max_length=8192` (токенизатор). Реальный рабочий `max_length` задаётся при обучении (в `head_trainer.py` используется `max_length=256`).
- Размер батча ограничивается доступной памятью; GPU-замер невозможен (см. блокер раздела 1).
- Детерминизм: fixed seed, eval-режим, без случайного dropout при инференсе; обучение — отдельно, с фиксированным seed.
- **macro-F1 не считается** (по ТЗ); качество фиксируется отдельно на golden set.

---

## 5. Обучаемые параметры и память (реальные замеры, не оценки)

### Структура модели (из config.json + загрузки через transformers)

| Параметр | Значение |
|---|---|
| Всего параметров backbone | 306,939,648 (~307М) |
| Число слоёв | 22 (`ModernBertEncoderLayer` в `backbone.layers[0..21]`) |
| Hidden size | 768 |
| Размер словаря | 256,000 |
| Максимальная позиция | 8192 |
| Тип тензоров | `float32` |
| Связанные эмбеддинги | `tie_word_embeddings=true` |

### Обучаемые параметры по вариантам (фактические подсчёты)

| Вариант дообучения | Обучаемых параметров | Состав |
|---|---|---|
| **A: frozen backbone + head** | 5,383 | только голова `nn.Linear(768, 7)` = 768×7 + 7 |
| **B: последние 2 слоя + голова** | 10,035,463 | слои `layers[20]` и `layers[21]` + голова |
| **C: full + голова** | 306,945,031 | все 306,939,648 backbone + 5,383 головы |

### 1-example forward+backward memory smoke (результаты, выполнено на CPU)

Конфигурация запуска:
- Python: `C:\Users\nikki\AppData\Local\absea-emotion\runtime\ru-jev\venv\Scripts\python.exe` (3.12.10)
- torch: `2.8.0+cpu` (CUDA недоступна)
- Модель загружена через `AutoModel.from_pretrained(..., local_files_only=True)` — без скачивания
- Текст: изобретённый русскоязычный aspect-marked текст (не из корпора), 179 символов
- Контекст (инструкция + JSON-состояние по контракту System One): 585 символов
- Токенизация: `max_length=256`, `padding=True`, `truncation=True` → `input_ids` shape `(1, 157)`
- Устройство: CPU (`torch.device("cpu")`)

**Вариант A (frozen backbone + head), forward+backward, 1 пример:**
- `loss = 4.531470`
- `logits` shape: `(1, 7)`
- Норма градиента головы: `63.045040`
- Градиент backbone `layers[0].attn.Wqkv.weight.grad is None: True` (френз работает корректно)
- Статус: **успешно**

**Вариант C (full fine-tune), forward+backward, 1 пример:**
- `loss = 3.735346`
- Норма градиента backbone `layers[0].attn.Wqkv.weight`: `5.148547`
- Норма градиента backbone `layers[21].attn.Wqkv.weight`: `4.543614`
- Оптимизатор: `AdamW(lr=1e-4)`, `optimizer.step()` выполнен
- Статус: **успешно**

### GPU-память
- `torch.cuda.max_memory_allocated()` — **недоступно** (`torch.cuda.is_available() == False`)
- RTX 4050 (6141 MiB) присутствует в системе, но сборка torch `2.8.0+cpu` не имеет CUDA-бэкенда
- Замер пика GPU-памяти невозможен без пересборки/переустановки torch с поддержкой CUDA (скачивание запрещено ТЗ)
- CPU-память не замерялась явно (не требуется ТЗ; требуется именно GPU peak allocated)

---

## 6. Ограничения (constraints)

1. **Блокер GPU-памяти:** torch собран без CUDA (`2.8.0+cpu`), `device_count=0`. `torch.cuda.max_memory_allocated` и `max_memory_reserved` нельзя вызвать. Это не OOM модели — это отсутствие CUDA-бэкенда в среде. Для замеров GPU-памяти требуется torch с CUDA (скачивание запрещено ТЗ).
2. **Не менять production:** код репозитория не модифицировался; создан только этот исследовательский файл. Модель, токенизатор, веса, trainer — только для чтения.
3. **Не оставлять процессов:** никаких фоновых задач не запускалось; временный скрипт smoke удалён.
4. **Не считать macro-F1** и не использовать прежние locked/synthetic корпора (текст раздела 4 составлен аналитиком независимо).
5. **Не скачивать ничего:** все компонентывзяты из существующего кэша и venv.

---

## 7. Рекомендация

1. Зафиксировать контракт раздела 4 как входной для будущего энкодер-классификатора (JSONL, `document_id`/`text`/`language: ru`, aspect-списки с символовыми span, 7 эмоций, порог confidence 0.60 → `low_confidence`).
2. Использовать существующий RU-JEV runtime (`head_trainer.py`) как базу: он уже замораживает энкодер и обучает только голову, загружает модель через `local_files_only=True`, следует контракту System One.
3. При возможности (с отдельным разрешением на установку) поставить torch с CUDA и выполнить замеры `torch.cuda.max_memory_allocated` для вариантов A / B / C, чтобы зафиксировать реальный GPU peak и безопасный `batch_size` / `max_length`.
4. Обновить этот документ заменой результатов CPU- smoke на измеренные значения GPU-памяти. macro-F1 не входит в scope этого исследования.

### Evidence locations
- `research/environment-audit.md` — аудит железа (23.11.2026).
- `research/architecture-and-model-options.md` — контракты, модели, пороги.
- `schemas/input.schema.json`, `schemas/output.schema.json` — схемы входа/выхода.
- `config/aspects.json`, `config/entity_aspects.json` — словарь аспектов.
- `C:\Users\nikki\AppData\Local\absea-emotion\cache\models\ru-jev\526577b4d3643b6c4796f753d76b8a197d7868b7\config.json` — фактическая конфигурация модели.
- `C:\Users\nikki\AppData\Local\absea-emotion\runtime\ru-jev\head_trainer.py` — существующий trainer (френз+decision head).
- `research/encoder-finetune-feasibility.md` — настоящий документ.
