# Five-class LoRA Independent Review

**Task ID**: task-174  
**Reviewed by**: tester-39  
**Status**: STOP — risks block production promotion

## Experiment Identity (PEFT / RU-JEV)

- **Framework**: PEFT 0.22.0, LoRA r=8, alpha=16, dropout=0.05
- **Target modules**: `Wqkv, Wo`
- **Backbone**: RU-JEV ModernBERT HF (FP32), **not** Nimble GGUF, **not** QLoRA
- **Head**: Linear `hidden_size → 5` classes
- **Trainable parameters**: 1,152,773 (including head)
- **Optimizer**: AdamW lr=1e-4, gradient accumulation 8
- **No production promotion claimed**: `production_promoted: False`, `quality_acceptance_claim: False`

## Data Split & Hashes

| Split | Rows | Documents | Source breakdown |
|---|---|---|---|
| **Fit** | 429 | 403 | 379 NIM-v2 LLM-judged + 50 clean77 human |
| **Aux-dev** | 26 | 11 | — |

- **Fit labels**: neutral 388, joy 19, anger 14, sadness 6, **fear 2**
- **Aux-dev labels**: neutral 14, sadness 5, anger 4, **fear 3**, **joy support=0**
- Document overlap: 0; normalized text overlap: 0
- LLM-judged not human gold: `llm_judged_not_human_gold: True`
- Test reserve and old locked set: **not used**

## Training Regime

- Requested 4 epochs / max 100 optimizer steps
- **Stopped after 2 epochs at step 100**
- Peak reserved VRAM: **1,621,098,496 bytes**; allocated: 1,594,979,328 bytes
- Initial independent smoke: peak reserved 1,293,942,784 bytes

## Quality Result (aux-dev supported macro-F1)

| Class | Support | Recall | F1 |
|---|---|---|---|
| sadness | 5 | 0 | 0 |
| fear | 3 | 0 | 0 |
| anger | 4 | 0 | 0 |
| neutral | 14 | 1.0 | 0.70 |
| joy | 0 | NOT_AVAILABLE | NOT_AVAILABLE |

- **Supported macro-F1: 0.175**
- **Confusion**: anger→neutral 4, fear→neutral 3, sadness→neutral 5
- `neutral_fpr=1.0`; min supported recall=0
- **All-five acceptance not evaluable**: joy has no aux-dev support
- **Neutral collapse**: all 12 non-neutral aux-dev rows predicted `neutral` — independently blocks promotion

## Verdict

**STOP**

### Reasons

1. **Data distribution bottleneck**: 26-row aux-dev with zero joy support and extreme class imbalance (fear=3, sadness=5, anger=4 out of 12 non-neutral rows) makes macro-F1=0.175 evaluable only as a lower bound, not an acceptance signal.
2. **Neutral collapse**: All 12 non-neutral aux-dev rows are predicted `neutral`, giving `neutral_fpr=1.0` and min recall=0. This independently blocks any production promotion claim.
3. **Five-class not evaluable**: joy has zero aux-dev support; all-five macro-F1 cannot be meaningfully computed or claimed.
4. **Not a LoRA feasibility defect**: The bottleneck is label distribution, not LoRA code, PEFT config, or GPU memory. Repeated optimizer tweaks will not fix the data problem.
5. **No production promotion**: The experiment markdown explicitly states "STOP for production" and `quality_acceptance_claim: False`.

### Risks if ignored

- Tuning LoRA hyperparameters on this imbalanced 26-row aux-dev set will not improve class coverage or macro-F1 meaningfully.
- Any claim of "five-class acceptance" would be incorrect — joy is unsupported in aux-dev, and neutral collapse makes the confusion matrix uninformative.
- Promoting to production without a balanced, document-disjoint training set with substantial fear/sadness/anger representation would produce unreliable emotion predictions.

### Recommended next steps

- Build an emotion-rich, document-disjoint training set with substantially more fear/sadness/anger and joy support.
- Include independent evaluation (held-out test reserve) rather than relying solely on aux-dev.
- Only after all-five classes have non-zero aux-dev support and recall > 0 should macro-F1 be reconsidered for acceptance.

## Test Results

- `tests/test_train_lora_five_class.py::test_prepare_data_uses_exact_spans_and_drops_two_classes`: **1 passed**
- Full test suite (321 passed, 1 skipped): consistent with bounded experiment scope

## Conclusion

The five-class LoRA experiment is a **valid bounded smoke** that confirms PEFT/LoRA feasibility on RU-JEV ModernBERT, but the **data distribution — not the model — is the limiting factor**. The supported macro-F1 of 0.175 and neutral collapse 12/12 independently block production promotion. Verdict: **STOP**. Do not repeat optimizer tweaks on this aux-dev set; require a new balanced training corpus.