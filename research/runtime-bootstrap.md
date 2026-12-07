# Runtime bootstrap: Ollama и nimble

Дата проверки: 2026-11-23 (Asia/Novosibirsk, UTC+07:00).  
Итог: **DONE** — официальный Ollama установлен, сервер отвечает, оба разрешённых тега доступны и прошли русский `POST /v1/systemone` smoke.

## 1. Установка и сервер

До установки CLI, процессы и API `127.0.0.1:11434` отсутствовали. Использован официальный сценарий со [страницы Ollama для Windows](https://ollama.com/download/windows):

```powershell
irm https://ollama.com/install.ps1 | iex
```

Наблюдение установщика:

```text
>>> Downloading Ollama for Windows...
>>> Installing Ollama...
>>> Install complete. Run 'ollama' from the command line.
```

Проверки:

```powershell
& "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe" --version
Invoke-RestMethod http://127.0.0.1:11434/api/version
Get-AuthenticodeSignature "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe"
```

```text
ollama version is 0.40.17
{"version":"0.40.17"}
Authenticode Status: Valid
Signer: CN=Ollama Inc., O=Ollama Inc., L=Toronto, S=Ontario, C=CA
```

Бинарник: `C:\Users\nikki\AppData\Local\Programs\Ollama\ollama.exe`. Первоначальный workaround-сервер имел PID 20416; после описанной ниже persistent cold-start проверки работает штатный `ollama.exe serve`, PID 20804. Финальный `GET /api/version` снова вернул `0.40.17`.

## 2. Загрузка только разрешённых моделей

### Проблема стандартного registry и обход через официальный хост

Первоначальная команда:

```powershell
ollama pull nimble:9b
```

завершилась без загрузки модели:

```text
Error: pull model manifest: Get "https://registry.ollama.ai/v2/library/nimble/manifests/9b": net/http: TLS handshake timeout
```

Локальный `curl` к `registry.ollama.ai` также получил connection reset, тогда как официальный `https://registry.ollama.com/v2/library/nimble/manifests/9b` вернул HTTP 200. Поэтому использован тот же официальный Ollama registry под доступным именем хоста, без стороннего зеркала:

```powershell
ollama pull registry.ollama.com/library/nimble:9b
ollama cp registry.ollama.com/library/nimble:9b nimble:9b

ollama pull registry.ollama.com/library/nimble:9b-q4_K_M
ollama cp registry.ollama.com/library/nimble:9b-q4_K_M nimble:9b-q4_K_M
```

Q8 pull завершился `success`, включая `verifying sha256 digest` и `writing manifest`. Q4 скачал model blob и записал manifest, но его CLI не завершился после записи; неотвечающий pull-процесс был остановлен без удаления данных. Наличие blob/manifest и обоих тегов затем подтверждено `list`, `show`, `/api/tags` и inference. Полные registry-имена остались локальными alias тех же двух digest; другие модели не скачивались и данные не удалялись.

## 3. Идентификация: version / list / show / digests

Команды:

```powershell
ollama list
ollama show nimble:9b
ollama show nimble:9b-q4_K_M
ollama show --modelfile nimble:9b
ollama show --modelfile nimble:9b-q4_K_M
Invoke-RestMethod http://127.0.0.1:11434/api/tags
```

Финальный `ollama list` (два уникальных digest, четыре имени из-за registry-alias):

```text
NAME                                            ID              SIZE
nimble:9b-q4_K_M                                d99f22c363ce    5.6 GB
registry.ollama.com/library/nimble:9b-q4_K_M    d99f22c363ce    5.6 GB
nimble:9b                                       6aa3fde96874    9.5 GB
registry.ollama.com/library/nimble:9b           6aa3fde96874    9.5 GB
```

| Точный тег | Manifest digest из `/api/tags` | Размер `/api/tags` | Model blob SHA-256 из `show --modelfile` | Квантование |
|---|---|---:|---|---|
| `nimble:9b` | `6aa3fde96874d5d9f03306e795016e232610aaa5f19efcb107bf9311c712ccd9` | 9 527 504 198 байт | `15d64cb733d619b7cd85b81973f3fae7d2d0387f0cb3931bd265623f4dabbc6f` | `Q8_0` |
| `nimble:9b-q4_K_M` | `d99f22c363cea449151cc473887de081b98ca98e8a29b1a8710e09da916f2c79` | 5 629 111 625 байт | `5e2219906f98ced48ef6e1bb9535a5594a842f107116a6b470408995089fa01c` | `Q4_K_M` |

Оба `ollama show` сообщают:

```text
architecture        qwen35
parameters          9.0B
context length      262144
embedding length    4096
requires            0.40.4
Capabilities        decision
Parameters          num_ctx 8194
License             Apache License 2.0
```

`/api/tags` дополнительно подтверждает `format=gguf`, `runner=llamacpp`, `capabilities=["decision"]`. Размеры и blob digest совпали с официальными manifest [`9b`](https://registry.ollama.com/v2/library/nimble/manifests/9b) и [`9b-q4_K_M`](https://registry.ollama.com/v2/library/nimble/manifests/9b-q4_K_M).

## 4. Русский `/v1/systemone` smoke

Использована схема из [официального System One API](https://docs.ollama.com/api/systemone). Для каждого тега отправлялся один безопасный read-only запрос; менялось только поле `model`:

```json
{
  "model": "nimble:9b | nimble:9b-q4_K_M",
  "state": "Отзыв: доставка была быстрой и аккуратной.",
  "questions": {
    "sentiment": {
      "type": "choice",
      "instructions": "Определи тональность отзыва о доставке.",
      "criteria": {
        "positive": "Доставка описана положительно.",
        "negative": "Доставка описана отрицательно.",
        "neutral": "Тональность нейтральная или не указана."
      }
    }
  },
  "keep_alive": "5m"
}
```

PowerShell-вызов (тело сериализовано через `ConvertTo-Json`, затем UTF-8 bytes):

```powershell
Invoke-WebRequest `
  -Uri 'http://127.0.0.1:11434/v1/systemone' `
  -Method Post `
  -ContentType 'application/json; charset=utf-8' `
  -Body $body -TimeoutSec 600 -UseBasicParsing
```

Проверка результата: HTTP 200, существует `answers.sentiment`, и `choice=positive`.

### `nimble:9b-q4_K_M`

```text
HTTP 200; elapsed_ms=41774
SMOKE_ASSERTION_OK: answers.sentiment.choice=positive
```

```json
{"model":"nimble:9b-q4_K_M","answers":{"sentiment":{"type":"choice","choice":"positive","probabilities":{"positive":0.9984865740835989,"negative":8.800702693700686e-05,"neutral":0.0014254188894641164},"confidence":0.9977298611253983}},"usage":{"input_tokens":222,"output_tokens":0}}
```

Сразу после ответа:

```text
ollama ps: SIZE=7.2 GB; PROCESSOR=42%/58% CPU/GPU; CONTEXT=8194; RUNNER=llamacpp
nvidia-smi memory.used: 4141 MiB
```

### `nimble:9b`

```text
HTTP 200; elapsed_ms=20946
SMOKE_ASSERTION_OK: answers.sentiment.choice=positive
```

```json
{"model":"nimble:9b","answers":{"sentiment":{"type":"choice","choice":"positive","probabilities":{"positive":0.9987007217693017,"negative":0.000167834715870055,"neutral":0.0011314435148282443},"confidence":0.9980510826539524}},"usage":{"input_tokens":222,"output_tokens":0}}
```

Сразу после ответа:

```text
ollama ps: SIZE=11 GB; PROCESSOR=63%/37% CPU/GPU; CONTEXT=8194; RUNNER=llamacpp
nvidia-smi memory.used: 4031 MiB
```

Это по одному вызову на тег **с загрузкой/переключением модели**, а не latency benchmark; по этим двум интервалам нельзя утверждать, что Q8 быстрее Q4. Успешный ответ на один простой пример подтверждает API и минимальную обработку русского UTF-8 state, но не качество русской классификации в целом.

## 5. CUDA failure и необходимый workaround

Первый Q8 inference с настройками установщика по умолчанию завершился HTTP 500:

```text
llama-server process has terminated: exit status 0xc0000409
CUDA error: shared object initialization failed
```

Для проверки обхода flash attention был отключён только в окружении нового серверного процесса:

```powershell
$env:OLLAMA_FLASH_ATTENTION = '0'
Start-Process `
  -FilePath "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe" `
  -ArgumentList 'serve' -WindowStyle Hidden
```

После этого оба smoke выше прошли. На том этапе это было процессное, **не постоянное пользовательское** environment-изменение. Последующая проверка ниже закрепила workaround в User scope и подтвердила его после штатного cold start; дополнительный launcher не потребовался.

### 5.1. Persistent User workaround и cold start

23.11.2026 в 23:10–23:12 (Asia/Novosibirsk) значение записано только для текущего пользователя:

```powershell
[Environment]::SetEnvironmentVariable('OLLAMA_FLASH_ATTENTION', '0', 'User')
```

Чтобы обновить окружение процессов, запускаемых через Windows shell без повторного входа, отправлено стандартное уведомление (само по себе `SetEnvironmentVariable` такого уведомления не отправляет):

```powershell
Add-Type -Namespace Win32 -Name NativeMethods -MemberDefinition '[DllImport("user32.dll", SetLastError = true, CharSet = CharSet.Auto)] public static extern IntPtr SendMessageTimeout(IntPtr hWnd, uint Msg, UIntPtr wParam, string lParam, uint fuFlags, uint uTimeout, out UIntPtr lpdwResult);'
$HWND_BROADCAST = [IntPtr]0xffff
$WM_SETTINGCHANGE = 0x001A
$SMTO_ABORTIFHUNG = 0x0002
$result = [UIntPtr]::Zero
[void][Win32.NativeMethods]::SendMessageTimeout($HWND_BROADCAST, $WM_SETTINGCHANGE, [UIntPtr]::Zero, 'Environment', $SMTO_ABORTIFHUNG, 5000, [ref]$result)
```

Отдельный новый процесс PowerShell подтвердил persistent User scope:

```powershell
[Environment]::GetEnvironmentVariable('OLLAMA_FLASH_ATTENTION', 'User')
[Environment]::GetEnvironmentVariable('OLLAMA_FLASH_ATTENTION', 'Process')
```

```text
USER_ENV=0
INHERITED_PROCESS_ENV=
PERSISTENT_USER_ASSERTION_OK
```

Пустой Process scope в уже запущенном Harness ожидаем: дочерний процесс наследует environment block родителя, а не перечитывает User registry автоматически. Поэтому сервер не запускался как дочерний процесс этого shell с ручным `$env:OLLAMA_FLASH_ATTENTION`; после broadcast использован штатный запуск через Explorer.

Перед остановкой `ollama ps` был пуст. PID 20416, его executable path, командная строка `serve` и владение listener `127.0.0.1:11434` были проверены; остановлен только этот сервер. Модели и данные не удалялись, новые модели не скачивались.

```powershell
Get-CimInstance Win32_Process -Filter 'ProcessId=20416'
Get-NetTCPConnection -LocalPort 11434 -State Listen
Stop-Process -Id 20416
Wait-Process -Id 20416 -Timeout 15 -ErrorAction SilentlyContinue
& "$env:WINDIR\explorer.exe" "$env:LOCALAPPDATA\Programs\Ollama\ollama app.exe"
Invoke-WebRequest -Uri 'http://127.0.0.1:11434/api/version' -TimeoutSec 2 -UseBasicParsing
```

```text
OLD_SERVER_STOPPED=20416
COLD_START_API_VERSION_HTTP=200
COLD_START_API_VERSION_BODY={"version":"0.40.17"}
ollama app.exe: PID 16960
ollama.exe serve: PID 20804, parent PID 16960
listener 127.0.0.1:11434: owning PID 20804
```

Новый `%LOCALAPPDATA%\Ollama\server.log` прямо подтвердил применение persistent настройки штатным app-service:

```text
server config ... OLLAMA_FLASH_ATTENTION:false
starting llama-server ... --flash-attn off
llama_context: flash_attn            = disabled
```

После cold start один раз повторён минимальный русский smoke из раздела 4 только для `nimble:9b-q4_K_M`. JSON сериализован через `ConvertTo-Json -Depth 8 -Compress`, затем передан как UTF-8 bytes:

```powershell
$body = [System.Text.Encoding]::UTF8.GetBytes($json)
Invoke-WebRequest `
  -Uri 'http://127.0.0.1:11434/v1/systemone' `
  -Method Post `
  -ContentType 'application/json; charset=utf-8' `
  -Body $body -TimeoutSec 600 -UseBasicParsing
```

Фактический компактный request JSON:

```json
{"questions":{"sentiment":{"instructions":"Определи тональность отзыва о доставке.","criteria":{"positive":"Доставка описана положительно.","negative":"Доставка описана отрицательно.","neutral":"Тональность нейтральная или не указана."},"type":"choice"}},"keep_alive":"5m","model":"nimble:9b-q4_K_M","state":"Отзыв: доставка была быстрой и аккуратной."}
```

```text
HTTP=200
ELAPSED_MS=10144
SMOKE_ASSERTION_OK: answers.sentiment.choice=positive
ollama ps: SIZE=7.2 GB; PROCESSOR=42%/58% CPU/GPU; CONTEXT=8194; RUNNER=llamacpp
```

```json
{"model":"nimble:9b-q4_K_M","answers":{"sentiment":{"type":"choice","choice":"positive","probabilities":{"positive":0.9984865740835989,"negative":8.800702693700686e-05,"neutral":0.0014254188894641164},"confidence":0.9977298611253983}},"usage":{"input_tokens":222,"output_tokens":0}}
```

Это cold-start smoke с загрузкой модели, а не latency benchmark. Persistent workaround подтверждён для текущей версии `0.40.17`; после обновления Ollama/драйвера исходный CUDA failure имеет смысл проверять отдельно, не удаляя User setting до контролируемого теста.

## 6. VRAM, RAM и эксплуатационные риски

```text
GPU: NVIDIA GeForce RTX 4050 Laptop GPU
VRAM: 6141 MiB
Driver: 621.14
RAM: 15.74 GiB total (6.55 GiB свободно при предварительном замере)
```

- Ни Q8, ни Q4 при активном `num_ctx=8194` не разместились полностью на GPU: наблюдались 11 GB и 7.2 GB total runtime size соответственно и CPU/GPU offload.
- Q8 требует заметно больше RAM при offload; на машине с 16 GB RAM это риск memory pressure при параллельных приложениях. Q4 тоже использует CPU offload, хотя его model blob меньше.
- Загрузка/выгрузка моделей и конкурентные запросы могут доминировать над временем ответа. Нужен отдельный повторяемый warm benchmark с одинаковыми запросами, а также измерение RAM/VRAM и качества на русском наборе.
- `confidence`/вероятности не являются калиброванной correctness. Один positive smoke не заменяет русскоязычный quality test.
- Использовались только локальные `http://127.0.0.1:11434` inference и официальные Ollama download/registry; облачные модели, API keys и сторонние зеркала не использовались.

Production-код не создавался и не изменялся; в репозитории добавлен только этот отчёт.
