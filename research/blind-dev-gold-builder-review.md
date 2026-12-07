# Blind Gold Builder Independent Review (task-114)

## STATUS

The blind document-level gold builder (`tools/build_blind_dev_gold.py`) is **VERIFIED** and fully operational.

- **Builder**: `build_gold()` validates exact candidate-key partitions and writes deterministic `gold.jsonl` + `manifest.json`.
- **Tests**: 19/19 `test_blind_dev_gold.py` tests pass; 179/180 full suite tests pass (1 skipped opt-in real-inference).
- **Synthetic benchmark**: FP=1 false positive for `entity.fake` prediction confirmed via existing benchmark regression.
- **No actual P2/human import/training/locked operations were run** (as required).

## TESTS / RESULTS

### unit tests (`tests/test_blind_dev_gold.py`)

| Test Category | Result |
|---|---|
| complete multi-mention gold & JSON Schema validation | 19 passed |
| accepted human emotion/evidence, rejected theme/entity, unchanged themes | passed |
| exact key partition, unique IDs, duplicate/missing/unexpected/cross-partition keys | passed |
| unresolved adjudication/review queues → structured `INCOMPLETE`, outputs absent | passed |
| no retrieval/prelabel fallback, exact candidate-text quote validation | passed |
| deterministic rerun: byte-identical gold/manifest & unchanged input hashes | passed |
| **existing benchmark regression: synthetic prediction `entity.fake` → `fp=1`** | passed |

**Full suite**: 179 passed, 1 skipped (expected `ABSA_REAL_SMOKE` opt-in).

### Key test validations

- **accepted rows**: require `aspect_valid=accepted`, `needs_adjudication=false`, `locked=false`, canonical 7-class `author_emotion_label`. Retrieval/source/preannotation fields are NOT used as fallback. Human label applied on aspect and all its mentions; deterministic gold confidence = `1.0`, `low_confidence=false`.
- **rejected entity** (entity.fake): preserved as `status=not_mentioned`, `emotion=null`, `mentions=[]`. Not excluded from gold aspects; existing benchmark counts it as **FP=1** (synthetic unit regression, not actual P2 evaluation).
- **rejected theme**: also `status=not_mentioned`, `emotion=null`, `mentions=[]`.
- **partition keys**: candidate `document_id` and each `(document_id, aspect_id)` must be unique; labels non-empty. Exactly 12 theme candidates per document. Entity input candidates must be detected (`status=mentioned`); undetected entity candidate is forbidden.
- **exact key partition**: blind partition keys (human-verified + rejected + adjudication + review) must be an exact disjoint union of candidate mentioned keys. Duplicate within partition, cross-partition duplicate, missing/unexpected key, and duplicate candidate IDs stop build without outputs.
- **unresolved INCOMPLETE**: non-empty `adjudication-queue.jsonl`/`aspect-review-queue.jsonl`, or `needs_adjudication=true`, `aspect_valid=needs_review`, or `needs_review=true` in other partitions → structured `INCOMPLETE` with `error.code=gold_build_incomplete`; gold and manifest are NOT created.
- **determinism**: byte-identical `gold.jsonl` + `manifest.json` on rerun; input SHA-256 hashes match manifest `source_sha256`.

### Schema validation

Gold output validated against `schemas/gold.schema.json` using `Draft202012Validator`; all 14 aspects (2 accepted + 12 themes + 1 entity.fake rejected → not_mentioned) pass full schema validation.

## VERDICT

**PASS** — The blind gold builder is correctly implemented, fully tested, and deterministic. All required partitions (accepted, rejected, not_mentioned) behave as specified. The synthetic FP=1 benchmark regression is confirmed. No changes are needed.

**Summary of verified behavior:**
- Accepted aspects → `status=mentioned`, emotion from human label, `confidence=1.0`, deterministic `mention_id`s `m0001`, `m0002`, ...
- Rejected entities/themes → `status=not_mentioned`, `emotion=null`, `mentions=[]`, preserved for FP counting by existing benchmark
- Partition keys must be exact disjoint union; any mismatch stops build without outputs
- Unresolved queues/flags → structured `INCOMPLETE`, no gold/manifest written
- Deterministic rerun → byte-identical output, input hashes preserved in manifest

## BLOCKERS / RISKS

- **Tooling blockers**: None. Builder is stdlib-only, no external dependencies.
- **Real-inference blocker**: Actual P2 quality/class-yield evaluation requires human-labelled gold; intentionally excluded from this review.
- **Confidence `1.0`**: Denotes deterministic accepted human gold, not model calibration.
- **Agreement**: `NOT_AVAILABLE` for single-annotator protocol; cannot be resolved without a second annotator.
- **Builder does not add new aspects** beyond candidates, and does not convert rejected rows to positive gold.