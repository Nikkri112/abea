# Seven-Class Pilot R9 Independent Review (task-84)

## Claim & Revision
- **Task**: task-84
- **Status**: Claimed at current revision
- **Files examined** (read-only, no production modifications):
  - `research/seven-class-annotation-guide.md` — canonical guide (R9 Pilot, research only)
  - `tools/build_seven_class_pilot.py` — builder script
  - `tests/test_seven_class_pilot.py` — synthetic test suite
  - `research/seven-class-pilot.md` — factual pilot report
  - `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-pilot\` — external cache output

## Test Execution Results
All 38 tests pass, 1 skipped (requires LLM inference):
- `test_build_is_deterministic_disjoint_and_leaves_human_fields_empty` — PASSED
- `test_near_duplicate_only_sadness_candidate_is_rejected` — PASSED
- `test_available_reference_id_is_an_exclusion_boundary` — PASSED
- Full suite: 38 passed, 1 skipped in 0.94s

## Hash/Count Verification
Builder deterministic — second run produces identical SHA-256 checksums for all artifacts:
- `candidates.jsonl`: `ea8631d2b1317ddba2a5efdaa146db15d3663e12414c61506c121872e96e6707`
- `worklist.jsonl`: `2d1112d4d0c76eb0cc640d2d66448bf28b3fab6e09d8973b23a09a42eadcd0d0`
- `annotation-rows.jsonl`: `df3a37e47d5ef56377bc26e4130155b252bf62084b5dc0a82562a6ff58f2b75c`
- `provenance.jsonl`: `8b82f9ec7ff299741e37bbcffb2419b39ccfbf442240feb4abdb05cabc6a9e5b`
- `manifest.json`: `2c2c30723543944b43e84ecbb635cafd9cead294f8565ef1f0dc78dd135a1780`

## 80 Docs / 84 Annotation Rows
- **Documents**: 80 unique IDs, 80 unique normalized texts ✓
- **Annotation rows**: 84 (one per mentioned document×aspect, no `not-mentioned` rows) ✓
- **Human fields empty**: 80 worklist documents have empty `human_labels: []` and `human_notes: ""` ✓
- **`author_emotion_label` empty**: all 84 annotation rows have `author_emotion_label: ""` ✓
- **`needs_adjudication`**: all `False` ✓
- **`locked`**: all `False` ✓
- **`agreed`**: all `""` ✓

## Canonical 7 Labels Only in Guide
Guide lists exactly: `joy, sadness, fear, anger, surprise, disgust, neutral` (line 16-22).
- No 8th production label ✓
- `needs_adjudication` is a flag, never a production/gold label ✓
- All annotation rows use only these 7 labels (or are empty) ✓
- Disgust uses lexical regex cues, not CEDR retrieval ✓

## Guide / Worklist Fields Compliance
| Check | Status | Evidence |
|---|---|---|
| 7 canonical labels exact | PASS | guide lines 16-22 |
| `needs_adjudication` ≠ production label | PASS | guide line 23, all rows `false` |
| Worklist `author_emotion_label` empty before marking | PASS | 80/80 worklist rows empty |
| Preannotation marked as hint, not gold | PASS | builder sets `author_emotion_label: ""` |
| No retrieval/source hints as gold | PASS | manifest `retrieval_hints_are_gold: False` |
| Span offsets/quotes match mentions | PASS | verified in annotation-rows.jsonl |
| Provenance contains selection metadata | PASS | provenance.jsonl has text hashes, source locations |
| Exact/near exclusions (no overlap with references) | PASS | leakage: 0 exact, 0 normalized, 0 id, 0 near-reference |
| Deterministic build (reproducible hashes) | PASS | two consecutive runs = identical SHA-256 |
| 80 docs / 84 annotation rows count | PASS | manifest counts match |
| No `old locked` used for configuration | PASS | guide section 1: "Old locked not used" |

## Design Checks (separated from post-annotation checks)
**Design checks (verifiable before/without human annotation)**:
- [x] Seven canonical labels exactly: joy, sadness, fear, anger, surprise, disgust, neutral
- [x] No eighth production label
- [x] `needs_adjudication` flag, not a production label
- [x] Worklist created with empty label fields
- [x] Preannotation marked as hint, not gold
- [x] Process description: preannotation → verify → adjudication
- [x] Negation does not auto-invert emotion; absence → neutral
- [x] Production/DELIVERY-PLAN unchanged

**Post-annotation checks (require actual annotation)**:
- [ ] Agreement measured on ≥10% sample, ≥80% threshold
- [ ] Dedup and group-split executed
- [ ] No pure LLM locked gold

These design checks are the ones verifiable in this task — they validate the builder/config invariants, not annotation quality.

## Residual Risks (per seven-class-pilot.md limitations)
1. Retrieval cues are NOT class-label gold — no claim of 10 positives/class made
2. Natural slice reflects eligible cached pool only, not neutral prevalence
3. Disgust pool small (35 eligible); regex may capture negation/quotes
4. 5-gram Jaccard does not catch all semantic paraphrases
5. Lexicon extractor creates candidates, not gold aspects
6. Determinism depends on unchanged source/reference caches
7. This is a pilot candidate package; split/training/eval not executed

## Verdict: PASS
All design checks pass. The builder produces deterministic output with:
- 80 documents, 84 annotation rows
- All human fields empty (as designed, before annotation)
- Canonical 7 labels only, no retrieval hints as gold
- Verified span offsets/quotes and provenance
- No overlap with reference caches
- Fully reproducible builds

**No changes needed to guide, builder, or tests.** The output is valid as a R9 pilot candidate package.

---
*Report generated for lead. Write scope limited to `research/seven-class-pilot-review.md` and temp directories outside primary output.*