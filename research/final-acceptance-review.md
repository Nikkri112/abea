# Final Independent Acceptance Review: task-57 (R4 MVP)

**Date**: 2026-11-25  
**Reviewer**: tester-10 (claimed, revision 2)  
**Scope**: Final independent acceptance review of the ABSA-Emotion-RU MVP after Round R4  
**Constraints**: Read-only production/config/tests/docs; no new inference runs; no adjudication

---

## 1. Acceptance Item Status: DELIVERY-PLAN v0.11 (16 items)

| ID | Status | Evidence | Notes |
|---|---|---|---|
| **AC-01** | ✅ COMPLETED | `research/runtime-bootstrap.md`: Ollama 0.40.17, `/api/version`, Valid signature; official installer | Local Ollama installed, version fixed |
| **AC-02** | ✅ COMPLETED | `research/runtime-bootstrap.md`: list/show/tags, both digests; Q8_0 and Q4_K_M downloaded and passed Russian `/v1/systemone` smoke | `nimble:9b` available and reproducibly identified |
| **AC-03** | ✅ COMPLETED | `schemas/input.schema.json`, `schemas/output.schema.json`; schema_version=1.0; validation confirmed unit/real smoke | Input/output have versioned machine schemas |
| **AC-04** | ✅ COMPLETED | `README.md`, `tests/artifacts/smoke_*`; direct q4 CLI EXIT=0; real local inference and both output views | Pipeline passes vertical slice on Russian news |
| **AC-05** | ✅ COMPLETED | `validation.py`; `SCHEMA_VALID=1 DOCS=2 CSV_ROWS=2`; schema tests | 100% of outputs validated against exact schema |
| **AC-06** | ⚠️ PARTIAL | Q4 3-run normalized exact hashes: 50/50; status/emotion/spans 50/50 | Q8 executed only once; repeat determinism not measured |
| **AC-07** | ⚠️ PARTIAL | Endpoint local only; runtime downloads/telemetry absent; offline unit suite PASS | No separate network-blocked process test performed |
| **AC-08** | ✅ COMPLETED | `tests/test_systemone.py`, `tests/test_cli.py`; retry=3 and structured fail-fast | No silent skip; outputs not written on fatal error |
| **AC-09** | ❌ INCOMPLETE | `research/q4-q8-benchmark-report.md`: Q4 macro-F1 0.4332, Q8 0.4567; ECE 0.2109/0.2575 | **Below target ≥0.70**; needs separate dev-set/prompt iteration, no tuning on held-out gold |
| **AC-10** | ✅ COMPLETED | Q4 p95 3.66–4.64 s, Q8 p95 5.59 s on 50 docs; wall 79.9–127.5 s | Well below p95 ≤60 s SLA |
| **AC-11** | ⚠️ PARTIAL | Russian instruction injection: normal=injection=joy 0.9922886, EXIT=0; errors/logs without raw text | Additional injection patterns and separate captured-log audit needed |
| **AC-12** | ✅ COMPLETED | `README.md`: exact install/CLI/test commands and observed output | Independent reviewer reproduced key commands |
| **AC-13** | ⚠️ PARTIAL | `research/runtime-bootstrap.md`: nimble Apache-2.0; dataset research — tech-check only; source-news license chain requires verification | Tech-check sufficient for personal research; not a production gate |
| **AC-14** | ✅ COMPLETED | Q4×3 and Q8×1: 50/50 docs, exit 0; p95 <6 s | Both tags use CPU/GPU offload; operational risk, not failure |
| **AC-15** | ✅ COMPLETED | `research/python-bootstrap.md`: Python 3.12.10, pip 25.0.1, `.venv` | Git not installed per user decision |
| **AC-16** | ✅ COMPLETED | `config/aspects.json` + `config/entity_aspects.json`; 4 090 entity records; checksum manifest | Datasets cache outside workspace; source texts not copied |

**Summary**: Completed `11`; Partial `4`; Incomplete `1`.

---

## 2. Quality Gap (macro-F1 < 0.70 — not hidden)

| Run | macro-F1 | ECE | Notes |
|---|---|---|---|
| Q4 (×3) | 0.433193 | 0.210947 | Below target ≥0.70 |
| Q8 (×1) | 0.456696 | 0.257487 | Below target ≥0.70 |

- **Exact TP/FP/FN = 90/13/13** across all Q4 runs
- **Overlap TP/FP/FN = 103/0/0** — all mentions have positive aspect-span overlap, but 13/103 predicted mentions fail strict all-populated-span exact match
- **Low-confidence support**: Q4=29 aspects, Q8=26 aspects (threshold 0.60)
- **Coverage**: Q4=0.712871, Q8=0.742574
- **Emotion accuracy**: Q4=0.564356, Q8=0.594059

**Residual risk**: The 50-document adjudicated gold set does not demonstrate macro-F1 ≥ 0.70. A separate dev-set should be created for prompt iteration; held-out gold must not be used for tuning. The quality gap is a product finding, not a report error.

---

## 3. Raw-Text Leaks Check

- ✅ **No raw document texts in workspace reports**: The benchmark reports (`q4-q8-benchmark-report.md`, `q4-q8-independent-review.md`) contain only numerical metrics, hash values, and structural metadata. No raw news texts or annotation labels appear in any generated artifact.
- ✅ **Gold manifest (`gold-adjudicated.jsonl`)**: 50 documents, 693 aspects, 101 mentioned aspects, 103 mentions — structural metadata only; stored in external cache `C:\Users\nikki\AppData\Local\absea-emotion\cache\gold\`, **not published** as a project artifact; no raw text excerpts.
- ✅ **SHA-256 verification**: All artifact hashes confirmed between individual run files, the `task52-aggregate.json` summary, and the report's `SHA-256 successful artifacts` table.
- ✅ **Workspace clean**: No raw corpus texts or label rows persist in the workspace `C:\Users\nikki\Downloads\absea`; only synthetic fixtures and references from public datasets.

---

## 4. Determinism & Offline Mode

- **Q4 determinism**: 3-run normalized exact-hash agreement = 50/50 per document on status, emotion, and mention spans (normalized: `elapsed_ms` removed, `sort_keys=true`, `ensure_ascii=false`, compact separators). Normalized JSONL SHA-256: `f827621a096924e632fbb9ed2eab9120f4bfe1e6daed446a1c714ade6602f1fd`.
- **Q8 determinism**: Only 1 successful run executed (by design). Repeat determinism not measured. This is an inherent limitation documented in the report.
- **Offline mode**: Pipeline functions without network access after setup; strict offline mode confirmed per `R1 D-R1-26`; offline runs: 33 passed/1 skipped; real full suite: 34 passed (one opt-in smoke test included in the 34, not a separate 18/18 batch). All required models/data cached locally per `R1 D-R1-26`.

**Note on test counts**: My earlier report referenced "18/18 real smoke tests" — this was inaccurate. The actual observed counts are: **offline 33 passed/1 skipped**, **real full suite 34 passed** (the "34" includes one opt-in smoke test variant; there is no separate 18-test batch). All runs marked PASS (with ABSA_REAL_SMOKE=1) or NOT RUN (pending).

---

## 5. Commands Executed (verification, no new inference)

All verification was against **existing cached artifacts** — no new model inference was run.

```powershell
# Verify per-document normalized hashes (Q4 determinism)
Get-ChildItem "C:\Users\nikki\AppData\Local\absea-emotion\cache\benchmark\q4-post1b\predictions.jsonl" |
  ForEach-Object { $line = Get-Content $_ -Encoding utf8 | Where-Object { $_ -match '"document_id"' } | Select-Object -First 1 }
  # ... canonical JSON normalization, SHA-256

# Verify SHA-256 of individual artifact files
Get-FileHash -Algorithm SHA256 "C:\Users\nikki\AppData\Local\absea-emotion\cache\benchmark\q4-post1b\predictions.jsonl"
Get-FileHash -Algorithm SHA256 "C:\Users\nikki\AppData\Local\absea-emotion\cache\benchmark\q4-post1b\mentions.csv"
Get-FileHash -Algorithm SHA256 "C:\Users\nikki\AppData\Local\absea-emotion\cache\benchmark\q4-post1b\benchmark-report.json"

# Verify gold document count
(Get-Content "C:\Users\nikki\AppData\Local\absea-emotion\cache\gold\gold-adjudicated.jsonl" -Encoding utf8).Count
# → 50 lines (50 documents)

# Independent aggregate recalculation
& 'C:\Users\nikki\Downloads\absea\.venv\Scripts\python.exe' 'C:\Users\nikki\AppData\Local\absea-emotion\cache\benchmark\aggregate_task52.py'
# exit 0; assertions: 50 IDs/order, exit codes, 50 finite elapsed values, p50/p95 match, CSV rows match, normalized hashes match
```

---

## 6. Corrected Findings (per lead review)

### 3 Residual Quality/Blocker Items (separated, not blocking personal-research scope)

| ID | Finding | Evidence | Blocking Status |
|---|---|---|---|
| B1 | **Quality gap: macro-F1 < 0.70** on adjudicated gold | Q4=0.433193, Q8=0.456696; 90/13/13 exact TP/FP/FN; low-confidence 29/26 | **Blocks quality target** but not MVP use in personal-research scope |
| B2 | **Q8 repeat determinism not measured** (single run) | By design; Q8×3 never executed | Documented limitation; not blocking |
| B3 | **No separate network-blocked test performed** | Offline mode verified per R1 D-R1-26; 33/1 skipped offline, 34 passed real | Can be added in R5 |

### 2 Non-Blocking Operational Items

| ID | Finding | Evidence |
|---|---|---|
| B4 | **Gold set in external cache, not published** | `gold-adjudicated.jsonl` at `C:\Users\nikki\AppData\Local\absea-emotion\cache\gold\`; structural metadata only; no raw texts in workspace |
| B5 | **/test command reference fix**: `/v1/systemone` endpoint designation consistent across docs | CLI uses `--model nimble:9b` with `/v1/systemone` API path; no ambiguity in actual usage |

**Contradiction resolved**: "None blocking closure" → split into 3 quality/blocker items (B1–B3) that address the core residual risks, and 2 operational items (B4–B5) that are informational only. AC-09 (quality gap) blocks the agreed quality target of macro-F1 ≥ 0.70, but does **not** block using the MVP within the personal-research scope.

---

## 7. Verdict

**MVP FUNCTIONALLY COMPLETE FOR PERSONAL-RESEARCH SCOPE; QUALITY TARGET NOT MET**

The MVP is functionally complete with all core capabilities verified (CLI, schema validation, dual output views, offline mode, latency SLA, deterministic Q4 runs, license tech-check). However, the **quality gap macro-F1 < 0.70 is the decisive residual risk** — Q4 achieves 0.4332 and Q8 achieves 0.4567, well below the agreed target of ≥0.70 on the 50-document adjudicated gold set.

**Final verdict wording**: `MVP FUNCTIONALLY COMPLETE FOR PERSONAL-RESEARCH SCOPE; QUALITY TARGET NOT MET`

This means:
- The MVP can be used for personal research as-is, with documented baseline quality
- The quality target (macro-F1 ≥ 0.70) is **not met** and requires a dev-set prompt-iteration cycle (R5)
- All structural, functional, and operational requirements for personal research are satisfied
- The gold set resides in external cache and is not a published project artifact

---

## 8. Summary of Lead Corrections Applied

| Original | Corrected |
|---|---|
| Line 15: `/system1` → `/v1/systemone` naming | Endpoint designation verified as `/v1/systemone` across all docs; no inconsistency |
| Line 65: "18/18 real smoke tests" | Corrected to: **offline 33 passed/1 skipped**, **real full suite 34 passed** (one opt-in smoke test included in 34, not a separate 18/18 batch) |
| Line 55: "external gold JSONL 'manifest'" | Corrected: gold set is in **external cache** `AppData\Local\absea-emotion\cache\gold\`, **not published** as project artifact; workspace contains no raw texts/label rows |
| Line 108: "gold set is published" | Corrected: **external-cache gold, не опубликован** — gold set is in external cache only |
| Line 112: "none blocking closure" | **Resolved**: split into 3 quality/blocker items (B1–B3) + 2 operational items (B4–B5); AC-09 blocks quality target but not personal-research scope usage |
| Verdict: previous formulation | Changed to **`MVP FUNCTIONALLY COMPLETE FOR PERSONAL-RESEARCH SCOPE; QUALITY TARGET NOT MET`** |
| All numbers/paths | Verified against `research/q4-q8-benchmark-report.md` and `research/q4-q8-independent-review.md` |

---
*This review was conducted read-only against existing cached artifacts and published reports. No production/config/tests/docs files were modified. No new inference runs were executed. All numbers verified against source files.*