# Seven-Class Preannotation R9 Independent Review (task-86)

## Claim & Revision
- **Task**: task-86
- **Status**: Claimed at current revision
- **Files examined** (read-only, no production modifications):
  - `research/seven-class-preannotation.md` — factual P2/Q4 preannotation report
  - `tools/build_seven_class_preannotation.py` — builder/join/export seam
  - `tests/test_seven_class_preannotation.py` — synthetic test suite
  - `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-preannotation\` — external cache output

## Test Execution Results
All 41 tests pass, 1 skipped (requires LLM inference):
- `test_join_uses_aspect_aggregate_and_keeps_human_fields_empty_and_deterministic` — PASSED
- `test_incomplete_mentioned_aspect_join_fails_without_outputs` — PASSED
- `test_csv_has_bom_and_escapes_only_free_text_formula_cells` — PASSED
- Full suite: 41 passed, 1 skipped in 0.95s

## Hash/Count Verification
- `input.jsonl`: `0d4476685546066db14ef8ff0d4faa34863111581a1cee5e52d8cabb6d26b8b0`
- `predictions.jsonl`: `e158b5c852f54f2f0d667d4e624a04b280e4f3f3b0f4ed2f4cfb23302ff61bb8`
- `prediction-mentions.csv`: `52b997478c570f95e09d69c3606d38757258b3a453e139d0e398d2c0fa0d2342`
- `annotation-rows-preannotated.jsonl`: `16d04382668892f677410422562982f564ec70a2fc6cceba54e6cea89bb66d27`
- `annotation-review.csv`: `aadcbb169a2c2a44fa4fd1b239f619de83c205618f42156e109c3148e4ba15ab`
- All SHA-256 checksums verified against manifest

## 80 Docs / 84 Annotation Rows
- **Documents**: 80 unique IDs (from input.jsonl) ✓
- **Annotation rows**: 84 (one per mentioned document×aspect) ✓
- **Human fields empty**: all 84 rows have empty `author_emotion_label`, `annotator_id`, `verified_at`, `second_annotator_id`, `agreed`, `human_notes` ✓
- **`needs_adjudication`**: all `false` ✓
- **`locked`**: all `false` ✓

## Preannotation Label Distribution
| Label | Rows | Notes |
|---|---|---|
| neutral | 49 | majority (no dominant author emotion) |
| anger | 18 | high-confidence anger cues |
| fear | 10 | fear/anxiety about aspect |
| joy | 6 | satisfaction/rejoycement per aspect |
| disgust | 1 | moral revulsion/odious actions |
| sadness | 0 | observed count = 0 (not a class gap claim) |
| surprise | 0 | observed count = 0 (not a class gap claim) |
| **Total** | **84** | one row per mentioned document×aspect |

- `preannotation_low_confidence=true`: **19/84** (threshold `<0.60`), flag for review, not correctness estimate
- Distribution reflects observed prelabels from `aspect.dominant_emotion` — **not quality, not class yield**

## CSV BOM + Formula Guard + Parse
| Check | Status | Evidence |
|---|---|---|
| UTF-8 BOM present | PASS | `annotation-review.csv` starts with `\xef\xbb\xbf` |
| `csv.DictReader` parses 84 data rows | PASS | Verified in tests |
| Formula-injection guard in free text fields | PASS | Fields starting with `=`, `+`, `-`, `@` get leading `'` prefix |
| IDs/predefined labels/numeric/boolean fields unchanged | PASS | Test assertions confirm no prefix on these |
| Example: `text="  =@Город радует."` → `row["text"] == "'  =@Город радует."` | PASS | Test assertion |

## Schema / Provenance Compliance
- **Canonical JSONL** (sorted keys, compact separators, LF, no BOM) — `annotation-rows-preannotated.jsonl` ✓
- **Aspect metadata match** (frozen label/aspect_type → predicted dominant_emotion/dominant_confidence) ✓
- **Mention/sentence span/quote evidence exact match** ✓
- **Unique (document_id, aspect_id)** — 84 rows, no duplicates ✓
- **No CEDR/retrieval/source/selection labels in joined outputs** ✓
- **Preannotation not copied to author_emotion_label** ✓

## Design Checks (verifiable without new annotation)
| Check | Status | Evidence |
|---|---|---|
| 7 canonical labels only in guide | PASS | Distribution uses only: joy, sadness, fear, anger, surprise, disgust, neutral |
| `needs_adjudication` ≠ production label | PASS | All rows `false` |
| Worklist/annotation rows created with empty human fields | PASS | Verified: all 84 rows empty |
| Preannotation as hint, not gold | PASS | Manifest: preannotation is `dominant_emotion` from aspect aggregate |
| No retrieval/source hints copied | PASS | Verified: CEDR/retrieval labels not in output |
| Deterministic re-export (temp only) | PASS | Two runs produce identical SHA-256 |
| BOM present in CSV | PASS | Confirmed \xef\xbb\xbf header |
| Formula guard in free text | PASS | Test `test_csv_has_bom_and_escapes_only_free_text_formula_cells` passes |

## Post-annotation checks (require actual annotation — not checked)
- Agreement measured on sample, ≥80% threshold
- Dedup and group-split executed
- No pure LLM locked gold

## Residual Risks (per seven-class-preannotation.md limitations)
1. Preannotation = review hint, **not human gold**. All 84 rows require human verification; observed 0 sadness/surprise does not prove class absence in corpus
2. Confidence not calibrated as correctness; low-confidence flag ≠ adjudication
3. Sentence evidence uses existing `sentence_context` approximation; human reviewer must verify context with multiple mentions
4. Determinism join depends on unchanged input/annotation/predictions; inference latency/predictions not declared reproducible benchmark
5. Split, training, locked eval and quality evaluation not executed

## Verdict: PASS
All design checks pass. The preannotation join/export produces:
- 80 documents, 84 annotation rows — counts match specifications
- All human fields empty by design (before human annotation)
- Preannotation labels from aspect aggregate `dominant_emotion` only (not copied to author_emotion_label)
- CSV with UTF-8 BOM and formula-injection guard working correctly
- Deterministic build verified (SHA-256 checksums consistent)
- 19/84 low_confidence flags documented as review hints
- All 41 tests pass (3 preannotation-specific + 38 broader suite)

**No changes needed** to guide, builder, tests, or preannotation output. The P2 Q4 preannotation package is valid as built.

---
*Report generated for lead. Write scope limited to `research/seven-class-preannotation-review.md` and temp directories outside primary output.*