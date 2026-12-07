# Qwen3.5 9B dev-v2 evaluation (task-159)

Дата: 2026-11-29.

## STATUS

**DONE — Qwen3.5 9B скачан, structured smoke и два dev-v2 run выполнены; candidate STOP.** Прямой Qwen и lead-created offline ensemble хуже Nimble P3 document. Legacy regression не запускался, reserve/training не использовались. Production default P2/systemone не изменён.

## DOWNLOAD / RUNTIME

- Official pull: `qwen3.5:9b`, job `pwsh-c64224c86ce549be`, exit `0`.
- Installed digest: `56671c2ab9385f9cfcb404638e32cd62d88e3501d44822208363c010179a3c90`.
- Size: `6 550 825 550 bytes`, Q4_K_M, context `262 144`, capabilities `completion, vision, tools, thinking`.
- Structured `/api/chat` smoke: `think=false`, JSON schema; на явно радостном примере вернулся `{"confidence":0.95,"emotion":"joy"}`.
- Первый pull attempt не начал скачивание из-за `ollama` вне PATH; повтор запущен полным путём `C:\Users\nikki\AppData\Local\Programs\Ollama\ollama.exe`.

Добавлен opt-in `src/absa_emotion/ollama_chat.py` и CLI `--transport {systemone,ollama-chat}`. Strict JSON schema/validation, `think=false`, `stream=false`, `temperature=0`, `seed=42`, `num_predict=64`, max-3 retry/backoff. Default `systemone` и P2 не изменены. Confidence — model-reported uncalibrated; ECE вычислен, но не сопоставим напрямую с provider-calibrated Nimble confidence.

## TESTS / RUNS

Полный offline suite после adapter: **278 passed, 1 skipped**.

Два обязательных run на frozen dev-v2 candidates с dedup, 80/80 documents, оба analyze и benchmark exit `0`, без fallback:

| Variant | Wall time, ms | Accuracy | Supported macro-F1 | ECE |
|---|---:|---:|---:|---:|
| Qwen P2 sentence | 310 593.013 | 0.514019 | 0.329164 | 0.433178 |
| Qwen P3 document | 304 240.070 | 0.532710 | 0.399440 | 0.413084 |

Aspect exact/overlap F1 обоих: `0.995434`.

Nimble reference:

- P2 sentence `0.535488`;
- P2 document `0.561031`;
- P3 document `0.589337`.

Qwen P3 per-class F1: joy `0.571429`, sadness `0.400000`, fear `0.307692`, anger `0.444444`, surprise `0`, neutral `0.673077`; disgust gold support=`0`, predicted=`4`.

## LEAD-CREATED OFFLINE ENSEMBLE

После прямых результатов lead выполнил одну заранее описанную offline majority проверку: Nimble P2 document + Nimble P3 document + Qwen P3 document. Majority ≥2, all-distinct fallback Nimble P3, confidence = mean supporters. Это не посторонний artifact и не новый inference.

| Variant | Accuracy | Supported macro-F1 | ECE |
|---|---:|---:|---:|
| **Nimble P2/P3 + Qwen majority** | 0.654206 | **0.560937** | 0.187677 |

Ensemble также ниже Nimble P3 document `0.589337` и незначительно ниже Nimble P2 document `0.561031`. Поэтому legacy regression не выполнялся, candidate promotion нет.

## VERDICT

**STOP:** Qwen3.5 9B не продвигать ни отдельно, ни в этом ensemble. Оставить model installed и opt-in transport доступным, но production candidate остаётся Nimble P2/P3 document. Нет final/all-seven claim; dev-v2 уже использовался для сравнений.

Dataset research параллельно не нашёл подходящего RU/multilingual corpus с `disgust + aspect spans + news + human labels` в проверенных первичных источниках; `RuWarBlog-EPT` не соответствует aspect/news/human-gold требованиям.

## OUTPUTS

- Root: `C:\Users\nikki\AppData\Local\absea-emotion\cache\qwen35-dev-r11`.
- P2: `p2-sentence/{predictions.jsonl,mentions.csv,run-meta.json,benchmark-report.json}`.
- P3: `p3-document/{predictions.jsonl,mentions.csv,run-meta.json,benchmark-report.json}`.
- Lead-created ensemble: `ensemble/{predictions.jsonl,run-meta.json,benchmark-report.json}`.
- Transport report: `research/ollama-chat-transport.md`.
- Independent review: `research/qwen35-dev-independent-review.md`.

## LIMITATIONS

Один run на вариант, dev-v2 single annotator, disgust support=0, model confidence uncalibrated. Полная стоимость online ensemble не измерена. Новые prompt/model variants после результата не добавлялись.
