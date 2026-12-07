# NVIDIA NIM natural-v3 input

Вход: `annotation-blind.csv` — 50 новых news-документов, 108 аспектов, нулевые пересечения с прежними pools.

SHA-256: `3be223b9ec5aead71330126324a4e52abda8d73def11f5671839f67534497ab4`.

## Полный запуск

```powershell
$env:NVIDIA_API_KEY = Read-Host 'NVIDIA API key'

.\.venv\Scripts\python.exe .\annotate_nim.py `
  --input ".\nim-input-v3\annotation-blind.csv" `
  --output-dir ".\nim-annotations-v3" `
  --timeout 300 --retries 5 --qps 1
```

## Проверка без HTTP

```powershell
.\.venv\Scripts\python.exe .\annotate_nim.py `
  --input ".\nim-input-v3\annotation-blind.csv" `
  --dry-run --limit 1
```

Результат и checkpoint будут в `nim-annotations-v3/`. После завершения будут собраны gold и сравнение P2/P3/majority против уже существующих predictions из `seven-class-independent-v3-natural-eval`.

Это LLM-разметка, не human-verified gold.
