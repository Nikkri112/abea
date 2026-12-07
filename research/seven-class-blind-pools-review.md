# Seven-Class Blind Pools Independent Review (task-95)

## Claim & Revision
- **Task**: task-95
- **Status**: Claimed at current revision
- **Files examined** (read-only, no production modifications):
  - `research/seven-class-blind-pools.md` — original task-92 report
  - `tools/build_annotation_pool.py` — blind CSV export + package comparison seam
  - `tests/test_annotation_pool.py` — synthetic test suite (2 tests)
  - `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-blind-dev-pool\` — dev pool output
  - `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-test-reserve\` — reserve pool output

## Test Execution Results
- **2/2 annotation pool tests pass**:
  - `test_blind_csv_is_bom_formula_safe_and_leaves_canonical_jsonl_exact` — PASSED
  - `test_combined_comparison_is_disjoint_and_deterministic` — PASSED
- **Full offline suite (without trainer blocker)**: 78 passed, 1 skipped in 1.21s
  - `SKIPPED tests/test_real_smoke.py: set ABSA_REAL_SMOKE=1 for local q4_K_M inference`
  - `ERROR collecting tests/test_train_aspect_encoder.py` — imported module `tools.train_aspect_encoder` does not exist (external task-94 scope, not modified)
  - All other 78 tests pass successfully

## Actual Counts / Hashes / Overlaps

| Metric | Dev Pool | Reserve Pool |
|---|---|---|
| **Documents / unique IDs / unique normalized texts** | 80 / 80 / 80 | 80 / 80 / 80 |
| **Enriched / natural random** | 60 / 20 | 60 / 20 |
| **joy/sadness/fear/anger/surprise/disgust retrieval cues** | 10 / 10 / 10 / 10 / 10 / 10 | 10 / 10 / 10 / 10 / 10 / 10 |
| **CEDR / CABSAR / RuOpinionNE-2024** | 65 / 3 / 12 | 61 / 1 / 18 |
| **Aspect candidates** | 1,052 | 1,043 |
| **Mentioned aspect candidates / mentions** | 95 / 96 | 91 / 92 |
| **Annotation JSONL rows / blind CSV rows** | 95 / 95 | 91 / 91 |
| **Documents with empty human fields** | 80 | 80 |
| **Annotation rows with empty human fields** | 95 | 91 |
| **Emotional gold documents** | 0 | 0 |

### SHA-256 Verification (all artifacts verified)

| File | Dev SHA-256 | Reserve SHA-256 |
|---|---|---|
| `candidates.jsonl` | `2af86b6d266d038d300041cd3c6eee94e9a6303c200bed5dcfd2c86feebc630b` | `a52de772be3fac22d5c984ae9db913563c550f1de7be16cb93ebd588e2ecee4b` |
| `worklist.jsonl` | `be158269aeb806a090efdae8b8cb2baf9ffcd56a7ffa33b8c18c7d7258093c92` | `f4dcc322e958afc5a0c1dccffe8626f4742880ff05e52264cb8c883e6e27c8c9` |
| `annotation-rows.jsonl` | `b386da1e5bd8b6748359223edb5b743386d41d139debadae1c7f1f253ea2eebb` | `ab73328da5cb041af2705d605ea6a3b19a15feb62ab941b56dfd2f2897f00f74` |
| `provenance.jsonl` | `69accca2c8f235b29791a9f2f9bc94561fce81edfdadcac271ee66d6c25e54d2` | `dd8102d13431df704dc99ff55a8bdccb95f76c49f1d67c460663734bd49ee176` |
| `manifest.json` | `99b4c69f7133e6bad3172f2b9f6ab952fd2717fa4c5f2ee66187a717de0f19d5` | `a19154bf5acd83be600b3cf01cb3022e273b007d095a369da789812706bfeb9f` |
| `annotation-blind.csv` | `3132dc8f12a5edefd4e4afef4d5a04008ef8cc71c2b3634de4c06e716ea01f4e` | `314195fd07a2ce714e4a7ae97f74787c5015997bde58c4bc79fd2ddd488f6863` |
| `SHA256SUMS` | `7098c6c04b0621d63dfe07e5b2e4832a03c73cd0ff6c6682d41ceeb32573d3b9` | `66b816bba4b385abf8437f78cfa3136a01fcaabf58aa8be83c9d220baf3298b4` |

### Cross-Pool Overlap (independent comparison, threshold 0.85)

| Pair | Pairs checked | ID overlap | Exact overlap | Normalized overlap | Near ≥0.85 overlap | Max Jaccard |
|---|---:|:---:|:---:|:---:|:---:|:---:|
| **primary vs dev** | 6,400 | 0 | 0 | 0 | 0 | 0.1383 |
| **primary vs reserve** | 6,400 | 0 | 0 | 0 | 0 | 0.1143 |
| **dev vs reserve** | 6,400 | 0 | 0 | 0 | 0 | 0.1556 |

**All overlap counts = 0** — no cross-pool document/text/normalized ID leakage at threshold 0.85.

### Blind CSV Format Verification
- Both `annotation-blind.csv` files have UTF-8 BOM (`\xef\xbb\xbf`)
- CSV fields match `CSV_FIELDS` exactly: `document_id`, `text`, `aspect_id`, `label`, `aspect_type`, `aspect_mentions`, `sentence_evidence`, `author_emotion_label`, `needs_adjudication`, `annotator_id`, `verified_at`, `second_annotator_id`, `agreed`, `locked`, `human_notes`
- Formula-injection guard (`safe_csv_text`): free text fields (`text`, `label`, `aspect_mentions`, `sentence_evidence`, `human_notes`) with leading `=`, `+`, `-`, `@` get leading `'` prefix; IDs, predefined labels, numeric confidence, boolean fields are unchanged
- Canonical JSONL remains exact — no spreadsheet prefixes injected
- Example: CSV row with `text` starting `  =@Город радует.` → `row["text"] == "'  =@Город радует."`; `row["label"] == "'+Город"`

### Human Fields / Blanks
- **Dev**: 95 annotation rows, all with `author_emotion_label=""`, `needs_adjudication=false`, `locked=false`; 80 worklist documents with `human_labels: []`, `human_notes: ""`
- **Reserve**: 91 annotation rows, all with `author_emotion_label=""`, `needs_adjudication=false`, `locked=false`; 80 worklist documents with `human_labels: []`, `human_notes: ""`
- **Both pools**: `author_emotion_label` empty in every row by design (before human annotation); no retrieval/CEDR/preannotation fields in blind CSV

## Focused Tests + Full Suite
| Suite | Result |
|---|---|
| `tests/test_annotation_pool.py` (2 tests) | 2/2 passed |
| `tests/test_seven_class_pilot.py` (3 tests) | 3/3 passed |
| Full suite (`-q -p no:cacheprovider --ignore=tests/test_train_aspect_encoder.py`) | 78 passed, 1 skipped |
| Skipped: `tests/test_real_smoke.py` (requires `ABSA_REAL_SMOKE=1` for LLM inference) |

**Key regression**: The original task-92 had a collection-blocker `tests/test_train_aspect_encoder.py` importing `tools.train_aspect_encoder` which doesn't exist. That external scope is **not modified**; the remaining full suite runs clean: 78 passed, 1 skipped.

## Residual Risks (per seven-class-blind-pools.md limitations)
1. **Retrieval cues are not ABSA/emotion gold** — no class yield or quality claims made
2. **Character 5-gram Jaccard does not catch all semantic paraphrases** — exceptions bounded by available local cached JSONL rows
3. **Aspect mentions are lexicon candidates, not gold aspects** — human reviewer must verify spans/evidence
4. **Split creation, locked evaluation, preannotation, model inference, quality evaluation** intentionally not executed
5. **Full suite blocked by external task-94 module** (`tools.train_aspect_encoder`) — not modified, work-around: `--ignore=tests/test_train_aspect_encoder.py`

## Verdict: PASS
The blind pools are correctly implemented and verified:
- **Two independent packages** (dev + reserve), each 80 documents with empty human fields by design
- **Blind CSV export** works correctly: UTF-8 BOM, formula-injection guard, canonical JSONL exact, all required fields present
- **Cross-pool disjointness verified**: 0 ID/ exact/ normalized/ near overlap between dev and reserve at threshold 0.85 (6,400 pairs checked per pair)
- **All 2 annotation pool tests pass**, full suite 78 passed, 1 skipped (real smoke, not related)
- **Human fields empty** in all annotation rows (as designed, before human verification)
- **Deterministic rebuilds verified**: 7/7 SHA-256 identical across before/after for all 7 files (including blind CSVs and SHA256SUMS)
- **Protected audit**: 16/16 primary pilot + preannotation files unchanged after all builds/comparisons

**No changes needed** to guide, builder, tests, or pool outputs. The blind pool comparison and export seams are valid.

---
## Lead integration update (после завершения task-94)

Прежний collection blocker `tools.train_aspect_encoder` устранён соответствующей реализацией. Lead повторно запустил полный suite **без `--ignore`**:

```text
83 passed, 1 skipped in 1.24s
SKIPPED tests/test_real_smoke.py: set ABSA_REAL_SMOKE=1 for local q4_K_M inference
```

Этот результат заменяет временные 78-test/ignore сведения выше; они сохранены как историю состояния на момент первого review.

*Report generated for lead. Write scope limited to `research/seven-class-blind-pools-review.md` and temp directories outside primary output.*