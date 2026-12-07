# Q4/Q8 benchmark на adjudicated gold

## Итог

**DONE для task-52.** После исправления language policy в task-54 успешно выполнены три Q4 run и один Q8 run на одних и тех же 50 документах. Каждый successful run завершился с `analyze exit=0`, `benchmark exit=0`, содержит 50 unique/matched documents, отдельные JSONL/CSV и числовые quality/latency metrics.

Successful post-fix runs выполнены отдельным captain suite. В рамках финального aggregate inference повторно не запускался; независимо пересчитаны hashes, counts, latency и Q4 determinism. Pre-fix failed attempts сохранены и не смешиваются с post-fix metrics.

## Входы, модели и воспроизводимость

| Параметр | Значение |
|---|---|
| Input / gold documents | 50 / 50 |
| Unique IDs / одинаковый порядок ID | 50 / `true` |
| Gold aspect rows / mentioned aspect rows / mention rows | 693 / 101 / 103 |
| Python / installed CLI | 3.12.10 / `absa-emotion 0.1.0`, editable checkout |
| Ollama / endpoint | 0.40.17 / local only |
| CLI HTTP timeout per attempt | 180 s |
| Input SHA-256 | `f740156b5911b00dfeee3de2d55e7c8326b3b72095d8f332756c43b1cd1b6c51` |
| Adjudicated gold SHA-256 | `7a531d10aec453f215115b23aa6c0cb3ee3001d943a54be568675823b8d9a72b` |

| Model tag | Ollama ID | Quantization | Model blob SHA-256 |
|---|---|---|---|
| `nimble:9b-q4_K_M` | `d99f22c363ce` | `Q4_K_M` | `5e2219906f98ced48ef6e1bb9535a5594a842f107116a6b470408995089fa01c` |
| `nimble:9b` | `6aa3fde96874` | `Q8_0` | `15d64cb733d619b7cd85b81973f3fae7d2d0387f0cb3931bd265623f4dabbc6f` |

Команды successful runs использовали installed entry point с соответствующими `runName`/`model`:

```powershell
& 'C:\Users\nikki\Downloads\absea\.venv\Scripts\absa-emotion.exe' analyze `
  --input 'C:\Users\nikki\AppData\Local\absea-emotion\cache\gold\annotation-input.jsonl' `
  --output-jsonl "C:\Users\nikki\AppData\Local\absea-emotion\cache\benchmark\$runName\predictions.jsonl" `
  --output-csv "C:\Users\nikki\AppData\Local\absea-emotion\cache\benchmark\$runName\mentions.csv" `
  --model $model --timeout 180

& 'C:\Users\nikki\Downloads\absea\.venv\Scripts\absa-emotion.exe' benchmark `
  --gold 'C:\Users\nikki\AppData\Local\absea-emotion\cache\gold\gold-adjudicated.jsonl' `
  --predictions "C:\Users\nikki\AppData\Local\absea-emotion\cache\benchmark\$runName\predictions.jsonl" `
  --report "C:\Users\nikki\AppData\Local\absea-emotion\cache\benchmark\$runName\benchmark-report.json"
```

Независимый aggregate пересчёт:

```powershell
& 'C:\Users\nikki\Downloads\absea\.venv\Scripts\python.exe' `
  'C:\Users\nikki\AppData\Local\absea-emotion\cache\benchmark\aggregate_task52.py'
# exit 0; assertions: 50 IDs/order, exit codes, 50 finite elapsed values,
# p50/p95 == benchmark reports, CSV rows == prediction mention rows
```

## Successful post-fix runs

| Run | Model | Analyze / benchmark exit | Wall time, ms | Wall time, s |
|---|---|---:|---:|---:|
| `q4-post1b` | `nimble:9b-q4_K_M` | 0 / 0 | 79874.8815 | 79.875 |
| `q4-post2` | `nimble:9b-q4_K_M` | 0 / 0 | 91568.9125 | 91.569 |
| `q4-post3` | `nimble:9b-q4_K_M` | 0 / 0 | 85679.1269 | 85.679 |
| `q8-post1` | `nimble:9b` | 0 / 0 | 127538.6660 | 127.539 |

Wall time — фактический `run-meta.json` timing всего CLI analyze process. `q4-post1b` — successful replacement первого Q4 run; более позднее время выполнения не влияет на порядок canonical document IDs.

| Run | Docs / matched | Aspect rows | Mentioned aspects | Mentions / CSV rows | Low-confidence aspects | Document errors |
|---|---:|---:|---:|---:|---:|---:|
| `q4-post1b` | 50 / 50 | 693 | 101 | 103 / 103 | 29 | 0 |
| `q4-post2` | 50 / 50 | 693 | 101 | 103 / 103 | 29 | 0 |
| `q4-post3` | 50 / 50 | 693 | 101 | 103 / 103 | 29 | 0 |
| `q8-post1` | 50 / 50 | 693 | 101 | 103 / 103 | 26 | 0 |

## Per-document latency

Независимо пересчитано из 50 top-level `elapsed_ms` на run. p50/p95 используют linear interpolation `(n-1)*fraction`, как benchmark runner; пересчитанные значения совпали с каждым benchmark report. В таблице значения округлены до 0.001 ms только для отображения.

| Run | Support | p50, ms | p95, ms | Max, ms |
|---|---:|---:|---:|---:|
| `q4-post1b` | 50 | 1339.421 | 3657.807 | 9686.899 |
| `q4-post2` | 50 | 1465.820 | 4639.248 | 5677.156 |
| `q4-post3` | 50 | 1441.914 | 3733.839 | 5708.568 |
| `q8-post1` | 50 | 1994.367 | 5586.578 | 23375.147 |

Для всех четырёх successful runs наблюдаемый p95 ниже 60 s. Это результат данной машины, batch и последовательного режима, не общий SLA.

## Quality на adjudicated gold

Источник — фактические `benchmark-report.json` каждого successful run. Aspect metrics имеют `unit=mention`, support/predicted=`103/103`; emotion metrics имеют `unit=aspect`, support=`101`. Все приведённые quality values числовые.

| Run | Exact P / R / F1 | Overlap P / R / F1 | Emotion accuracy | Emotion macro-F1 | ECE | Coverage | Low-confidence accuracy |
|---|---|---|---:|---:|---:|---:|---:|
| `q4-post1b` | 0.873786 / 0.873786 / 0.873786 | 1.000000 / 1.000000 / 1.000000 | 0.564356 | 0.433193 | 0.210947 | 0.712871 | 0.551724 |
| `q4-post2` | 0.873786 / 0.873786 / 0.873786 | 1.000000 / 1.000000 / 1.000000 | 0.564356 | 0.433193 | 0.210947 | 0.712871 | 0.551724 |
| `q4-post3` | 0.873786 / 0.873786 / 0.873786 | 1.000000 / 1.000000 / 1.000000 | 0.564356 | 0.433193 | 0.210947 | 0.712871 | 0.551724 |
| `q8-post1` | 0.873786 / 0.873786 / 0.873786 | 1.000000 / 1.000000 / 1.000000 | 0.594059 | 0.456696 | 0.257487 | 0.742574 | 0.615385 |

Во всех runs exact TP/FP/FN=`90/13/13`, overlap TP/FP/FN=`103/0/0`. Low-confidence support: Q4=`29`, Q8=`26`. Macro-F1 использует классы с gold support; zero-support per-class значения здесь не подменяются нулями и не включены в aggregate table.

## Q4 determinism без `elapsed_ms`

Нормализация независимо выполнена для каждого документа: удалён **только top-level `elapsed_ms`**, все остальные поля и значения сохранены. Каждый объект сериализован как canonical UTF-8 JSON (`sort_keys=true`, `ensure_ascii=false`, compact separators); per-document SHA-256 посчитан от этой canonical строки. Normalized JSONL hash включает final LF.

| Сравнение | Exact per-document hash | Aspect status agreement | Emotion agreement | Mention span agreement |
|---|---:|---:|---:|---:|
| `q4-post1b` ↔ `q4-post2` | 50 / 50 | 50 / 50 | 50 / 50 | 50 / 50 |
| `q4-post1b` ↔ `q4-post3` | 50 / 50 | 50 / 50 | 50 / 50 | 50 / 50 |
| `q4-post2` ↔ `q4-post3` | 50 / 50 | 50 / 50 | 50 / 50 | 50 / 50 |
| Все три Q4 run одновременно | 50 / 50 | 50 / 50 | 50 / 50 | 50 / 50 |

Emotion signature включает aspect-level и mention-level decisions; span signature включает mention identity и оба span. Exact hash строго охватывает весь normalized document, включая confidence и остальные canonical fields.

| Проверка | Результат |
|---|---|
| Общий normalized JSONL SHA-256 для каждого из трёх Q4 runs | `f827621a096924e632fbb9ed2eab9120f4bfe1e6daed446a1c714ade6602f1fd` |
| Q4 raw predictions SHA-256 совпадают? | Нет: различаются фактические `elapsed_ms` |
| Q4 normalized predictions совпадают? | Да, полностью: 50 / 50 documents |
| Q8 normalized JSONL SHA-256 | `592ff486a40f501c8c61a9560b06d1a2231780528980621e36baf87200d7815d` |
| Q8 repeat determinism | Не оценивался: успешно выполнен один required run, Q8×3 не запускался |

## SHA-256 successful artifacts

| Run | Predictions JSONL | Mentions CSV | Benchmark report JSON |
|---|---|---|---|
| `q4-post1b` | `bc6ae8bd0026a73c1e3e421f86c5461fdace523630f1d64f76f0e50d312a7145` | `f4386861594341a53da4e8cd364ec6ee55039d9d7ef65fa189b1d296a82a7f42` | `33be63f09ab4591828eb6c1f6c6efd15db023523c618cc9b1e3d752180807887` |
| `q4-post2` | `87a6f3de94105fdf9144b0dbd4b2cb75f49fbe53084b76c42753acc6f4c04b83` | `f4386861594341a53da4e8cd364ec6ee55039d9d7ef65fa189b1d296a82a7f42` | `ed5282af93a1401a1ad32e68ca2836ce53585f8c251d0b38fe5617581549fb52` |
| `q4-post3` | `7c31ff7d0da8a1c4646a000ed2e006c63c826b1d05ea59b068f13e4612583b2f` | `f4386861594341a53da4e8cd364ec6ee55039d9d7ef65fa189b1d296a82a7f42` | `64d711e0e0637eed92cec6b53c985b9a6397f1f049ba888e61ed5fe64e978097` |
| `q8-post1` | `cfed13cc255bf0b10b041c354be76d41ae3fbfdd509a163a117aa72b608a9163` | `542bb16d19004ea75f89b1a5a0c47d4067336686fc1a35b3d48707ebe94910e8` | `b8c35b6a03e79558300303211372d7391c48c1262462b1fee199f469b39ea373` |

Дополнительные hashes, включая `run-meta.json` и full-precision values, находятся в external `task52-aggregate.json`.

| Aggregate evidence | SHA-256 |
|---|---|
| `aggregate_task52.py` | `8655e93b9e1921643467b3467e23a64721ff85edc549187f8a88bb306460e644` |
| `task52-aggregate.json` | `e7c068193dea63a85c3b9275fb52352e4d29c8370f1903a170ee3785126b0d6b` |
| `q4-normalized-hashes.json` (50 per-document rows) | `73c277421dec1b8e0bc8b0a54c3f685fd9e249ebd11c3202979c880e731aa103` |

## Pre-fix failed evidence и excluded attempt

Эти records сохранены для аудита, но **не входят** в successful metrics/determinism.

| Attempt | Phase / причина | Exit | Wall time, ms | Outputs |
|---|---|---:|---:|---|
| `q4-run1` | pre-fix strict language gate | 1 | 357.212 | predictions/CSV/report не созданы |
| `q4-run2` | pre-fix strict language gate | 1 | 345.422 | predictions/CSV/report не созданы |
| `q4-run3` | pre-fix strict language gate | 1 | 304.907 | predictions/CSV/report не созданы |
| `q8-run1` | pre-fix strict language gate | 1 | 286.793 | predictions/CSV/report не созданы |
| `q4-post1` | duplicate run остановлен по указанию lead; заменён на `q4-post1b` | `null` | 81.6822 | predictions/CSV/report отсутствуют; excluded |

Общий pre-fix structured error:

```json
{"error":{"code":"unsupported_language","message":"Only Russian text using the Russian alphabet is supported.","document_id":"ruopinionne-test-44a3fea1fbfe10de5bef"}}
```

Primary pre-fix evidence hashes:

| Artifact | SHA-256 |
|---|---|
| Original stderr | `9c6e8e5da3cc7da04c38d96817abcdc570e8ff32d912b113ed72c5465d194b27` |
| Decoded UTF-8 stderr | `2696b8ab441582b35e7754538ea55e226226e0c86bdad15ffebdba83a26187d2` |
| Timing metadata | `61afcd94f10854ea040925efec926b05cd1d6d6957a58d409dff7c39ff51dae4` |

External evidence root:

```text
C:\Users\nikki\AppData\Local\absea-emotion\cache\benchmark
```

## Residual risks

- Q4 determinism доказан только для этих трёх последовательных runs и текущей среды; Q8 repeat determinism не измерялся.
- Exact/overlap расхождение означает, что 13/103 predicted mentions не прошли strict all-populated-span exact match, хотя все имеют positive aspect-span overlap. Opinion span остаётся sentence-context approximation.
- Emotion quality ограничена: macro-F1 Q4=`0.433193`, Q8=`0.456696`; одна 50-doc adjudicated выборка не доказывает обобщение на другие корпуса.
- Latency зависит от hardware, model warm state и последовательного выполнения; повторные замеры могут отличаться.
- В финальном aggregate production/config/tests/dictionaries/input/gold не изменялись, cache не удалялся, model downloads и external API не использовались. Report не содержит raw news texts или annotation labels.
