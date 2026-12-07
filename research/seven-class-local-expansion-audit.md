# R9 residual local expansion audit (task-116)

## STATUS

**DONE — EXHAUSTED, v3 НЕ создан.** При текущих source caches и **всех текущих non-dataset references** запрошенная квота `10 documents × 6 emotion cues + 20 natural = 80` невозможна: broad-keyword `disgust` имеет **0 eligible / 10 required**, shortfall **10**. Фактический public selector останавливается с `ValueError: insufficient candidates for disgust: 0 < 10`.

Это исчерпание до near-dedup: после length/Cyrillic фильтров и ID/exact/normalized reference exclusions в broad-disgust retrieval не остаётся ни одного document. Следовательно, это не недобор из-за character 5-gram Jaccard и не отсутствие review/dedup fields. Для requested v3 нужен **новый local source** либо отдельное решение вне этой задачи; keywords не расширялись, quotas не уменьшались и slots не перераспределялись.

Candidate package, pool, production, inference и training не создавались/не запускались. Единственный новый repo artifact — этот report.

## COUNTS

### Reference/pool snapshot

Read-only snapshot получен фактическими `load_references(...)` и `load_pool(...)` из [builder](tools/build_seven_class_pilot.py#L113-L254):

| Показатель | Наблюдено |
|---|---:|
| Non-dataset JSONL reference files | **314** |
| Reference document rows с nonempty `text` | **4998** |
| Unique reference `document_id` | **1120** |
| Unique normalized reference texts / near-dedup reference rows | **1025 / 1025** |
| Canonical reference inventory SHA-256 | `02900fe46ec4e2ba8c2d8c2bd0ddbfd9099ed0fb4f6231e3fd30f4265e0d55ac` |
| Eligible unique pool после ID/exact/normalized exclusions, до near-dedup | **8562** |
| Prospective output `seven-class-train-expansion-v3` существует | **false** |

Cache root: `C:\Users\nikki\AppData\Local\absea-emotion\cache`. Как и фактический builder, scan исключает `cache/datasets` и prospective output. Output отсутствовал, поэтому исключение output ничего не удалило из snapshot. Inventory hash вычислен над canonical compact JSON (`sort_keys=true`, UTF-8, LF) списка `{absolute path, sha256}` всех 314 reference files.

`eligible_pool` ниже имеет точный builder meaning: documents после length `[30,320]`, Cyrillic ratio `>=0.60`, internal normalized-pool dedup и **ID/exact/normalized reference exclusions**, затем cue retrieval. Это значение считается **до** near-reference/near-selected Jaccard. `selected` — наблюденный результат deterministic rank/order probe с тем же `THRESHOLD=0.85`, seed `seven-class-train-expansion-v3`, enriched-before-natural порядком и без записи artifacts.

### Residual candidates и feasibility

| Bucket | Retrieval, без изменений | Required | Eligible pool после current references | Selected в read-only probe | Shortfall |
|---|---|---:|---:|---:|---:|
| joy | existing broad keywords | 10 | **364** | **10** | 0 |
| sadness | CEDR `labels == ["sadness"]` | 10 | **27** | **10** | 0 |
| fear | CEDR `labels == ["fear"]` | 10 | **53** | **10** | 0 |
| anger | CEDR `labels == ["anger"]` | 10 | **52** | **10** | 0 |
| surprise | existing broad keywords | 10 | **17** | **10** | 0 |
| disgust | existing broad keywords | 10 | **0** | **0** | **10** |
| natural random | unfiltered deterministic SHA256 slice | 20 | **8562** | **20** | 0 |

Для всех неисчерпанных buckets near-reference/near-selected rejection counts равны **0 на фактически inspected prefix до достижения quota**. Natural probe также выбрал 20 после 50 доступных enriched selections. Отдельный вызов настоящего `select_documents(pool, references, 0, 20, seed, True)` независимо вернул `natural_random: {eligible_pool: 8562, selected: 20}`.

Таким образом, единственный установленный quota blocker — **disgust 0/10**. Пакет на 80 documents не строился; условный branch «если возможна — v3 с dedup/review fields» не наступил. Source/CEDR labels остаются retrieval-only provenance и **не являются ABSA gold**.

### Actual source caches

| Source | Rows | SHA-256 |
|---|---:|---|
| CEDR `lenta-train.jsonl` | 2295 | `6c941b1231c0ab91970b226908a1ede41e313e57d32e0ec3e79f5a686f91e7a3` |
| CEDR `lenta-test.jsonl` | 556 | `7568b0a135b347bc415760f3a3e8a51b4ab61fbd42dd9452360ab7f525e44287` |
| CABSAR `lenta-train.jsonl` | 2103 | `f5f94dc45fff024bfa0feba900c9f5361d294f8457cf09e8700d2c179704525b` |
| CABSAR `lenta-test.jsonl` | 500 | `937e0e14d0d650738adeabc14439a0164d2e05a6656d8ea02f070719187dc315` |
| RuOpinionNE-2024 `train.jsonl` | 2556 | `dc20424059ded7ce62eed8185ef0e6d4916444643c32e66a8343445e2f865fdd` |
| RuOpinionNE-2024 `validation.jsonl` | 1316 | `02cc5acd4e35d1ad935a8480ce99339950fab2c868a184d382887615ee112b7e` |
| RuOpinionNE-2024 `test.jsonl` | 803 | `d0a79eb3e4e785362e011da0f0168bdc617208e2769a1e2baf9b63ae5b5491ce` |
| **Total source rows** | **10129** | — |

Builder SHA-256: `ba7ffd18cca0efc3eaf6bccd7134dd2b16ce7fe075b57ec7541fe34864ba5379`. Broad keyword constants и CEDR single-label rules взяты непосредственно из этого файла; отдельного списка/расширения keywords в audit нет.

## COMMANDS / OBSERVED RESULTS

Все вычисления выполнялись из workspace `C:\Users\nikki\Downloads\absea` через `.venv\Scripts\python.exe`; stdin here-string использовался вместо создания analysis script. Ниже фактический основной read-only selector probe (вывод сокращён до summary; source stats приведены выше):

```powershell
@'
import json
from collections import Counter
from pathlib import Path
from tools.build_seven_class_pilot import (
    BROAD_KEYWORD_PATTERNS, EMOTIONS, THRESHOLD, digest, file_hash,
    jaccard, json_bytes, load_pool, load_references, normalized, rank,
    select_documents,
)
workspace = Path.cwd()
cache = Path(r'C:\Users\nikki\AppData\Local\absea-emotion\cache')
output = cache / 'seven-class-train-expansion-v3'
seed = 'seven-class-train-expansion-v3'
references = load_references(cache, output)
pool, source_stats = load_pool(cache, references)
print(json.dumps({
    'reference_files': len(references['files']),
    'reference_document_rows': references['document_rows'],
    'reference_unique_ids': len(references['ids']),
    'reference_unique_normalized_texts': len(references['norms']),
    'reference_inventory_sha256': digest(json_bytes(references['files'])),
    'eligible_unique_pool_after_id_exact_normalized_exclusions': len(pool),
    'builder_sha256': file_hash(workspace / 'tools/build_seven_class_pilot.py'),
    'prospective_output_exists': output.exists(),
    'source_stats': source_stats,
}, ensure_ascii=False, sort_keys=True))

candidates = {}
for emotion in (*EMOTIONS, 'disgust'):
    if emotion in BROAD_KEYWORD_PATTERNS:
        candidates[emotion] = [x for x in pool.values()
            if BROAD_KEYWORD_PATTERNS[emotion].search(normalized(x['text']))]
    else:
        candidates[emotion] = [x for x in pool.values()
            if x['dataset'] == 'CEDR' and x['cedr_labels'] == [emotion]]

# Same acceptance order/rules as select_documents; preserve stats after exhaustion
# and continue to natural instead of raising. No artifact writes.
selected, stats = [], {}
for emotion in (*EMOTIONS, 'disgust'):
    count = Counter(selected=0)
    for item in sorted(candidates[emotion],
            key=lambda x: (rank(x, emotion, seed), x['document_id'])):
        if count['selected'] == 10:
            break
        if item in selected:
            continue
        max_ref = max((jaccard(item['grams'], ref['grams'])
            for ref in references['rows']), default=0.0)
        if max_ref >= THRESHOLD:
            count['near_reference_rejected'] += 1
            continue
        max_selected = max((jaccard(item['grams'], other['grams'])
            for other in selected), default=0.0)
        if max_selected >= THRESHOLD:
            count['near_selected_rejected'] += 1
            continue
        selected.append(item)
        count['selected'] += 1
    stats[emotion] = {'eligible_pool': len(candidates[emotion]),
        **dict(sorted(count.items())), 'shortfall': 10 - count['selected']}

natural = Counter(selected=0, eligible_pool=len(pool))
for item in sorted(pool.values(),
        key=lambda x: (rank(x, 'natural_random', seed), x['document_id'])):
    if natural['selected'] == 20:
        break
    if item in selected:
        continue
    max_ref = max((jaccard(item['grams'], ref['grams'])
        for ref in references['rows']), default=0.0)
    if max_ref >= THRESHOLD:
        natural['near_reference_rejected'] += 1
        continue
    max_selected = max((jaccard(item['grams'], other['grams'])
        for other in selected), default=0.0)
    if max_selected >= THRESHOLD:
        natural['near_selected_rejected'] += 1
        continue
    selected.append(item)
    natural['selected'] += 1
stats['natural_random'] = {**dict(sorted(natural.items())),
    'shortfall': 20 - natural['selected']}
print(json.dumps({'selection_audit': stats}, ensure_ascii=False, sort_keys=True))

natural_selected, natural_stats = select_documents(pool, references, 0, 20, seed, True)
print(json.dumps({'actual_selector_natural_only': natural_stats['natural_random'],
    'actual_selector_natural_selected': len(natural_selected)}, sort_keys=True))
'@ | .\.venv\Scripts\python.exe -
```

Наблюденный summary, exit `0`:

```json
{"reference_files":314,"reference_document_rows":4998,"reference_unique_ids":1120,"reference_unique_normalized_texts":1025,"reference_inventory_sha256":"02900fe46ec4e2ba8c2d8c2bd0ddbfd9099ed0fb4f6231e3fd30f4265e0d55ac","eligible_unique_pool_after_id_exact_normalized_exclusions":8562,"prospective_output_exists":false}
{"selection_audit":{"joy":{"eligible_pool":364,"selected":10,"shortfall":0},"sadness":{"eligible_pool":27,"selected":10,"shortfall":0},"fear":{"eligible_pool":53,"selected":10,"shortfall":0},"anger":{"eligible_pool":52,"selected":10,"shortfall":0},"surprise":{"eligible_pool":17,"selected":10,"shortfall":0},"disgust":{"eligible_pool":0,"selected":0,"shortfall":10},"natural_random":{"eligible_pool":8562,"selected":20,"shortfall":0}}}
{"actual_selector_natural_only":{"eligible_pool":8562,"selected":20},"actual_selector_natural_selected":20}
```

Отдельно вызван настоящий public selector с requested quota, снова без вызова `build_package` и без writes:

```powershell
@'
import json
from pathlib import Path
from tools.build_seven_class_pilot import load_pool, load_references, select_documents
cache = Path(r'C:\Users\nikki\AppData\Local\absea-emotion\cache')
output = cache / 'seven-class-train-expansion-v3'
references = load_references(cache, output)
pool, _ = load_pool(cache, references)
try:
    select_documents(pool, references, 10, 20, 'seven-class-train-expansion-v3', True)
except ValueError as exc:
    print(json.dumps({'actual_selector_result': 'ValueError', 'message': str(exc),
        'output_exists': output.exists()}, sort_keys=True))
'@ | .\.venv\Scripts\python.exe -
# {"actual_selector_result":"ValueError","message":"insufficient candidates for disgust: 0 < 10","output_exists":false}
# exit 0 because the expected ValueError was caught; selector feasibility = FAIL
```

Protected hashes получены `Get-FileHash -Algorithm SHA256`; v3 проверен `Test-Path`. После всех read-only commands `seven-class-train-expansion-v3` отсутствует.

## CHANGES / PROTECTED INPUTS

- Создан только [research/seven-class-local-expansion-audit.md](research/seven-class-local-expansion-audit.md).
- `seven-class-train-expansion-v3`: **not created**; `candidates/worklist/annotation-rows/provenance/manifest/SHA256SUMS` отсутствуют.
- Pools, human labels, production source/config, builder, keywords и tests не редактировались.
- Dedup/review fields не генерировались, поскольку feasibility condition не выполнен.
- Inference, benchmark/evaluation, training, split/locked operations и test-reserve не запускались.
- Pytest не запускался: production/tooling code не менялся; verification состоит из воспроизводимых read-only actual-builder commands выше.

Контрольные SHA-256 после audit:

| Protected file | SHA-256 |
|---|---|
| `src/absa_emotion/aspects.py` | `bf24f7e78fcc6f7b6daee2d7586dc5a006c18a83e925c6acc031e891e7778214` |
| `src/absa_emotion/pipeline.py` | `acd143cf029da6dc7eb8b16e4e000e4eaaeaa729cf2f7ae558d3d2f588a230b2` |
| `src/absa_emotion/cli.py` | `ba0c10f10c97ad8d9cfc8a9375e442ad7f8574c7f07d690426d4601f3ee11242` |
| `config/aspects.json` | `16e24bf3ff6bde9b08c7fc41ed10bcb91cf4466d91876e8fd5b2835e25e4662f` |
| `config/entity_aspects.json` | `a570a3223d01a3978c2d2f569ebfdedece5756e928c55b2bd714b3b833a39a14` |
| `seven-class-pilot/manifest.json` | `2c2c30723543944b43e84ecbb635cafd9cead294f8565ef1f0dc78dd135a1780` |
| `seven-class-blind-dev-pool/manifest.json` | `99b4c69f7133e6bad3172f2b9f6ab952fd2717fa4c5f2ee66187a717de0f19d5` |
| `seven-class-test-reserve/manifest.json` | `a19154bf5acd83be600b3cf01cb3022e273b007d095a369da789812706bfeb9f` |
| `seven-class-human-pilot/manifest.json` | `940de4faa2b722035c228ed638c6aee4f36ec646e3c09ec0c03860030c497517` |
| `seven-class-human-clean/manifest.json` | `dbb36ab35bbfa01ecfd6d6556d376ad978551c5cb83a3acc8fa2882e6df41ad9` |
| `seven-class-blind-dev-v2/manifest.json` | `a6831aa1a0b0f93c3793f2da27496c3876969a81bba582c7d1234ce1c16d6a5a` |
| `seven-class-test-reserve-v2/manifest.json` | `dd41308cf30a9509f5663187865b780b657da150f12b33db299ccc8d3264884e` |
| `seven-class-blind-dev-gold/manifest.json` | `15d53455ed0cdd49667e6341f9254a4fe4baf1690d6eabd064164fd07ea2584e` |

Manifest paths находятся под cache root выше. Значения primary/v1/v2/dev-gold совпадают с ранее зафиксированными отчётами; protected files только читались.

## BLOCKERS / RESIDUAL RISKS

1. **v3 blocker:** broad-disgust `0 eligible / 10 required`. При неизменных keywords/source caches/references новый 80-document pool невозможен. Нужен новый local source с дополнительными документами, проходящими существующие filters/cues; никаких новых keywords или quota deviations этот report не предлагает как выполненные.
2. **Snapshot limitation:** cache может пополняться другими задачами. Counts относятся строго к inventory SHA-256 выше; после добавления любого cached non-dataset JSONL расчёт нужно повторить.
3. **Near-dedup boundary:** character 5-gram Jaccard `<0.85` не гарантирует удаление semantic paraphrases. Это не влияет на disgust exhaustion, потому что его `eligible_pool=0` уже до near-dedup.
4. **Not gold:** broad keywords и CEDR single-label retrieval обеспечивают candidate enrichment, но не доказывают author emotion/ABSA gold. Даже доступные other-cue/natural candidates требуют отдельного human review; class yield здесь не оценивался.
5. Git executable недоступен (`git` не распознан), поэтому `git status/diff` не выполнялись. Scoped write — только этот report; protected hashes и отсутствие v3 проверены напрямую.
