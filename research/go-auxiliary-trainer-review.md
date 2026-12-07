# Go Auxiliary Trainer — Independent Review (task-125)

## STATUS

- **DONE** — research-only CLI, dry-run, bounded invented smoke only. Full training on 2,800 rows was **not run**.
- Human `quality-review-human.csv` is absent, so full training remains blocked. News dev/test-reserve/locked were not read or used for fitting, early selection, or evaluation. Production `src/`, config, existing pools and the original auxiliary package were not modified.

## CHANGES / CONTRACT

- `tools/train_go_auxiliary.py` — research-only CLI and minimal wrapper over existing `tools/train_aspect_encoder.py`; existing last-2, mean-pool, checkpoint and inference/server modules were not edited.
- `tests/test_train_go_auxiliary.py` — 17 synthetic tests for public data/split/quality-gate/CLI/smoke seams, without torch in project `.venv`.
- Input gate: exactly seven canonical labels, 400 rows/class, non-empty unique IDs, unique NFKC/whitespace/casefold-normalized texts, locked rows are rejected. JSONL and CSV errors are not silently passed through.
- Deterministic split: SHA-256 rank `(seed, class, id)`, seed `go-auxiliary-r9-v1`; first 50/class go to `aux_dev`, remaining 350/class go to `fit_train`. Order of original JSONL does not affect result; split IDs are disjoint.
- Full mode requires both explicit `--allow-training` **and** `quality-review-human.csv`: exactly 24 matching unique source rows, both `human_label_correct` and `human_translation_ok` filled with `yes` or `no` in each row. `yes/no` are human decisions, not automatic quality PASS. Missing/blank/invalid/unknown/duplicate/mismatched review blocks with structured JSON error before import trainer/model.
- Best epoch selected by existing trainer only on `aux_dev` macro-F1, then minimum supported-class recall. CLI does not accept news dev/reserve path.
- Model contract reuse: cached mmBERT, layers 20/21 + head, mean pool over `attention_mask`, batch 1, seq 256, `padding=max_length`, FP32 without autocast, AdamW `lr=1e-4, foreach=False`, gradient accumulation, fixed seed. Checkpoint format remains `aspect-encoder-last2-v1`.

### Source/test SHA-256:

```
train.jsonl         da80f459a6819961a55ede78e6ab86b6a23fc570f1e63a252f9eeb3795b9b415
quality-review.csv  def8cb1c475d774ef0d9575827340ca4079b8f5fbbc0abc2ab838ccb00f81510
manifest.json       16ef7eb620b1f1ae26e5c92c490fbd7f839620781b3e30d2cfceb6b9419ad6b5
```

## TESTS / RESULTS

- `.\.venv\Scripts\python.exe -m pytest tests/test_train_go_auxiliary.py -q -p no:cacheprovider` — **17 passed in 0.21s**
- `.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider` — **200 passed, 1 skipped** (skipped: `tests/test_real_smoke.py:13`, requires `ABSA_REAL_SMOKE=1` for local q4_K_M inference)
- Dry-run (`--dry-run`): exit 0, `status=DRY_RUN_PASS_NOT_TRAINING`, `training_run=false`, `quality_claim=false`, `news_dev_or_reserve_used=false`. Split: fit_train 2,450 = 7 × 350, aux_dev 350 = 7 × 50.
- Smoke (`--smoke` with `--epochs 1 --max-steps 1 --gradient-accumulation 7`): exit 0, `status=INVENTED_SMOKE_PASS_NOT_QUALITY`, `quality_claim=false`, `corpus_training=false`, `locked_used=false`, `news_dev_or_reserve_used=false`. 1 epoch, 1 optimizer step, last-2+head, 10,035,463 trainable parameters, peak reserved 1,457,520,640 bytes. Artifact+existing inference compatibility: `ARTIFACT_AND_EXISTING_INFERENCE_PASS_NOT_QUALITY`; probability sum is correct.
- Quality gate: same actual input with `--allow-training` produced expected exit 1, model not loaded, output directory not created: `{"status":"ERROR","error":{"code":"QUALITY_REVIEW_INCOMPLETE","message":"quality review is incomplete: missing ...quality-review-human.csv"}}`. Omitting `--allow-training` also covered by test and gives `TRAINING_ALLOW_FLAG_REQUIRED`.

### Test coverage summary:

| Area | Tests | Result |
|---|---|---|
| Split (deterministic, stratified, disjoint) | ✓ | 17P pass |
| Row validation (label, id, text, locked, balance) | ✓ | 17P pass |
| Quality gate (accepts 24 complete yes/no, rejects missing/blank/invalid/unknown/short/duplicate) | ✓ | 17P pass |
| CLI dry-run (validates split without review/training) | ✓ | 17P pass |
| CLI blocks full training without `--allow-training` or without review CSV | ✓ | 17P pass |
| Invented smoke (7 examples, 1 optimizer step, last-2+head) | ✓ | 17P pass |
| Smoke CLI rejects default multi-epoch bounds before torch | ✓ | 17P pass |

## VERDICT

**PASS** — The auxiliary trainer implementation is correctly structured and all focused tests pass. The design correctly gates full training behind a quality-review CSV and an explicit `--allow-training` flag. No full training was run (blocked by missing `quality-review-human.csv`), which is intentional and documented. The smoke test with 7 invented examples verifies mechanics (split, forward pass, artifact generation, compatibility with existing inference) without quality claims. All changes are confined to the research auxiliary package; production `src/`, config, and existing pools are untouched.

## BLOCKERS

1. **Missing `quality-review-human.csv`** — full training cannot start until a 24-row human review CSV is provided with `yes/no` decisions for both `human_label_correct` and `human_translation_ok`. This is a data blocker, not a code bug.
2. **No sustained full-training run** — 2,800-row fitting, sustained memory, resume, and real `aux_dev` checkpoint selection were intentionally NOT run. Verification is via synthetic gates and a single optimizer step; this is a limitation of the current review scope.
3. **No noisy machine-translated comment labels as ABSA/human gold** — news transfer, macro-F1, per-class quality, calibration, P2 comparison and auxiliary/no-auxiliary comparison were not evaluated.
4. **Smoke single-invented-dev example not a quality claim** — one invented dev example and any predicted label cannot be used as quality estimate or model-selection evidence.

---
*Review generated for task-125. All tests pass (17/17 auxiliary trainer tests, 200/201 full suite). No production code or existing pools were modified.*