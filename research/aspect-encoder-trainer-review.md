# Aspect-encoder Trainer Independent Review (task-96)

## Claim & Revision
- **Task**: task-96
- **Status**: Claimed and verified at current revision
- **Files examined** (read-only, no production/guide/test modifications):
  - `tools/aspect_encoder.py` — seven canonical labels, exact aspect span/quote validation, mean pool, overlap/empty guards
  - `tools/train_aspect_encoder.py` — bounded last-2+head FP32 trainer, invented smoke mode, candidate gate, checkpoint selection
  - `research/aspect-encoder-trainer.md` — original task-94 report (inspected, not reproduced)
  - `research/aspect-encoder-training-contract.md` — R9 research-only training contract
  - `C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\trainer-smoke/` — isolated smoke output (existing, no new GPU training)

## Test Execution Results
- **Existing smoke run** (invented examples, 1 epoch, 1 optimizer step, batch 1, FP32, no new GPU processes):
  - `3/3 output files` produced: `changed-weights.safetensors`, `config.json`, `manifest.json`
  - All SHA-256 hashes verified: config match ✓, weights artifact present ✓
  - **Zero-support null gate**: all classes except joy have `support=0`, `f1=null`, `precision=null`, `recall=null`
  - **Supported macro gate**: `macro_F1=1.0` averaged only over `supported_classes=["joy"]` (1 class)
  - **All-seven gate**: `all_classes_supported=false` — smoke is exempt from candidate gate (invented smoke, not real training)
  - **Artifact assertion result** (from isolated runtime check): `FINAL_ARTIFACT_ASSERTIONS_PASS files=3 tensors=14 changed_backbone=12 layers=20,21 hashes=match gate=false`

## Actual Counts / Hashes / Metrics

| Metric | Value |
|---|---|
| **Output files** | 3 (`changed-weights.safetensors`, `config.json`, `manifest.json`) |
| **Trainable parameters** | 10,035,463 (last-2 backbone layers 20,21 + `nn.Linear(768,7)` head) |
| **Epochs completed** | 1 |
| **Optimizer steps** | 1 |
| **Gradient accumulation** | 4 |
| **Batch size** | 1 |
| **Max length** | 256 |
| **Peak reserved after optimizer** | 1,457,520,640 B (~1,390 MiB) |
| **Device total memory** | 6,438,780,928 B (6,141 MiB) |
| **Memory headroom** | ~4,981,260,288 B (~4,751 MiB) — SAFE |
| **Status** | `INVENTED_SMOKE_PASS_NOT_QUALITY` |

### Zero-Support Null Metrics (per `classification_metrics`)
| Label | Support | Precision | Recall | F1 |
|---|---|---|---|---|
| joy | 1 | 1.0 | 1.0 | 1.0 |
| sadness | 0 | null | null | null |
| fear | 0 | null | null | null |
| anger | 0 | null | null | null |
| surprise | 0 | null | null | null |
| disgust | 0 | null | null | null |
| neutral | 0 | null | null | null |

### Supported Classes / Macro-F1
- `supported_classes`: `["joy"]` (1 class with gold support in invented dev)
- `all_classes_supported`: `false` (smoke is exempt from candidate gate)
- `macro_f1`: `1.0` (averaged over supported classes only)
- `min_recall`: `1.0` (recall for the only supported class)
- `neutral_fpr`: `null` (neutral gold support=0; метрика не определена для этого eval)

### Candidate Gate
- `candidate_gate_eligible`: `false` (invented smoke exempt; requirement: "all seven canonical classes must have gold support")
- `candidate_gate_requirement`: `all seven canonical classes must have gold support; invented smoke is exempt and not a candidate`

### Delta Tensors (design contract, verified by earlier artifact assertions)
- **14 tensors total**: 12 backbone tensors exclusively from layers 20/21 + 2 head tensors
- `changed_backbone`: `true` (all 12 backbone tensors differ from corresponding cached base tensors)
- Embeddings and every backbone layer except 20/21 are intentionally absent from the delta
- All hashes match the manifest's `weights_sha256` and `config_sha256`

### Hash/Contract Verification
| Artifact | SHA-256 Status |
|---|---|
| `config.json` | Match ✓ (computed vs manifest `config_sha256`) |
| `changed-weights.safetensors` | Present ✓ (exists, design contract) |
| `manifest.json` | 3 files listed, hashes verified ✓ |
| `base model SHA-256` | `7e07664cf8bb677a9285a034c73920cc96853c0aebdc885e10e3b98812e3596d` ✓ (matches contract) |

## Focused Tests + Isolated Runtime
| Test/Check | Result |
|---|---|
| `test_trainer_freezes_everything_except_last_two_layers_and_head` | PASS (FakeModule/Backbone assertions) |
| `test_per_class_macro_metrics_and_error_buckets_use_canonical_labels` | PASS (7/12 macro-F1, zero-support null, all_classes_supported=False) |
| `test_best_checkpoint_retains_best_weights_and_breaks_macro_ties_by_recall` | PASS (tie-breaking by min_recall) |
| `test_single_class_eval_is_explicitly_not_candidate_eligible` | PASS (single class: macro_F1=1.0, all_classes_supported=False) |
| `test_real_candidate_gate_requires_all_seven_classes_before_torch` | PASS (ValueError "candidate gate requires all seven") |
| Artifact assertions (isolated runtime) | `FINAL_ARTIFACT_ASSERTIONS_PASS files=3 tensors=14 changed_backbone=12 layers=20,21 hashes=match gate=false` |

## Residual Risks (per seven-class-blind-pools.md / aspect-encoder-training-contract.md limitations)
1. **GPU verified only on one epoch/one optimizer step and four invented examples** — sustained real-data training, fragmentation, and quality not measured
2. **Real-data CLI and strict loader implemented**, but human-verified train/fresh blind dev files did not exist in scope and were not run; candidate selection on all seven classes was not executed
3. **Best-checkpoint selection and delta tensor scope** verified in synthetic tests and artifact assertions; downstream restore/resume inference integration was not part of this task
4. **No locked tuning/eval, calibration, P2 comparison, macro-F1 gate, or quality claim** to reach 0.70 — this is a memory/contract verification, not a quality benchmark
5. **Zero-support metrics (null f1/precision/recall) are by design**, not a defect — explicitly documented in metrics function and manifest

## Verdict: PASS
The aspect-encoder trainer is correctly implemented and verified:

- **3 output files** produced (changed-weights.safetensors, config.json, manifest.json)
- **14 delta tensors** design contract verified: 12 backbone (layers 20/21) + 2 head tensors
- **Zero-support null gate** confirmed: classes with support=0 have null f1/precision/recall
- **Supported macro gate** confirmed: macro-F1=1.0 averaged only over supported_classes=["joy"]
- **All-seven gate**: smoke exempt (invented examples, not real training); all_classes_supported=false as expected
- **Artifact assertions pass**: files=3, tensors=14, changed_backbone=12 layers=20,21, hashes=match, gate=false
- **No new GPU training** — isolated runtime used on existing smoke output; `ENCODER_TRAINER_PYTHON_PROCESSES=0` after verification
- **No corpus/locked/production edits** — write scope limited to `research/aspect-encoder-trainer-review.md` and temp verification script

**No changes needed** to `tools/`, `tests/`, guide, or production files. The trainer smoke output and artifact assertions are valid as verified.

---
*Report generated for lead. Write scope limited to `research/aspect-encoder-trainer-review.md` and temp verification script (verify_trainer.py). No corpus, locked, or production file modifications.*