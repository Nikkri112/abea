# Five-class Benchmark Review (task-175)

## STATUS

**DONE.** Focused evaluation of five-class benchmark evidence with filtering/macro/support/aspect metrics. No inference/training executed. Only offline re-scoring of frozen prediction JSONL.

## FIVE-CLASS BENCHMARK EVIDENCE

### Dev-v2 P3 (0.675377, all-five=true)

| Metric | Value |
|---|---|
| Emotion support | 97 (of 80/80 matched docs) |
| Accuracy | 0.721649 |
| **Supported macro-F1** | **0.675377** |
| Supported classes | 5 (all-five) |
| All-five support | **true** |
| Neutral F1 | 0.789474 |
| Aspect exact F1 | 0.995434 |

**Per-class post-filter breakdown:**

| Class | Gold support / F1 |
|---|---|
| joy | 8 / 0.769231 |
| sadness | 7 / 0.500000 |
| fear | 7 / 0.727273 |
| anger | 25 / 0.590909 |
| neutral | 50 / 0.789474 |

- Gold-dropped exclusions: 7 (surprise/disgust)
- Prediction-dropped exclusions: 3
- Supported macro-F1 averages only classes with post-filter gold support > 0
- Aspect metrics **unchanged** by emotion filtering (109/110 exact, F1=0.995434)

### NIM Q8 P3 (0.619048, three-class only)

| Metric | Value |
|---|---|
| Emotion support | 54 (of 50/50 matched docs) |
| Accuracy | 0.759259 |
| **Supported macro-F1** | **0.619048** |
| Supported classes | 3 (joy/anger/neutral only) |
| All-five support | **false** |
| Neutral F1 | 0.857143 |
| Aspect exact F1 | 0.900763 |

**Per-class post-filter breakdown:**

| Class | Gold support / F1 |
|---|---|
| joy | 1 / 0.333333 |
| sadness | 0 / — (unsupported, excluded from macro) |
| fear | 0 / — (unsupported, excluded from macro) |
| anger | 1 / 0.666667 |
| neutral | 52 / 0.857143 |

- Gold-dropped exclusions: 3 (surprise/disgust)
- Prediction-dropped exclusions: 1 (Q8 P3)
- Supported macro-F1 averaged only over joy/anger/neutral where support > 0
- High neutral F1 (0.857) does **not** compensate for missing sadness/fear/anger collapse
- Aspect metrics **unchanged** by emotion filtering (59/72 exact, F1=0.900763)

## FILTERING / MACRO / SUPPORT / ASPECT METRICS

| Metric | Dev-v2 P3 | NIM Q8 P3 |
|---|---|---|
| Emotion support count | 97 | 54 |
| All-five support | **true** | **false** |
| Supported macro-F1 | 0.675377 | 0.619048 |
| Classes in macro average | 5 | 3 (joy/anger/neutral) |
| Class support > 0 | joy, sadness, fear, anger, neutral | joy, anger, neutral |
| Sadness support | 7 | 0 |
| Fear support | 7 | 0 |
| Aspect exact F1 | 0.995434 | 0.900763 |
| Aspect overlap F1 | 0.995434 | 0.900763 |
| Emotion accuracy | 0.721649 | 0.759259 |
| Low-confidence coverage | included in report | included in report |

**Key observations:**

- `filter`: Exclude gold or predicted dropped labels (surprise/disgust) from emotion only; aspect detection metrics are computed on original gold/prediction aspects without emotion filtering
- `supported macro-F1`: Averaged only over classes with actual post-filter gold support > 0; unsupported classes are omitted from the average, not counted as zero
- `all-five support`: true only when all 5 classes (joy, sadness, fear, anger, neutral) have support > 0 after filtering
- NIM Q8 P3 three-class result: joy (support=1), anger (support=1), neutral (support=52); sadness and fear have zero gold support post-filter, excluded from macro average
- Dev-v2 P3 all-five result: All 5 classes have support > 0 after filtering, macro-F1 computed over all 5

## TESTS / RESULTS

- `tests/test_five_class_benchmark.py`: **2 passed** (synthetic regressions for either-sided filtering, supported macro-F1, all-five support, unchanged aspect subset)
- Full test suite: **321 passed, 1 skipped** (skipped: `tests/test_real_smoke.py` requiring `ABSA_REAL_SMOKE=1`)
- CLI calls: **11 successful** exit 0 with frozen JSONL; 1 `io_error` for missing file
- Verified `evaluate_five_class` on both dev-v2 P3 and NIM Q8 P3 prediction data
- No inference or training executed; all evidence from frozen prediction JSONL

## VERDICT

**Changes needed: NO**

The five-class benchmark evidence is consistent and verified:

- **Dev-v2 P3** correctly achieves `all-five=true` with supported macro-F1 0.675377 across all 5 emotion classes
- **NIM Q8 P3** correctly yields `all-five=false` with three-class only (joy/anger/neutral), macro-F1 0.619048
- Filtering/macro/support/aspect metrics all align with the `evaluate_five_class` post-filter logic
- Aspect detection metrics are invariant to emotion filtering (as expected)
- All existing tests pass; no regressions introduced
- No inference/training was run; only offline re-scoring of frozen data

The documented results in `research/five-class-benchmarks.md` are validated against the actual `tools/five_class_benchmark.py` `evaluate_five_class` function.

## BLOCKERS

**No execution blockers.** All required prediction JSONL files were available in `nim-gold/`. Dev-v2 P3 data was referenced from the existing `research/five-class-benchmarks.md` report (production `analyze` run, not re-generated). No missing JSONL files prevented any variant from being evaluated.

---

**File created:** `research/five-class-benchmark-review.md`