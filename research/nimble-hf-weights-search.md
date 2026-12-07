# Поиск HF-весов Nimble для LoRA (Bespoke Labs)

**Задача:** task-176 — найти 공개тые HF-веса Nimble LoRA по описанию из `research/jev-weight-architecture-options.md` (§2 "Bespoke-Nimble-9B LoRA — запасной путь").
**Исполнитель:** analyst-31. **Дата:** 2026-12-01.
**Правила:** только первичные источники (HF model cards/repos, официальный репо Bespoke Labs, Ollama manifests); веса не скачивались — проверялись только карточки, JSON-метаданы, манифесты и исходники кода.

---

## STATUS

**Вердикт: ПОДТВЕРЖДЕНО.** Описанное в существующем исследовании публичное PEFT/LoRA Nimble'existe на Hugging Face и совпадает с описанием по всем ключевым поля: репо `bespokelabs/Bespoke-Nimble-9B`, адаптер ≈165 MiB, `r=16`, `α=32`, базовая модель `Qwen/Qwen3.5-9B` (ревизия `c202236...`), Apache-2.0, несамостоятельный адаптер (требует базовую модель). Официальный trainer Bespoke Labs также доступен: `github.com/bespokelabsai/nimble`, `nimble/training/schema_train.js`.

### Таблица проверенных артефактов

| Класс | HF / источник | Что это | Статус проверки |
|---|---|---|---|
| **LoRA adapter** | `bespokelabs/Bespoke-Nimble-9B` (ревизия `bd792f44ec8e265be861bfcdf4e05967ffe0e858`) | PEFT-адаптер `adapter_model.safetensors` + `adapter_config.json`, токенайзер, `inference.py`, `schema_config.json`; ≈165 MiB адаптера, репо ≈366 MiB всего | ✅ HTTP 200 на карточку, `adapter_config.json`, `inference.py`, `SHA256SUMS`, HF API |
| **Базовая модель** | `Qwen/Qwen3.5-9B` (ревизия `c202236235762e1c871ad0ccb60c8ee5ba337b9a`) | Полные веса 9B, требуются для загрузки адаптера | ✅ HTTP 200 на карточку и дерево ревизии |
| **Настоящий базовый checkpoint** | `Qwen/Qwen3.5-9B-Base` | pretrained-чекпоинт, от которого пошла `Qwen3.5-9B` | ✅ HTTP 200, existe |
| **GGUF (Ollama)** | `nimble:9b` (Q8_0) / `nimble:9b-q4_K_M` | Фьюзд адаптер+база, квантованные, `llamacpp/gguf` | ✅ Манифесты `registry.ollama.com/v2/library/nimble/manifests/9b` и `.../9b-q4_K_M` HTTP 200 |
| **Официальный trainer** | `bespokelabsai/nimble` (`main/nimble/training/schema_train.py`) | Скрипт дообучения Qwen LoRA под schema-решения | ✅ HTTP 200 на исходник |

### Проверенные факты из первичных источников

**Bespoke-Nimble-9B (HF)**
- Карта модели: https://huggingface.co/bespokelabs/Bespoke-Nimble-9B — `library_name: peft`, `pipeline_tag: text-classification`, теги `lora`, `qwen3.5`, `text-classification`, `structured-prediction`, `evidence-grounding`, лицензия apache-2.0, не гейтед, не отключён.
- HF API (`/api/models/bespokelabs/Bespoke-Nimble-9B`): `sha = bd792f44ec8e265be861bfcdf4e05967ffe0e858` (== ревизия, pinned в существующем исследовании, это текущий main), `lastModified 2026-09-24`, 699 скачиваний, 257 лайков, `usedStorage 366 366 349` байт.
- `adapter_config.json` (ревизия `bd792f44...`): `"base_model_name_or_path": "Qwen/Qwen3.5-9B"`, `"r": 16`, `"lora_alpha": 32`, `"lora_dropout": 0.05`, `"peft_type": "LORA"`, `"peft_version": "0.21.0"`, `"task_type": "CAUSAL_LM"`, `"inference_mode": true`, `"use_dora": false`, `"revision": "c202236235762e1c871ad0ccb60c8ee5ba337b9a"`, 12 `target_modules` (`up_proj`, `o_proj`, `in_proj_qkv`, `q_proj`, `v_proj`, `out_proj`, `in_proj_z`, `k_proj`, `down_proj`, `in_proj_b`, `in_proj_a`, `gate_proj`).
- `adapter_model.safetensors` присутствует в `SHA256SUMS` (`29ef39b072de...`); карта модель утверждает адаптер "about 165 MiB", полные базовые веса не дублируются в репо.
- `inference.py`:参照ный запуск на CUDA + BF16 (`torch.cuda.is_available() and torch.cuda.is_bf16_supported()`), `Qwen3_5ForConditionalGeneration` + `PeftModel.from_pretrained`, softmax одного forward над candidate-токенами, `T=1.0`, не требует `trust_remote_code`.
- Карта модель: ранний чекпоинт доступен по `revision="original-2676"`; существует `bespokelabs/Bespoke-Nimble-9B-v2` (неизменённое v2).

**База Qwen**
- `Qwen/Qwen3.5-9B` (ревизия `c202236...`): Apache-2.0, 9B, 32 слоя, контекст 262 144 токена. Важное уточнение: по своей карте модель — **post-trained (инструктированная) модель**, а неpretrained-база; у неё propria `base_model: Qwen/Qwen3.5-9B-Base`; тип — Causal Language Model **с vision encoder** (multimodal VLM). Репозиторий `Qwen/Qwen3.5-9B-Base` существует и тоже Apache-2.0.
- adaptерится `Qwen/Qwen3.5-9B`, а не `Qwen3.5-9B-Base` — в существующем исследовании фраза "отдельный Qwen3.5-9B base" неточна: Nimble adapts post-trained инструктированную модель, простое выделение "базы" требует уточнения контракта токенайзера/шаблона чата.

**GGUF (Ollama)**
- `registry.ollama.com/v2/library/nimble/manifests/9b`: config digest `sha256:581ae4f3...`, слой модели `sha256:15d64cb733d6...` размер **9 527 503 648** байт (Q8_0, ≈9.5 GB), лицензия, params; `"runner":"llamacpp"`, `"format":"gguf"`.
- `registry.ollama.com/v2/library/nimble/manifests/9b-q4_K_M`: слой модели `sha256:5e2219906f98...` размер **5 629 111 072** байт (Q4_K_M, ≈5.6 GB); то же `runner`/`format`.
- По библиотечной карте Ollama: модель "fuses two artifacts... Bespoke-Nimble-9B LoRA adapter + Qwen3.5-9B base", oba под Apache-2.0. Это **объединённый квантованный инференс-артефакт**, а не обучаемый HF-чекпоинт.

### Сравнение с существующим исследованием (`jev-weight-architecture-options.md`)

| Утверждение в исследовании | Проверка | Комментарий |
|---|---|---|
| Публичный PEFT LoRA ≈165 MiB, `r=16`, `α=32` | ✅ Подтверждено | adapter_config.json ревизии `bd792f44...` |
| База `Qwen3.5-9B`, ревизия `c202236...` | ✅ Подтверждено | Точная ревизия совпадает |
| URL `huggingface.co/bespokelabs/Bespoke-Nimble-9B` | ✅ Доступен | HTTP 200, основная карта |
| URL `.../blob/bd792f44.../adapter_config.json` | ✅ Доступен | HTTP 200, ревизия == текущий main |
| URL `.../blob/bd792f44.../inference.py` | ✅ Доступен | HTTP 200 |
| URL `Qwen/Qwen3.5-9B/tree/c202236...` | ✅ Доступен | HTTP 200 |
| Официальный trainer `bespokelabsai/nimble/.../schema_train.py` | ✅ Доступен | HTTP 200 |
| "Qwen3.5-9B base" | ⚠️ Требует уточнения | `Qwen/Qwen3.5-9B` — post-trained инструктированная VLM; настоящий pretrained базовый чекпоинт — `Qwen/Qwen3.5-9B-Base` |
| Adapter/base Apache-2.0 | ✅ Подтверждено | Карты обеих реп + лицензионные блобы Ollama |
| Ollama `nimble:9b` / `nimble:9b-q4_K_M` | ✅ Подтверждено | Манифесты, дайджесты, размеры совпадают с `research/runtime-bootstrap.md` |
| HF manifest `huggingface.co/api/models/bespokelabs/Bespoke-Nimble-9B` | ✅ Доступен | HTTP 200, `sha=bd792f44...` |

**Нет скачанных весов.** Проверка ограничилась текстовыми метаданными (HTML/JSON/RAW исходники) первичных источников.

---

## RECOMMENDATION

HF-артефакт для LoRA-ветки из `jev-weight-architecture-options.md` существует и верифицирован:
1. **База:** `Qwen/Qwen3.5-9B` @ `c202236235762e1c871ad0ccb60c8ee5ba337b9a` (полные веса 9B, Apache-2.0; загружаются через `transformers`/`AutoModelForCausalLM`).
2. **Адаптер:** `bespokelabs/Bespoke-Nimble-9B` @ `bd792f44ec8e265be861bfcdf4e05967ffe0e858` (~165 MiB `adapter_model.safetensors`, `r=16`, `α=32`, `lora_dropout=0.05`, CAUSAL_LM, несамостоятельный — работает только с базой выше).
3. **Обучение:** официальный trainer `github.com/bespokelabsai/nimble`, `nimble/training/schema_train.py` (дефолт `lora_rank=16`, `lora_alpha=2×rank`, `dropout=0.05`, BF16, gradient checkpointing).

**GGUF-теги Ollama (`nimble:9b` Q8_0, `nimble:9b-q4_K_M` Q4_K_M) — только для инференса через `/v1/systemone`; не являются обучаемыми HF-весами, обучение LoRA с них невозможно без промежуточного HF-конверта, который не поддерживается vendored-путь.**

Перед продолжением LoRA-ветки следует поправить описание базы в `jev-weight-architecture-options.md`: "`Qwen3.5-9B` — post-trained инструктированная мультимодальная модель; pretrained-база `Qwen3.5-9B-Base` существует отдельно; Nimble-адAPTER заточен под `Qwen/Qwen3.5-9B` и его токенайзер/шаблон чата".

---

## TRADE_OFFS

| Артефакт | Плюсы | Минусы / ограничения |
|---|---|---|
| **LoRA adapter (HF)** | Маленький (~165 MiB), Apache-2.0, готов к загрузке через PEFT, зафиксирована ревизия базы и контракта обучения; референсный `inference.py` и официальный trainer открыты | Не работает без базы `Qwen/Qwen3.5-9B` (≈16.8 GiB BF16); язык карты/тегов — en (русская ABSA не заявлена, требуется дообучение на русских aspect-эмоциях); контракт адаптера `schema_candidate_classification_v2`, а公開ный trainer пишет `v1` — при продолжении обучения released adapter возможна несовместимость контрактов; referencia-раннер требует CUDA + BF16 |
| **База Qwen3.5-9B** | Полные веса 9B, Apache-2.0, ревизия зафиксирована | Не является LoRA-адAPTER-ом; использование её без Nimble-адаптера — это базовая инструктированная модель, не Nimble decision model; мультимодальность (vision) не нужна для текстовой ABSA, но токенайзер gemeinsamen |
| **База Qwen3.5-9B-Base** | Настоящий pretrained checkpoint | Nimble-адаптер обучался на `Qwen/Qwen3.5-9B` (post-trained), загрузка адаптера на `-Base` может дать неопределённое поведение |
| **GGUF (Ollama)** | Уже скачаны локально (Q8_0 ≈9.5 GB, Q4_K_M ≈5.6 GB), проверены дайджесты, работают на текущем железе с CPU offload | ГГУФ — инференс только; `/api/chat` не поддерживается (`does not support chat`); несовместимы с PEFT/QLoRA дообучением; квантование необратимо для training |

---

## RISKS

1. **URL/ревизионный риск:** карта модель обновлялась 2026-09-24 ("Update September 24, 2026", T=1.0, ранний чекпоинт ушёл на `revision="original-2676"`); ссылки в существующем исследовании на ревизию `bd792f44...` актуальны (SHA API совпадает), но Pin на конкретную ревизию обязателен при загрузке.
2. **Контрактный риск обучения:** released adapter — контракт `schema_candidate_classification_v2`,公開ный trainer — `v1`; продолжение обучения released adapter не является turnkey без сверки контракта (prompt hashes, schema_config), см. `inference.py` и `schema_train.py`.
3. **Аппаратный риск:** на целевой машине RTX 4050 6.14 GiB VRAM полная загрузка 9B BF16 невозможна; LoRA-пилот только при ограничениях (r=4, seq=512, NF4+dq, BF16 compute, gradient checkpointing, ограниченные цели), и только после реального memory benchmark — по протоколу из `jev-weight-architecture-options.md`.
4. **Доменный риск:** Nimble обучался на английских структурированных решениях (tags `en`, text-classification); русская aspect-conditioned ABSA эмоции — не покрыта обучающей выборкой адаптера; дообучение требует нового корпуса, аналогично RU-JEV.
5. **Лицензионный риск:** адаптер и база — Apache-2.0 (подтверждено первичными источниками); сторонние сообщения о Nimble v3 с некоммерческой лицензией — не проверялись первично, v2 существует и неизменён; использовать только v1/v2 под Apache-2.0.
6. **Граница форматов:** GGUF → HF обратная конвертация не добавляет обучаемости; смешивание Nimble 9B и RU-JEV 307M не определено (разные架туры/токенайзеры/контракты).

---

## ACCEPTANCE

Приемочные условия для этого исследования:

- [x] **STATUS:** все три класса артефактов (база Qwen / LoRA-адаптер Nimble / GGUF Ollama) найдены, разделены и верифицированы по первичным источникам.
- [x] **URL и доступность:** `huggingface.co/bespokelabs/Bespoke-Nimble-9B`, `.../blob/bd792f44.../adapter_config.json`, `.../blob/bd792f44.../inference.py`, `Qwen/Qwen3.5-9B/tree/c202236...`, `github.com/bespokelabsai/nimble/blob/main/nimble/training/schema_train.py`, `registry.ollama.com/v2/library/nimble/manifests/9b`, `.../manifests/9b-q4_K_M`, `huggingface.co/api/models/bespokelabs/Bespoke-Nimble-9B` — HTTP 200, contenu сверено; дайджесты и размеры записаны выше.
- [x] **Никаких весов не скачано:** проверка только метаданных, JSON, исходного кода.
- [x] **RECOMMENDATION / TRADE_OFFS / RISKS сформулированы** и содержат azioni для продолжения (поправить описание базы, сверку контракта v1/v2, memory benchmark перед QLoRA-пилотом).
- [x] **Документ создан:** `research/nimble-hf-weights-search.md`.

---

## Первичные источники (URL)

1. https://huggingface.co/bespokelabs/Bespoke-Nimble-9B — модель-карта адаптера (PEFT, Apache-2.0, ≈165 MiB)
2. https://huggingface.co/bespokelabs/Bespoke-Nimble-9B/blob/bd792f44ec8e265be861bfcdf4e05967ffe0e858/adapter_config.json — `r=16`, `α=32`, база `Qwen/Qwen3.5-9B` @ `c202236...`
3. https://huggingface.co/bespokelabs/Bespoke-Nimble-9B/blob/bd792f44ec8e265be861bfcdf4e05967ffe0e858/inference.py — референс CUDA/BF16 инференса
4. https://huggingface.co/bespokelabs/Bespoke-Nimble-9B/blob/bd792f44ec8e265be861bfcdf4e05967ffe0e858/SHA256SUMS — хеши файлов релиза
5. https://huggingface.co/api/models/bespokelabs/Bespoke-Nimble-9B — HF API манифест (`sha=bd792f44...`, `base_model=Qwen/Qwen3.5-9B`)
6. https://huggingface.co/Qwen/Qwen3.5-9B/tree/c202236235762e1c871ad0ccb60c8ee5ba337b9a — база Nimble, ревизия, зафиксированная адаптером
7. https://huggingface.co/Qwen/Qwen3.5-9B-Base — настоящий pretrained базовый чекпоинт (Apache-2.0)
8. https://github.com/bespokelabsai/nimble/blob/main/nimble/training/schema_train.py — официальный trainer LoRA
9. https://registry.ollama.com/v2/library/nimble/manifests/9b — GGUF Q8_0 манифест (9 527 503 648 байт)
10. https://registry.ollama.com/v2/library/nimble/manifests/9b-q4_K_M — GGUF Q4_K_M манифест (5 629 111 072 байт)

**Связанный документ репо:** `research/jev-weight-architecture-options.md` (§2 Bespoke-Nimble-9B LoRA — запасной путь), `research/runtime-bootstrap.md` (Ollama дайджесты совпадают).
