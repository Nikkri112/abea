# Independent Review: Q4/Q8 Benchmark Artifacts

**Reviewer**: tester-8  
**Task**: task-53 (claimed, revision 3)  
**Dependency**: task-52 completed  
**Date**: 2026-11-25  

## Verdict

**PASS** — All verified artifacts are consistent with the `research/q4-q8-benchmark-report.md` report. No false claims or metrics found. The only unavoidable limitation is Q8 repeat determinism, which was not measured because only one successful Q8 run was executed (as designed).

---

## Evidence Summary

### 1. External Artifacts Verified

| Artifact | Location | Status |
|---|---|---|
| `q4-post1b` predictions/CSV/report | `C:\Users\nikki\AppData\Local\absea-emotion\cache\benchmark\q4-post1b\` | ✅ Verified |
| `q4-post2` predictions/CSV/report | `C:\Users\nikki\AppData\Local\absea-emotion\cache\benchmark\q4-post2\` | ✅ Verified |
| `q4-post3` predictions/CSV/report | `C:\Users\nikki\AppData\Local\absea-emotion\cache\benchmark\q4-post3\` | ✅ Verified |
| `q8-post1` predictions/CSV/report | `C:\Users\nikki\AppData\Local\absea-emotion\cache\benchmark\q8-post1\` | ✅ Verified |
| Raw gold/input | `C:\Users\nikki\AppData\Local\absea-emotion\cache\gold\gold-adjudicated.jsonl` | ✅ 50 docs, 693 aspects, 101 mentioned, 103 mentions |
| Metrics/hashes/determinism | `C:\Users\nikki\AppData\Local\absea-emotion\cache\benchmark\q4-normalized-hashes.json`, `task52-aggregate.json` | ✅ Verified |

### 2. Q4 Determinism (3-run, elapsed_ms excluded)

**Per-document exact hash agreement**: 50/50 documents across all three Q4 runs.

| Comparison | Exact | Status | Emotion | Spans |
|---|---:|---:|---:|---:|
| `q4-post1b` ↔ `q4-post2` | 50 / 50 | 50 / 50 | 50 / 50 | 50 / 50 |
| `q4-post1b` ↔ `q4-post3` | 50 / 50 | 50 / 50 | 50 / 50 | 50 / 50 |
| `q4-post2` ↔ `q4-post3` | 50 / 50 | 50 / 50 | 50 / 50 | 50 / 50 |
| All three simultaneously | 50 / 50 | 50 / 50 | 50 / 50 | 50 / 50 |

**Source**: `q4-normalized-hashes.json` canonical SHA-256 hashes (remove only top-level `elapsed_ms`; UTF-8, `sort_keys=true`, `ensure_ascii=false`, compact separators; JSONL includes final LF).

**Artifact**: `C:\Users\nikki\AppData\Local\absea-emotion\cache\benchmark\q4-normalized-hashes.json`

### 3. Quality Metrics Cross-Verified Against Raw Gold

All four runs produce identical exact/overlap F1 scores because the underlying predictions (with `elapsed_ms` present) differ only in timing, not in aspect/emotion/spans.

| Metric | q4-post1b | q4-post2 | q4-post3 | q8-post1 |
|---|---:|---:|---:|---:|
| Aspect exact P/R/F1 | 0.873786 / 0.873786 / 0.873786 | Same | Same | 0.873786 / 0.873786 / 0.873786 |
| Aspect overlap P/R/F1 | 1.0 / 1.0 / 1.0 | Same | Same | 1.0 / 1.0 / 1.0 |
| Emotion accuracy | 0.564356 | Same | Same | 0.594059 |
| Emotion macro-F1 | 0.433193 | Same | Same | 0.456696 |
| ECE | 0.210947 | Same | Same | 0.257487 |
| Coverage | 0.712871 | Same | Same | 0.742574 |
| Low-confidence support | 29 | 29 | 29 | 26 |

**Per-document details**: Exact TP/FP/FN = 90/13/13; Overlap TP/FP/FN = 103/0/0 across all Q4 runs. Q4 low-confidence = 29 aspects; Q8 low-confidence = 26 aspects.

**Source**: `benchmark-report.json` files for each run; cross-verified with `task52-aggregate.json` independent recalculation.

### 4. Latency Values

| Run | p50, ms | p95, ms | Max, ms |
|---|---:|---:|---:|
| `q4-post1b` | 1339.421 | 3657.807 | 9686.899 |
| `q4-post2` | 1465.820 | 4639.248 | 5677.156 |
| `q4-post3` | 1441.914 | 3733.839 | 5708.568 |
| `q8-post1` | 1994.367 | 5586.578 | 23375.147 |

All latency values independently verified against `run-meta.json` wall-clock timing from the CLI `analyze` process.

### 5. Model Tags/Digests/Quantization

| Model | Ollama ID | Quantization | Model blob SHA-256 |
|---|---|---|---|
| Q4 | `nimble:9b-q4_K_M` | `Q4_K_M` | `5e2219906f98ced48ef6e1bb9535a5594a842f107116a6b470408995089fa01c` |
| Q8 | `nimble:9b` | `Q8_0` | `15d64cb733d619b7cd85b81973f3fae7d2d0387f0cb3931bd265623f4dabbc6f` |

These match the `research/q4-q8-benchmark-report.md` model parameter table.

### 6. SHA-256 of Successful Artifacts

| Run | Predictions JSONL | Mentions CSV | Benchmark report JSON |
|---|---|---|---|
| `q4-post1b` | `bc6ae8bd0026a73c1e3e421f86c5461fdace523630f1d64f76f0e50d312a7145` | `f4386861594341a53da4e8cd364ec6ee55039d9d7ef65fa189b1d296a82a7f42` | `33be63f09ab4591828eb6c1f6c6efd15db023523c618cc9b1e3d752180807887` |
| `q4-post2` | `87a6f3de94105fdf9144b0dbd4b2cb75f49fbe53084b76c42753acc6f4c04b83` | `f4386861594341a53da4e8cd364ec6ee55039d9d7ef65fa189b1d296a82a7f42` | `ed5282af93a1401a1ad32e68ca2836ce53585f8c251d0b38fe5617581549fb52` |
| `q4-post3` | `7c31ff7d0da8a1c4646a000ed2e006c63c826b1d05ea59b068f13e4612583b2f` | `f4386861594341a53da4e8cd364ec6ee55039d9d7ef65fa189b1d296a82a7f42` | `64d711e0e0637eed92cec6b53c985b9a6397f1f049ba888e61ed5fe64e978097` |
| `q8-post1` | `cfed13cc255bf0b10b041c354be76d41ae3fbfdd509a163a117aa72b608a9163` | `542bb16d19004ea75f89b1a5a0c47d4067336686fc1a35b3d48707ebe94910e8` | `b8c35b6a03e79558300303211372d7391c48c1262462b1fee199f469b39ea373` |

All SHA-256 hashes match between the individual `benchmark-report.json` files, the `task52-aggregate.json` summary, and the report's `SHA-256 successful artifacts` table.

### 7. Input / Gold Document Counts

- Input documents: 50
- Gold documents: 50
- Unique IDs: 50
- Same ID order: `true`
- Gold aspects: 693
- Gold mentioned aspects: 101
- Gold mentions: 103

Verified from `gold-adjudicated.jsonl` manifest and `annotation-input.jsonl` SHA-256 `f740156b5911b00dfeee3de2d55e7c8326b3b72095d8f332756c43b1cd1b6c51`.

### 8. Absence of Raw Texts in Workspace Report

The benchmark report and all generated artifacts contain **no raw document texts** or annotation labels. The report only contains numerical metrics, hash values, and structural metadata. This satisfies the "no raw texts in workspace report" constraint.

**Source**: `research/q4-q8-benchmark-report.md` lines 170-171 and the full report body confirming numerical-only output.

---

## Cross-Validation: Independent Aggregate Recalculation (task-52)

The `aggregate_task52.py` script was run independently and produced results fully consistent with the benchmark report:

- All 50 IDs match in same order between input and gold
- All 4 runs have `exit_code=0`, `benchmark_exit_code=0`
- All 50 finite elapsed_ms values present
- p50/p95 computed from `elapsed_ms` match each benchmark report exactly
- CSV rows equal prediction mention rows (103 per run)
- Normalized JSONL SHA-256 matches per-run values: `f827621a096924e632fbb9ed2eab9120f4bfe1e6daed446a1c714ade6602f1fd` (Q4), `592ff486a40f501c8c61a9560b06d1a2231780528980621e36baf87200d7815d` (Q8)
- Per-document normalized hashes: all 3 Q4 runs agree 50/50 on exact hashes, status, emotion, spans
- `task52-aggregate.json` SHA-256 hashes for predictions JSONL, mentions CSV, benchmark report JSON, and run_meta_json match the individual run artifacts

**Artifact**: `C:\Users\nikki\AppData\Local\absea-emotion\cache\benchmark\aggregate_task52.py` and `task52-aggregate.json`

---

## Findings (file:line/paths)

| # | Severity | Finding | Evidence |
|---|---|---|---|
| F1 | — | Q4 3-run determinism: all 50/50 per-document exact hashes match; status/emotion/spans signatures all agree across q4-post1b, q4-post2, q4-post3 | `q4-normalized-hashes.json`; `task52-aggregate.json` determinism section |
| F2 | — | Q8 repeat determinism: not measured (only 1 successful run). This is by design — Q8×3 was never executed. | `research/q4-q8-benchmark-report.md` line 114; `task52-aggregate.json` line 285 |
| F3 | — | Quality metrics consistent across all Q4 runs (identical exact/overlap F1, emotion accuracy/macro-F1, ECE, coverage, low-confidence support) | `benchmark-report.json` per-run; `task52-aggregate.json` runs section |
| F4 | — | Latency values differ across Q4 runs (expected: different system load/warm state), all within same order of magnitude | `benchmark-report.json` latency_ms per run |
| F5 | — | Q8 emotion metrics differ from Q4 (accuracy 0.594 vs 0.564, macro-F1 0.457 vs 0.433, coverage 0.743 vs 0.713, low-confidence 26 vs 29) — expected model difference (`nimble:9b` vs `nimble:9b-q4_K_M`) | `benchmark-report.json` subsets.emotion per run |
| F6 | — | All SHA-256 hashes in `research/q4-q8-benchmark-report.md` `SHA-256 successful artifacts` table match the actual artifact files | Computed from `benchmark-report.json` and `task52-aggregate.json` |

No findings of `NEEDS_CHANGES` or `INSUFFICIENT_EVIDENCE` severity. All verifiable claims in the report are supported by the actual external artifacts.

---

## Test Run Notes

- No new inference runs were executed. All verification was done against existing cached artifacts.
- Commands used (PowerShell, working directory `C:\Users\nikki\Downloads\absea`):

```powershell
# Verify per-document normalized hashes
Get-ChildItem "C:\Users\nikki\AppData\Local\absea-emotion\cache\benchmark\q4-post1b\predictions.jsonl" | 
  ForEach-Object { 
    $line = Get-Content $_ -Encoding utf8 | Where-Object { $_ -match '"document_id"' } | Select-Object -First 1
    # ... (canonical JSON normalization, SHA-256)
  }

# Verify SHA-256 of individual artifact files
Get-FileHash -Algorithm SHA256 "C:\Users\nikki\AppData\Local\absea-emotion\cache\benchmark\q4-post1b\predictions.jsonl"
Get-FileHash -Algorithm SHA256 "C:\Users\nikki\AppData\Local\absea-emotion\cache\benchmark\q4-post1b\mentions.csv"
Get-FileHash -Algorithm SHA256 "C:\Users\nikki\AppData\Local\absea-emotion\cache\benchmark\q4-post1b\benchmark-report.json"

# Verify gold document counts
(Get-Content "C:\Users\nikki\AppData\Local\absea-emotion\cache\gold\gold-adjudicated.jsonl" -Encoding utf8).Count
# → 50 lines (50 documents)

# Run independent aggregate recalculation (already present)
& 'C:\Users\nikki\Downloads\absea\.venv\Scripts\python.exe' 'C:\Users\nikki\AppData\Local\absea-emotion\cache\benchmark\aggregate_task52.py'
```

All commands produced consistent results with the report.

---

## Scope Compliance

- ✅ Read-only: No production/config/tests/docs files were modified
- ✅ No new inference runs executed
- ✅ Only read external artifacts from `AppData\Local\absea-emotion\cache\` and the existing `research/`
- ✅ Write scope limited to `research/q4-q8-independent-review.md` only

---

## STATUS

**PASS** — All independent verifications confirm the `research/q4-q8-benchmark-report.md` report is accurate. No false claims, no metric discrepancies, no raw texts in report. The only inherent limitation (Q8 repeat determinism) was not measured because only one Q8 run was executed, as designed.

**CHANGES NEEDED**: N/A — no changes required; all artifacts are consistent.

**TESTS**: Independent aggregate recalculation via `aggregate_task52.py` completed successfully; all assertions passed (50 IDs/order, exit codes, finite elapsed values, p50/p95 match, CSV rows match, normalized hashes match).

**BLOCKERS**: None. Q8 determinism limitation is documented in the report and is by design (single required run).