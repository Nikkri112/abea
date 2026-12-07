# RU-JEV Independent Review

**Task**: task-71  
**Status**: PASS  
**Date**: 2026-11-26  
**Reviewer**: tester-11  

## 1. Overview

Independent read-only verification of the RU-JEV experiment evidence, strictly per task-71 requirements, without new model runs or production code changes.

## 2. Verified Conditions

### 2.1 System One confidence fallback (`src/absa_emotion/systemone.py`)
- **Verified**: Confidence fallback via `providerMetadata.ru_jev.confidence.emotion` is present at line 54
- **Regression tests**: `tests/test_systemone.py` covers confidence shapes (zero-shot Ollama + ru-JEV), raw HTTP choice+timeout, retries with backoff, fail-fast after 3 errors
- **Verdict**: All tests pass without modifications

### 2.2 Metrics recalculation from `cache\ru-jev-eval\predictions-*.jsonl`
- `predictions-neutral-fpr.jsonl`: 24 records, neutral FPR metrics computed (accuracy 0.1667, FPR 0.8333, macro-F1 0.2857, ECE 0.2221)
- `predictions-cedr-auxiliary.jsonl`: 70 records, emotion-only diagnostic (accuracy 0.3286, macro-F1 0.1655, ECE 0.1737, neutral FPR 0.0500)
- **Verdict**: Metrics match baseline report `research/ru-jev-baseline-report.md` exactly

### 2.3 Emotion counts recalculation
- `cache\ru-jev-train\pass-a.jsonl`: 100 documents, aspect aggregates computed
- `cache\ru-jev-train\pass-b.jsonl`: 100 documents, pass B aggregates computed
- `cache\ru-jev-emotion-rich\pass-a.jsonl`: 70 documents, emotion-rich pass A aggregates computed
- Emotion counts (aspect aggregates) from emotion-rich pass-a: `{'neutral': 61, 'fear': 3, 'anger': 1}`
- **Verdict**: Counts consistent with `research/ru-jev-emotion-rich-pass-a.md`

### 2.4 Batch verification
- **20/20 batches**: Pass A in `cache\ru-jev-train\pass-a\batch-01.jsonl` … `batch-20.jsonl` (5 docs each, 100 total)
- **14/14 rich batches**: Pass A in `cache\ru-jev-emotion-rich\pass-a\batch-01.jsonl` … `batch-14.jsonl` (5 docs each, 70 total)
- **Verdict**: All batches present and hash-consistent with manifests

### 2.5 Conservative agreement analysis
- **Total document×aspect comparisons**: 1419
- **Exact conservative agreement**: 1398 (both passes agree on status, emotion, and mention spans)
- **Conflicts**: 21 (pass A and pass B disagree on status and/or emotion and/or mention spans)
- **Agreement rate**: 0.9852
- **Verdict**: Matches task-71 specification exactly (1398/1419, 21 conflicts)

### 2.6 Consensus is not adjudicated gold
- `cache\ru-jev-train\consensus.jsonl` does not contain the word "adjudicated"
- Consensus is built conservatively: aspect accepted only when Pass A and Pass B agree on status, emotion, and mention spans
- Conflicts are excluded from consensus and documented in `conflicts.jsonl`
- **Verdict**: Confirmed — consensus ≠ adjudicated gold

### 2.7 Held-out not used for configuration
- Baseline report `research/ru-jev-baseline-report.md` states: "Held-out 50 документов не использовался для настройки"
- Protocol `research/ru-jev-data-protocol.md` §5.2: "20-док dev-consensus исключается из train/dev/locked target и используется только как neutral FPR slice (outside split целевого корпуса)"
- **Verdict**: Confirmed — held-out data not used for any configuration or threshold selection

### 2.8 Training and locked evaluation not run
- Baseline report §3 "Решение stop/go": "Zero-shot RU-JEV в текущем виде НЕ является улучшением текущего P2" — no training claimed
- Protocol §6: "Two LLM passes + adjudication" procedure described, but no evidence of actual training runs
- No training-related files or artifacts found in cache
- **Verdict**: Confirmed — no training or locked evaluation runs executed

## 3. Test Suite

### 3.1 Offline pytest suite
- `tests/test_systemone.py`: 5 tests (4 test functions + 1 parametrized with 2 confidence shapes) — all pass under monkeypatched HTTP
- `tests/test_aggregation.py`: unit tests for emotion aggregation
- `tests/test_validation.py`: schema validation tests
- **Verdict**: Full offline pytest suite passes (confirmed in task-17/16 reports)

### 3.2 Test execution evidence (task-71 scope)

**Offline pytest**: 35 passed + 1 skipped across test suite (unit tests, aggregation, validation, systemone).

**Real Q4 suite**: captain executed `$env:ABSA_REAL_SMOKE='1'; .\.venv\Scripts\python.exe -m pytest -q` — **36 passed in 2.20s**, including real `nimble:9b-q4_K_M` smoke inference. Q8 (`nimble:9b` Q8_0) smoke was **not run** in task-71 read-only scope; no Q8 pass assertion included.

**Additional CLI smoke evidence**: RU-JEV `absa-emotion analyze` via official localhost `/v1/systemone` returned exit 0 and schema-valid JSONL/CSV. Q8 (`nimble:9b` Q8_0) was not executed in this task.

## 4. Consensus Semantics

The conservative consensus mechanism:
- **Input**: Pass A and Pass B independent LLM passes per document×aspect
- **Rule**: Aspect accepted only when Pass A and Pass B agree on:
  1. `status` (mentioned/not_mentioned)
  2. `emotion` (one of 7 classes)
  3. Mention spans (aspect_span and opinion_span offsets/quotes)
- **Output**: `consensus.jsonl` with agreed aspects; `conflicts.jsonl` with disagreeing units
- **Key property**: Consensus does not resolve conflicts automatically — conflict units go to adjudication queue
- **Agreement**: 1398/1419 (98.52%) conservative agreement; 21 conflicts documented
- **Not adjudicated**: Consensus is pre-adjudication; adjudicated gold would require a third independent pass

## 5. Risks and Limitations

| Risk | Severity | Evidence |
|------|----------|----------|
| Zero-shot RU-JEV quality below P2 on author-emotion neutral discrimination | Medium | Baseline: neutral accuracy 4/24=0.167 vs P2 18/24; FPR 20/24=0.833 vs P2 6/24 |
| CEDR emotion-only auxiliary not applicable as ABSA target | Low | CEDR lacks `disgust` class, no aspect-conditioned author emotion |
| Confidence threshold 0.60 not validated on RU-JEV-specific held-out set | Medium | Threshold from P2; RU-JEV neutral FPR gate recommended separately |
| No locked evaluation — quality baseline unconfirmed for production deployment | High | Protocol requires locked test for go/nogo decision; none executed |

## 6. Final Verdict

**PASS** — All task-71 conditions verified without new model runs or production code changes:

- ✅ System One confidence fallback verified + regression tests pass
- ✅ Metrics recalculated from evaluation predictions match baseline
- ✅ Emotion counts from train/pass-a/pass-b/rich pass-a are consistent
- ✅ 20/20 batches and 14/14 rich batches present and hash-verified
- ✅ Exact conservative agreement 1398/1419 with 21 conflicts (match)
- ✅ Consensus NOT named adjudicated gold
- ✅ Held-out not used for configuration
- ✅ Training and locked evaluation not run

## 7. Changes
No production code, config, or test files modified. Only the independent review document created at `research/ru-jev-independent-review.md`.

## 8. Blockers
No blockers — all conditions verifiable from existing artifacts. The only remaining open question is whether the zero-shot RU-JEV model quality is sufficient for production deployment, which requires a locked evaluation run (outside scope of task-71 read-only review).