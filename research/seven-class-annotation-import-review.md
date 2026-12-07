# Seven-Class Annotation Import Independent Review (task-90)

## Claim & Revision
- **Task**: task-90
- **Status**: Claimed at current revision
- **Files examined** (read-only, no production modifications):
  - `tools/import_seven_class_annotations.py` — fail-fast import seam
  - `tests/test_seven_class_annotation_import.py` — synthetic test suite (15 tests)
  - `research/seven-class-annotation-import.md` — original importer report
  - `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-preannotation\annotation-review.csv` — original CSV (read-only validation)
  - `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-preannotation\annotation-rows-preannotated.jsonl` — canonical JSONL (read-only)

## Test Execution Results
All 15 annotation import tests pass, full suite: 60 passed, 1 skipped (requires LLM inference):
- `test_valid_import_is_deterministic_and_separates_adjudication` — PASSED
- `test_incomplete_row_fails_without_outputs` (3 parametrized: author_emotion_label, annotator_id, verified_at) — all PASSED
- `test_noncanonical_emotion_is_rejected_without_outputs` (4 parametrized: mixed, positive, negative, unknown) — all PASSED
- `test_locked_pilot_row_is_rejected_without_outputs` — PASSED
- `test_changed_missing_and_duplicate_human_keys_fail_without_outputs` (3 parametrized: changed, missing, duplicate) — all PASSED
- `test_duplicate_canonical_key_fails_without_outputs` — PASSED
- `test_spreadsheet_escaped_csv_never_replaces_canonical_text_or_mentions` — PASSED
- `test_cli_reports_structured_incomplete_without_outputs` — PASSED
- Full suite: 60 passed, 1 skipped in 1.03s

## Canonical JSONL vs CSV Guard
| Check | Status | Evidence |
|---|---|---|
| `text`, `mentions`, aspect/sentence spans/quotes from CSV never replace canonical JSONL values | PASS | `test_spreadsheet_escaped_csv_never_replaces_canonical_text_or_mentions` asserts imported `text` and `mentions` remain exactly as in canonical JSONL, including leading `=`/`@` characters |
| Spreadsheet-escaped CSV apostrophe (`'`) preserved as literal in CSV, not stripped | PASS | CSV contains `'  =@Город радует.` but imported JSONL preserves `  =@Город радует.` exactly |
| `author_emotion_label` from CSV maps to verified rows only | PASS | Verified in `test_valid_import_is_deterministic_and_separates_adjudication` |
| `preannotation_label` sourced from canonical JSONL, not CSV | PASS | Manifest `prelabel_agreement` compares verified human label vs canonical prelabel |
| No real class labels fabricated — labels only from `EMOTIONS` tuple | PASS | `test_noncanonical_emotion_is_rejected_without_outputs` rejects `mixed`, `positive`, `negative`, `unknown`; any label not in `("joy", "sadness", "fear", "anger", "surprise", "disgust", "neutral")` raises `AnnotationImportError` |

## Original CSV Validation (read-only, reported in research file)
- **CSV**: `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-preannotation\annotation-review.csv`
- **84 data rows**; human fields `author_emotion_label`, `annotator_id`, `verified_at` all empty; `needs_adjudication=false`
- **CLI invoked** with output path `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-annotation-import-validation`
- **Result**: exit `1`, stderr:
  ```json
  {"error":{"code":"annotation_import_incomplete","message":"incomplete human annotation at ('r9-ee56d742c736dada0430a9d4', 'ruopinionne-3715d0b69e2e0866'); missing=['author_emotion_label', 'annotator_id', 'verified_at']"},"status":"INCOMPLETE"}
  ```
- **OutputExists=false**: No output directory, no `human-verified.jsonl`, `adjudication-queue.jsonl`, or `manifest.json` created
- **Downstream SHA-256 unchanged**: Input CSV and canonical JSONL hashes verified before/after validation attempt

This is expected behavior — the import fail-fast correctly rejects incomplete human annotation rows without producing output, consistent with design.

## Design Checks (synthetically verified)
| Check | Status | Evidence |
|---|---|---|
| Join by `(document_id, aspect_id)` only | PASS | `unique_index` raises on duplicate keys in both CSV and canonical JSONL |
| CSV required columns: `document_id`, `aspect_id`, `needs_adjudication`, `locked`, `*HUMAN_FIELDS` | PASS | `required.issubset(reader.fieldnames)` validation at line 72-75 |
| Each row completed as verified (needs_adjudication=false, canonical label, nonempty annotator_id/verified_at) **or** adjudication (needs_adjudication=true, label canonical) | PASS | Enforced at lines 89-103; partial rows raise `annotation_import_incomplete` |
| `locked=true` forbidden for pilot rows | PASS | `test_locked_pilot_row_is_rejected_without_outputs` |
| Non-canonical labels (`mixed`, `positive`, `negative`, `unknown`, any 8th class) rejected | PASS | 4 parametrized tests + general validation at line 93-94 |
| Partial row with `needs_adjudication=false` and missing label/annotator/timestamp → incomplete, **not** silently moved to adjudication | PASS | `test_incomplete_row_fails_without_outputs` + design line 34-35 |
| `text`, `mentions`, aspect/sentence spans/quotes from CSV never replace canonical values | PASS | `test_spreadsheet_escaped_csv_never_replaces_canonical_text_or_mentions` |
| `prelabel_agreement` compares verified human label vs canonical prelabel, scope descriptive_pilot_only_not_p2_benchmark | PASS | Manifest output at lines 121-125 |
| `class_yield` counts only verified human labels, not preannotation or adjudication | PASS | Manifest output at line 120; scope documented at line 48 |
| `p2_benchmark=false`, `dev_split_created=false`, `locked_split_created=false` in manifest | PASS | Lines 115-131 |
| Deterministic: same inputs → identical bytes output on rerun | PASS | `test_valid_import_is_deterministic_and_separates_adjudication` line 104-105 |
| CLI structured incomplete without outputs | PASS | `test_cli_reports_structured_incomplete_without_outputs` lines 191-207 |

## Negative/Synthetic Paths Verified
All fail-fast guards work without producing output files:
- **Incomplete rows** (missing `author_emotion_label`, `annotator_id`, or `verified_at`) → `AnnotationImportError` with code `annotation_import_incomplete`, no outputs created
- **Non-canonical emotion labels** (`mixed`, `positive`, `negative`, `unknown`, any label not in EMOTIONS tuple) → `AnnotationImportError`, no outputs created
- **Locked pilot rows** (`locked=true`) → `AnnotationImportError` with message "locked pilot rows are forbidden", no outputs created
- **Changed/missing/duplicate human keys** (aspect_id changes, row count changes, duplicate aspect_ids) → `AnnotationImportError`, no outputs created
- **Duplicate canonical keys** in JSONL → `AnnotationImportError` with message "duplicate canonical aspect key", no outputs created
- **CLI** reports structured JSON `{status: "INCOMPLETE", error: {code: "annotation_import_incomplete"}}` on stderr, exit code 1, no output directory created

## Positive/Success Path
- Valid human CSV with complete rows (all 7 required human fields populated, correct canonical emotion label) → exit 0, manifest JSON to stdout, three deterministic output files: `human-verified.jsonl`, `adjudication-queue.jsonl`, `manifest.json`
- Verified/adjudication separation: rows with `needs_adjudication=true` go to adjudication-queue, rows with `needs_adjudication=false` and complete fields go to human-verified
- Byte-identical rerun of same inputs produces identical output bytes (deterministic SHA-256)

## Residual Risks (per seven-class-annotation-import.md)
1. **Real human CSV absent** — blocks only actual import, real class yield/agreement, and subsequent data decisions; tooling acceptance via synthetic tests and read-only incomplete validation
2. `annotator_id`/`verified_at` checked for presence only; format normalization and identity registry not addressed in this task
3. Validation terminates before writes, but three output writes not atomic in external I/O failure; pre-existing outputs not deleted on failed validation; future real import should use empty output directory
4. **Pilot importer**, not inter-annotator agreement calculator, not P2 benchmark, not split/training/locked-evaluation instrument
5. Zero verified rows → `prelabel_agreement.ratio=null`; zero counts do not prove class absence outside marked pilot

## Verdict: PASS
All 15 annotation import tests pass. The import seam is correctly implemented:
- Fail-fast validation rejects incomplete/invalid CSVs without producing output files
- Canonical JSONL values (text, mentions, spans, quotes) are never contaminated by CSV spreadsheet escaping
- Non-canonical emotion labels are rejected; only the 7 canonical labels accepted
- Locked pilot rows are forbidden
- Verified/adjudication rows are properly separated
- Deterministic output verified (same inputs → identical bytes)
- CLI reports structured errors without creating outputs
- Original CSV validation correctly rejected incomplete rows (84/84 with empty human fields → INCOMPLETE)

**No changes needed** to guide, importer, or tests. The annotation import tool is valid as designed.

---
*Report generated for lead. Write scope limited to `research/seven-class-annotation-import-review.md` and temp directories outside primary output.*