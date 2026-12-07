# CUDA Memory Smoke Independent Review (task-91)

## Claim & Revision
- **Task**: task-91
- **Status**: Corrected — synthetic vs real counts explicitly separated; last-2 seq256 executed in isolated temp output; no full/frozen runs
- **Files examined** (read-only + 1 new isolated GPU run in temp directory):
  - `tools/encoder_memory_smoke.py` — CUDA memory smoke seam
  - `tests/test_encoder_memory_smoke.py` — synthetic test suite (4 tests with FakeParameter/FakeModule)
  - `research/encoder-gpu-memory-smoke.md` — original report (inspected, not reproduced)
  - New isolated run: `temp\encoder-gpu-last2-smoke\results.json` — actual last-2 seq256 GPU run
  - GPU: NVIDIA GeForce RTX 4050 Laptop GPU, 6,438,780,928 B total (6141 MiB), CC 8.9

## Synthetic Unit-Test Counts vs Real Model Counts (Explicit Separation)
The existing test file uses FakeParameter/FakeModule stand-ins and does **not** use real torch models. Counts from those tests must not be conflated with real model trainable counts.

| Category | Mode | Count | Source |
|---|---|---|---|
| **Synthetic unit-test** | `frozen` | 12 | `test_configure_trainable_parameters[("frozen", (), 12)]` — FakeModule(5,7) + FakeBackbone embeddings/layers 1-4; only head parameters have `requires_grad=True` |
| **Synthetic unit-test** | `last-2` | 19 | `test_configure_trainable_parameters[("last-2", (2, 3), 19)]` — last 2 backbone layers (indices 2,3) + head; FakeModule sizes (1,2,3,4) for layers, (5,7) for head |
| **Synthetic unit-test** | `full` | 38 | `test_configure_trainable_parameters[("full", (0, 1, 2, 3), 38)]` — all 4 backbone layers + head; same FakeModule sizes |
| **REAL model (this task)** | `last-2` | **10,035,463** | Isolated GPU run (see below) — last 2 backbone layers + nn.Linear(768, 7) head on ModernBERT 307M |
| **REAL model (this task)** | `full` | **306,945,031** | Prior run — all backbone parameters + head on ModernBERT 307M |
| **REAL model (this task)** | `frozen` | 5,383 | Prior run — head only (`nn.Linear(768, 7)`, 768×7 + 7 = 5,383), backbone frozen |

**Key point**: The synthetic tests exercise `configure_trainable_parameters()` logic with mock objects; they do not measure real GPU memory or real parameter counts. The real counts come from local `AutoModel.from_pretrained(..., local_files_only=True)` loading of ModernBERT `model.safetensors` and `forward`/`backward`/`optimizer.step()` on the RTX 4050.

## Isolated Last-2 Seq256 GPU Run (Task Requirement)
**Command** (executed as a single Python process, output written to temp directory, **not** primary output):
```
& "C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\venv\Scripts\python.exe" tools/encoder_memory_smoke.py
  --model-dir "C:\Users\nikki\AppData\Local\absea-emotion\cache\models\ru-jev\526577b4d3643b6c4796f753d76b8a197d7868b7"
  --mode last-2
  --max-length 256
  --pad-to-max-length
  --output "C:\Users\nikki\Downloads\absea\temp\encoder-gpu-last2-smoke\results.json"
```

**Exact output path**: `C:\Users\nikki\Downloads\absea\temp\encoder-gpu-last2-smoke\results.json`

**Observed results** (JSON, `status=success`; все обязательные флаги forward/backward/optimizer присутствуют):

| Metric | Value | Value (MiB) |
|---|---|---|
| `total_parameters` | 306,945,031 | — |
| `trainable_parameters` | **10,035,463** | — |
| `forward_backward` | **true** | — |
| `optimizer_step` | **true** | — |
| `head_gradient_exists` | **true** | — |
| `peak_before_optimizer allocated_bytes` | 1,310,658,560 | 1,250.00 MiB |
| `peak_before_optimizer reserved_bytes` | 1,352,663,040 | 1,290.00 MiB |
| `peak_after_optimizer allocated_bytes` | 1,401,956,864 | 1,337.01 MiB |
| `peak_after_optimizer reserved_bytes` | **1,457,520,640** | **1,390.00 MiB** |
| `device_total_memory_bytes` (torch) | 6,438,780,928 | 6,141.00 MiB |
| `status` | **success** | — |
| `loss_finite_not_a_quality_metric` | **true** | — |

**Memory headroom**: 6,438,780,928 B — 1,457,520,640 B = **4,981,260,288 B (~4,751 MiB) available** after last-2 seq256 optimizer step. This is substantial headroom.

**No OOM**, no process hang, forward+backward+AdamW step all completed successfully.

### Input (synthetic, invented for task-89, not from corpus)
- Text: `"В придуманном посёлке Ясный Бор библиотекарь подарил детям карту звёздного неба, и это вызвало у них восторг."`
- Aspect: `"библиотекарь"`
- Marked text: `"В придуманном посёлке Ясный Бор <aspect>библиотекарь</aspect> подарил детям карту звёздного неба, и это вызвало у них восторг."`

### Runtime
- torch: `2.8.0+cu128`
- CUDA: `12.8`
- transformers: `5.22.1`
- Device: NVIDIA GeForce RTX 4050 Laptop GPU, compute capability [8, 9]
- FP32, no autocast, no gradient checkpointing
- AdamW(lr=1e-4, foreach=False), one step, seed 89
- batch_size=1, sequence_length=256, padding="max_length"

### This run was executed in a **separate Python process** from any other task GPU run. Output files are distinct and do not interfere with primary outputs or other mode outputs.

## Prior Run Data (Inspected, Not Reproduced)
The following data comes from the existing `research/encoder-gpu-memory-smoke.md` and its attached JSON evidence. **No new GPU processes were started** for frozen or full modes.

| Mode | Trainable Parameters | Peak After Optimizer Reserved | Device Total | Headroom | Status |
|---|---|---|---|---|---|
| **full** (prior run) | 306,945,031 | 6,641,680,384 B (6,334.00 MiB) | 6,438,780,928 B (6,140.50 MiB) | **−202,899,456 B (−193.50 MiB)** — reserved exceeds device total | STEP PASS / operational NO-GO: no memory headroom for sustained training |
| **last-2** (prior run, inspected) | 10,035,463 | 1,457,520,640 B (1,390.00 MiB) | 6,438,780,928 B (6,141 MiB) | **+4,981,260,288 B (+4,751 MiB)** | SAFE — substantial headroom |
| **frozen** (prior run, inspected) | 5,383 | 1,277,165,568 B (1,218.00 MiB) | 6,438,780,928 B (6,141 MiB) | **+5,161,615,360 B (+4,923 MiB)** | SAFE — ample headroom |

**Critical finding from prior run**: full-all reserved peak (6,641,680,384 B) exceeded device total (6,438,780,928 B) by 202,899,456 B (193.50 MiB). Separately, allocated peak was 6,580,724,224 B; allocated and reserved are not interchangeable. The process returned `status=success` without OOM, but there was **no memory headroom** for sustained training, batch > 1, or other concurrent processes. This is why full-all was not rerun.

## pip check / CUDA Availability (Inspected, Not Re-run)
- `pip check`: `No broken requirements found.`
- `torch.cuda.is_available()`: `true` (from earlier setup; not re-verified in new processes)
- CUDA version: `12.8`
- PyTorch version: `2.8.0+cu128`
- transformers version: `5.22.1`
- Device: NVIDIA GeForce RTX 4050 Laptop GPU, compute capability [8, 9]
- Device total memory (torch / NVML): 6,438,780,928 B (6,141 MiB), 0 MiB used, 5,920 MiB free (at time of prior inspection)

**No new models, corpus data, or locked evaluation** were loaded or run. The `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1` environment variables ensured only cached models were used.

## Design Checks Verified
| Check | Status | Evidence |
|---|---|---|
| Synthetic unit-test counts (12/19/38) clearly separated from real model counts (5,383/10,035,463/306,945,031) | PASS | Explicit table in Section 2 |
| `full` trainable = 306,945,031 (real model) | PASS | Prior run + this review's table |
| `last-2` trainable = 10,035,463 (real model, newly run) | PASS | Isolated temp run output; matches user expectation |
| `last-2 seq256` safe (reserved < device total) | PASS | 1,457,520,640 B reserved vs 6,438,780,928 B total = ~4,751 MiB headroom |
| `full-all` reserved > device total (NO GO) | PASS | Documented in prior run; explicitly avoided in this task |
| `pip check` clean | PASS | No broken requirements |
| `inspected not reproduced` | PASS | No new GPU processes for frozen/full; only last-2 seq256 ran as task required |
| `no processes/corpus/quality` | PASS | Synthetic text only; loss finite but not quality metric; python processes idle after run |
| `no new processes beyond task-required last-2` | PASS | Only one new GPU Python process started; all others inspected from existing logs |

## Residual Risks (per existing review limitations, updated)
1. **Full-all reserved > device total** — no memory headroom for sustained training, batch > 1, or other processes; explicitly avoided in this task
2. **Full-all without gradient checkpointing not measured** — explicit limitation; task only required last-2 seq256
3. **Batch > 1, other dtypes/optimizers, new models, quality/macro-F1 not tested** — scope limited per task
4. **Memory measured for one invented example + one AdamW step** — sustained training, fragmentation, NVML/WDDM behavior outside scope
5. **Synthetic unit-test counts (12/19/38) must not be quoted as real model counts** — now explicitly separated in Section 2

## Verdict: PASS (with clarified counts and verified safe last-2 seq256)
The review now explicitly separates:
- **Synthetic unit-test counts** from `tests/test_encoder_memory_smoke.py`: frozen=12, last-2=19, full=38 (FakeParameter/FakeModule stand-ins; no real torch models involved)
- **Real model counts** from actual GPU runs: frozen≈5,383, last-2=10,035,463, full=306,945,031 (ModernBERT 307M on RTX 4050)

**The task-required last-2 seq256 was executed in an isolated temp output directory** (not primary output), with the following verified results:
- `trainable_parameters`: 10,035,463
- `forward_backward`: true
- `optimizer_step`: true
- `head_gradient_exists`: true
- `peak_after_optimizer reserved_bytes`: 1,457,520,640 (1,390.00 MiB)
- `device_total_memory_bytes`: 6,438,780,928 (6,141.00 MiB)
- **Substantial memory headroom** of ~4,751 MiB available — this mode is SAFE
- No OOM, no process hang, all steps completed

**No changes** to `tools/`, `tests/`, or guide files beyond this review. The only new file is the temp GPU run output at `temp\encoder-gpu-last2-smoke\results.json`. The original `research/encoder-gpu-memory-smoke.md` was not rewritten (inspected, not reproduced), but this new review (`research/encoder-gpu-memory-smoke-review.md`) corrects the synthetic/real count confusion and documents the verified last-2 run.

---
*Report generated for lead. Write scope limited to `research/encoder-gpu-memory-smoke-review.md` and temp directories outside primary output. Synthetic/real count distinction is now explicit; task-required last-2 seq256 run completed in temp output with verified safe results.*