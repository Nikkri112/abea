# NVIDIA NIM gold и оценка кандидатов

Дата: 2026-11-30.

## STATUS

NIM-разметка первого набора завершена: **71/71 rows**, из них **33 resumed**. Это LLM-judged gold, не human-verified. `evaluation_mode=llm_judged`, `human_verification=false`, `inter_annotator_agreement=NOT_AVAILABLE`.

- Accepted: **58**; rejected: **13**.
- Emotion support: neutral 53, surprise 2, joy 1, anger 1, disgust 1; **fear=0, sadness=0**.
- Gold: `nim-gold/gold.jsonl`, SHA-256 `a88242294748cd4f127ba03aed530879e6891aa354d5c6646cf613b7c74ff71a`.
- Gold builder: 50 documents, 667 aspects, 59 accepted mentions, 609 not-mentioned. Rejected не превращены в neutral.

## RESULTS

| Variant | Accuracy | Supported macro-F1 (5 classes) | ECE |
|---|---:|---:|---:|
| P2 sentence | 0.637931 | 0.315556 | 0.199487 |
| P2 document | 0.724138 | 0.394409 | 0.173200 |
| **P3 document** | **0.758621** | **0.412632** | 0.264814 |
| P2/P3 majority | 0.706897 | 0.391884 | 0.185744 |

P3 document — лучший текущий вариант на этой NIM-разметке. Majority не улучшает P3. Aspect exact/overlap F1 у всех `0.900763`.

Seven-class acceptance: **FAIL** для P3 document и majority по `class_support`, `macro_f1`, `per_class_f1`. `fear=0` и `sadness=0` не позволяют оценить все семь классов; добавлять их искусственно нельзя.

## NEXT: natural-v3

Подготовлен `nim-input-v3/annotation-blind.csv`: 50 news docs, 108 aspects, zero overlaps, SHA-256 `3be223b9ec5aead71330126324a4e52abda8d73def11f5671839f67534497ab4`, dry-run PASS.

```powershell
.\.venv\Scripts\python.exe .\annotate_nim.py `
  --input ".\nim-input-v3\annotation-blind.csv" `
  --output-dir ".\nim-annotations-v3" `
  --timeout 300 --retries 5 --qps 1
```

Для natural-v3 уже существуют P2 document, P3 document и majority predictions. После NIM-разметки можно построить gold и выполнить независимую оценку без новых model runs.

## Q8_0 Nimble (дополнительный прогон)

`nimble:9b` — Q8_0, не FP16, но более слабое квантование, чем Q4_K_M.

| Variant | Accuracy | Supported macro-F1 (5 classes) | ECE |
|---|---:|---:|---:|
| Q8 P2 sentence | 0.706897 | 0.365957 | 0.191302 |
| Q8 P2 document | 0.724138 | 0.368421 | 0.180747 |
| **Q8 P3 document** | **0.741379** | **0.496232** | 0.196320 |
| Q8 majority | 0.724138 | 0.368421 | 0.148383 |

Q8 P3 document — лучший macro-F1 среди проверенных вариантов на этом NIM-gold: `0.496232` против Q4 P3 `0.412632`. При этом accuracy немного ниже Q4 P3 (`0.741379` против `0.758621`). Seven-class acceptance всё ещё FAIL: `fear=0`, `sadness=0`, macro-F1 <0.70, а часть per-class F1 <0.50. Для production promotion нужен полный independent all-seven benchmark.

## LIMITATIONS

Один NIM annotator; нет human agreement или второго независимого annotator. Распределение neutral-heavy, поэтому macro-F1 зависит от пяти поддерживаемых классов и не сопоставимо с all-seven целью.
