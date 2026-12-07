# R9 P2 Q4 baseline predictions на dev-v2 (task-111)

## STATUS

**DONE.** Выполнен один production `analyze` только для dev-v2: P2, `nimble:9b-q4_K_M`, `--dedup-entities`, default `classification_context=sentence`. Флаг `--classification-context=document` не передавался; явный sentence flag также не передавался. Analyze exit=`0`; успешно обработано **80/80** документов.

Predictions не добавлялись в worklist или blind CSV. Benchmark, quality metrics, class yield и emotion distribution не вычислялись. Test-reserve, encoder, training и locked evaluation не запускались. Human labels отсутствуют и не использовались.

## CHANGES

Production source/config/tests и входные v2 files не редактировались. Создан отдельный external output root:

`C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-dev-p2-baseline`

- `input.jsonl` — sanitized projection исходных candidates; у каждой строки ровно `document_id,text,language`; 80 строк, 80 unique IDs, порядок и содержимое document fields совпадают с candidates.
- `predictions.jsonl` — canonical output production analyze.
- `mentions.csv` — flattened mention output.
- `run-meta.json` — фактические arguments/config/timestamps/exit code.
- `logs/preflight.json` — исходные operational counts и SHA-256 before.
- `logs/analyze.log` — captured analyze output; размер 0 bytes.
- `validation.json` — operational acceptance results и SHA-256 after.
- `SHA256SUMS` — SHA-256 всех перечисленных artifacts, кроме самого checksum file.

Добавлен только этот research report; production/human annotation files не создавались и не изменялись.

### Run metadata

| Parameter | Value |
|---|---|
| Started / ended, UTC | `2026-11-27T12:57:20.3985885Z` / `2026-11-27T12:59:05.9868233Z` |
| Wall time | `105583.013 ms` |
| Command | `analyze` |
| Profile / model | `P2` / `nimble:9b-q4_K_M` |
| Endpoint | `http://127.0.0.1:11434` |
| Aspects / entity aspects | `config/aspects.json` / `config/entity_aspects.json` |
| Timeout | `180 s` |
| Dedup entities | `true` |
| Classification context | `sentence` (CLI default) |
| Document context flag | absent |
| Analyze exit | `0` |

## TESTS / RESULTS

Operational artifact validation: **PASS**.

| Check | Result |
|---|---:|
| Documents input / succeeded | 80 / 80 |
| Unique input / prediction document IDs | 80 / 80 |
| Prediction ID order equals sanitized input | true |
| Output JSON Schema valid | 80 / 80 |
| Document errors | 0 |
| Mentioned document×aspect keys | **108** |
| Key set equals dev-v2 annotation rows | true |
| Key set equals candidate mentioned aspects | true |
| Unique document×aspect keys | 1065 |
| JSONL / CSV mention rows | 110 / 110 |
| Unique mention keys | 110 |
| CSV↔JSONL mention key order | exact match |
| All mention rows use sentence context | true |
| Protected dev-v2 files unchanged | **7/7** |
| Protected blind CSV unchanged | true |
| Protected production/config/schema files unchanged | **8/8** |

Первая ad-hoc validation попытка остановилась на `KeyError: aspects` из-за неверного имени candidate container; artifacts validation/checksum тогда не записывались. Исправленный audit использует фактическое поле `aspect_candidates` и завершился PASS. Это не analyze failure и не production change.

Полный offline suite фактически запущен без opt-in real smoke:

```powershell
Remove-Item Env:ABSA_REAL_SMOKE -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
# 160 passed, 1 skipped in 2.87s
# SKIPPED tests/test_real_smoke.py: set ABSA_REAL_SMOKE=1 for local q4_K_M inference
```

Background inference job `pwsh-6a5f69600bd44400` собран после завершения с exit `0`; running/leftover jobs нет.

## Output paths и SHA-256

| Artifact | SHA-256 |
|---|---|
| `input.jsonl` | `6a8d81f6a08dc78c6ec21ed76e33a434d8feedd47e4a30eb0bb653f707de0285` |
| `predictions.jsonl` | `e090412c2b1e3f6b79bf660558066c3cd0fc88d8d68fdb2ad575ec0d41133663` |
| `mentions.csv` | `7024a4d71042e1cec8d671b279f6d1e0f63a8d98c8c4ef9b750e11ca1248e026` |
| `run-meta.json` | `f62760ce0483966b79e557e481ca6606be71dae924a79dad359f58f53724d1f2` |
| `logs/preflight.json` | `798a44836093fcbdb742574b783d77a0b6340b38bb653ca73465428bec3243c9` |
| `logs/analyze.log` | `e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855` |
| `validation.json` | `d24f9d24d61b9ee0010b1fa50b13f1a45b4bbe8e3e7ae566f06fbdf869b24ef6` |

Protected source hashes before = after:

| Protected input | SHA-256 |
|---|---|
| dev-v2 `candidates.jsonl` | `4ae5386d53bdc7137c3d3beecdf4096243c1b1282f791a02ccca2052aaa3defe` |
| dev-v2 `annotation-rows.jsonl` | `eacbcf7046e1429212439915a1ef63e2b6f9e9a1ae7df70ff2ea41642c9c34b2` |
| dev-v2 `annotation-blind.csv` | `bb373aea9a736b77f970c1f259b75773ce075e10bfa5f765662138a49e761de9` |
| dev-v2 `worklist.jsonl` | `abd3911bd242873508192d35a595fb00653db2fd3a4a92f7260cd823892e0634` |
| `config/aspects.json` | `16e24bf3ff6bde9b08c7fc41ed10bcb91cf4466d91876e8fd5b2835e25e4662f` |
| `config/entity_aspects.json` | `a570a3223d01a3978c2d2f569ebfdedece5756e928c55b2bd714b3b833a39a14` |
| `src/absa_emotion/systemone.py` | `156103d40da81fd2f9ecf366de32417e009b7eafc047d3d65b5af8c44ae815d0` |
| `src/absa_emotion/pipeline.py` | `acd143cf029da6dc7eb8b16e4e000e4eaaeaa729cf2f7ae558d3d2f588a230b2` |
| `src/absa_emotion/cli.py` | `ba0c10f10c97ad8d9cfc8a9375e442ad7f8574c7f07d690426d4601f3ee11242` |

## BLOCKERS

**Нет.** Baseline является operational prediction artifact, не human-verified gold. До завершения blind human annotation его labels остаются скрытыми; quality/class-yield оценка не выполнялась и в этот отчёт не входит.
