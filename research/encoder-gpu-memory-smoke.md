# CUDA encoder memory smoke (task-89)

**Дата:** 2026-11-27  
**Статус:** DONE — isolated CUDA runtime создан, реальные GPU forward+backward+AdamW step и peak memory измерены.  
**Область вывода:** только один invented aspect-marked пример, batch 1, max_length 256. Это не corpus training, не locked evaluation и не оценка качества.

## 1. Итог / go-no-go

Основные результаты ниже получены в трёх отдельных процессах с фактическим `sequence_length=256` и `padding="max_length"`.

| Режим | Trainable params | Gradient checkpointing | До optimizer: max allocated / reserved | После optimizer: max allocated / reserved | Результат |
|---|---:|---|---:|---:|---|
| frozen backbone + head | 5,383 | нет | 1,265,821,184 / 1,277,165,568 B (1207.18 / 1218.00 MiB) | 1,265,907,200 / 1,277,165,568 B (1207.26 / 1218.00 MiB) | **SUCCESS; memory GO только для этого exact smoke config** |
| last 2 layers + head | 10,035,463 | нет | 1,310,658,560 / 1,352,663,040 B (1249.94 / 1290.00 MiB) | 1,401,956,864 / 1,457,520,640 B (1337.01 / 1390.00 MiB) | **SUCCESS; memory GO только для этого exact smoke config** |
| full: **все backbone params + head** | **306,945,031** | да, `use_reentrant=False` | 2,513,633,280 / 2,573,205,504 B (2397.19 / 2454.00 MiB) | **6,580,724,224 / 6,641,680,384 B (6275.87 / 6334.00 MiB)** | **STEP PASS / operational NO-GO для routine full fine-tuning на этой GPU: нет memory headroom** |

Для всех трёх процессов наблюдено: `forward_backward=true`, `optimizer_step=true`, `head_gradient_exists=true`, `loss_finite_not_a_quality_metric=true`. Значение loss не использовалось и не интерпретировалось как качество.

У full-all reserved peak превышает reported device total (`6,438,780,928 B`, 6140.50 MiB) на **202,899,456 B / 193.50 MiB**. Процесс тем не менее вернулся с `status=success`, OOM не возникло. Причина превышения reserved над reported total в рамках задачи не диагностировалась; результат не даёт основания считать full training безопасным или переносить его на batch > 1 / другой config.

«До optimizer» означает после forward+backward и `torch.cuda.synchronize()`, непосредственно перед `optimizer.step()`. «После optimizer» — сразу после `optimizer.step()` и синхронизации. Это `torch.cuda.max_memory_allocated()` и `torch.cuda.max_memory_reserved()` с reset перед загрузкой модели на GPU, а не current memory.

## 2. Isolated runtime и доказательства установки

Project `.venv` и существующий RU-JEV venv не изменялись. Использован только новый runtime:

```text
C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\venv
```

| Параметр | Наблюденное значение |
|---|---|
| Python | 3.12.10, isolated venv |
| torch | `2.8.0+cu128` |
| CUDA в torch | `12.8` |
| transformers | `5.22.1` |
| safetensors | `0.8.0` |
| `torch.cuda.is_available()` | `true` |
| Device count | 1 |
| GPU | NVIDIA GeForce RTX 4050 Laptop GPU, compute capability 8.9 |
| Драйвер | 621.14 |
| Device total по torch | 6,438,780,928 B |
| NVML baseline | 6141 MiB total, 0 MiB used, 5920 MiB free |
| Disk free до установки | 277,512,503,296 B |
| Disk free после установки | 266,134,712,320 B |
| `pip check` | `No broken requirements found.` |

### Wheel SHA256

| Пакет | SHA256 wheel из pip install report |
|---|---|
| torch `2.8.0+cu128` | `0ad925202387f4e7314302a1b4f8860fa824357f9b1466d7992bf276370ebcff` |
| transformers `5.22.1` | `c940b4bf98de4f568723895f330ba1460a398bd83061b93b70238c3fe32e4389` |
| safetensors `0.8.0` | `096ec1a98435df7beb08853bb5aa9081a84f23d0adc67ed1a0a10550f608373f` |

Cached `model.safetensors` SHA256: `7e07664cf8bb677a9285a034c73920cc96853c0aebdc885e10e3b98812e3596d`.

Полный список versions/URLs/hashes всех установленных зависимостей находится в:

```text
C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\runtime-info.json
C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\pip-torch-report.json
C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\pip-transformers-report.json
C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\pip-freeze.txt
C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\pip-check.txt
```

### Exact setup commands

Выполнялись в PowerShell из `C:\Users\nikki\Downloads\absea` (здесь переменные раскрыты в фактические пути):

```powershell
$base = 'C:\Users\nikki\AppData\Local\Programs\Python\Python312\python.exe'
$root = 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder'
$python = "$root\venv\Scripts\python.exe"

& $base -m venv "$root\venv"
& $python -m pip install --report "$root\pip-torch-report.json" 'torch==2.8.0+cu128' --index-url 'https://download.pytorch.org/whl/cu128'
& $python -m pip install --report "$root\pip-transformers-report.json" 'transformers==5.22.1' 'safetensors==0.8.0'
& $python -m pip check
& $python -m pip freeze --all | Out-File -Encoding utf8 "$root\pip-freeze.txt"
```

Torch wheel получен с official PyTorch `download-r2.pytorch.org`; transformers/safetensors и их зависимости — с official PyPI/`files.pythonhosted.org`. После setup модель загружалась только локально с `HF_HUB_OFFLINE=1`, `TRANSFORMERS_OFFLINE=1`, `local_files_only=True`.

## 3. Вход и точный конфиг

Самостоятельно придуманный для task-89 текст, не взятый из corpus:

```text
В придуманном посёлке Ясный Бор библиотекарь подарил детям карту звёздного неба, и это вызвало у них восторг.
```

Aspect: `библиотекарь`. Фактический model input:

```text
В придуманном посёлке Ясный Бор <aspect>библиотекарь</aspect> подарил детям карту звёздного неба, и это вызвало у них восторг.
```

Общие параметры основных замеров:

- cached ModernBERT/mmBERT 307M: `C:\Users\nikki\AppData\Local\absea-emotion\cache\models\ru-jev\526577b4d3643b6c4796f753d76b8a197d7868b7`;
- новая `nn.Linear(768, 7)` head; существующие cached head weights не изменялись;
- batch 1, `max_length=256`, `padding="max_length"`, observed `sequence_length=256`;
- FP32 (`torch.float32`), без autocast;
- `AdamW(lr=1e-4, foreach=False)`, один step, seed 89;
- synthetic target `[0]` только для вызова backward, без label/quality interpretation;
- full-all: `gradient_checkpointing_enable({"use_reentrant": False})`; frozen/last-2 — без checkpointing;
- никаких новых моделей, corpus data или locked eval.

## 4. Exact GPU commands и JSON evidence

Каждая строка запуска ниже выполнялась как отдельный Python process. PowerShell environment перед каждым запуском:

```powershell
$env:HF_HUB_OFFLINE = '1'
$env:TRANSFORMERS_OFFLINE = '1'
$python = 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\venv\Scripts\python.exe'
$model = 'C:\Users\nikki\AppData\Local\absea-emotion\cache\models\ru-jev\526577b4d3643b6c4796f753d76b8a197d7868b7'
$results = 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\results'
```

Основные 256-token процессы:

```powershell
& $python tools/encoder_memory_smoke.py --model-dir $model --mode frozen --max-length 256 --pad-to-max-length --output "$results\frozen-seq256.json"
& $python tools/encoder_memory_smoke.py --model-dir $model --mode last-2 --max-length 256 --pad-to-max-length --output "$results\last-2-seq256.json"
& $python tools/encoder_memory_smoke.py --model-dir $model --mode full --max-length 256 --pad-to-max-length --gradient-checkpointing --output "$results\full-all-parameters-gc-seq256.json"
```

Наблюдаемые exit code всех трёх: `0`. Primary evidence:

```text
C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\results\frozen-seq256.json
C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\results\last-2-seq256.json
C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\results\full-all-parameters-gc-seq256.json
```

### Preliminary seq43 outputs и исправление full

Первые frozen/last-2/full запуски использовали `padding=True`, поэтому observed sequence length была 43. Они сохранены отдельно и **не заменяют** основной 256-token gate:

```text
results\frozen.json
results\last-2.json
results\full-all-parameters-gc-seq43.json
```

Первый full-процесс до исправления разморозил только `backbone.layers`: observed trainable был 110,335,495, embeddings/norm оставались frozen. Это был режим `all-layers-frozen-embeddings`, а не full; его память исключена из go/no-go. Наблюдаемые значения первого stdout сохранены с явной пометкой rejected/transcribed:

```text
results\all-layers-frozen-embeddings-gc-seq43.transcribed.json
```

Первоначальный `results\full-gc.json` был повторно использован до инструкции о сохранении различимых outputs; теперь он содержит corrected full-all seq43 и дублирует `full-all-parameters-gc-seq43.json`. Этот путь не используется как evidence ошибочного subset-режима.

В synthetic regression добавлен backbone parameter вне `layers`. До исправления тест дал ожидаемый RED: `22 == 38` assertion failure; после исправления `full` выставляет `requires_grad=True` для **всех** backbone parameters и head. Corrected full-all seq43 и seq256 выполнены отдельными процессами; основной seq256 имеет trainable `306,945,031`.

## 5. Tests / verification

Команды выполнялись через существующий project `.venv` без установки в него пакетов:

```powershell
& '.\.venv\Scripts\python.exe' -m pytest tests/test_encoder_memory_smoke.py -q
# 4 passed in 0.02s

& '.\.venv\Scripts\python.exe' -m pytest -q
# 60 passed, 1 skipped in 1.36s
```

Skip — существующий opt-in `tests/test_real_smoke.py` (`ABSA_REAL_SMOKE=1` не задавался). Synthetic tests не импортируют torch и проверяют aspect marking, frozen/last-2/full trainability, включая embeddings вне `layers`.

После всех GPU-процессов наблюдено:

```text
encoder_python_processes=0
nvidia-smi: 0 MiB used, 5920 MiB free
nvidia-smi compute apps: пусто
```

## 6. Ограничения / residual risks

1. Full-all без gradient checkpointing не измерялся; никаких выводов о нём нет.
2. Full-all technical step success не является GO для corpus training: peak reserved превысил reported device total и не оставил запаса.
3. Не тестировались batch > 1, другие dtypes/optimizers, новые модели, качество или macro-F1.
4. Память измерена для одного invented примера и одного AdamW step; sustained training, fragmentation и NVML/WDDM поведение вне scope.
5. Production `src/`, `config/`, README и DELIVERY-PLAN не изменялись. Изменены только `tools/encoder_memory_smoke.py`, `tests/test_encoder_memory_smoke.py` и этот отчёт; runtime evidence находится вне репозитория.
