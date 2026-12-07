# Nimble QLoRA — что скачать вручную

Дата: 2026-12-01. Фоновый загрузчик остановлен, чтобы не дублировать трафик.

## Что уже скачано

| Артефакт | Путь | Состояние |
|---|---|---|
| Bespoke-Nimble-9B adapter | `C:\Users\nikki\AppData\Local\absea-emotion\cache\models\bespoke-nimble-9b` | **ГОТОВО**, 184.3 MB (20 файлов) |
| Qwen3.5-9B base | `C:\Users\nikki\AppData\Local\absea-emotion\cache\models\qwen3.5-9b` | config + tokenizer есть; **4 safetensors shard не скачаны** (частично: 3.4 GB из 18.4 GB в `.part`) |

## Нужные файлы (base)

Репозиторий: **Qwen/Qwen3.5-9B**
Ревизия (обязательно pin): **`c202236235762e1c871ad0ccb60c8ee5ba337b9a`**

Четыре файла (все обязательны):

```text
model.safetensors-00001-of-00004.safetensors   5 276 436 216 байт
model.safetensors-00002-of-00004.safetensors   5 335 161 512 байт
model.safetensors-00003-of-00004.safetensors   5 368 717 440 байт
model.safetensors-00004-of-00004.safetensors   3 325 995 712 байт
```

Плюс уже скачанные `model.safetensors.index.json`, `config.json`, tokenizer и chat template.

Прямые ссылки (по одной на shard):

```text
https://huggingface.co/Qwen/Qwen3.5-9B/resolve/c202236235762e1c871ad0ccb60c8ee5ba337b9a/model.safetensors-00001-of-00004.safetensors
https://huggingface.co/Qwen/Qwen3.5-9B/resolve/c202236235762e1c871ad0ccb60c8ee5ba337b9a/model.safetensors-00002-of-00004.safetensors
https://huggingface.co/Qwen/Qwen3.5-9B/resolve/c202236235762e1c871ad0ccb60c8ee5ba337b9a/model.safetensors-00003-of-00004.safetensors
https://huggingface.co/Qwen/Qwen3.5-9B/resolve/c202236235762e1c871ad0ccb60c8ee5ba337b9a/model.safetensors-00004-of-00004.safetensors
```

Зеркало (тот же контент, если основной домен тормозит):

```text
https://hf-mirror.com/Qwen/Qwen3.5-9B/resolve/c202236235762e1c871ad0ccb60c8ee5ba337b9a/model.safetensors-0000N-of-00004.safetensors
```

## Куда положить

```text
C:\Users\nikki\AppData\Local\absea-emotion\cache\models\qwen3.5-9b\
```

Имя файла должно быть точным, без `.part`. Мои `.part`-файлы можно удалить.

## Проверка после скачивания

```powershell
$root = 'C:\Users\nikki\AppData\Local\absea-emotion\cache\models\qwen3.5-9b'
Get-ChildItem $root -Filter 'model*.safetensors' |
  Select-Object Name, @{n='MB';e={[math]::Round($_.Length/1MB,1)}}
```

Ожидается 4 файла: 5031.4 / 5082.0 / 5120.0 / 3170.6 MB. Сумма — 19 306 216 416 байт (совпадает с `metadata.total_size` в `model.safetensors.index.json`).

## Проверка целостности

Официальные SHA-256 (LFS oids) берутся из:

```text
https://huggingface.co/api/models/Qwen/Qwen3.5-9B/revision/c202236235762e1c871ad0ccb60c8ee5ba337b9a
```

Для каждого `siblings[].rfilename`, оканчивающегося на `.safetensors`, поле `lfs.sha256` — искомый хеш.

Проверка локально:

```powershell
Get-FileHash -Algorithm SHA256 'C:\Users\nikki\AppData\Local\absea-emotion\cache\models\qwen3.5-9b\model.safetensors-00001-of-00004.safetensors'
```

## После скачивания

```powershell
$env:PYTHONUTF8='1'
& 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\venv\Scripts\python.exe' `
  -m tools.train_nimble_qlora `
  --output 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\nimble-qlora-five-class'
```

Это один smoke step (NF4 QLoRA + BF16 autocast, released v2 candidate-token contract). Только если он даст `SMOKE_PASS`, запускается fit:

```powershell
& 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\venv\Scripts\python.exe' `
  -m tools.train_nimble_qlora `
  --fit `
  --output 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\nimble-qlora-five-class'
```

## Альтернатива: официальный клиент

Если curl/браузер удобнее, официальный загрузчик сам докачает и проверит хеши:

```powershell
& 'C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\venv\Scripts\python.exe' -c @"
from huggingface_hub import snapshot_download
snapshot_download(repo_id='Qwen/Qwen3.5-9B',
                  revision='c202236235762e1c871ad0ccb60c8ee5ba337b9a',
                  local_dir=r'C:\Users\nikki\AppData\Local\absea-emotion\cache\models\qwen3.5-9b',
                  max_workers=2)
"@
```

`HF_TOKEN` в переменной окружения ускоряет и снимает rate limits для анонимных запросов.

## Важно

- Веса нужны **только для дообучения**. Production inference остаётся на локальном Ollama `nimble:9b-q4_K_M` (GGUF).
- NF4 QLoRA training не равен Q4_K_M GGUF inference: после обучения потребуется merge + конвертация и отдельная проверка SystemOne.
- Данные для обучения прежние: 429 fit rows, `fear` всего 2. Даже успешный технический запуск не гарантирует macro-F1.
