# LLM-judged P2 reserve evaluation (task-140)

## STATUS

**DONE — the predefined protocol completed; seven-class acceptance is FAIL.**

- Reused the completed production P2 predictions; P2 inference was **not rerun**.
- Evaluated 50 documents and all 71 mentioned aspect rows. RU-JEV primary ran for every row before the separate Q8 audit.
- Judge status: **COMPLETE** — 44 primary resolutions, 27 Q8-only fallbacks, 0 unresolved.
- Gold status: **COMPLETE** — 71 accepted, 0 rejected, 596 originally not-mentioned candidates unchanged.
- Acceptance: **FAIL** — `macro_f1` and `per_class_f1`; schema/ID alignment, canonical classes, all-seven support >=1, and latency gates passed.
- No training, tuning, row/class cherry-picking, threshold changes after results, old locked data, or production/config changes.

## CHANGES

- [run_llm_judged_reserve_eval.py](<tools/run_llm_judged_reserve_eval.py>) — minimal blind two-stage RU-JEV primary/Q8 audit, needs-review-only fallback, deterministic evidence, and benchmark-compatible gold construction. It reuses the existing SystemOne transport from [run_go_llm_jury.py](<tools/run_go_llm_jury.py>) and the candidate/aspect gold helpers from [build_blind_dev_gold.py](<tools/build_blind_dev_gold.py>).
- [test_llm_judged_reserve_eval.py](<tests/test_llm_judged_reserve_eval.py>) — seven focused synthetic tests covering two-stage order, blind prompts, accepted/rejected/needs-review behavior, Q8-only fallback, unresolved `INCOMPLETE`, no neutral substitution, schema-valid gold, and byte determinism.
- This report. No other source, production, model, dataset, or threshold file was changed by coder-55.

## FACTS: sealed P2 input

The inherited P2 run used the production default `nimble:9b-q4_K_M` P2 profile, default sentence context, entity deduplication, and timeout 180 seconds. Its recorded exit code was 0; operational validation passed for 50/50 documents, 71 mentioned keys, exact full aspect-key alignment, sentence-only context, and 50/50 latency coverage.

| Artifact | SHA-256 |
|---|---|
| [P2 input.jsonl](<C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-llm-judged-reserve\p2\input.jsonl>) | `aaae09c8a85b631752fb5c05f04730c00bbc5ad19d3ad3e0bf7964f9967d5204` |
| [P2 predictions.jsonl](<C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-llm-judged-reserve\p2\predictions.jsonl>) | `d5994fb9490cd0f45fc39166d52f4dbbe45ef64a8dbd3d3c9ae89addce17cc2b` |
| [Reserve candidates.jsonl](<C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-test-reserve-v2\candidates.jsonl>) | `c831bdb470b2f97ae94ade1dd8f5cdd5dba32eefbb291b5cc1eb14a99e1f52e6` |
| [Reserve annotation-rows.jsonl](<C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-test-reserve-v2\annotation-rows.jsonl>) | `9f6c30de1ace3c00f42e7bc381a18cfd9deb2d00461b9ed2db3c0c939a5432c6` |

The prediction hash was checked again during this task and is unchanged. [validation.json](<C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-llm-judged-reserve\p2\validation.json>) records that protected reserve/production hashes were unchanged by the P2 run.

## FACTS: judging and gold

Primary was original official `ru-jev-v1.3`, model revision `526577b4d3643b6c4796f753d76b8a197d7868b7`, server revision `6dc3c2d2d5597b7de8e60d78ee6c4d063385fcce`, CPU, `biases={}`. Q8 audit was `nimble:9b`, digest `6aa3fde96874d5d9f03306e795016e232610aaa5f19efcb107bf9311c712ccd9`, quantization `Q8_0`.

Every prompt contained only document ID/text and aspect ID/label/type/mentions. The sealed P2 file was hashed but never parsed into a judge prompt. Each judge used `aspect_valid=accepted|rejected|needs_review` first; emotion was requested only for an accepted aspect. Q8 ran separately after all primary rows and could resolve only primary needs-review rows. A rejected resolution maps to `not_mentioned`, `emotion=null`, and empty mentions; both unresolved produces `INCOMPLETE`, not a substitute label.

| Observed judge fact | Count |
|---|---:|
| Primary `aspect_valid` responses | 71 |
| Primary `author_emotion` responses | 47 |
| Q8 `aspect_valid` responses | 71 |
| Q8 `author_emotion` responses | 71 |
| Total response records / valid / errors / attempts | 260 / 260 / 0 / 260 |
| Resolved directly by primary | 44 |
| Resolved by Q8 fallback | 27 |
| Both unresolved | 0 |
| Actual accepted / rejected | 71 / 0 |

The actual reserve had no rejected row, so rejected-to-negative behavior is demonstrated by the synthetic regression tests rather than claimed as an observed reserve outcome.

Gold metadata is explicitly `evaluation_mode=llm_judged`, `human_verification=false`, and `inter_annotator_agreement=NOT_AVAILABLE`. On the 44 rows where both judges were fully resolved and comparable, aspect agreement was 44/44 (1.0), but emotion agreement was only **3/44 = 0.06818**. This is LLM audit agreement, not human inter-annotator agreement.

### LLM-judged class distribution and frozen P2 results

| Class | Gold support | Predicted support | F1 |
|---|---:|---:|---:|
| joy | 13 | 6 | 0.315789 |
| sadness | 2 | 4 | 0.000000 |
| fear | 4 | 10 | 0.428571 |
| anger | 1 | 3 | 0.500000 |
| surprise | 1 | 5 | 0.333333 |
| disgust | 23 | 0 | 0.000000 |
| neutral | 27 | 43 | 0.600000 |

| Metric | Result |
|---|---:|
| Emotion accuracy | 0.408451 (29/71) |
| Macro-F1 | **0.311099** |
| ECE, 10 bins / support | 0.359071 / 71 |
| Neutral false-emotion rate | 6/27 = **0.222222** |
| Aspect exact F1 | 1.000000 (72 mentions) |
| Aspect overlap F1 | 1.000000 (72 mentions) |
| Prediction coverage | 60/71 = 0.845070 |
| Latency support | 50/50 documents |
| Latency p50 / p95 | 785.236 / 3190.942 ms |

P2 emitted no disgust prediction for any of the 23 LLM-judged disgust rows.

### Acceptance gates and paired document bootstrap

Prespecified command settings were support >=1, per-class F1 >=0.50, macro-F1 >=0.70, p95 latency <=60000 ms, 1000 bootstrap iterations, seed 2027, and no strict-CI gate. The same frozen P2 file was passed as `candidate` and `p2`, because this task evaluates P2 itself and introduces no candidate model; the paired delta is therefore identically zero and is not a model comparison.

| Gate | Result |
|---|---|
| Schema and exact document/aspect ID alignment | PASS |
| Canonical seven classes | PASS |
| Every class support >=1 | PASS |
| Macro-F1 >=0.70 | **FAIL: 0.311099** |
| Every class F1 >=0.50 | **FAIL** |
| Latency p95 <=60000 ms and support 50/50 | PASS |

Paired document bootstrap macro-F1 95% CI: **[0.228510, 0.406578]**, point 0.311099. Of 1000 resamples, 348 were valid and 652 were discarded because at least one canonical class was absent. Candidate-minus-P2 delta CI is [0,0] solely because the two inputs are the same bytes.

## TESTS / COMMANDS / RESULTS

1. Initial focused TDD run: `python -m pytest tests/test_llm_judged_reserve_eval.py -q` — expected RED, `ModuleNotFoundError` before implementation.
2. Inherited implementation check: same command — **7 passed**. A subsequent helper-reuse cleanup exposed a `file_hash(__file__)` path-type regression (7 failed); changing that call to `Path(__file__)` restored the final **7 passed** result.
3. Full offline suite: `python -m pytest -q` — **261 passed, 1 skipped in 9.85s**. The only skip was the opt-in `ABSA_REAL_SMOKE=1` real-inference test.
4. Actual judge command: `python -m tools.run_llm_judged_reserve_eval judge ...` — exit 0, `COMPLETE`, 71 rows, 0 unresolved. RU-JEV primary completed before Q8 began.
5. Gold command: `python -m tools.run_llm_judged_reserve_eval build-gold ...` — `COMPLETE`, 50 documents, 667 total aspects, 71 reviewed rows.
6. One benchmark command: `python -m absa_emotion.cli benchmark --gold <gold.jsonl> --predictions <p2/predictions.jsonl> --report <benchmark-report.json>` — exit 0; report written.
7. One acceptance command: `python tools/seven_class_acceptance.py --gold <gold.jsonl> --candidate <p2/predictions.jsonl> --p2 <p2/predictions.jsonl> --min-class-support 1 --min-class-f1 0.50 --min-macro-f1 0.70 --max-latency-p95-ms 60000 --bootstrap-iterations 1000 --seed 2027 ...` — exit 1 with observed **FAIL**, failed gates `macro_f1, per_class_f1`. It was not rerun or adjusted.

## OUTPUT PATHS AND HASHES

| Evidence | SHA-256 |
|---|---|
| [judge-input.jsonl](<C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-llm-judged-reserve\judge\judge-input.jsonl>) | `f3b84dc6bb9e0eeee56866e60202b0ade8132309f549452c10f3674551ef8ffa` |
| [responses.jsonl](<C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-llm-judged-reserve\judge\responses.jsonl>) | `899112f606e629741da60f608d1046d45ee479d685daf23e511b557da0fb4075` |
| [judgments.jsonl](<C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-llm-judged-reserve\judge\judgments.jsonl>) | `acd191300e3ba1a5709728f49557698bc573b877f394ea919bd5fc4495051134` |
| [judge-manifest.json](<C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-llm-judged-reserve\judge\judge-manifest.json>) | `2003921e2c23eacbe64bef844a65d1cd417880f8122b333e7be0cf2a729ceaf2` |
| [sequence-seal.json](<C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-llm-judged-reserve\judge\sequence-seal.json>) | `c41d8a31fff2c964ab9583957fca7a164487db9ec8e1e01bab288f185fb6386a` |
| [gold.jsonl](<C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-llm-judged-reserve\gold\gold.jsonl>) | `50a46a618604da75e0bc90c12b38d801d6470967901574430fec97e92b02f465` |
| [gold-manifest.json](<C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-llm-judged-reserve\gold\gold-manifest.json>) | `ddc2cd499d5d1fe16de4d1b7032d7bf3f1966ba65a7b895498b6b91d73677aaf` |
| [benchmark-report.json](<C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-llm-judged-reserve\benchmark-report.json>) | `fc6fa7f0ec9d9f5b13815bfe5411d3fa9922fe7a572ca3dee76316b5f65b5f77` |
| [seven-class-acceptance.json](<C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-llm-judged-reserve\seven-class-acceptance.json>) | `b0f71d75021a49625f3723d34661cf44b658b3778c5e2b44443a7872eea8c429` |
| [run_llm_judged_reserve_eval.py](<tools/run_llm_judged_reserve_eval.py>) | `063b866ef68a75d4651c48f772b873983a3a22e41576c0abf07fe9eda8254395` |

Additional sealed P2 evidence: [run-meta.json](<C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-llm-judged-reserve\p2\run-meta.json>), [validation.json](<C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-llm-judged-reserve\p2\validation.json>), [preflight.json](<C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-llm-judged-reserve\p2\logs\preflight.json>), [mentions.csv](<C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-llm-judged-reserve\p2\mentions.csv>), and [analyze.log](<C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-llm-judged-reserve\p2\logs\analyze.log>).

## CLAIMS

The supported claim is narrow: **against this specific LLM-judged reserve reference, the unchanged production P2 predictions achieved macro-F1 0.311099 and failed the predefined seven-class acceptance.** These results do not establish human-labeled accuracy, production readiness, or improvement over another candidate. No model or threshold was changed after seeing the result.

## BLOCKERS / LIMITS / RESIDUAL RISKS

- **Execution blockers: none.** The quality acceptance failure is an observed result, not an incomplete run.
- Gold is LLM-judged, not human-verified. The 27/71 Q8 fallbacks and only 3/44 comparable emotion agreements materially limit reference reliability.
- Q8 and P2 are the same base family, so the Q8 audit is not an independent model-family validation.
- Anger and surprise each have support 1; sadness has support 2. Per-class estimates and macro-F1 are unstable. The CI uses only 348 valid resamples; 652 were discarded.
- All 71 candidate aspects were accepted and gold spans derive from those candidates. Aspect exact/overlap F1=1.0 is therefore not evidence of general aspect-discovery quality.
- Official RU-JEV health reports `max_len=256`; full document text was supplied exactly, but long inputs remain subject to the official runtime's fixed truncation behavior. No runtime parameter was changed.
- Latency is reused from the sealed P2 run, not a new judge-runtime or load benchmark.
- Actual model judging was intentionally run once. Byte determinism was verified with synthetic transports, not by repeating the real reserve judgments.
