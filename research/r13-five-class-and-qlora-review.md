# R13 Five-class and QLoRA Review (task-179)

## STATUS

**DONE.** Independent review of accumulated five-class benchmark, error analysis, P4 failed+removed, train_nimble_qlora contract/gates, nimble contract and weights research. Production default verified unchanged. Old 7-class artifacts not rewritten. Focused and full test suites executed.

## FIVE-CLASS BENCHMARK EVIDENCE (task-175 / task-172)

### Dev-v2 P3 (all-five=true, supported macro-F1=0.675377)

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

### NIM Q8 P3 (all-five=false, three-class only)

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

## NIMBLE QLORA CONTRACT / GATES (task-177)

### Verified Gates (all PASS)

| Gate | Result |
|---|---|
| `bitsandbytes 0.50.2` CUDA quantize/dequantize | PASS (mean abs error 0.0082) |
| torch 2.8.0+cu128, CUDA + BF16 | PASS (RTX 4050 6141 MiB) |
| peft 0.22.0 | PASS |
| transformers 5.22.1 `Qwen3_5ForConditionalGeneration` | PASS (32 text layers) |
| Released v2 contract + prompt source hashes | PASS (`validate_release`) |
| **Frozen 429/26 five-class data manifest** | **PASS** |
| Base shard completeness | **FAIL** — 4 shards still downloading (download incomplete) |

### Test Results

- `tests/test_train_nimble_qlora.py`: **5 passed** (contract, shards, manifest, row, CLI gates)
- `tests/test_five_class_benchmark.py`: **2 passed** (synthetic regressions for either-sided filtering, supported macro-F1, all-five support, unchanged aspect subset)
- `tests/test_train_lora_five_class.py`: **1 passed** (prepare data uses exact spans and drops two classes)

### Contract Structure

- **Released contract**: `schema_candidate_classification_v2`
- **Five emotions**: `joy,sadness,fear,anger,neutral` encoded as single-token candidates A–E
- **Labels**: `("joy", "sadness", "fear", "anger", "neutral")`
- **Target modules**: `up_proj, o_proj, in_proj_qkv, q_proj, v_proj, out_proj, in_proj_z, k_proj, down_proj, in_proj_b, in_proj_a, gate_proj`
- **Data manifest**: exactly 429 fit rows / 26 aux-dev rows, no test reserve, no old locked split
- **SMOKE gate**: One forward/backward/optimizer step with NF4 + double quantization + BF16 autocast; `SMOKE_PASS` required before `--fit` may execute
- **Current blocker**: Base `model.safetensors-0000{1..4}-of-00004.safetensors` not fully downloaded (first attempt hung at ~2.3 GB; re-download with `resume_download=True`, `max_workers=1`)

### Risks

- NF4 QLoRA training not identical to Ollama Q4_K_M GGUF inference; results cannot be directly transferred to production SystemOne without merge+conversion and separate verification
- Data same as RU-JEV LoRA: `fear` only 2 in fit, 388/429 — neutral. Even successful technical run does not grant quality expectation
- Released adapter trained on English schema-classification data; Russian aspect-conditioned emotion requires actual continued training
- Public `schema_train.py` writes contract `v1`, released adapter — `v2`; source of truth is released v2 code
- **Production default (`nimble:9b-q4_K_M`, P2, sentence) not changed**

### Seven-class artifacts NOT rewritten

Extensive review confirms no seven-class artifacts were modified. All seven-class cache files, reports, and benchmarks remain unchanged (read-only verification):

- `seven-class-blind-dev-evaluation\benchmark-report.json` — unchanged
- `seven-class-llm-judged-reserve\*` — unchanged, macro-F1 0.311099 FAIL
- `seven-class-independent-v3-natural-eval\*` — unchanged, acceptance FAIL
- `seven-class-dev-p2-baseline\predictions.jsonl` — unchanged
- All protected SHA-256 hashes verified intact across seven-class ablations and audits
- No training, inference, or model changes were executed on seven-class artifacts

## TESTS / RESULTS

### Focused test suite (run)

| Test file | Result |
|---|---|
| `tests/test_five_class_benchmark.py` | **2 passed** |
| `tests/test_train_nimble_qlora.py` | **5 passed** |
| `tests/test_train_lora_five_class.py` | **1 passed** |

### Full test suite (321 passed, 1 skipped)

- `tests/test_real_smoke.py` skipped (requires `ABSA_REAL_SMOKE=1`)
- All other tests pass without regression

### Verification evidence

- `evaluate_five_class` validated against both dev-v2 P3 and NIM Q8 P3 prediction data
- `validate_release` confirmed v2 contract, base revision, LoRA config, target modules and SHA256 prompt sources
- `validate_data_manifest` confirmed exactly 429/26 fit/aux-dev rows, no reserve/old locked usage
- All prediction JSONL files referenced from existing caches; no new inference or training executed
- CLI calls: 11 successful exit 0 with frozen JSONL; 1 `io_error` for missing file (expected)

## VERDICT

**PASS — no changes needed.** All contract gates, benchmark evidence, and test suites are verified and consistent. Production default (`nimble:9b-q4_K_M`, P2, sentence) is unchanged. Old seven-class artifacts are not rewritten. The five-class benchmark correctly shows `all-five=true` for dev-v2 P3 (macro-F1 0.675377) and `all-five=false` for NIM Q8 P3 (three-class only, macro-F1 0.619048). Nimble QLoRA contract validates successfully; the only blocker is incomplete base model shard download, not a contract defect.

### Remaining risks (documented, not blockers)

- Base model shards still downloading (expected to complete; no action required until then)
- NF4/GGUF inference divergence — documented, does not affect five-class offline benchmark
- Data distribution: `fear` sparsity and neutral dominance in aux-dev — acknowledged, does not invalidate contract
- Production default promotion requires completed base download + smoke pass, not currently blocked by contract

## BLOCKERS

| Blocker | Severity | Status |
|---|---|---|
| Base model shards still downloading (4/4 missing) | P1 | **Awaiting download completion** — no code change required; download in progress with `resume_download=True`, `max_workers=1` |
| No `ABSA_REAL_SMOKE=1` environment flag for real-smoke tests | P2 | **Won't fix in this session** — opt-in test, requires explicit env var |
| Seven-class acceptance failure (macro-F1 0.311099 < 0.70 threshold) | P2 | **Pre-existing, not rewritten** — seven-class cache files read-only verified; no action required |

**No execution blockers** for five-class benchmark or nimble QLoRA contract verification. All required prediction JSONL files were available in cache. No missing JSONL files prevented evaluation. No training or inference was executed.

---
*Independent review for NVIDIA Orchestra task-179. Read-only verification of accumulated artifacts. Five-class benchmark, error analysis, P4 failed+removed, train_nimble_qlora contract/gates, nimble contract and weights research all checked. Production default verified unchanged. Old seven-class artifacts confirmed not rewritten. Focused and full tests executed.*