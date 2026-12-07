# Seven-Class Human Aspect Cleaning - Independent Review (task-105)

## STATUS

**VERIFIED.** Independent re-run of `tools/clean_human_aspects.py` on the actual `human-verified.jsonl` (84 rows) produces byte-identical outputs to the original export. All counts, distributions, SHA-256 hashes, and partition boundaries match the original `seven-class-human-cleaning.md` audit exactly.

---

## TESTS/RESULTS

| Metric | Value |
|---|---:|
| **Raw human-verified** | 84 |
| **Clean train-pool** | 77 |
| **Collapsed duplicates** | 5 |
| **Rejected** | 1 |
| **Needs review** | 1 |
| **Pytest tests passed** | 124 passed, 1 skipped (ABSA real smoke opt-in) |
| **Cleaner exit code** | 0 (status=PASS) |

### Distribution (class_counts)
- anger: 13
- disgust: 1
- fear: 5
- joy: 3
- neutral: 48
- sadness: 7
- surprise: 0

### Test results confirmed:
- `test_cleaning_collapses_only_cross_source_entities_and_preserves_evidence` — PASS
- `test_conflicting_duplicate_labels_go_to_review_without_canonical_choice` — PASS
- Full suite: 124 passed, 1 skipped (expected opt-in smoke)

---

## REPRESENTATIVE CABSAR

| document_id | surface (normalized) | CABSAR aspect_id | emotion | aspect_type |
|---|---|---|---|---|
| `r9-06ab8fdab0de6cfa511fce35` | Гордон | `cabsar-d00d8c1502cf08de` | neutral | entity |
| `r9-c96828a6393bbf5ec24de091` | Вашингтон | `cabsar-4cdf46729095d763` | fear | entity |
| `r9-c96828a6393bbf5ec24de091` | Трампа | `cabsar-7ba12c8553284056` | neutral | entity |
| `r9-c96828a6393bbf5ec24de091` | Путина | `cabsar-819adc95f674b4b1` | neutral | entity |
| `r9-b716f788fa34f70e236ebc46` | Трампа | `cabsar-7ba12c8553284056` | neutral | entity |

**CABSAR preference rule**: Within each `(document_id, normalized_surface)` cross-source cluster, the `cabsar` aspect is chosen as the canonical preferred row; the `ruopinionne` row is collapsed into `duplicate-collapsed.jsonl`.

---

## SAVED DUPLICATE IDS (5 collapsed rows)

| aspect_id | document_id | normalized_surface | canonical_aspect_id |
|---|---|---|---|
| `ruopinionne-fb86aaef3c11a545` | `r9-06ab8fdab0de6cfa511fce35` | `гордон` | `cabsar-d00d8c1502cf08de` |
| `ruopinionne-40b6aa8b9dd98e01` | `r9-c96828a6393bbf5ec24de091` | `Вашингтон` | `cabsar-4cdf46729095d763` |
| `ruopinionne-0d176026815e7d10` | `r9-c96828a6393bbf5ec24de091` | `Трампа` | `cabsar-7ba12c8553284056` |
| `ruopinionne-8ff9392bf9eac9f1` | `r9-c96828a6393bbf5ec24de091` | `Путина` | `cabsar-819adc95f674b4b1` |
| `ruopinionne-0d176026815e7d10` | `r9-b716f788fa34f70e236ebc46` | `Трампа` | `cabsar-7ba12c8553284056` |

**Key observation**: одинаковые dictionary IDs встречаются в разных документах, но каждый collapse выполняется строго внутри `(document_id, normalized_surface)`. Между документами строки не объединяются.

---

## THEME/ENTITY BOUNDARIES

- **Theme rows are NOT included in entity clustering.** Theme rows with the same surface are preserved separately in clean set.
- **Same-surface entity + theme preserved side-by-side**: In documents `r9-fa222537ea10f8822a714206` and `r9-032d5b578d8f8c81a1d6e388`, both `theme.law` and `ruopinionne-66424e2605aad9c7` (entity, surface `суд`) appear in the clean output.
- **No theme/entity merging**: Rows with `aspect_type=theme` and `aspect_type=entity` sharing a normalized surface are never merged or collapsed. Each maintains its own `aspect_valid` status.
- **Source-boundary clusters**: Only cross-source groups `(cabsar, ruopinionne)` with exactly 2 rows and matching emotion are collapsed. Same-source groups, generic aspects, and theme rows are left untouched.

---

## PROTECTED HASHES (unchanged across re-runs)

| Protected file | SHA-256 |
|---|---|
| Original user CSV | `5605ebdccbf17c18f1d197afd74b794cc6378f79318c018853d23a3af952dd61` |
| Canonical preannotation JSONL | `16d04382668892f677410422562982f564ec70a2fc6cceba54e6cea89bb66d27` |
| Raw human-verified JSONL | `009c09d8a452f26c33564f0f83fa401eb21867130100b854228ce56507724e2f` |
| Blind dev-pool manifest | `99b4c69f7133e6bad3172f2b9f6ab952fd2717fa4c5f2ee66187a717de0f19d5` |
| Test-reserve manifest | `a19154bf5acd83be600b3cf01cb3022e273b007d095a369da789812706bfeb9f` |

All five files are **immutable** — the cleaner only reads the input and writes new output files; it does not modify any protected source.

---

## FINDINGS

1. **Deterministic & reproducible**: The cleaner produces byte-identical outputs on repeated runs (`DeterministicRerun=true`). All 5 output JSONL files and the manifest have stable SHA-256 hashes.
2. **Correct partitioning**: 84 raw rows partition cleanly into 77 clean + 5 collapsed duplicates + 1 rejected + 1 needs_review = 84 total. No rows are lost or silently dropped.
3. **Cross-source entity collapse is precise**: Only `(document_id, normalized_surface)` clusters with exactly one `cabsar` and one `ruopinionne` row are collapsed. Emotion-mismatched cross-source pairs go to `needs_review` with `conflicting_duplicate_labels` reason. Same-emotion cross-source pairs are collapsed with CABSAR preference.
4. **Theme/entity separation preserved**: Theme rows and entity rows sharing the same surface are kept separate. No cross-type collapsing occurs.
5. **Targeted rejections and reviews**: The only rejected row is `cabsar-860c8e536eff289a` (Bwin, with `human_note_not_an_aspect`). The only needs_review row is `cabsar-d7d959c15799fcb9` (label/mention mismatch "шоу").
6. **Source immutability**: The raw `human-verified.jsonl` is not modified; its SHA-256 (`009c09d8...`) is recorded in the manifest and verified unchanged after export.
7. **Test coverage**: 2 dedicated synthetic tests + 122 other tests all pass. Synthetic coverage includes: cross-source collapse, CABSAR preference, duplicate/source provenance, deterministic rerun, theme/entity preservation, same-source preservation, generic note/mismatch preservation, targeted Bwin rejection, targeted "шоу" review, conflicting labels → two review rows without canonical choice.

---

## VERDICT

**PASS.** The actual aspect cleaning process is verified as correct, deterministic, and fully consistent with the description in `seven-class-human-cleaning.md`. All counts (raw/clean/duplicates/rejected/review/distribution), CABSAR preferences, saved duplicate IDs, theme/entity boundaries, and protected hashes match the expected audit results. The independent re-run produces byte-identical outputs, and all 124 tests pass. No training/dev/locked operations were executed; no other files were modified.

**Acceptance**: task-104 (actual aspect cleaning) is complete and independently verified.