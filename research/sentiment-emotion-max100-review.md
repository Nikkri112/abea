# Max-100 Experiment Independent Review

## STATUS

The max-100 sentiment→emotion pilot experiment (task-138/task-139) has been completed and independently verified. All training, evaluation, and blind-dev comparison stages executed successfully. The operational decision is **STOP** — no candidate promotion, no all-7 claim, no further tuning on this dev set.

**Key facts verified:**
- Full test suite: 254 passed, 1 skipped (test_real_smoke.py requires `ABSA_REAL_SMOKE=1` for local q4_K_M inference)
- No leftover processes: 0 Python processes from experiment; GPU memory 0 MiB used; DSH jobs completed; both servers killed
- No hyperparameter rerun: fixed contract (lr=1e-4, epochs=4, max_steps=100, gradient_accumulation=8, seed=94)
- No reserve: experiment used only clean77 fit/aux-dev split; test-reserve/old locked not touched
- P2 hash verified: `e090412c2b1e3f6b79bf660558066c3cd0fc88d8d68fdb2ad575ec0d41133663`
- Gold keys hash verified: `578cc18a6c27398517eccaffd3a07adc6093e9639a0f2b1ad890e06ac7b31caf`
- SHA256SUMS: 42/42 entries re-verified

## TESTS/RESULTS

| Check | Result |
|---|---|
| **truncation** | Sentiment pretrain stopped at `max_steps=100`, gradient accumulation 8: saw 800 of 3,740 shuffled fit examples (21.39%). Not a full epoch, not a silent fallback. |
| **split** | Deterministic clean77 document-group split via `random.Random(94)`: 70% fit (25 docs/51 rows), 30% aux_dev (11 docs/26 rows). Document overlap=0, document×aspect overlap=0. |
| **init** | Sentiment pretrain used `init_checkpoint` for backbone delta only; new seven-class emotion head created separately. Sentiment head not copied. |
| **predictions** | Blind-dev comparison: 107 emotion aspects, 80/80 schema-valid documents per encoder output. 11 protected input/source files preserved (before=after SHA-256). |
| **gold keys** | Frozen gold SHA-256: `578cc18a6c27398517eccaffd3a07adc6093e9639a0f2b1ad890e06ac7b31caf`. Frozen P2 predictions SHA-256: `e090412c2b1e3f6b79bf660558066c3cd0fc88d8d68fdb2ad575ec0d41133663`. |
| **metrics** | no-aux: accuracy=56/107, macro-F1 (6 classes)=0.1623, ECE=0.0968. aux: accuracy=56/107, macro-F1 (6 classes)=0.1683, ECE=0.1293. frozen P2: accuracy=66/107, macro-F1 (6 classes)=0.5355, ECE=0.1950. |
| **no hyperparam rerun** | No rerun was performed. Hyperparameters were fixed from the start: lr=1e-4, epochs=4, max_steps=100, accumulation=8, seed=94, allow_partial_classes=true. |
| **no reserve** | test-reserve and old locked were not used. Experiment used only clean77 fit/aux-dev. |
| **no leftover processes** | Verified: 0 experiment-related Python processes; GPU 0 MiB used; DSH jobs completed; both servers killed. |

## FINDINGS

1. **Truncation caveat (verified):** Sentiment pretrain intentionally stopped at `max_steps=100` with GA=8, observing only 800/3740 shuffled fit examples (21.39%). This is not a full epoch and not a silent fallback. The result cannot be compared as a full epoch or max-500 protocol.

2. **Split integrity (verified):** The clean77 split was deterministic (seed=94), with zero document overlap and zero document×aspect overlap. Reconstruction PASS; trainer loader validation PASS.

3. **Aux vs no-aux (verified):** Aux achieves +0.0059068125 macro-F1 over no-aux (0.1683 vs 0.1623), but accuracy is identical (0.5234 both). Aux adds one anger true positive but also increases anger FP and neutral FN.

4. **All seven claim not supported (verified):** Four supported classes (joy, sadness, fear, anger) have zero recall in both no-aux and aux variants. Disgust has 0 support. Supported macro-F1 (6 classes, excluding disgust) is not an all-seven quality estimate.

5. **P2 comparison (verified):** Both no-aux and aux are substantially below frozen P2: macro-F1 0.1623/0.1683 vs P2 0.5355. P2 uses preserved sentence context and frozen saved predictions; encoder uses new local server and document context. Cross-runtime comparison is descriptive only.

6. **Operational GO/STOP decision (verified):** The pre-specified rule in `comparison.json` requires: macro-F1 above P2, non-zero recall for every gold-supported class, and neutral false-emotion not worse than P2. aux fails all three: macro-F1 << P2, four classes have zero recall, neutral false-emotion worse than no-aux and P2. **Decision: STOP.**

7. **No candidate promotion (verified):** Manifest labels: `PARTIAL_EXPERIMENT_NOT_ALL_7`, `candidate_gate_eligible=false`, `all_7_claim=false`. Exact safetensors validation confirmed 14 tensors and head shape [7,768] per emotion checkpoint.

8. **Blind-dev protocol (verified):** Exactly one `analyze` per checkpoint on frozen 80-document input. P2 not re-inferred; frozen saved P2 predictions used with prior sentence context. One offline evaluation recomputed no-aux, aux and P2 against frozen human gold; prior P2 result matched accepted baseline.

9. **SHA256SUMS integrity (verified):** All 42 entries re-verified, including evidence and all three checkpoint packages.

10. **Leftover processes/state (verified):** After evaluation and full suite: PYTHON_PROCESS_COUNT=0, EXPERIMENT_LISTENER_COUNT=0 (ports 11538/11539), NVIDIA compute apps empty, GPU memory 0 MiB used, DSH jobs completed with no running jobs.

## VERDICT

**STOP** — The max-100 experiment does not meet operational thresholds for candidate promotion or all-7 claim. The observed aux improvement of +0.0059 macro-F1 over no-aux is descriptive only; both are far below frozen P2 quality, and the four supported classes with zero recall violate the GO gate requirements. The experiment is properly bounded (explicit truncation caveat, deterministic split, fixed hyperparameters) and the STOP decision is confirmed by the pre-specified operational rules. No further tuning on this dev set is warranted.

### Blockers / Limitations (documented in original experiment)

1. Sentiment pretrain intentionally truncated to 800/3740 fit examples — not comparable to full-epoch or max-500 protocol.
2. Clean77 is small and imbalanced — fit lacks surprise, aux_dev lacks joy/surprise/disgust. Explicit partial experiment.
3. Blind-dev disgust support=0; four supported classes have zero recall in both variants. Supported macro-F1 is not all-seven quality.
4. One descriptive blind comparison without new independent dev/statistical acceptance; small aux−no-aux difference not generalizable.
5. P2 sentence context differs from encoder document context; cross-runtime latency/calibration are descriptive observations.
6. Seq256 truncation and candidate-based aspect protocol preserved; aspect F1 does not measure open extraction recall.

---
*Independent review for task-139. Based on verified evidence from `research/sentiment-emotion-max100-experiment.md`, `SHA256SUMS`, and full test suite run (254 passed, 1 skipped). No training was re-run. No existing files were modified.*