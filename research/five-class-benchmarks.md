# Five-class benchmark на frozen predictions (task-172)

Дата: 2026-12-01.

## STATUS

**DONE для всех доступных frozen prediction JSONL.** Пересчитаны dev-v2 P2 sentence/P2 document/P3 document/majority и NIM-gold Q4 P2 document/P3 document/majority plus Q8 P2 sentence/P2 document/P3 document/majority. Inference, training, calibration и production changes не выполнялись. Historical seven-class reports и predictions только читались и не перезаписывались.

В [nim-gold](<../nim-gold>) отсутствует Q4 P2-sentence prediction JSONL: сохранён только historical [p2-benchmark-report.json](<../nim-gold/p2-benchmark-report.json>). Без per-aspect predictions невозможно применить either-sided filter; этот variant не реконструировался и не подменялся другим набором.

## CHANGES

- [tools/five_class_benchmark.py](<../tools/five_class_benchmark.py>) — минимальный offline CLI над существующим `evaluate(...)`: `--gold`, `--predictions`, `--report`.
- [tests/test_five_class_benchmark.py](<../tests/test_five_class_benchmark.py>) — synthetic CLI regressions для either-sided filtering, supported macro-F1, all-five support и неизменного aspect subset.
- External full reports и [summary.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/five-class-benchmarks-task-172/summary.json>) записаны в новый `five-class-benchmarks-task-172` root.

## METHOD

Supported classes: `joy,sadness,fear,anger,neutral`; dropped: `surprise,disgust`.

1. Для emotion record исключается строка, если dropped label находится **в gold или в prediction**. Supported gold с dropped prediction также исключается, а не превращается в ошибку другого класса.
2. `supported macro-F1` усредняется только по supported classes с фактическим post-filter gold support > 0. Unsupported классы не добавляются в average как нули.
3. `class_support`, `supported_classes`, `supported_class_count` и `all_five_support` сохранены в каждом full report. Поэтому support может отличаться между variants: dropped predictions удаляют разные строки.
4. Aspect exact/overlap metrics вычисляются отдельно на исходных gold/prediction aspects, без emotion filtering. Это extended read-only scoring path; production seven-class default не изменён.

## RESULTS

### Dev-v2: 80/80 matched documents

| Variant | Emotion support | Accuracy | Supported macro-F1 | Supported classes | All-five support | Neutral F1 | Aspect exact F1 |
|---|---:|---:|---:|---:|---|---:|---:|
| P2 sentence | 95 | 0.673684 | 0.619221 | 5 | **true** | 0.745455 | 0.995434 |
| P2 document | 97 | 0.690722 | 0.645581 | 5 | **true** | 0.765217 | 0.995434 |
| **P3 document** | 97 | **0.721649** | **0.675377** | 5 | **true** | **0.789474** | 0.995434 |
| Majority | 97 | 0.690722 | 0.665935 | 5 | **true** | 0.754386 | 0.995434 |

Post-filter class cells ниже: **gold support / F1**.

| Variant | joy | sadness | fear | anger | neutral |
|---|---:|---:|---:|---:|---:|
| P2 sentence | 8 / 0.714286 | 7 / 0.545455 | 7 / 0.545455 | 24 / 0.545455 | 49 / 0.745455 |
| P2 document | 8 / 0.769231 | 7 / 0.444444 | 7 / 0.727273 | 25 / 0.521739 | 50 / 0.765217 |
| P3 document | 8 / 0.769231 | 7 / 0.500000 | 7 / 0.727273 | 25 / 0.590909 | 50 / 0.789474 |
| Majority | 8 / 0.769231 | 7 / 0.545455 | 7 / 0.727273 | 25 / 0.533333 | 50 / 0.754386 |

Gold-dropped exclusions равны 7 во всех variants; prediction-dropped exclusions: P2 sentence `5`, остальные `3`. P3 document — лучший measured dev-v2 macro-F1, но `0.675377` не является all-five acceptance PASS и не превращается в independent/final claim.

### NIM-gold: 50/50 matched documents, LLM-judged gold

| Variant | Emotion support | Accuracy | Supported macro-F1 | Supported classes | All-five support | Neutral F1 | Aspect exact F1 |
|---|---:|---:|---:|---:|---|---:|---:|
| Q4 P2 document | 54 | 0.740741 | 0.393720 | 3 | **false** | 0.847826 | 0.900763 |
| Q4 P3 document | 54 | **0.777778** | 0.424113 | 3 | **false** | **0.872340** | 0.900763 |
| Q4 majority | 54 | 0.722222 | 0.389499 | 3 | **false** | 0.835165 | 0.900763 |
| Q8 P2 sentence | 55 | 0.709091 | 0.276596 | 3 | **false** | 0.829787 | 0.900763 |
| Q8 P2 document | 55 | 0.727273 | 0.280702 | 3 | **false** | 0.842105 | 0.900763 |
| **Q8 P3 document** | 54 | 0.759259 | **0.619048** | 3 | **false** | 0.857143 | 0.900763 |
| Q8 majority | 55 | 0.727273 | 0.280702 | 3 | **false** | 0.842105 | 0.900763 |

| Variant | joy | sadness | fear | anger | neutral |
|---|---:|---:|---:|---:|---:|
| Q4 P2 document | 1 / 0.333333 | 0 / — | 0 / — | 1 / 0.000000 | 52 / 0.847826 |
| Q4 P3 document | 1 / 0.400000 | 0 / — | 0 / — | 1 / 0.000000 | 52 / 0.872340 |
| Q4 majority | 1 / 0.333333 | 0 / — | 0 / — | 1 / 0.000000 | 52 / 0.835165 |
| Q8 P2 sentence | 1 / 0.000000 | 0 / — | 0 / — | 1 / 0.000000 | 53 / 0.829787 |
| Q8 P2 document | 1 / 0.000000 | 0 / — | 0 / — | 1 / 0.000000 | 53 / 0.842105 |
| Q8 P3 document | 1 / 0.333333 | 0 / — | 0 / — | 1 / 0.666667 | 52 / 0.857143 |
| Q8 majority | 1 / 0.000000 | 0 / — | 0 / — | 1 / 0.000000 | 53 / 0.842105 |

`—` означает отсутствие gold support и исключение из macro average, а не нулевой headline score. Gold-dropped exclusions равны 3; prediction-dropped exclusions: Q4 variants и Q8 P3 `1`, остальные Q8 `0`.

Q8 P3 имеет наивысший NIM supported macro-F1 (`0.619048`), но он усреднён только по **joy/anger/neutral**, где joy и anger имеют support по **1**. Это не all-five result. Sadness/fear неоценимы; anger collapse сохранён явно у всех Q4 и остальных Q8 variants, joy collapse — у Q8 P2/majority. Neutral не скрыт: F1 остаётся `0.829787–0.872340`, но высокий neutral score не компенсирует отсутствующие классы.

### Aspect metrics отдельно

Emotion filtering не изменил detection metrics:

| Dataset | Support / predicted / TP / FP / FN | Exact F1 | Overlap F1 |
|---|---|---:|---:|
| Dev-v2, все variants | 109 / 110 / 109 / 1 / 0 | 0.995434 | 0.995434 |
| NIM-gold, все variants | 59 / 72 / 59 / 13 / 0 | 0.900763 | 0.900763 |

## TESTS / VERIFICATION

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_five_class_benchmark.py -q -p no:cacheprovider
# TDD red: ModuleNotFoundError: tools.five_class_benchmark
# green: 2 passed in 0.12s

Remove-Item Env:ABSA_REAL_SMOKE -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
# 321 passed, 1 skipped in 8.64s
# SKIP: opt-in tests/test_real_smoke.py; real inference не включался

.\.venv\Scripts\python.exe -m py_compile tools/five_class_benchmark.py tests/test_five_class_benchmark.py
# exit 0
```

Все 11 успешных CLI scoring calls завершились exit `0`; одна попытка запуска с несуществующим `nim-gold/p2-predictions.jsonl` завершилась structured `io_error` exit `1`, без report и без изменения inputs. Повторный запуск использовал только реально существующие frozen JSONL. Дополнительная consistency-проверка подтвердила 11 reports, supported-only macro average и all-five flags. `git` недоступен в PATH, поэтому `git status` не выполнялся; записывались только три scoped repo files и новый external output root.

## Дополнительный Q8 P3 dev-v2 run

После основного report выполнен один новый local inference `nimble:9b` (Q8_0) с P3 document на frozen dev-v2 candidates. Пять классов поддержаны, emotion support=96, aspect exact F1 остаётся отдельным. Supported macro-F1 = **0.616714**, что ниже Q4 P3 `0.675377`. Q8 не улучшил лучший dev-v2 результат.

Report: `C:\Users\nikki\AppData\Local\absea-emotion\cache\five-class-q8-p3-dev\five-class-report.json`.

## BLOCKERS / LIMITATIONS

- **Execution blockers: нет.** Отсутствующий Q4 P2-sentence JSONL ограничивает только этот дополнительный NIM variant; доступные required P2/P3/Q8 predictions обработаны.
- Dev-v2 — single-annotator development evidence; NIM-gold — single-LLM judgment, не human-verified gold. CI, significance и repeated-run variability не вычислялись.
- Post-filter supported macro-F1 между datasets/variants имеет разные class bases; особенно NIM three-class score нельзя представлять как five-class acceptance.
- Training, новые model calls, production rollout и historical seven-class artifact rewrite не выполнялись.
