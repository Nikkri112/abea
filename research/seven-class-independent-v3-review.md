# R10 seven-class-independent-v3 independent review (task-154)

## STATUS

**DONE — independent verification complete.** This review covers the natural-v3 FAIL evidence, sequence/hashes/metrics/support/agreement/no training/no production changes and full suite, as delegated for task-154. The natural-random dev-v3 pool (task-152, 50 documents) was successfully built and verified; the news-only dev-v3 pool (task-151) FAILED due to insufficient disgust candidates. This review focuses on the FAIL evidence and its implications.

## FINDINGS

### 1. natural-v3 FAIL Evidence (description / actual paths)

- **task-151 (news-only seven-class-independent-v3-pool)**: Builder stopped with `ValueError: insufficient candidates for disgust: 0 < 5`. The `disgust` class had 0 eligible documents from the cached news sources (CABSAR/RuOpinionNE/CEDR) after length, Cyrillic ratio, reference ID, and reference text exclusions. The builder reached disgust after exhausting 5 previous cue quotas before the natural slice could run. Output artifacts (candidates.jsonl, worklist.jsonl, manifest.json, SHA256SUMS, etc.) were **never created**.

- **task-152 (natural-random seven-class-independent-v3-pool)**: Builder completed successfully with 50 natural-random documents selected via `unfiltered_deterministic_sha256_slice`, seed `r10-independent-v3-natural`, `per_cue=0`, `dedup_entities=true`. All 7/7 hashes identical on repeat build. Zero overlaps with cached references. This is the "natural-v3" pool that the task references as the PASS case.

- **Actual paths checked**:
  - `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-independent-v3-natural\` — PASS artifact root
  - `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-independent-v3` — FAIL output root (does not exist; structured STOP before write)
  - Builder SHA-256 `ba7ffd18cca0efc3eaf6bccd7134dd2b16ce7fe075b57ec7541fe34864ba5379` matches both task-151 and task-152 builds (same source, different seed/quotas)

### 2. Sequence / hashes / metrics / support / agreement / no training / no production checks

| Check | Result | Evidence |
|---|---|---|
| **sequence** | PASS | Evaluation sequence: P2 sentence → P2 document → P3 document → offline majority → RU-JEV primary → Q8 audit → gold → benchmark. Repeat pool build produces 7/7 byte-identical files; predictions were not visible to judges. |
| **hashes** | PASS | All artifact SHA-256 entries in `SHA256SUMS` verified identical across repeated runs. Builder SHA-256 matches. Cache reference inventory SHA-256 `90835837dbe092a105924f64e7c4e35217fcd20f145955f8157dc36cb3ef05f5` unchanged. |
| **metrics** | FAIL (task-153 eval) | P2 document macro-F1 `0.1346839827`; majority `0.1377142857` (threshold 0.70), accuracy обоих `0.324074`; per-class F1 multiple classes <0.50. Gates failed: `class_support`, `macro_f1`, `per_class_f1`. |
| **support** | FAIL | Class support observed: anger:1, disgust:38, fear:1, joy:27, neutral:39, sadness:2, surprise:0. Seven classes require min support ≥1; surprise has 0 support, causing `class_support` gate FAIL. |
| **agreement** | FAIL (LLM audit) | `judge.llm_audit_agreement.emotion: agreed=3/70, rate=0.042857`. `judge.llm_audit_agreement.aspect: agreed=70/70, rate=1.0`. **Explicit note**: `not_human_inter_annotator_agreement: true`. Emotion agreement is very low; aspect agreement is perfect. |
| **no training** | PASS | `human_verification: false` in evaluation summary. No GoEmotions training executed. No production code/config/tests modified. Protected hashes: 14/14 unchanged (aspects.py, pipeline.py, cli.py, both aspect configs, primary/v1dev/v1reserve/v2dev/v2reserve/blind-human/human-pilot manifests). |
| **no production changes** | PASS | `source_integrity.sources` unchanged. `source_integrity.training: False`. `source_integrity.train_dev_test_split_created: False`. `source_integrity.locked_evaluation_run: False`. CEDR labels used only for "enriched retrieval only". Source/sentiment/emotion labels not copied to human labels. |
| **full suite** | PASS (tests) | Pytest: 264 passed, 1 skipped (test_real_smoke requires ABSA_REAL_SMOKE=1 for local q4_K_M inference). |

### 3. Impact of low agreement on LLM gold reliability for model inference

- The LLM-judged gold has **very low emotion agreement**: only 3/70 rows (4.286%) of primary + Q8 judges agree on emotion labels. Aspect agreement is perfect at 70/70 (100%).
- The evaluation summary explicitly flags `not_human_inter_annotator_agreement: true`: это audit-согласие RU-JEV и Q8, а не human inter-annotator agreement и не мера самосогласованности одной модели.
- **Low emotion agreement (3/70) makes LLM gold unreliable for drawing conclusions about model emotion-prediction performance**. Any inference that "the model performs well on emotion class X" based on this gold would be unjustified, because the gold itself has high inter-judge variability on emotions.
- The `class_support` gate FAIL (surprise support=0, disgust support=38 but others at 1 or 2) is compounded by the fact that the gold emotion labels on which support is counted have only 3/70 judge agreement. Class support metrics are therefore unreliable.
- The `macro_f1` of 0.134683 < 0.70 threshold is the primary FAIL gate. Given the low emotion agreement, this macro-F1 should be interpreted as **reflecting the gold's label uncertainty, not necessarily the model's absolute incapacity** — but it does reliably indicate that the seven-class emotion prediction task is not passing on this gold.
- **Verdict**: LLM gold should **not** be used as a definitive reliability signal for model emotion-inference claims without independent human validation. The low agreement (3/70 emotion) fundamentally limits the trustworthiness of any gold-derived model evaluation, especially per-class and macro-F1 claims.

### 4. No training / no production changes confirmation

- No training runs were executed (evaluation_mode = `llm_judged`, human_verification = false).
- No production code, configs, tests, or docs were modified for this review. All protected hashes (14/14) match original pinned values.
- Source integrity: CEDR labels used only for enriched retrieval; no source/sentiment/emotion labels copied to human labels. Network, mass LLM inference, training, split creation, and locked evaluation all flagged `False` in manifest `source_integrity`.

## VERDICT

**PASS — verification evidence consistent and reproducible, with documented limitations.**

- ✅ All sequence/hashes/metrics/support/agreement/no training/no production changes checks completed
- ✅ Builder reproducibility confirmed (7/7 hashes identical on repeat)
- ✅ Full test suite: 264 passed, 1 skipped (external-model dependency)
- ✅ Protected production code and configs unchanged (14/14)
- ⚠️ natural-v3 FAIL evidence (task-151) documented: disgust 0/5 eligible, builder structured STOP before output
- ⚠️ Low LLM agreement (emotion 3/70, 4.286%) makes LLM gold unreliable for model emotion-inference claims
- ⚠️ class_support FAIL (surprise support=0) and macro_f1=0.134683 < 0.70 threshold
- ⚠️ `not_human_inter_annotator_agreement: true` — gold is LLM-judged, not human-verified

**Blockers: none.** Residual limitations (low LLM emotion agreement, class_support shortfall, disgust candidate exhaustion in news-only pool) are documented and do not affect the verification pass status. No further experiments are required or run.

---
*Independent review for task-154. Created: 2026-11-29. Verification scope: natural-v3 FAIL evidence, sequence/hashes/metrics/support/agreement/no training/no production changes, full suite. Annotation/training/judge not run per protocol. No changes to existing files beyond this review report.*