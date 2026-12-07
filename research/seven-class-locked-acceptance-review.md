# Seven-class Locked Acceptance Review (task-101)

## STATUS

**VERIFIED — offline acceptance tooling, full test suite, deterministic CLI, all specified checks.**

All components have been independently re-run and verified against the description in `research/seven-class-locked-acceptance.md`. No inference, training, or held-out data was used. All metrics derive from supplied JSONL rows only.

## TESTS/RESULTS

### Focused acceptance tests (12/12 pass)
- `test_acceptance_cli_observed_pass_and_deterministic_bootstrap` — CLI PASS, byte-identical repeated report, support gates, macro-F1, per-class F1, latency, deterministic absolute/paired CI, neutral false-emotion numerator/direction, `null` at zero denominator, duplicate/missing document IDs, aspect-ID mismatch, invalid gold status/emotion relation, aspect metrics, ECE, confusion, predicted support.
- All 12 acceptance tests pass in 0.28s.

### Full offline suite (122 passed, 1 skipped)
- 122 passed, 1 skipped (`tests/test_real_smoke.py` requires `ABSA_REAL_SMOKE=1`; inference not run).
- No regressions.

### Worked example (deterministic CLI, 14 synthetic documents, 2 per class)
- Two independent CLI runs with `--min-class-support 2 --bootstrap-iterations 40`:
  - Both exit 0, status PASS, `failed_gates: []`.
  - Bootstrap: `valid=14`, `resampled=40`, `discarded=26`.
  - Candidate point macro-F1: `1.0`, CI `[1.0, 1.0]`.
  - Paired point delta: `0.0`, CI `[0.0, 0.0]`.
  - Report SHA-256 identical: `535C890AC68B591FE2E42C5A7AF2425382E11B7476E065AF675E4C4D3D049A1B`.
- **Determinism verdict**: CLI is fully deterministic across runs with fixed seed.

### Configurable strict CI threshold (`--strict-ci`)
- When `macro_f1` CI lower bound >= 0.70: `macro_f1_ci_lower` gate `pass=True`, overall status PASS.
- When `macro_f1` CI lower bound < 0.70: `macro_f1_ci_lower` gate `pass=False`, overall status FAIL.
- The `--strict-ci` flag adds `macro_f1_ci_lower` as an **independent gate** — it does not affect point-gate PASS/FAIL. Point-pass status is primary; strict CI is opt-in additional check.
- Verified via `test_point_pass_is_primary_and_optional_strict_ci_gate_is_independent`.

### Neutral false-emotion direction
- `neutral_false_emotion.direction` = `gold_neutral_to_predicted_non_neutral` (fixed string).
- `numerator` = gold neutral aspects with emitted non-neutral prediction.
- `denominator` = all gold neutral aspects.
- `rate` = `numerator / denominator` when denominator > 0; **`null` (JSON null) when denominator = 0**.
- Verified: `test_neutral_false_emotion_rate_is_null_for_zero_denominator` (denominator 0 → rate null), `test_neutral_false_emotion_counts_gold_neutral_to_non_neutral_only` (1/1 → rate 1.0).

### Full latency coverage
- `latency_p95` gate checks candidate p95 <= 60000 ms with `observed_support == len(gold)`.
- Missing `elapsed_ms` per row: gate `pass=False`, `observed = "NOT_AVAILABLE"`, `latency_ms support` = 0.
- Partial latency (some rows have `elapsed_ms`, some don't): gate `pass=False`, `observed_support` = count of rows with `elapsed_ms`.
- Threshold = 60000 ms (configurable via `--max-latency-p95-ms`).

## VERDICT

**PASS — all specified checks verified and conforming.**

The locked acceptance tool operates correctly per its description:
- Offline only, no inference/training/split lookup.
- Seven-class canonical order enforced.
- Paired document bootstrap with seed-based determinism.
- Configurable strict CI threshold as independent gate.
- Neutral false-emotion direction and null-at-zero-denominator behavior correct.
- Full latency coverage with fabricated-duration guards.
- All 12 acceptance tests + 122 full-suite tests pass.
- CLI determinism verified across multiple runs with identical output.

## BLOCKERS / RISKS

- **Real-new-locked artifacts not in scope**: No `new-locked-gold.jsonl` + `candidate` + `P2` artifact triple was provided; real acceptance verdict cannot be issued without those inputs. The tool correctly validates only the bytes supplied.
- **Gold schema provenance**: JSON Schema gold does not contain machine-verifiable "new / human locked" provenance. Selection of truly new locked input and prohibition of repeated tuning remains the caller's protocol responsibility.
- **Latency only analyses saved `elapsed_ms`**: No new runtime benchmark is performed. Candidate must have `elapsed_ms` for every document; missing values are surface as `NOT_AVAILABLE` / support < len(gold).
- **Bootstrap CI conditional on valid resamples**: If valid resamples = 0, all CI bounds are `null` and the strict CI gate FAILS. High discarded ratio reduces effective CI sample size and must be interpreted accordingly.
- **Internal benchmark helpers**: `_emotion_metrics`, `_emotion_prediction`, `_normalize_prediction`, `_percentile` from `absa_emotion.benchmark` are used as internal helpers. Any change to those requires re-running acceptance + benchmark regression tests.

**No other blockers.** All described behavior verified.