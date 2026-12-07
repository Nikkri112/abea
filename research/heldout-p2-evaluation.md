# Единственная held-out evaluation P2 на Q4

## Вердикт

**Цель по emotion macro-F1 ≥ 0.70 НЕ достигнута:** P2 даёт **0.512858** против **0.433193** у каждого Q4 baseline (`q4-post1b`, `q4-post2`, `q4-post3`). Прирост составляет **+0.079665** (**+7.9665 п.п.**), но до цели не хватает **0.187142** (**18.7142 п.п.**).

Это **единственная held-out evaluation нового P2 production prompt**. Для P2 зафиксирован один фактический Q4 run и один сохранённый benchmark; повторный выбор профиля и prompt tuning по held-out результату не проводились. В рамках task-61 новый inference не запускался, Q8 не запускался, production/config/tests/gold не изменялись. Baseline runs использованы только как ранее зафиксированная точка сравнения.

## Protocol и целостность входов

| Параметр | Значение |
|---|---|
| Run / profile / model | `q4-p2` / `P2` / `nimble:9b-q4_K_M` |
| Started / ended, UTC | `2026-11-25T13:35:29.6268734Z` / `2026-11-25T13:36:44.9232433Z` |
| Analyze / benchmark exit | `0` / `0` |
| Wall time | `74883.4439 ms` (`74.883 s`) |
| Input / gold / predictions / matched | `50 / 50 / 50 / 50` |
| Unique IDs / порядок IDs совпадает с gold | `50 / true` для P2 и каждого baseline |
| Emotion support / aspect mention support | `101 / 103` |
| P2 CSV rows / predicted mentions | `103 / 103` |
| Input SHA-256 | `f740156b5911b00dfeee3de2d55e7c8326b3b72095d8f332756c43b1cd1b6c51` |
| Adjudicated gold SHA-256 | `7a531d10aec453f215115b23aa6c0cb3ee3001d943a54be568675823b8d9a72b` |

Независимый пересчёт выполнен через существующий `absa_emotion.benchmark.evaluate` на сохранённых JSONL и adjudicated gold, **без inference**. Для P2 и каждого из трёх baseline полный пересчитанный report exactly равен сохранённому `benchmark-report.json`; дополнительно проверены counts, predicted distributions и CSV rows.

`q4-post1b`, `q4-post2` и `q4-post3` имеют одинаковые quality metrics и predicted emotion distribution; различаются фактические latency. Поэтому для quality ниже указана общая baseline величина, а latency сравнивается отдельно с каждым run. Все delta определены как **P2 − baseline**.

## Quality и deltas

| Metric | Каждый Q4 baseline | P2 Q4 | Δ P2 − baseline |
|---|---:|---:|---:|
| Emotion accuracy | 0.564356 (`57/101`) | **0.722772** (`73/101`) | **+0.158416** (`+15.8416 п.п.`) |
| Emotion macro-F1 | 0.433193 | **0.512858** | **+0.079665** (`+7.9665 п.п.`) |
| ECE ↓ | 0.210947 | **0.137150** | **−0.073797** (`−7.3797 п.п.`) |
| Coverage | 0.712871 (`72/101`) | **0.851485** (`86/101`) | **+0.138614** (`+13.8614 п.п.`) |
| Low-confidence accuracy | 0.551724 (`16/29`) | 0.533333 (`8/15`) | **−0.018391** (`−1.8391 п.п.`) |
| Aspect exact F1 | 0.873786 | 0.873786 | 0.000000 |
| Aspect overlap F1 | 1.000000 | 1.000000 | 0.000000 |

Aspect exact TP/FP/FN не изменились: `90/13/13`; overlap TP/FP/FN: `103/0/0`. ECE использует 10 equal-width confidence bins и support `101`. Coverage — доля predictions без `low_confidence`; low-confidence support уменьшился с `29` до `15`, поэтому low-confidence accuracy сравнивается при разных denominators и не является сравнением на фиксированном подмножестве.

Macro-F1 усредняет только классы с gold support: `joy`, `anger`, `neutral`; zero-support классы не подменяются нулями и не входят в среднее.

| Supported class | Gold support | Baseline F1 | P2 F1 | Δ F1 |
|---|---:|---:|---:|---:|
| joy | 3 | 0.250000 | 0.315789 | +0.065789 |
| anger | 7 | 0.368421 | 0.400000 | +0.031579 |
| neutral | 91 | 0.681159 | 0.822785 | +0.141625 |

## Predicted emotion distribution

Distribution посчитана на тех же `101` gold-mentioned aspects, что и emotion metrics. В скобках — доля от `101`; delta count и delta share относятся к каждому baseline.

| Emotion | Каждый Q4 baseline | P2 Q4 | Δ count | Δ share |
|---|---:|---:|---:|---:|
| joy | 21 (`20.7921%`) | 16 (`15.8416%`) | −5 | −4.9505 п.п. |
| sadness | 2 (`1.9802%`) | 0 (`0.0000%`) | −2 | −1.9802 п.п. |
| fear | 0 (`0.0000%`) | 0 (`0.0000%`) | 0 | 0.0000 п.п. |
| anger | 31 (`30.6931%`) | 18 (`17.8218%`) | −13 | −12.8713 п.п. |
| surprise | 0 (`0.0000%`) | 0 (`0.0000%`) | 0 | 0.0000 п.п. |
| disgust | 0 (`0.0000%`) | 0 (`0.0000%`) | 0 | 0.0000 п.п. |
| neutral | 47 (`46.5347%`) | 67 (`66.3366%`) | +20 | +19.8020 п.п. |
| **Total** | **101** | **101** | **0** | **0.0000 п.п.** |

## Latency

p50/p95 независимо пересчитаны из 50 top-level `elapsed_ms` на run с linear interpolation `(n−1)×fraction`, как в benchmark runner. Delta — P2 минус соответствующий baseline; отрицательное значение означает меньшую наблюдаемую latency.

| Run | p50, ms | p95, ms | Δ P2 p50, ms | Δ P2 p95, ms |
|---|---:|---:|---:|---:|
| `q4-post1b` | 1339.421 | 3657.807 | −58.753 | −44.503 |
| `q4-post2` | 1465.820 | 4639.248 | −185.152 | −1025.945 |
| `q4-post3` | 1441.914 | 3733.839 | −161.246 | −120.535 |
| **P2 `q4-p2`** | **1280.668** | **3613.303** | — | — |

В этом batch P2 p50 и p95 численно ниже каждого из трёх baseline runs. Это наблюдение для данной машины и последовательного режима, не общий SLA и не доказательство устойчивого latency преимущества.

## Prompt freeze после held-out

Production prompt после этой held-out evaluation **не менялся**. На момент финальной проверки отчёта:

- `src/absa_emotion/systemone.py`: `LastWriteTimeUtc = 2026-11-25T13:30:06.3609273Z`, что предшествует P2 `started_utc = 2026-11-25T13:35:29.6268734Z`;
- SHA-256 файла: `9006c1eec50ecef9f20d4b56b63bff9686dc595a895fe89a3cdc6cfdb04f3ae1`;
- task-61 не редактировал prompt и не использовал held-out metrics для дальнейшего tuning. Любая последующая prompt iteration потребует нового независимого protocol и не должна подгоняться под этот held-out набор.

## Artifact evidence

External root: `C:\Users\nikki\AppData\Local\absea-emotion\cache\benchmark\heldout-p2`.

| Artifact | SHA-256 |
|---|---|
| `q4-p2.jsonl` | `55bf7b8fbd83a15c80fa0412cf7a2a87d0fd835add343835ba3e0701162a7735` |
| `q4-p2.csv` | `9c99b55274f60e07163d4d32144c305275ad1db79c374a050ac48e5561f2a33c` |
| `benchmark-report.json` | `6ea1f40c57114e3882795fab1d52f8a9e9a37ff346ea8bf4a64469c8af7c9563` |
| `run-meta.json` | `efebfa93eaade995baee26be6e131084efccd40ce5c9991bf43f3dc32381b23d` |

## Ограничения

- Выборка содержит только 50 документов; gold support вне `neutral` ограничен `joy=3`, `anger=7`, остальные четыре класса имеют zero gold support. Обобщение на полную emotion taxonomy не доказано.
- Рост accuracy/macro-F1 и снижение ECE не отменяют неудовлетворённый target macro-F1 ≥ 0.70.
- Отчёт содержит только aggregate metrics, hashes и run metadata: никаких per-document predictions, raw news texts или annotation labels.
