# Аудит локальной среды Windows и Ollama

Дата основного снимка: **2026-11-23 15:20–15:25 (UTC+07:00)**.  
Рабочая директория всех команд: `C:\Users\nikki\Downloads\absea`.  
Метод: только read-only команды Windows/PowerShell и `nvidia-smi`; программы и модели не устанавливались и не скачивались, системная конфигурация не изменялась.

## Краткий результат

| Область | Подтверждённый результат |
|---|---|
| Windows | Майкрософт Windows 10 Pro, `10.0.19045`, build `19045`, 64-bit |
| CPU | 12th Gen Intel Core i5-12450H; 8 физических ядер, 12 логических процессоров; CIM MaxClockSpeed = 2000 MHz |
| RAM | 15.74 GiB доступно ОС всего; 7.25 GiB свободно на `2026-11-23T15:24:54.7322143+07:00` (значение свободной памяти динамическое) |
| NVIDIA GPU | GeForce RTX 4050 Laptop GPU; driver `621.14`; 6141 MiB VRAM всего, 5920 MiB свободно в момент запроса; CUDA UMD Version `13.5` |
| Другой GPU | Intel UHD Graphics; CIM driver `31.0.101.3688` |
| Ollama | Не обнаружена в `PATH`, стандартных путях, uninstall-реестре, службах и процессах; listener TCP `11434` отсутствует; версия недоступна |
| `nimble:9b` | Manifest в стандартном каталоге Ollama не найден; стандартный каталог моделей отсутствует. Наличие модели не подтверждено; `ollama list` недоступен без CLI |
| Python | `python`, `python3`, `py` не найдены в `PATH`; стандартные установки, aliases и PythonCore-реестр не обнаружены; версия недоступна |
| Git | `git` не найден в `PATH` и проверенных стандартных путях; версия недоступна |
| Рабочая директория | Существует и доступна. До создания этого отчёта была пуста; локальный `.git` отсутствовал. Git-статус не проверен из-за отсутствия CLI |

**Практический вывод:** машина имеет NVIDIA GPU с примерно 6 GiB VRAM, но Ollama, Python и Git не обнаружены в текущей стандартной среде. Запуск локального пайплайна с `nimble:9b` пока не подтверждён.

## 1. Windows, CPU, RAM и GPU

### Команда

```powershell
Get-CimInstance Win32_OperatingSystem | Select-Object Caption,Version,BuildNumber,OSArchitecture,TotalVisibleMemorySize,FreePhysicalMemory | Format-List
Get-CimInstance Win32_Processor | Select-Object Name,NumberOfCores,NumberOfLogicalProcessors,MaxClockSpeed | Format-List
Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion,AdapterRAM | Format-List
```

### Наблюдаемый вывод

```text
Caption                : Майкрософт Windows 10 Pro
Version                : 10.0.19045
BuildNumber            : 19045
OSArchitecture         : 64-разрядная
TotalVisibleMemorySize : 16509248
FreePhysicalMemory     : 7828308

Name                      : 12th Gen Intel(R) Core(TM) i5-12450H
NumberOfCores             : 8
NumberOfLogicalProcessors : 12
MaxClockSpeed             : 2000

Name          : NVIDIA GeForce RTX 4050 Laptop GPU
DriverVersion : 32.0.16.2114
AdapterRAM    : 4293918720

Name          : Intel(R) UHD Graphics
DriverVersion : 31.0.101.3688
AdapterRAM    : 1073741824
```

`AdapterRAM` из CIM не использован как итоговый объём VRAM NVIDIA: для этой видеокарты `nvidia-smi` сообщил 6141 MiB. Сырые значения CIM сохранены выше без подмены.

Для согласованного по времени показателя RAM выполнена команда:

```powershell
$os = Get-CimInstance Win32_OperatingSystem
[pscustomobject]@{ Timestamp = Get-Date -Format o; TotalVisibleMemorySizeKiB = $os.TotalVisibleMemorySize; FreePhysicalMemoryKiB = $os.FreePhysicalMemory; TotalRAMGiB = [math]::Round($os.TotalVisibleMemorySize / 1MB, 2); FreeRAMGiB = [math]::Round($os.FreePhysicalMemory / 1MB, 2) } | Format-List
```

Вывод:

```text
Timestamp                 : 2026-11-23T15:24:54.7322143+07:00
TotalVisibleMemorySizeKiB : 16509248
FreePhysicalMemoryKiB     : 7605444
TotalRAMGiB               : 15,74
FreeRAMGiB                : 7,25
```

Промежуточный пересчёт в другой момент показал `FreeRAMGiB = 7,22`; это подтверждает динамичность свободной памяти. В сводке использован согласованный снимок `15:24:54`.

### Команда NVIDIA

```powershell
nvidia-smi
nvidia-smi --query-gpu=name,driver_version,memory.total,memory.used,memory.free,utilization.gpu --format=csv,noheader
```

Ключевые строки первого вывода:

```text
Mon Nov 23 15:20:26 2026
NVIDIA-SMI 621.14                 KMD Version: 621.14        CUDA UMD Version: 13.5
NVIDIA GeForce RTX 4050 ...  WDDM
0MiB /   6141MiB |      0%      Default
```

Точный вывод query-команды:

```text
NVIDIA GeForce RTX 4050 Laptop GPU, 621.14, 6141 MiB, 0 MiB, 5920 MiB, 0 %
```

`CUDA UMD Version` — сведение драйвера, а не доказательство установки CUDA Toolkit.

## 2. Доступность CLI

### Команда

```powershell
'ollama','python','python3','py','git','nvidia-smi' | ForEach-Object { $command = Get-Command $_ -ErrorAction SilentlyContinue; [pscustomobject]@{ Name = $_; Found = [bool]$command; Source = if ($command) { $command.Source } else { $null }; Version = if ($command) { $command.Version } else { $null } } } | Format-Table -AutoSize
```

### Вывод

```text
Name       Found Source                             Version
----       ----- ------                             -------
ollama     False
python     False
python3    False
py         False
git        False
nvidia-smi  True C:\WINDOWS\system32\nvidia-smi.exe  10.0.10011.16384
```

Отсутствие в `PATH` само по себе не доказывает отсутствие установки, поэтому выполнены дополнительные проверки ниже.

## 3. Стандартные пути и uninstall-реестр

### Команда

```powershell
$paths = [ordered]@{
  OllamaLocalPrograms = "$env:LOCALAPPDATA\Programs\Ollama\ollama.exe"
  OllamaLocal = "$env:LOCALAPPDATA\Ollama\ollama.exe"
  OllamaProgramFiles = "$env:ProgramFiles\Ollama\ollama.exe"
  GitProgramFiles = "$env:ProgramFiles\Git\cmd\git.exe"
  GitProgramFilesX86 = "${env:ProgramFiles(x86)}\Git\cmd\git.exe"
  PythonLauncher = "$env:WINDIR\py.exe"
  AnacondaPython = "$env:USERPROFILE\anaconda3\python.exe"
  MinicondaPython = "$env:USERPROFILE\miniconda3\python.exe"
}
$paths.GetEnumerator() | ForEach-Object { [pscustomobject]@{ Check = $_.Key; Path = $_.Value; Exists = Test-Path -LiteralPath $_.Value -PathType Leaf } } | Format-Table -AutoSize
$uninstallPaths = 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*','HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*','HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*'
Get-ItemProperty $uninstallPaths -ErrorAction SilentlyContinue | Where-Object { $_.DisplayName -match 'Ollama|Python|Git' } | Select-Object DisplayName,DisplayVersion,Publisher,InstallLocation | Format-List
```

### Вывод

```text
Check               Path                                                    Exists
-----               ----                                                    ------
OllamaLocalPrograms C:\Users\nikki\AppData\Local\Programs\Ollama\ollama.exe  False
OllamaLocal         C:\Users\nikki\AppData\Local\Ollama\ollama.exe           False
OllamaProgramFiles  C:\Program Files\Ollama\ollama.exe                       False
GitProgramFiles     C:\Program Files\Git\cmd\git.exe                         False
GitProgramFilesX86  C:\Program Files (x86)\Git\cmd\git.exe                   False
PythonLauncher      C:\WINDOWS\py.exe                                        False
AnacondaPython      C:\Users\nikki\anaconda3\python.exe                      False
MinicondaPython     C:\Users\nikki\miniconda3\python.exe                     False
```

Фильтр uninstall-реестра по `Ollama|Python|Git` не вернул записей (пустой вывод). Это не исключает portable/custom установки вне проверенных расположений.

Дополнительная проверка Python:

```powershell
$pythonCorePaths = 'HKLM:\SOFTWARE\Python\PythonCore','HKCU:\SOFTWARE\Python\PythonCore'
$rows = foreach ($path in $pythonCorePaths) { [pscustomobject]@{ RegistryPath = $path; Exists = Test-Path -LiteralPath $path } }
$rows | Format-Table -AutoSize
$aliases = "$env:LOCALAPPDATA\Microsoft\WindowsApps\python.exe","$env:LOCALAPPDATA\Microsoft\WindowsApps\python3.exe"
$aliases | ForEach-Object { [pscustomobject]@{ Path = $_; Exists = Test-Path -LiteralPath $_ -PathType Leaf } } | Format-Table -AutoSize
```

Вывод:

```text
RegistryPath                     Exists
------------                     ------
HKLM:\SOFTWARE\Python\PythonCore  False
HKCU:\SOFTWARE\Python\PythonCore  False

Path                                                           Exists
----                                                           ------
C:\Users\nikki\AppData\Local\Microsoft\WindowsApps\python.exe   False
C:\Users\nikki\AppData\Local\Microsoft\WindowsApps\python3.exe  False
```

Первая вспомогательная версия этой Python-проверки содержала `foreach (...) { ... } | Format-Table` и завершилась `ParserError` / `EmptyPipeElement` в Windows PowerShell 5.1. Она не дала фактов; выше приведена исправленная успешно выполненная команда.

## 4. Ollama и `nimble:9b`

### Команда

```powershell
$service = Get-Service -Name 'ollama' -ErrorAction SilentlyContinue
[pscustomobject]@{ Check = 'Ollama service'; Found = [bool]$service; Status = if ($service) { $service.Status } else { $null } } | Format-List
$processes = @(Get-Process -Name 'ollama','ollama app' -ErrorAction SilentlyContinue)
[pscustomobject]@{ Check = 'Ollama processes'; Count = $processes.Count; Names = ($processes.ProcessName -join ', ') } | Format-List
$listeners = @(Get-NetTCPConnection -LocalPort 11434 -State Listen -ErrorAction SilentlyContinue)
[pscustomobject]@{ Check = 'TCP 11434 listeners'; Count = $listeners.Count; OwningProcesses = ($listeners.OwningProcess -join ', ') } | Format-List
[pscustomobject]@{
  OllamaHost = $env:OLLAMA_HOST
  OllamaModels = $env:OLLAMA_MODELS
  DefaultModelsDirectoryExists = Test-Path -LiteralPath "$env:USERPROFILE\.ollama\models" -PathType Container
  Nimble9bManifestExists = Test-Path -LiteralPath "$env:USERPROFILE\.ollama\models\manifests\registry.ollama.ai\library\nimble\9b" -PathType Leaf
} | Format-List
```

### Вывод

```text
Check  : Ollama service
Found  : False
Status :

Check : Ollama processes
Count : 0
Names :

Check           : TCP 11434 listeners
Count           : 0
OwningProcesses :

OllamaHost                   :
OllamaModels                 :
DefaultModelsDirectoryExists : False
Nimble9bManifestExists       : False
```

Следовательно:

- CLI Ollama недоступен, поэтому `ollama --version` и `ollama list` не выполнялись.
- Локальный API на стандартном порту не обнаружен, поэтому API-запрос списка моделей не выполнялся.
- `C:\Users\nikki\.ollama\models\manifests\registry.ollama.ai\library\nimble\9b` не существует.
- Никакие `ollama pull`, установщики или сетевые загрузки не запускались.

## 5. Git и состояние рабочей директории

### Команды

```powershell
Get-Location
git rev-parse --show-toplevel
git --no-optional-locks status --short --branch
```

### Результат

`Get-Location` вернул:

```text
C:\Users\nikki\Downloads\absea
```

Обе Git-команды завершились с ошибкой `CommandNotFoundException`; итоговый exit code команды = `1`:

```text
git : Имя "git" не распознано как имя командлета, функции, файла сценария или выполняемой программы.
```

Дополнительная команда:

```powershell
Get-Date -Format o
Get-Item -LiteralPath . | Select-Object FullName,Attributes,CreationTime,LastWriteTime | Format-List
[pscustomobject]@{ DotGitExists = Test-Path -LiteralPath .git; ResearchDirectoryExists = Test-Path -LiteralPath research -PathType Container; AuditFileExists = Test-Path -LiteralPath research\environment-audit.md -PathType Leaf } | Format-List
Get-ChildItem -Force | Select-Object Mode,Length,LastWriteTime,Name | Format-Table -AutoSize
```

Вывод:

```text
2026-11-23T15:20:30.5637966+07:00

FullName      : C:\Users\nikki\Downloads\absea
Attributes    : Directory
CreationTime  : 23.11.2026 14:57:10
LastWriteTime : 23.11.2026 14:57:10

DotGitExists            : False
ResearchDirectoryExists : False
AuditFileExists         : False
```

`Get-ChildItem -Force` вернул пустой вывод: на тот момент директория была пуста. После этого для требуемого результата созданы `research\` и данный файл. Из-за отсутствия Git CLI нельзя подтвердить принадлежность к родительскому репозиторию или чистоту Git working tree.

## Подтверждено

- ОС, CPU, объём RAM и NVIDIA GPU перечислены выше по фактическим локальным командам.
- NVIDIA driver виден в CIM и `nvidia-smi`; итоговая VRAM подтверждена `nvidia-smi` (6141 MiB), а не несовпадающим полем CIM `AdapterRAM`.
- В текущем процессе `ollama`, `python`, `python3`, `py` и `git` не разрешаются через `PATH`.
- Проверенные стандартные исполняемые файлы, записи реестра, служба/процессы Ollama, порт `11434` и стандартный manifest `nimble:9b` не обнаружены.
- Рабочая директория существует; на момент начального осмотра не содержала `.git` и была пуста.

## Неизвестно / не доказано

- Не доказано абсолютное отсутствие portable/custom установок Ollama, Python или Git в произвольных каталогах, на других дисках или в нестандартном окружении пользователя.
- Версии Ollama, Python и Git неизвестны, поскольку соответствующие исполняемые файлы не найдены.
- Не проверена модель в нестандартном `OLLAMA_MODELS`, на удалённом Ollama server или в другом пользовательском профиле. В текущем процессе `OLLAMA_HOST` и `OLLAMA_MODELS` пусты.
- Не подтверждено наличие `nimble:9b` командой `ollama list`; её выполнение невозможно без доступного CLI/API.
- Размер, квантование и фактические требования `nimble:9b` не проверялись; нельзя утверждать, что модель поместится в 6141 MiB VRAM.
- Наличие CUDA Toolkit, Python-пакетов и пригодность конкретного ML-стека не проверялись.
- Git-репозиторий в родительском каталоге и чистота рабочего дерева неизвестны.

## Риски и следующий шаг

1. **Риск нехватки VRAM:** доступно 6141 MiB всего; для 9B-модели это может быть ограничением в зависимости от квантования, контекста и overhead. До загрузки нужно проверить фактический размер конкретной модели.
2. **Риск отсутствия инструментов:** Ollama, Python и Git не обнаружены в стандартной среде, поэтому следующий этап пайплайна может остановиться на запуске команд.
3. **Риск ложного вывода об отсутствии:** проверка не была полным сканированием всех дисков; нестандартные установки остаются неизвестными.
4. **Свободная RAM и VRAM изменяются:** значения являются моментальным снимком, а не гарантией на момент инференса.

Если эти компоненты нужны следующему этапу, рекомендуемый следующий шаг — **отдельно, с разрешения пользователя**, установить официальные Ollama, Git for Windows и поддерживаемый Python 3, открыть новый PowerShell и повторить:

```powershell
ollama --version
python --version
git --version
ollama list
```

Только после отдельного разрешения на скачивание модели:

```powershell
ollama pull nimble:9b
ollama show nimble:9b
```

После установки/загрузки повторить аудит VRAM и подтвердить модель через `ollama list`/`ollama show`; в рамках текущей задачи эти действия не выполнялись.
