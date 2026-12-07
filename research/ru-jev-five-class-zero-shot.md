# Stock RU-JEV zero-shot с пятью классами

Дата: 2026-12-01.

## STATUS

**DONE — stock RU-JEV без дообучения прогнан на dev-v2 с пятью классами.** Результат слабый: **supported macro-F1 = `0.164851`**, все пять классов поддержаны.

Это отдельный zero-shot typed-choice run, не RU-JEV LoRA и не Nimble. Production не изменялся.

## Protocol

- Model: `ru-jev-v1.3`, revision `526577b4d3643b6c4796f753d76b8a197d7868b7`.
- Official local scorer, CPU, `max_len=256`, temperature `1.864`, empty biases.
- 80/80 documents, 108 mentioned aspects.
- Каждый mentioned aspect получил один `/v1/systemone` запрос с пятью choices: joy/sadness/fear/anger/neutral.
- Prompt соответствует P3 document author-attribution, но содержит только пять классов.
- Fine-tuning, training, calibration и fallback не использовались.
- Benchmark: `tools/five_class_benchmark.py`, тот же either-sided dropped-label protocol, что у Nimble.

## RESULT

- Emotion support: 100.
- Supported macro-F1: **0.164851**.
- All-five support: true.
- Aspect metrics вычисляются отдельно; candidate/aspect IDs сохранены.

| Class | Support | Predicted | TP | Recall | F1 |
|---|---:|---:|---:|---:|---:|
| joy | 8 | 2 | 0 | 0 | NOT_AVAILABLE |
| sadness | 7 | 60 | 5 | 0.714286 | 0.149254 |
| fear | 7 | 4 | 0 | 0 | NOT_AVAILABLE |
| anger | 25 | 7 | 4 | 0.160000 | 0.250000 |
| neutral | 53 | 27 | 17 | 0.320755 | 0.425000 |

Основные ошибки: `neutral→sadness` 31, `anger→sadness` 16, `fear→sadness` 4, `joy→sadness` 4. Модель сильно переоценивает sadness и не распознаёт fear/joy.

## Сравнение

| Model | Dev-v2 five-class macro-F1 |
|---|---:|
| **Nimble Q4 P3 document** | **0.675377** |
| Nimble Q4 P2 document | 0.645581 |
| Stock RU-JEV zero-shot | **0.164851** |
| RU-JEV LoRA (aux-dev, другой split) | 0.175000 |

**Вывод:** stock RU-JEV без дообучения не является конкурентом Nimble P3 на этой задаче. LoRA aux-dev использует другой, меньший split и несопоставим напрямую, но оба RU-JEV результата слабые.

## Artifacts

- Predictions/report: `C:\Users\nikki\AppData\Local\absea-emotion\cache\ru-jev-five-class-dev`.
- Runner: `tools/run_ru_jev_five_class.py`.
- Error analysis: `error-analysis.json` в том же каталоге.
