# Opt-in cross-source entity dedup (task-106)

## STATUS

**DONE.** Добавлен общий pure helper `absa_emotion.aspects.entity_candidates(text, entities, dedup_entities=False)` и opt-in propagation в `analyze_document`, `absa-emotion analyze --dedup-entities`, `build_package(..., dedup_entities=False)` и CLI `tools/build_seven_class_pilot.py --dedup-entities`.

Default остаётся выключенным. Synthetic mock доказал исходные **2 aspect rows** против **1 CABSAR row с 2 exact spans** при opt-in. Оба canonical output проходят существующую JSON Schema; новых output fields нет. Sentence/document classification и document `aspect_mentions` metadata сохранены.

Старые/pool данные для inference не использовались. Real inference, training, locked/dev/test evaluation и rebuild существующих pools не выполнялись. Все новые inputs/outputs в тестах synthetic; mock smoke artifacts записаны только в временный external directory.

## CHANGES

- `src/absa_emotion/aspects.py`: общий helper возвращает mentioned `(Aspect, exact_spans)` в прежнем порядке. Только при `dedup_entities=True` группирует candidates одного document по однозначной NFKC + whitespace-collapse + casefold mention surface. Объединяет исключительно two-row group с ровно одним `cabsar-*` и одним `ruopinionne-*`, выбирает CABSAR и объединяет/sort/deduplicates все exact spans. Theme/entity same-surface, same-source, cardinality≠2 и generic sources не collapse; candidate с несколькими разными normalized surfaces не участвует.
- `src/absa_emotion/pipeline.py`: optional trailing `dedup_entities=False`; entity loop использует общий helper. Themes, aggregation, emotions, schema и classification logic не изменены.
- `src/absa_emotion/cli.py`: `analyze --dedup-entities`, default `False`, передан в pipeline.
- `tools/build_seven_class_pilot.py`: optional builder/CLI flag; общий helper используется для новых candidate packages. `aspect_candidate` принимает уже найденные spans, чтобы не повторять matching. Manifest нового package записывает `aspect_extraction.dedup_entities` и implementation name.
- `tests/test_entity_dedup.py`: 9 synthetic regressions (включая 5-style parameterization) для helper/default/spans/boundaries, pipeline+schema+document metadata, analyze CLI JSONL/CSV, pilot builder/CLI+manifest.
- `README.md`: opt-in contract и гарантия отсутствия automatic pool rebuild.
- `research/entity-dedup.md`: этот evidence report.
- `tools/build_annotation_pool.py` не изменён: это export/compare существующих packages, а не extraction seam; добавление туда dedup потребовало бы мутации package и вышло бы за задачу.

## TESTS / RESULTS

### TDD red → green

До helper implementation:

```text
ImportError: cannot import name 'entity_candidates' from 'absa_emotion.aspects'
```

До integration propagation: 6 helper tests PASS и 3 expected FAIL (`analyze_document` unexpected keyword, оба CLI отклоняют `--dedup-entities`). После implementation:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_entity_dedup.py -q -p no:cacheprovider
# 9 passed in 0.26s
```

Пять synthetic duplicate styles: case variation, second surface, fullwidth NFKC Latin, whitespace collapse и mixed case. Для каждого default возвращает обе исходные candidates/spans, opt-in — только CABSAR с обоими spans. Отдельно проверены theme preservation, same-source, three-row cardinality и generic source preservation.

Existing risk-matched regressions:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_aspects.py tests/test_pipeline.py tests/test_cli.py tests/test_document_context.py tests/test_seven_class_pilot.py tests/test_annotation_pool.py -q -p no:cacheprovider
# 18 passed in 0.93s
```

Compile check:

```powershell
.\.venv\Scripts\python.exe -m py_compile src/absa_emotion/aspects.py src/absa_emotion/pipeline.py src/absa_emotion/cli.py tools/build_seven_class_pilot.py tests/test_entity_dedup.py
# exit 0
```

Full offline suite до изменений: **124 passed, 1 skipped**. После изменений:

```powershell
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
# 133 passed, 1 skipped in 1.84s
# SKIPPED tests/test_real_smoke.py: set ABSA_REAL_SMOKE=1 for local q4_K_M inference
```

Skip — ожидаемый opt-in real-inference test; он специально не включался.

### Actual deterministic mock smoke

Один synthetic document содержит два `Гордон` mentions и два duplicate entity dictionaries (`cabsar-synthetic`, `ruopinionne-synthetic`). Клиент — локальный mock, HTTP/LLM отсутствуют.

| Проверка | Default | `dedup_entities=True` |
|---|---|---|
| Aspect rows | **2** | **1** |
| Aspect IDs | `cabsar-synthetic`, `ruopinionne-synthetic` | `cabsar-synthetic` |
| Mentions в каждой row | 2, 2 | **2** |
| Exact spans | `[0,6]`, `[25,31]` в каждой row | **`[0,6]`, `[25,31]`** |
| JSON Schema | PASS | PASS |

`default == analyze_document(..., dedup_entities=False)` = `true`. Document-context opt-in сделал 2 mock calls, оба с полным text и exact `aspect_mentions` для обоих spans; sentence и document canonical results равны. CLI default: 14 rows (12 themes + 2 entities), CSV 4 mention rows; dedup: 13 rows, CSV 2 mention rows. Builder synthetic default: 2 entity rows + 1 same-surface theme / 3 annotation rows; opt-in: 1 CABSAR entity + theme / 2 annotation rows, manifest flag=`true`.

Canonical one-line JSONL smoke artifacts:

| Artifact | Path | SHA-256 |
|---|---|---|
| Default | `C:\Users\nikki\AppData\Local\Temp\absea-entity-dedup-task106\default.jsonl` | `c295a426d599279181e2a7206c31f56e35f6ace8cd5503a5e0b2656e34e8344c` |
| Dedup | `C:\Users\nikki\AppData\Local\Temp\absea-entity-dedup-task106\dedup.jsonl` | `946bc3abad1efa53de47a9d739080d81ec8c66d4d69c4c2213efe06cd3e6454f` |

### Final source/test SHA-256

| File | SHA-256 |
|---|---|
| `src/absa_emotion/aspects.py` | `bf24f7e78fcc6f7b6daee2d7586dc5a006c18a83e925c6acc031e891e7778214` |
| `src/absa_emotion/pipeline.py` | `acd143cf029da6dc7eb8b16e4e000e4eaaeaa729cf2f7ae558d3d2f588a230b2` |
| `src/absa_emotion/cli.py` | `ba0c10f10c97ad8d9cfc8a9375e442ad7f8574c7f07d690426d4601f3ee11242` |
| `tools/build_seven_class_pilot.py` | `3297e091854516dcd536475c3060603d77053ca5fa8033863a074979b733e5e4` |
| `tools/build_annotation_pool.py` (unchanged) | `e8290a2929887d642842c087a201182ff0d34e5e247d7365162bf1aa8dcf870b` |
| `tests/test_entity_dedup.py` | `39f8e633d6eb9422ac88b5b757e7025db69af35be7c05d7c4942932dfeed4a35` |
| `README.md` | `d66e439778366ebfa69d7b91e005baef3df24f845ecbf876509aec8fe96738a3` |

Protected pool manifests только read-only hashed и совпали с предыдущими зафиксированными отчётами:

| Existing package | Manifest SHA-256 | Result |
|---|---|---|
| `seven-class-pilot` | `2c2c30723543944b43e84ecbb635cafd9cead294f8565ef1f0dc78dd135a1780` | unchanged |
| `seven-class-blind-dev-pool` | `99b4c69f7133e6bad3172f2b9f6ab952fd2717fa4c5f2ee66187a717de0f19d5` | unchanged |
| `seven-class-test-reserve` | `a19154bf5acd83be600b3cf01cb3022e273b007d095a369da789812706bfeb9f` | unchanged |

## BLOCKERS / RISKS

- **Blockers: нет.** Git executable недоступен (`git` не распознан), поэтому `git status/diff` не выполнялись; scoped files и hashes проверены напрямую. Это не влияет на tests/smoke.
- Правило намеренно узкое: source определяется существующими `aspect_id` prefixes `cabsar-`/`ruopinionne-`; не выполняются fuzzy identity resolution, cross-document dedup или merge multi-surface/generic groups.
- Объединённые spans классифицируются под preferred CABSAR label/aspect_id. Это заявленный deterministic выбор, а не доказательство одинаковой семантики произвольных entities вне заданного two-source same-surface случая.
- Существующие pools не получили нового поведения и не должны считаться retroactively deduplicated. Для применения flag требуется явно новый builder output или новый analyze run.
