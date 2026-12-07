# Blind Importer Review (task-110)

## Findings

### 1. Test Results
- **24/24** blind-specific tests pass (`tests/test_import_blind_annotations.py`)
- **160/160** full test suite passes (1 expected opt-in real-inference test skipped)
- All tests use TDD-red synthetic data; no human import, training, or locked operations were run

### 2. Exactly-Once Partitions
- Verified: each `(document_id, aspect_id)` key appears in exactly one output partition
- Tested with accepted→human-verified, accepted+needs_adjudication→adjudication-queue, rejected→rejected-aspects, needs_review→aspect-review-queue
- No silent drop, no cross-partition duplication
- Output key count equals raw key count with no collisions

### 3. Canonical Text Preservation
- `text` field sourced exclusively from joined candidate document (`candidates.jsonl`)
- CSV `text`/spreadsheet escaping not used; `mentions`, aspect/sentence spans and quotes preserved from canonical annotation row
- Verified: `verified["text"] == escaped` and `verified["mentions"] == annotations[0]["mentions"]`

### 4. Fields & Metadata
- **All partitions** contain `annotator_id="synthetic-annotator"` and `verified_at="2026-01-02T03:04:05Z"`
- **All partitions** have `locked=False`
- Missing `annotator_id` or `verified_at` triggers `annotation_import_incomplete` error before any outputs are written
- Human fields (`author_emotion_label`, `annotator_id`, `verified_at`, etc.) overlaid from CSV onto canonical row basis

### 5. Yield (class_yield)
- `class_yield` counts **only** `accepted` rows in `human-verified.jsonl`
- Adjudication/rejected/review labels excluded from yield
- Zero verified rows → zero counts for all 7 emotion classes, empty `human-verified.jsonl`
- Example: 1 joy accepted + 1 rejected + 1 needs_adjudication accepted → `class_yield: {joy: 1, sadness: 0, fear: 0, anger: 0, surprise: 0, disgust: 0, neutral: 0}`

### 6. Determinism
- Repeated imports of identical inputs produce byte-identical outputs (5 JSONL files + manifest)
- JSON sorted keys, UTF-8 no BOM, compact separators, LF line endings
- Manifest includes source SHA-256 for 3 inputs + SHA-256 for 4 output files
- Partition sorting by `(document_id, aspect_id)` ensures stable order

### 7. Empty dev-v2 INCOMPLETE — Read-Only Evidence
- Dev-v2 inputs (7-class blind, incomplete human annotations) produce exit code 1
- Stderr output: structured JSON `{"error":{"code":"annotation_import_incomplete","message":"..."},"status":"INCOMPLETE"}`
- **No output directory created** — validation failure aborts before any files written
- Input SHA-256 checksums verified: `before == after` (no mutation of inputs)
- Error fields: missing `author_emotion_label`, `annotator_id`, `verified_at` at key `('r9-0083340c2042e085aec086f8', 'ruopinionne-a161c46b482a82de')`

### 8. Validation Failure Behavior
- `annotation_import_incomplete` → `status: INCOMPLETE`, structured stderr JSON, **no outputs created**
- Other validation errors (invalid emotion, locked=true, duplicate keys, missing documents) → `status: ERROR`, `code: annotation_import_error`, **no outputs created**
- CLI reports structured payload on exit 1; no partial files left in output directory

### 9. Contract Compliance (from research file)
1. Key sets (blind canonical) match exactly; candidate `document_id` unique; canonical key set matches candidate aspects with `status=mentioned`
2. `text` from candidate only; CSV/text escaping not used; spans/quotes from canonical
3. `aspect_valid`: empty → accepted; supported: accepted/rejected/needs_review; `locked=true` forbidden; output always `locked=false`
4. Every raw row requires non-empty `annotator_id` and `verified_at`; accepted without adjudication requires `author_emotion_label`; accepted with `needs_adjudication=true` allows empty label; non-empty label must be in EMOTIONS set
5. Exactly-one routing per key; no silent drop, no cross-partition duplication
6. Human/review fields from CSV overlaid; retrieval/preannotation hints never substituted as human labels
7. `class_yield` only from accepted in human-verified; zero verified → zero counts for all classes, empty verified JSONL

## Verdict

**PASS** — The blind aspect acceptance importer (task-109 / task-110) is correctly implemented and verified:

- All 24 blind-specific tests pass, all 160 suite tests pass
- Exactly-once partition routing verified across all 4 partition types
- Canonical text, mentions, spans, and quotes preserved correctly
- All metadata fields (annotator_id, verified_at, locked) present and correct in every partition
- Yield computation correct (accepted-only in human-verified, zero counts for empty verified)
- Full determinism confirmed (byte-identical outputs on rerun)
- Empty dev-v2 validation correctly produces INCOMPLETE status with structured error and **no output files created**
- Validation failures abort before any writes; no partial/leaked outputs
- No human import, training, or locked operations executed
- Contract terms (1-7) all satisfied per documented specification

The only remaining blocker is the dev-v2 data having missing human fields (`author_emotion_label`, `annotator_id`, `verified_at`), which is expected since the dev-v2 set is not yet labeled — the tooling acceptance is complete, and real class yield decisions require a populated CSV.

## Risks (residual)
- If output directory already contains files from a prior run, failed validation does **not** clean them ( documented in blocker #3 of research file)
- `annotator_id`/`verified_at` identity registry and timestamp format are out of scope for this importer
- This is a single-annotator train-pool importer; not an agreement calculator, P2 benchmark, or split/locked-evaluation tool