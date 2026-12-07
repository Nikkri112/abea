# Five-class LoRA experiment (task-173)

## STATUS

**DONE as bounded experiment; STOP for production.** Actual PEFT LoRA training completed on the local **RU-JEV ModernBERT HF backbone**, not on Nimble GGUF and not QLoRA. Five labels: `joy,sadness,fear,anger,neutral`; `surprise,disgust` excluded from fit and aux-dev.

The checkpoint is real and reproducible, but quality is unacceptable: **supported aux-dev macro-F1 = 0.175**, with all 12 non-neutral aux-dev rows predicted `neutral`. No production promotion and no quality acceptance claim.

## DATA GATE

- Fit: 429 rows / 403 documents.
- Aux-dev: 26 rows / 11 documents, used only for checkpoint selection.
- Sources: 379 NIM-v2 accepted LLM-judged rows + 50 clean77 human fit rows.
- Dropped labels never enter either split.
- Document overlap=0, normalized text overlap=0.
- Fit labels: neutral 388, joy 19, anger 14, sadness 6, **fear 2**.
- Aux-dev labels: neutral 14, sadness 5, anger 4, fear 3; joy support=0.
- Test reserve and old locked set were not used.

This is a mixed single-LLM/human experiment, not a human-verified balanced corpus.

## ACTUAL TRAINING

- PEFT 0.22.0, LoRA r=8, alpha=16, dropout=0.05, target modules `Wqkv,Wo`.
- Trainable parameters including head: 1 152 773.
- FP32 ModernBERT backbone, batch 1, max_length 256, gradient accumulation 8, AdamW lr 1e-4.
- Requested 4 epochs / max100 optimizer steps; stopped after 2 epochs at step100.
- Elapsed: 50 145.5 ms.
- Peak reserved VRAM: **1 621 098 496 bytes**; allocated 1 594 979 328 bytes.
- Initial independent smoke: one real optimizer step, adapter saved, peak reserved 1 293 942 784 bytes.

Checkpoint: `C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\lora-five-class-experiment\checkpoint`.

- adapter_config SHA-256 `5c1b873a83421caf21e9f8336a3dd3f1da29c9b6fcf743a009ccfcc63a577ecb`.
- adapter_model SHA-256 `ada63937be46a8272531710faf35c3386d60efb163ce2fd8efd1276d48de47a8`.
- head SHA-256 `1abb1bf62f5914bca160142459d0a36933b088e8df70741d015a486f576e87ef`.
- config SHA-256 `aea1fe0a8f38e0a2dcebc2dfdbda31bdf00db878894712af47b29408156f255d`.

## QUALITY RESULT

Best epoch=1 by aux-dev supported macro-F1 then min recall.

| Class | Support | Recall | F1 |
|---|---:|---:|---:|
| sadness | 5 | 0 | 0 |
| fear | 3 | 0 | 0 |
| anger | 4 | 0 | 0 |
| neutral | 14 | 1.0 | 0.70 |
| joy | 0 | NOT_AVAILABLE | NOT_AVAILABLE |

Supported macro-F1: **0.175**. Confusion: anger→neutral 4, fear→neutral 3, sadness→neutral 5. `neutral_fpr=1.0`; min supported recall=0. All-five acceptance is not evaluable because joy has no aux-dev support, and the observed neutral collapse independently blocks promotion.

## VERDICT

**STOP.** The bottleneck is data/label distribution, not LoRA feasibility or GPU memory. Do not tune repeatedly on this 26-row aux-dev. A new attempt requires an emotion-rich, document-disjoint training set with substantially more fear/sadness/anger and independent evaluation, not another optimizer tweak.

Tests after implementation: **321 passed, 1 skipped**. LoRA code: `tools/train_lora_five_class.py`; data/unit test: `tests/test_train_lora_five_class.py`.
