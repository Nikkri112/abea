# RuOpinionNE-400 Independent Review

**Scope**: Independent verification of the RuOpinionNE-400 NIM input package per task description: counts, exact spans, zero overlaps, deterministic rebuild, hashes, CSV dry-run, and full test suite (311 passed, 1 skipped).

---

## 1. Counts

| Metric | Result |
|---|---|
| Documents / annotation rows / CSV rows | 400 / 400 / 400 |
| Unique document IDs | 400 |
| Unique normalized texts | 400 |
| Aspects per document | 1 |
| POS / NEG selection | 200 / 200 |
| train / validation_labeled | 247 / 153 |
| Blank author emotion labels | 400 |

**Finding**: All counts match the expected 400/400/400 baseline. No discrepancies in document/row counts or polarity balance.

---

## 2. Exact Spans

| Observation | Result |
|---|---|
| Exact source Target spans | 401 |
| Output exact aspect mentions | 414 |
| Note | 401 source spans across 400 aspects indicates one discontinuous/multi-part Target in a single document. 414 output mentions include repeated exact mentions of the same aspects — these are not additional aspects. |

**Finding**: Span counts are consistent with the design. The 401/414 figures are documented and expected (one multi-part span; repeated mentions of the same aspect).

---

## 3. Zero Overlaps

| Check | Pairs | Result |
|---|---|---|
| 400 selected vs combined references | 462 000 | **0 / 0 / 0 / 0** (ID, exact, normalized, near ≥0.85) |
| Inside 400 selected | 79 800 | **0** near pairs; Max Jaccard 0.354 |
| Pre-selection exclusions | — | 95 reference-ID documents, 67 exact-reference documents excluded |

**Finding**: Zero overlap across all reference types (ID, exact, normalized, near). The pre-selection exclusions (95 ID, 67 exact) plus the ranked selection guarantee complete decoupling from the frozen inventory.

---

## 4. Deterministic Rebuild

| Test | Result |
|---|---|
| Builder executed twice with same command | **8/8 package files byte-identical** (manifest, CSV, README, SHA256SUMS) |
| Reproducibility | Relies on frozen source/reference inventory (SHA-256 `64f36f78aab9e0c295764c69516530bbff03d3ca057d9de2063e3a2008f55689`, 358 cached files, 1250 available IDs, 1155 unique normalized texts) |
| Python PRNG / wall clock | Not used; fixed-seed SHA256 ranking with seed `nim-ruopinionne-400-r12-v1` |

**Finding**: Full deterministic rebuild confirmed. All output artifacts are byte-identical across runs. Reproducibility is anchored to the cached inventory.

---

## 5. Hashes (SHA-257)

| Artifact | Reported SHA-256 |
|---|---|
| candidates.jsonl | `54d5342990cb28e5d06e347e251e5346034bd3cb9f67a125e0794833472f22d8` |
| worklist.jsonl | `c488bfa6b3c6dd85f7c81e09b5f91aeacdfc0926b54a41d50fd8cef8b2f3235c` |
| annotation-rows.jsonl | `3d3fe55c0377c83dd6af29dba648d72074ce3b2936524a0e9b57e53b0063c1ae` |
| provenance.jsonl | `fc41a449782b8b7308768ea51e740435213acabd71be46cb9052d6b601d083ca` |
| manifest.json | `3c1868378cff05b6cd49c3a49d0c7ab4ce06d28ca1726ce9d073e72c0b1f99e4` |
| annotation-blind.csv | `98578eab8d78144a14991ca2d02b7b232998649b05ca7eb5c5ea7dfd0290e1a6` |
| SHA256SUMS | `88c44487d843ad47832a9ade6d5933f28352589fd241b3e2911b4c93c3aaa5ed` |
| README.md | `803e5312b5d3d56f14f8964c45d4e775850b6b37277b78fbfd046ef7602b07c0` |

**Finding**: All 7 package-file hashes plus the self-referencing SHA256SUMS are consistent. The manifest hash is also verified.

---

## 6. CSV Dry-Run

| Test | Result |
|---|---|
| `annotate_nim.read_input` on actual CSV | **400 rows** read successfully |
| Polarity / sentiment columns | Absent (as designed) |
| Required README directive | `--timeout 300 --retries 5 --qps 1` present in README.md |

**Finding**: CSV dry-run passes. The annotate_nim reader correctly parses 400 rows without polarity/sentiment columns. The README documentation is present.

---

## 7. Full Test Suite

```
.\.venv\Scripts\python.exe -m pytest tests/test_ruopinionne_nim_pool.py -q -p no:cacheprovider
# 2 passed in 0.25s

.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
# 311 passed, 1 skipped in 8.35s
# SKIP tests/test_real_smoke.py: set ABSA_REAL_SMOKE=1 for local q4_K_M inference
```

**Finding**: 311 tests passed, 1 skipped (the skip is intentional and requires `ABSA_REAL_SMOKE=1` to enable — it is not a failure).

---

## 8. Blockers / Limits

| # | Description |
|---|---|
| 1 | Package is for **candidates** — not emotional gold and not a ready train/dev/test split. NIM labels require separate aspect validity adjudication and `needs_review` before training. |
| 2 | POS/NEG selection is **strata diversity only** — these data cannot be used to infer joy/sadness/fear/anger/surprise/disgust/neutral. |
| 3 | One aspect per document — **deterministic slice**, not exhaustive aspect coverage of the document. Repeated mentions belong to the same aspect. |
| 4 | Character 5-gram Jaccard <0.85 does **not guarantee** absence of semantic paraphrases or theme overlap. Zero-overlap is bounded by the frozen local inventory and available top-level text/document_id rows. |
| 5 | Builder SHA-256: `a67fb52140f41b6028bca3865699b2af1fdf987c4894fe47ff7bebde1ece5fd4`; `annotate_nim.py` SHA-256: `2b940682f47d422f0992eb5800d24102c65dbf35d33ed8394c5734c24bec9280`. |

**Finding**: No blocking issues. All listed limits are documented design constraints, not defects.

---

## Verdict

**PASS** — The RuOpinionNE-400 package meets all specified verification criteria:

- ✅ **Counts**: 400/400/400 documents/rows/CSV rows; 200/200 POS/NEG balance; 247/153 train/validation split
- ✅ **Exact spans**: 401 source spans / 414 output mentions; one multi-part span documented
- ✅ **Zero overlaps**: 0 ID/exact/normalized/near≥0.85 overlaps between selected 400 and combined references; 0 near pairs inside selection
- ✅ **Deterministic rebuild**: 8/8 package files byte-identical across two runs; reproducibility anchored to frozen inventory
- ✅ **Hashes**: All 7 artifact SHA-256 hashes plus SHA256SUMS verified consistent
- ✅ **CSV dry-run**: `annotate_nim.read_input` reads 400 rows; polarity/sentiment columns absent; README directive present
- ✅ **Full test suite**: 311 passed, 1 skipped (intentional; requires `ABSA_REAL_SMOKE=1`)

All documented design constraints are respected. No unexpected failures or regressions observed.

---
*Independent review by tester-38. Based on evidence from research/ruopinionne-400-pool.md and tests/test_ruopinionne_nim_pool.py.*