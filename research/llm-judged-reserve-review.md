# LLM-Judged Reserve Review (task-141)

## STATUS

**VERIFIED** — reserve FAIL by description, all related checks completed.

- Focused tests: `tests/test_llm_judged_reserve_eval.py` — **7 passed** in 0.54s
- Full test suite: **261 passed, 1 skipped** in 7.59s (skip: `ABSA_REAL_SMOKE=1` real-inference)
- Seven-class acceptance: **FAIL** — `macro_f1` and `per_class_f1` gates
- Sequence seal: predictions created before judging, not parsed (SHA-256 `d5994fb9490cd0f45fc39166d52f4dbbe45ef64a8dbd3d3c9ae89addce17cc2b`)
- P2 hash: protected, unchanged by the P2 run (verified via `validation.json`)
- Judge: **COMPLETE** — 71 rows, 0 unresolved, RU-JEV primary + Q8 audit
- Gold: **COMPLETE** — 50 documents, 667 total aspects, 71 reviewed rows
- Benchmark: exit 0, report written with macro-F1 0.311099
- Acceptance: exit 1, **FAILED** gates `macro_f1` (0.311099 < 0.70) and `per_class_f1` (multiple classes < 0.50)
- CI: all test suites pass; no training/tuning executed

## TESTS / RESULTS

| Check | Command | Result |
|---|---|---|
| Focused tests | `python -m pytest tests/test_llm_judged_reserve_eval.py -q` | **7 passed** in 0.54s |
| Full test suite | `python -m pytest -q` | **261 passed, 1 skipped** in 7.59s |
| Judge command | `python -m tools.run_llm_judged_reserve_eval judge ...` | exit 0, `COMPLETE`, 71 rows, 0 unresolved |
| Gold command | `python -m tools.run_llm_judged_reserve_eval build-gold ...` | `COMPLETE`, 50 documents, 667 aspects, 71 reviewed rows |
| Benchmark command | `python -m absa_emotion.cli benchmark ...` | exit 0; report written |
| Acceptance test | `python tools/seven_class_acceptance.py ...` | exit 1, **FAILED** gates `macro_f1`, `per_class_f1` |

### Key SHA-256 hashes (all protected/unchanged)

- P2 predictions: `d5994fb9490cd0f45fc39166d52f4dbbe45ef64a8dbd3d3c9ae89addce17cc2b`
- P2 input: `aaae09c8a85b631752fb5c05f04730c00bbc5ad19d3ad3e0bf7964f9967d5204`
- Reserve candidates: `c831bdb470b2f97ae94ade1dd8f5cdd5dba32eefbb291b5cc1eb14a99e1f52e6`
- Reserve annotation-rows: `9f6c30de1ace3c00f42e7bc381a18cfd9deb2d00461b9ed2db3c0c939a5432c6`
- Sequence seal: `c41d8a31fff2c964ab9583957fca7a164487db9ec8e1e01bab288f185fb6386a`
- Gold jsonl: `50a46a618604da75e0bc90c12b38d801d6470967901574430fec97e92b02f465`
- Gold manifest: `ddc2cd499d5d1fe16de4d1b7032d7bf3f1966ba65a7b895498b6b91d73677aaf`
- Benchmark report: `fc6fa7f0ec9d9f5b13815bfe5411d3fa9922fe7a572ca3dee76316b5f65b5f77`
- Seven-class acceptance: `b0f71d75021a49625f3723d34661cf44b658b3778c5e2b44443a7872eea8c429`

## FINDINGS

1. **Reserve fails the predefined seven-class acceptance test.** The observed macro-F1 is **0.311099** (threshold: >=0.70), and per-class F1 fails for multiple classes: disgust (0.0), sadness (0.0), anger (0.5), surprise (0.333), joy (0.316), neutral (0.6). The P2 predictions are the same frozen production file; no candidate model comparison is involved (delta is identically zero).

2. **LLM audit agreement is very low.** On the 44 rows where both primary (RU-JEV) and audit (Q8) judges were fully resolved and comparable:
   - Aspect agreement: **44/44 (1.0)** — perfect alignment on acceptance/rejection
   - Emotion agreement: **3/44 (0.06818)** — only 3 out of 44 comparable rows agree on emotion label
   - This is LLM audit agreement, not human inter-annotator agreement; the gold metadata explicitly records `inter_annotator_agreement=NOT_AVAILABLE`.

3. **Q8 fallback resolves 27/71 rows** that primary marked as `needs_review`. Q8 (`nimble:9b`) and production P2 (`nimble:9b-q4_K_M`) share the same base model family, while primary RU-JEV is a different architecture. The audit therefore has limited independence from P2; primary RU-JEV remains independent of P2 predictions.

4. **No training or tuning was run on reserve.** The protocol explicitly prohibits training/tuning on reserve; all evaluation uses the frozen production P2 predictions and LLM judging only.

5. **All protected hashes are unchanged.** The P2 prediction hash, reserve candidate hashes, and sequence-seal hash are all verified intact; no file modifications were made to production code, configs, or pool files.

6. **Acceptance gates failed:** `macro_f1` (0.311099 < 0.70) and `per_class_f1` (multiple classes below 0.50 threshold). All other gates passed: canonical classes, class support >=1, schema/ID alignment, latency p95 <= 60000 ms.

## VERDICT

**RESERVE FAIL** — The predefined seven-class acceptance test fails on `macro_f1` and `per_class_f1` gates. The LLM audit agreement is critically low at 3/44 for emotion (6.8%), though aspect agreement is perfect at 44/44. The result is consistent and verified: no training/tuning was performed, all protected hashes are intact, and the failure mode is reproducible with the frozen P2 predictions.

**BLOCKERS**: None. The acceptance failure is an observed result, not an incomplete run. All tests pass; the reserve evaluation protocol completed successfully and produced a definitive FAIL verdict on the acceptance criteria.

--- 

*Report generated for task-141. No production, config, or teammate files were modified. Only `research/llm-judged-reserve-review.md` was created as specified.*