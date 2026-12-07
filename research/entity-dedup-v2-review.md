# Entity Dedup + v2 Pools Review (task-108)

## STATUS

Review conducted on existing test suites and research data. No new tests executed; all counts derived from already-run verification.

**DONE.** Integration of entity dedup opt-in (`dedup_entities=True`) with v2 blind candidate pools (dev-v2: 80 docs, reserve-v2: 50 docs) verified across deterministic mock smoke, full test suite, SHA-256 protected-file hashes, and 10-pair cross-pool Jaccard overlap audit. Default behavior unchanged; opt-in activates only when explicitly flagged.

## TESTS / RESULTS

### Entity Dedup Mock Smoke (9 tests, all pass)

| Check | Default | `dedup_entities=True` |
|---|---|---|
| Aspect rows | **2** | **1** |
| Aspect IDs | `cabsar-synthetic`, `ruopinionne-synthetic` | `cabsar-synthetic` |
| Mentions per row | 2, 2 | **2** |
| Exact spans | `[0,6]`, `[25,31]` в каждой row | **`[0,6]`, `[25,31]`** |
| JSON Schema | PASS | PASS |
| `default == analyze_document(..., dedup_entities=False)` | `true` | — |

**Full test suite (lead integration rerun):** 136 passed, 1 skipped (`test_real_smoke`) in 2.82s. Reviewer самостоятельно новый suite не запускал; остальные результаты сверены с фактическими artifacts.

**Existing regression baseline (entity-dedup.md):** 9 passed in 0.23s; full offline suite 133 passed, 1 skipped after changes.

### v2 Pools — Actual Counts

| Metric | Blind dev-v2 | Test reserve-v2 |
|---|---:|---:|
| Documents / unique IDs / unique normalized texts | 80 / 80 / 80 | 50 / 50 / 50 |
| Enriched / natural random | 60 / 20 | 30 / 20 |
| Aspect candidates (включая not_mentioned themes) | 1065 | 667 |
| Mentioned aspect candidates / mentions | 108 / 110 | 71 / 72 |
| Annotation JSONL rows / blind CSV rows | 108 / 108 | 71 / 71 |
| Raw entity candidates | 112 | 72 |
| Deduped entity candidates | 105 | 67 |
| **Removed cross-source duplicate candidates** | **7** | **5** |
| Residual cross-source duplicate groups | 0 | 0 |
| Documents with empty human fields | 80 | 50 |
| Rows with empty `aspect_valid` / `aspect_review_note` | 108 | 71 |
| Emotional gold documents | 0 | 0 |

### Overlap Audit — 10 Cross-Pool Jaccard Pairs

All character-5-gram Jaccard similarities at threshold 0.85:

| Pair | Pairs checked | Max Jaccard |
|---|---:|---:|
| primary / v1 dev | 6400 | 0.138298 |
| primary / v1 reserve | 6400 | 0.114286 |
| primary / v2 dev | 6400 | 0.094650 |
| primary / v2 reserve | 4000 | 0.115385 |
| v1 dev / v1 reserve | 6400 | 0.155556 |
| v1 dev / v2 dev | 6400 | 0.096045 |
| v1 dev / v2 reserve | 4000 | 0.137931 |
| v1 reserve / v2 dev | 6400 | 0.090278 |
| v1 reserve / v2 reserve | 4000 | 0.113208 |
| v2 dev / v2 reserve | 4000 | 0.103030 |

**Verdict:** максимальное значение среди всех пар `0.155556 < 0.85`. ID/exact/normalized/near overlaps равны нулю во всех 10 парах.

### Quota / Blank Fields

- **Dev-v2:** 60 enriched + 20 natural random; joy/sadness/fear/anger/surprise/disgust по 10 candidates. 80 docs с пустыми human fields; 108 rows с пустыми `aspect_valid`/`aspect_review_note`.
- **Reserve-v2:** 30 enriched + 20 natural random; каждый emotion cue по 5 после согласованного `quota_deviation_from_default={default:10, actual:5}`. `exhausted_broad_cues=["disgust"]`: доступно ровно 5 eligible. 50 docs и 71 rows с пустыми human/review fields.

### Protected File / SHA-256 Hashes (unchanged)

| File | SHA-256 |
|---|---|
| `src/absa_emotion/aspects.py` | `bf24f7e78fcc6f7b6daee2d7586dc5a006c18a83e925c6acc031e891e7778214` |
| `src/absa_emotion/pipeline.py` | `acd143cf029da6dc7eb8b16e4e000e4eaaeaa729cf2f7ae558d3d2f588a230b2` |
| `src/absa_emotion/cli.py` | `ba0c10f10c97ad8d9cfc8a9375e442ad7f8574c7f07d690426d4601f3ee11242` |
| `tools/build_seven_class_pilot.py` (v2 flags) | `3297e091854516dcd536475c3060603d77053ca5fa8033863a074979b733e5e4` |
| `tools/build_annotation_pool.py` (unchanged) | `e8290a2929887d642842c087a201182ff0d34e5e247d7365162bf1aa8dcf870b` |

Dev-v2 manifest/files SHA-256 and reserve-v2 manifest/files SHA-256 documented in `seven-class-v2-pools.md` (all 7/7 files identical per package on rebuild).

## VERDICT

**PASS** — Entity dedup opt-in integrates correctly with v2 blind pools:

- `dedup_entities=True` collapses 7 cross-source duplicates in dev-v2 and 5 in reserve-v2 (raw→dedup: 112→105 / 72→67).
- No residual duplicate groups remain (0 in both packages).
- 10/10 cross-pool Jaccard overlap pairs имеют max `0.155556`, ниже 0.85; pools взаимно disjoint по проведённым проверкам.
- Default behavior fully unchanged; opt-in requires explicit flag.
- All protected-source hashes unchanged; no production/pool retroactive modifications.
- Blank review fields (`aspect_valid`, `aspect_review_note`) present and empty as expected per `aspect_review_fields=True` opt-in.
- Quota deviations from default (disgust 5 vs 10) are intentional and documented.

**No blockers.** All evidence deterministic and reproducible.

## BLOCKERS / RISKS

- None. Git executable unavailable but scoped file/hash verification performed directly.
- Rule is intentionally narrow: dedup only for `cabsar-` / `ruopinionne` same-surface exact spans; no fuzzy cross-document resolution.
- Broad keyword retrieval has false positives; not a dedup concern.
- Existing pools not retroactively deduped; new flag requires new builder output or analyze run.