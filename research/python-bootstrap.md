# Python bootstrap

Дата проверки: **2026-11-23 23:43:52 (UTC+07:00, Asia/Novosibirsk)**.  
Рабочая директория: `C:\Users\nikki\Downloads\absea`.  
Итог: **DONE** — установлен официальный per-user Python 3.12.10, создан project `.venv`, проверены Python, pip и модуль `venv`.

## Область и ограничения

- Установлен только Python runtime и его bundled pip; Git не устанавливался.
- Проектные зависимости не устанавливались. В `.venv` после создания присутствует только `pip==25.0.1`.
- Production-код не создавался и не изменялся.
- Установка выполнена для текущего пользователя (`InstallAllUsers=0`), без системной установки.

## Источник и проверка установщика

`winget` в исходном окружении не найден (`Get-Command winget` завершился `CommandNotFoundException`; стандартный alias также отсутствует), поэтому использован официальный Windows installer Python Software Foundation:

- URL: <https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe>
- Скачанный файл: `C:\Users\nikki\AppData\Local\Temp\absea-python-bootstrap\python-3.12.10-amd64.exe`
- Размер: `26 964 224` байт
- Локально вычисленный SHA-256: `67B5635E80EA51072B87941312D00EC8927C4DB9BA18938F7AD2D27B328B95FB`
- `Get-AuthenticodeSignature`: `Valid`
- Подписант: `CN=Python Software Foundation, O=Python Software Foundation, L=Beaverton, S=Oregon, C=US`
- Thumbprint сертификата: `DE01DAAE82D04F466A576E178F6B07A839238953`

Команда скачивания и проверки:

```powershell
$downloadDir = Join-Path $env:TEMP 'absea-python-bootstrap'
New-Item -ItemType Directory -Path $downloadDir -Force | Out-Null
$installer = Join-Path $downloadDir 'python-3.12.10-amd64.exe'
Invoke-WebRequest `
  -Uri 'https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe' `
  -OutFile $installer -UseBasicParsing -TimeoutSec 300
Get-FileHash -LiteralPath $installer -Algorithm SHA256
Get-AuthenticodeSignature -LiteralPath $installer
```

## Установка

Фактические аргументы установщика:

```powershell
$installDir = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312'
$arguments = @(
  '/quiet',
  'InstallAllUsers=0',
  "TargetDir=$installDir",
  'Include_pip=1',
  'Include_launcher=0',
  'PrependPath=1',
  'Include_test=0',
  'Include_doc=0',
  'Shortcuts=0'
)
$process = Start-Process -FilePath $installer -ArgumentList $arguments -Wait -PassThru
$process.ExitCode
```

Наблюдаемый результат:

```text
INSTALLER_EXIT_CODE=0
PythonExists : True
PipExists    : True
```

`PrependPath=1` — штатная настройка официального installer, добавившая Python в User `PATH`. Никаких других глобальных настроек вручную не менялось.

## Пути

| Компонент | Путь |
|---|---|
| Базовая установка | `C:\Users\nikki\AppData\Local\Programs\Python\Python312` |
| Базовый Python | `C:\Users\nikki\AppData\Local\Programs\Python\Python312\python.exe` |
| Базовый pip | `C:\Users\nikki\AppData\Local\Programs\Python\Python312\Scripts\pip.exe` |
| Project venv | `C:\Users\nikki\Downloads\absea\.venv` |
| Venv Python | `C:\Users\nikki\Downloads\absea\.venv\Scripts\python.exe` |
| Venv pip | `C:\Users\nikki\Downloads\absea\.venv\Scripts\pip.exe` |

## Создание `.venv`

До создания `.venv` отсутствовал. Команда не перезаписывала существующие данные:

```powershell
& 'C:\Users\nikki\AppData\Local\Programs\Python\Python312\python.exe' -m venv .venv
```

Проверка модуля и изоляции:

```powershell
& 'C:\Users\nikki\AppData\Local\Programs\Python\Python312\python.exe' -c "import sys, venv; print('executable=' + sys.executable); print('version=' + sys.version); print('venv_module=' + venv.__file__)"
& 'C:\Users\nikki\Downloads\absea\.venv\Scripts\python.exe' -c "import sys; print('executable=' + sys.executable); print('prefix=' + sys.prefix); print('base_prefix=' + sys.base_prefix); print('is_venv=' + str(sys.prefix != sys.base_prefix))"
```

```text
Python 3.12.10
executable=C:\Users\nikki\AppData\Local\Programs\Python\Python312\python.exe
version=3.12.10 (tags/v3.12.10:0cc8128, Apr  8 2025, 12:21:36) [MSC v.1943 64 bit (AMD64)]
venv_module=C:\Users\nikki\AppData\Local\Programs\Python\Python312\Lib\venv\__init__.py
executable=C:\Users\nikki\Downloads\absea\.venv\Scripts\python.exe
prefix=C:\Users\nikki\Downloads\absea\.venv
base_prefix=C:\Users\nikki\AppData\Local\Programs\Python\Python312
is_venv=True
```

`.venv\pyvenv.cfg` подтверждает `include-system-site-packages = false` и `version = 3.12.10`.

## Финальные проверки

Перед bare `python`/`pip` в уже запущенном Harness процессе `PATH` был обновлён только для этого процесса из Machine/User environment и каталогов новой установки: исходный процесс унаследовал старый `PATH` до установки. Это не дополнительное persistent-изменение. User `PATH` installer уже содержит:

```text
C:\Users\nikki\AppData\Local\Programs\Python\Python312\Scripts\;
C:\Users\nikki\AppData\Local\Programs\Python\Python312\;
C:\Users\nikki\AppData\Local\Microsoft\WindowsApps;
C:\Users\nikki\AppData\Local\Programs\Ollama
```

Команды и фактический вывод (все завершились успешно):

```powershell
python --version
pip --version
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -m pip --version
.\.venv\Scripts\python.exe -m pip list --format=freeze
```

```text
Python 3.12.10
pip 25.0.1 from C:\Users\nikki\AppData\Local\Programs\Python\Python312\Lib\site-packages\pip (python 3.12)
Python 3.12.10
pip 25.0.1 from C:\Users\nikki\Downloads\absea\.venv\Lib\site-packages\pip (python 3.12)
pip==25.0.1
```

Дополнительно базовый interpreter и pip были проверены напрямую:

```powershell
& 'C:\Users\nikki\AppData\Local\Programs\Python\Python312\python.exe' --version
& 'C:\Users\nikki\AppData\Local\Programs\Python\Python312\python.exe' -m pip --version
```

```text
Python 3.12.10
pip 25.0.1 from C:\Users\nikki\AppData\Local\Programs\Python\Python312\Lib\site-packages\pip (python 3.12)
```

Проверка `Get-Command git` после установки вернула `not found`; Git этой задачей не устанавливался.

## Риски и последующие шаги

1. Для команд в текущем уже открытом терминале может понадобиться обновить `PATH` или открыть новый терминал; абсолютные пути выше работают независимо от этого.
2. Зафиксирована версия `3.12.10`; обновление patch-версии и проверка совместимости будущих проектных зависимостей выполняются отдельным решением.
3. `.venv` содержит только bundled pip. Установка `pyproject`-зависимостей намеренно не выполнялась.
4. Установщик оставлен во временном каталоге пользователя для воспроизводимой проверки подписи/SHA-256; данные проекта не удалялись.
