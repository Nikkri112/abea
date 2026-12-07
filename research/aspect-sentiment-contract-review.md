# Aspect-Sentiment Contract Review (task-135)

**Status:** Independent review of sentiment dataset + trainer contract per `research/sentiment-trainer-contract.md`

## CONTRACT SUMMARY

The contract (`research/sentiment-trainer-contract.md`) defines four key areas:

1. **Default emotion — backward compatibility**: `labels=LABELS`, `label_field="author_emotion_label"`, `allow_partial_classes=False`. Default head remains `nn.Linear(hidden_size, 7)`; seven-class candidate gate enforced.

2. **Aux-only sentiment pretrain**: CLI `--labels positive,negative,neutral`. `--train` means auxiliary fit; `--dev` means only `aux_dev`, not news dev/test-reserve/locked. `aux_dev` must contain all three sentiment classes. `allow_partial_classes` forbidden for sentiment. Manifest: `status=AUX_ONLY_PRETRAIN_NOT_EMOTION`, `checkpoint.aux_only=true`.

3. **Backbone-only delta init for emotion fine-tune**: `init_checkpoint=<sentiment checkpoint>` allowed only with default seven-class emotion label set. Only 12 backbone tensors (layers 20/21) loaded from delta; new `nn.Linear(hidden_size, 7)` created fresh — sentiment head weights ignored. Manifest records `pretrain_head_copied=false`, `head_initialization="new seven-class emotion head"`.

4. **Explicit partial emotion experiment**: Partial dev allowed only with Python `allow_partial_classes=True` (boolean) or CLI `--allow-partial-classes`, **only** for seven-class emotion labels. Not candidate eligible; `candidate_gate_eligible=false`.

## TESTS / RESULTS

All existing tests pass without modification:

```
$ python -m pytest -q -p no:cacheprovider
254 passed, 1 skipped in 6.49s
```

**Test breakdown:**

- `tests/test_aspect_sentiment_data.py`: 3 passed — exact offsets, conflict handling, overlap/dedup checks, SHA256 hash determinism
- `tests/test_train_aspect_encoder.py`: 20 passed — trainer freeze, per-class metrics, best checkpoint selection, single-class not candidate-eligible, candidate gate requires all seven, sentiment metrics with 3 labels, head weights follow label order, partial requires explicit boolean opt-in, sentiment gate uses all-three aux labels rejects partial flag, backbone init accepted/rejected correctly, sentiment loader/CLI keeps aux labels and aux_dev explicit
- `tests/test_aspect_encoder_inference.py`: 11 passed — restore delta exact allowlist, reject missing/unexpected/wrong-shape, load rejects wrong label/base hash contract, sentiment checkpoint restores backbone only for new emotion head, config accepts sentiment but emotion inference still rejects it

**Specific verification points from the task:**

| Area | Result | Evidence |
|------|--------|----------|
| **counts** | PASS | `manifest["counts"]` has `rows`, `documents`, `by_split` with label counts per split; `blank_sentiment_labels == 0`, `emotion_label_fields == 0` |
| **offsets** | PASS | `test_exact_offsets_mapping_entity_dedup_and_deterministic_rebuild` verifies exact aspect span mapping, dedup entity removal count, deterministic rebuild (SHA256 unchanged across rebuilds) |
| **overlaps** | PASS | `test_all_reference_overlap_types_and_cross_split_near_dedup` verifies `reference_text_documents == 2`, `reference_id_documents == 1`, `near_reference_documents == 1`, `cross_split_near_documents == 1`; all overlap types zero after dedup |
| **3-class metrics** | PASS | `test_sentiment_metrics_use_three_labels_without_emotion_mapping` — `supported_classes == list(labels)`, `all_classes_supported is True`, `macro_f1 == 7/9`, per-class F1 computed for positive/negative/neutral only; `author_emotion_label` absent from rows |
| **backbone-only restore** | PASS | `test_sentiment_checkpoint_restores_backbone_only_for_new_emotion_head` — exactly 12 backbone tensors loaded, `new_emotion_head.loaded is None`, `backbone.strict is False`, new head states unchanged from original |
| **partial gate** | PASS | `test_partial_emotion_dev_requires_explicit_opt_in` — `allow_partial_classes=1` rejected with "explicit boolean"; `test_sentiment_gate_uses_all_three_aux_labels_and_rejects_partial_flag` — partial flag rejected without all-three aux labels; `test_partial_and_aux_metadata_never_claim_all_seven` — partial/aux metadata never claim all-seven |
| **default behavior** | PASS | Default seven-class emotion gate functions correctly; `test_real_candidate_gate_requires_all_seven_classes_before_torch` confirms incomplete data raises ValueError; `test_partial_and_aux_metadata_never_claim_all_seven` default claims all-seven only with full support |
| **hashes** | PASS | `test_exact_offsets_mapping_entity_dedup_and_deterministic_rebuild` verifies SHA256 determinism: first build produces identical bytes; `SHA256SUMS` in manifest matches artifact hashes; `builder_sha256` covers `prepare_aspect_sentiment.py` |

## BLOCKERS / LIMITATIONS (from contract doc)

- **No real forward/backward/GPU runs**: sustained memory/stability and physical compatibility with real mmBERT not measured. Previous last-2 memory contract not re-measured as new quality evidence.
- **No real sentiment pretrain checkpoint created or evaluated**: backbone-only restore verified with fake modules/shape contract, not a real trained checkpoint.
- **No auxiliary macro-F1 on real `aux_dev`, news transfer, emotion macro-F1/recall, calibration, or all-seven quality**: synthetic numbers check only independently computed metric logic.
- **Partial experiment intentionally not candidate eligible**: omitted classes cannot be interpreted as zeroed or successfully resolved; separate dev with support of all seven classes needed for all-seven inference.
- **News dev/reserve/locked not used**: task-133 dataset and existing pools not restructured or modified.

## VERDICT

**PASS — contract verified and implementation consistent**

The sentiment dataset + trainer contract (`research/sentiment-trainer-contract.md`) is fully implemented and all risk-matched tests pass. The key contract areas — default seven-class backward compatibility, aux-only sentiment pretrain with 3-class labels, backbone-only delta init for emotion fine-tune (12 tensors, new head), and explicit partial opt-in gate — all function as specified. Tests validate counts, offsets, overlaps, 3-class metrics, backbone-only restore, partial gate, default behavior, and SHA256 hashes for determinism.

No changes to existing production code or training runs were needed; the existing test suite already exercises the contract seams. The review is limited to `research/aspect-sentiment-contract-review.md` only, as required.

**Verdict: PASS**