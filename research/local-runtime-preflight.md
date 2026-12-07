# Local Ollama runtime preflight (R11)

Дата: 2026-11-29.

## Observed local state

- Ollama API `http://127.0.0.1:11434` доступен; работают `ollama app.exe` и `ollama.exe serve`.
- Установлены только Nimble Q4/Q8:
  - `nimble:9b-q4_K_M`, digest `d99f22c363cea449151cc473887de081b98ca98e8a29b1a8710e09da916f2c79`, 5 629 111 625 bytes, Q4_K_M, family `qwen35`, capability `decision`.
  - `nimble:9b`, digest `6aa3fde96874d5d9f03306e795016e232610aaa5f19efcb107bf9311c712ccd9`, 9 527 504 198 bytes, Q8_0, capability `decision`.
- GPU: NVIDIA GeForce RTX 4050 Laptop GPU, 6 141 MiB total, 0 MiB used на момент проверки.
- RAM: 16 509 248 KB visible, 7 965 184 KB free.
- Диск C:: 258 327 945 216 bytes free.

## Official registry evidence

- [Qwen3.5 official Ollama library](https://ollama.com/library/qwen3.5): `qwen3.5:9b` существует, tag latest, 6.6–7.6 GB, 256K context, Text+Image; `/api/chat` показан в официальном примере.
- [Qwen3 official Ollama library](https://ollama.com/library/qwen3): fallback `qwen3:8b`, 5.2 GB, 40K context.

Qwen3.5 9B не помещается полностью в 6.14 GiB VRAM; ожидается partial CPU/GPU offload. Свободного диска достаточно. RAM может стать ограничением при длинном KV-context, поэтому первый benchmark — короткие новости с текущими contexts.

## Pull attempts

1. Job `pwsh-562d409fdc2149d6`: завершился exit 1 до скачивания — `ollama` не найден в PATH.
2. Найден фактический executable: `C:\Users\nikki\AppData\Local\Programs\Ollama\ollama.exe`.
3. Запущен job `pwsh-c64224c86ce549be`: `ollama.exe pull qwen3.5:9b`.

Фактический digest и structured `/api/chat` ещё требуют проверки после скачивания. Никакого production/inference changes на момент preflight.
