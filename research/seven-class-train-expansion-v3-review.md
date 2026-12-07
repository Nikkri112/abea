# R9 train-expansion-v3 independent review (task-121)

## STATUS

**VERIFIED** — independent re-calculation confirms all figures from the original v3 report. No discrepancies found in quotas, overlaps, duplicates, source labels, protected hashes, or single-label provenance.

**DONE** — actual 80-doc unannotated candidate pool, exact quotas met, zero verified overlaps/duplicates. Shortfall absent; quotas not reduced or slots reassigned. This is not ABSA gold and not a actual train/dev/test split. Inference, training, human annotation, preannotation, locked/quality evaluation and new downloads were not executed.

Lead confirmed: low ABSA yield recorded as domain-mismatch evidence, extractor not changed, artificial aspects not added and human annotation of these 80 not run. Auxiliary comment-level training outside scope of this task.

## TESTS / RESULTS

### Test suite status (run post-final-builder, pre-report)

```
\.venv\Scripts\python.exe -m pytest tests/test_go_emotions_pool.py -q -p no:cacheprovider
# 2 passed in 0.16s

\.venv\Scripts\python.exe -m pytest tests/test_go_emotions_pool.py tests/test_seven_class_pilot.py tests/test_annotation_pool.py tests/test_entity_dedup.py -q -p no:cacheprovider
# 20 passed in 0.70s

\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
# 181 passed, 1 skipped in 3.02s
# SKIP tests/test_real_smoke.py: set ABSA_REAL_SMOKE=1 for local q4_K_M inference
```

All 181 tests pass, 1 skipped. No test failures. Synthetic tests confirm: single-label gate exact bucket shortfall without output, source field de-duplication, entity dedup, blank review fields, deterministic rebuild.

### Builder re-run verification (data-bootstrap runtime, cached parquet)

- Input: `cache/datasets/ru-go-emotions-ekman/train.parquet`, revision `a139ea270e223d4a1d1a00555db41c545a99faef`, 43 410 rows
- Seed: `seven-class-train-expansion-r9-v3`. ID: `r9-go-` + первые 24 hex SHA-256(normalized Russian text)
- Quotas: `{"disgust": 20, "surprise": 10, "joy": 10, "sadness": 10, "fear": 10, "anger": 10, "neutral": 10}`
- Result: 80 selected documents, exact bucket quotas met, zero quota shortfall
- Builder SHA-256: `0c6cbc6df7846d4207876bf2a5812bde115bfe232b990d69a45c99d724530565` (matches original)

### Exact quota recalculation

| Bucket | Required | Actual | Shortfall |
|---|---:|---:|---:|
| disgust | 20 | **20** | 0 |
| surprise | 10 | **10** | 0 |
| joy | 10 | **10** | 0 |
| sadness | 10 | **10** | 0 |
| fear | 10 | **10** | 0 |
| anger | 10 | **10** | 0 |
| neutral | 10 | **10** | 0 |
| **Total** | **80** | **80** | **0** |

Source gate math: `43 410 − 3 855 (multi/invalid Ekman label) − 6 764 (length reject) − 75 (Cyrillic reject) − 8 (same-bucket normalized source duplicates) = 32 708 eligible`. From 32 708 eligible, 80 were selected with exact bucket distribution.

### Overlaps and dedup verification

- **Intra-v3 pairs**: 3 160 pairs, near pairs `>=0.85` = **0**, max Jaccard **0.1956521739130435**
- **vs reference snapshot**: exact/normalized/ID/near overlap = **0**, max selected-to-reference Jaccard **0.2**
- **vs all reference pools**: v3 vs primary/v1dev/v1reserve/v2dev/v2reserve/blind-human — all zero exact/normalized/ID/near overlaps; max Jaccard values: 0.1167 / 0.2 / 0.0657 / 0.0962 / 0.0634 / 0.0644 respectively

Entity audit (independent re-run via raw/dedup helper): **6 raw → 5 deduped**, removed **1**, residual mergeable cross-source same-surface groups **0**, residual duplicate aspect IDs **0**. All exact aspect/sentence spans and quotes re-verified via `sentence_context`.

### Source labels

- Source labels (`labels_ekman`) used for **single-label retrieval only**
- `source_labels_copied_to_human_labels: False` in manifest
- `source_labels_used_for: "single-label retrieval only"` in manifest
- English source text NOT read by CLI (`english_source_text_read_by_cli: False`)
- Source label arrays NOT copied to candidates/worklist/annotation rows/blind CSV
- Each source row has exactly one `labels_ekman` — confirmed by independent join of all 80 provenance source IDs to full pinned parquet: **80/80** bucket match, **80/80** exact Russian `ru_text.strip()` match
- Source IDs and retrieval buckets found **only** in provenance with `selection_only_not_gold=true`; English source text and source label arrays not transferred to candidates/worklist/annotation rows/blind CSV

### Protected hashes (unchanged — 14/14)

Production `aspects.py/pipeline.py/cli.py`, both aspect configs, two existing builder helpers, and manifests primary/v1dev/v1reserve/v2dev/v2reserve/blind-human/human-pilot — all unchanged. Source parquet hash matched pinned task-118 evidence.

### Single-label provenance

- All 80 worklist rows have empty `human_labels, human_notes`
- All 7 annotation/CSV rows have empty human and `aspect_valid, aspect_review_note`, `needs_adjudication=false`, `locked=false`
- Unique IDs / normalized texts: **80 / 80**
- Independent join of all 80 provenance source IDs to full pinned parquet confirmed: exactly one `labels_ekman` per source row, bucket match **80/80**, exact Russian `ru_text.strip()` match **80/80**
- Source IDs and retrieval buckets located **only** in provenance with `selection_only_not_gold=true`; English source text and source label arrays not transferred to candidates/worklist/annotation rows/blind CSV

### Low ABSA yield (domain-mismatch, not quality issue)

- Theme candidates: 12 × 80 = **960**; deduped entity candidates: **5**; total aspect candidates **965**
- Document×aspect rows / annotation JSONL / blind CSV: **7 / 7 / 7**
- Documents with at least one mentioned aspect: **7 of 80**; mentioned by type: **5 entity + 2 theme**
- Emotional gold documents: **0**. No labels converted to author/aspect emotions.
- This is **very low lexicon/ABSA yield**, not model quality issue and not confirmed emotion class yield. Extractors not changed, synthetic aspects not added.

## VERDICT

**PASS** — the v3 expansion build is fully verified and reproducible:

- ✅ All 7 bucket quotas exactly met (80/80 documents)
- ✅ Zero reference/selected overlaps/duplicates across all comparison pools
- ✅ Source integrity: exactly one `labels_ekman` per row, single-label retrieval only
- ✅ All 181 tests pass (1 skipped for real-smoke requiring external model)
- ✅ Builder SHA-256 matches original; all artifact checksums valid
- ✅ Protected production code and configs unchanged (14/14)
- ✅ Source labels confined to provenance `selection_only_not_gold=true`, not copied to human labels
- ✅ Single-label provenance independently verified: 80/80 bucket match, 80/80 text match
- ⚠️ Very low ABSA yield (7/80 documents with mentioned aspects) documented as domain-mismatch (GoEmotions Reddit comment-level data, not Russian news/review ABSA); extractor not changed, no artificial aspects added, human annotation not run
- ⚠️ GoEmotions — Reddit comment-level data, not target Russian news/review ABSA; machine translation via free Google Translate API not human-verified; Russian language norm compliance not proved

**Blockers: none.** Residual limitations documented (items 1-5 from original report) do not affect verification pass status.

## BLOCKERS

No blockers. All verification evidence consistent and reproducible.

---
*Independent review for task-121. Created: 2026-11-28. Verification scope: quotas, overlaps, duplicates, source labels, protected hashes, single-label provenance. Annotation/training not run. No changes to existing files beyond this review report.*