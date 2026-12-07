# Go Quality Decision + Trainer Enforcement Independent Review (task-127)

## STATUS

**VERIFIED** — all focused/full tests pass; thresholds, hashes, mismatch, stale/missing decisions, and dry-run without outputs all verified. Full training not required nor run.

## TESTS / RESULTS

### Quality Decision Tests (test_go_quality_decision.py)
- **17/17 passed** in 0.39s
- Covered: exact boundary passes (18/24=0.75 inclusive), per-class at 0.50, FAIL gate naming and reasons, missing/short/duplicate/unknown/text-mismatch/blank/invalid review rejection, deterministic SHA-256 hash on replay, complete `failed_gates`/`reasons` population

### Trainer Enforcement Tests (test_train_go_auxiliary.py)
- **21/21 passed** in 0.52s
- Covered: dry-run without review/decision (always `training_run=false`, `training_allowed=false`), `--allow-training` flag required, `--allow-training` + incomplete review blocks with `QUALITY_REVIEW_INCOMPLETE`, decision FAIL blocks with `QUALITY_DECISION_FAILED`, decision MISMATCH blocks with `QUALITY_DECISION_MISMATCH`, PASS decision reaches monkeypatched trainer without real fitting

### Full Test Suite (excluding real-smoke)
- **221/221 passed** in 3.04s (1 skipped: `test_real_smoke.py` needs `ABSA_REAL_SMOKE=1`)

### Key Observed Results (from existing go-quality-decision.md)

| Scenario | Outcome |
|---|---|
| Inclusive boundaries: `18/24=0.75`, `disgust=6/12=0.50` | PASS, deterministic replay produces identical bytes |
| Overall FAIL with 7 `no` (`17/24≈0.708 < 0.75`) | FAIL with correct `failed_gates` and `reasons` |
| Per-class-only FAIL | FAIL with per-class gate reported |
| Missing/short/duplicate/unknown/text-mismatch/blank/invalid review | exit 1, `QUALITY_REVIEW_INCOMPLETE`, no decision file created |
| Trainer missing/FAIL/stale decision | blocked with codes `QUALITY_REVIEW_INCOMPLETE`, `QUALITY_DECISION_REQUIRED`, `QUALITY_DECISION_MISMATCH`, `QUALITY_DECISION_FAILED` before model trainer starts |
| PASS integration | reaches existing trainer seam (2450 fit / 350 aux-dev rows) with trainer monkeypatched (no real fitting/optimizer/model loading) |
| Dry-run (no review, no decision) | exit 0, `DRY_RUN_PASS_NOT_TRAINING`, `training_run=false`, `training_allowed=false`, fit/aux-dev SHA-256 computed, no output directory created |

## THRESHOLDS / RATES / COUNTS

### Pre-registered fixed constants (CLI, not derived from human responses)

| Gate | PASS condition |
|---|---:|
| Overall `label_correct` | `yes / 24 >= 0.75` |
| Overall `translation_ok` | `yes / 24 >= 0.75` |
| `disgust.label_correct` | `yes / reviewed disgust rows >= 0.50` |
| Other reviewed class `label_correct` | `yes / reviewed class rows >= 0.50` |

### Thresholds embedded in decision output

```json
"thresholds": {
    "overall_label_correct": 0.75,
    "overall_translation_ok": 0.75,
    "class_label_correct": {"disgust": 0.50, "surprise": 0.50, "anger": 0.50, "neutral": 0.50}
}
```

### Rate computation (verified via test assertions)

- `rates.overall.label_correct = yes_count / 24`
- `rates.overall.translation_ok = yes_count / 24`
- `rates.by_class[label].label_correct = yes_count / reviewed_class_rows`
- Inclusive boundary: exact boundary value passes (e.g., 0.75 with exactly 18/24 yes)

### Counts structure (verified)

- `counts.reviewed_rows` = 24 (exactly)
- `counts.unique_source_rows` = 24 (each source_id unique, each exists in train.jsonl)
- `counts.by_class[label].label_correct` = {"no": 6, "yes": 6} for disgust at 0.50

## HASHES / DETERMINISM

### `decision_sha256`

- Computed as SHA-256 of canonical UTF-8 JSON of the result dict **without** the `decision_sha256` field
- `sort_keys=true`, `compact separators (",", ":")`, `ensure_ascii=false`, `allow_nan=false`
- Same input bytes + same paths → byte-identical pretty JSON on repeated runs
- Verified: actual subprocess CLI PASS on inclusive boundaries gave identical bytes and correct recomputed hash on replay

### Input hashes recorded in decision

- `train.sha256`: SHA-256 of `train.jsonl` bytes
- `quality_review.sha256`: SHA-256 of `quality-review-human.csv` bytes (normalized `utf-8-sig`)
- Changing train/review bytes or paths requires regenerating the decision; stale/edited decision intentionally blocked

### Source-code SHA-256 (changed since prior baseline)

```
941889915f22c20c47295c0a9d80672339b18ee563c934203b3d4503ca2e1063  tools/evaluate_go_quality_review.py
b6e97d2a4de79e16a0deafd8467111fc64d161d661c1203f2c6463dd91471249  tools/train_go_auxiliary.py
c3e4c64f33bb05eb21aee10f7af1e44c85a81dffa5ee1dcf26a6c78ee101e1fc  tests/test_go_quality_decision.py
5abe28a21cdddffb15132e014ad95dcf96e3fbbceea8725b6f026296c3cdf087  tests/test_train_go_auxiliary.py
```

## MISMATCH / STALE / MISSING DECISIONS

### Mismatch detection

- `tools/train_go_auxiliary.validate_quality_decision()` recomputes the deterministic decision from current `train.jsonl` + `quality-review-human.csv` and compares JSON-value equality
- Mismatch code: `QUALITY_DECISION_MISMATCH` — training blocked even if a decision file exists
- Verified by test `test_cli_blocks_full_training_without_current_pass_decision` with `"mismatch"` mode

### Stale/edited decision

- Any change to train/bytes, paths, or the decision contract (24 rows, yes/no fields, thresholds) causes mismatch
- Intentionally blocked; user must regenerate decision with current inputs

### Missing decision

- If `quality-decision.json` does not exist: code `QUALITY_DECISION_REQUIRED`
- Trainer blocks with this error before any model loading

### Missing/incomplete review

- If no `quality-review-human.csv` or it has wrong structure: code `QUALITY_REVIEW_INCOMPLETE`
- Trainer blocks before decision validation

## DRY-RUN WITHOUT OUTPUTS

### Behavior

- `main(["--train", ..., "--dry-run"])` → exit 0
- Produces manifest with `status: "DRY_RUN_PASS_NOT_TRAINING"`
- `training_run: False`, `training_allowed: False`
- `quality_claim: False`, `news_dev_or_reserve_used: False`
- `quality_gate.human_review_status`: `"PENDING"` (if no review present) or review's status
- `split` computed: `fit_train_rows=2450`, `aux_dev_rows=350`, per-class breakdown
- No `quality-decision.json` is written
- No output directory is created
- **Does not require** review or decision — purely validates data split

### Verified command

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_train_go_auxiliary.py::test_cli_dry_run_validates_split_without_review_or_training -q -p no:cacheprovider
# exit 0, all assertions pass
```

## VERDICT

**PASS** — The quality decision + trainer enforcement system is:

- ✅ Deterministic: same inputs → same SHA-256 decision, reproducible CLI
- ✅ Correctly gated: full training blocked without `--allow-training`, without complete 24-row review, without matching decision, or with `training_allowed=false`
- ✅ Threshold-compliant: inclusive boundary values pass (0.75 at 18/24, 0.50 at exact class quotas)
- ✅ Mismatch/ stale detection: decision validated against current input bytes before trainer starts
- ✅ Dry-run: validates data split without requiring review/decision, never trains
- ✅ All 221 tests pass (1 skipped for real-smoke requiring external inference model)
- ✅ No full training was run; all verifications done via focused synthetic/subset and monkeypatched trainer seams

**BLOCKERS**: None. The only remaining blocker is the absence of an actual 24-row human-review CSV for real data (task-126 limitation #1), which is by design — this is a stop/go gate for auxiliary quality, not a statistical corpus estimate.

## FILES MODIFIED / CREATED

- **Created**: `research/go-quality-decision-review.md` (this file)
- **No production files modified** — all changes were read-only verification against existing code and tests