# NVIDIA NIM annotation input

Готовый вход: `annotation-blind.csv` — 50 документов, 71 аспект, source `seven-class-test-reserve-v2`.

SHA-256: `4f3c767edd219ffbd4247f0633579541111bd1df283a4bb648879df57c3c4029`.

## Запуск из корня проекта

```powershell
$env:NVIDIA_API_KEY = Read-Host 'NVIDIA API key'

.\.venv\Scripts\python.exe .\annotate_nim.py `
  --input ".\nim-input\annotation-blind.csv" `
  --output-dir ".\nim-annotations" `
  --qps 1
```

## Проверка без HTTP и ключа

```powershell
.\.venv\Scripts\python.exe .\annotate_nim.py `
  --input ".\nim-input\annotation-blind.csv" `
  --dry-run --limit 1
```

## Smoke на одной строке

```powershell
.\.venv\Scripts\python.exe .\annotate_nim.py `
  --input ".\nim-input\annotation-blind.csv" `
  --output-dir ".\nim-annotations" `
  --limit 1 --qps 1
```

## Полный rerun/resume

Повторите ту же команду. `nim-annotations/checkpoint.json` позволяет продолжить после остановки без повторных API-запросов для уже размеченных строк.

Это LLM-разметка, не human-verified gold. Исходный CSV не изменяется.
