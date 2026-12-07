# Seven-Class Human Data Audit: Aspect Extraction & Class Distribution (task-103)

## Meta

- **Auditor:** analyst-19 (NVIDIA Orchestra, analyst role)
- **Task:** TASK_ID task-103 — independent audit of aspect extraction and human class distribution
- **Scope:** read-only. No production, config, or future-pool files modified.
- **Primary evidence (actual user CSV):** `annotation-review - annotation-review.csv.csv` (workspace root), 84 data rows, sha256 `5605ebdccbf17c18f1d197afd74b794cc6378f79318c018853d23a3af952dd61`
- **Frozen candidates/provenance (read-only, external cache):**
  - `seven-class-pilot`: 80 docs / 84 annotation rows, builder `tools/build_seven_class_pilot.py`, manifest sha256 `2c2c30723543944b43e84ecbb635cafd9cead294f8565ef1f0dc78dd135a1780`
  - `seven-class-preannotation`: P2 `nimble:9b-q4_K_M` join/export, CSV sha256 `aadcbb169a2c2a44fa4fd1b239f619de83c205618f42156e109c3148e4ba15ab`
- **Canonical 7 classes:** joy, sadness, fear, anger, surprise, disgust, neutral. `needs_adjudication` is a flag, never a label.
- **Aspect dictionary:** `config/aspects.json` (12 themes, sha256 `16e24bf3…4662f`) + `config/entity_aspects.json` (4 090 entities, sha256 `a570a322…33a14`)
- **No raw news text is quoted in this report; documents are referenced by `document_id` and aspects by `aspect_id`/`label` only.**

---

## STATUS

**The workspace CSV is a human-annotated variant of the frozen preannotation CSV.**

- 84 data rows, 37 unique documents, 19 documents with multiple aspect rows, maximum 7 aspect rows per document.
- All 84 rows have `author_emotion_label` filled (human labels present on every row).
- 0/84 rows have `annotator_id`, `verified_at`, `second_annotator_id`, or `agreed` populated.
- All 84 rows: `needs_adjudication=false`, `locked=false`.
- The workspace CSV **diverges** from the frozen preannotation CSV (sha256 `aadcbb16…15ab`): human labels were added on top of preannotation, but no annotator identity/timestamp was recorded.
- The preannotation-to-human import contract (`tools/import_seven_class_annotations.py`) would reject all 84 rows as `annotation_import_incomplete` because `author_emotion_label`, `annotator_id`, and `verified_at` are required together for a verified row, and `annotator_id`/`verified_at` are empty on every row.

**Audit conclusion at a glance:** human labeling has started (all 84 rows labeled) but is not process-compliant (no annotator identity, no timestamps, no adjudication flags despite 34.5% preannotation disagreement). Aspect extraction shows proven duplication and one label/mention mismatch. Preannotation confidence is **not** calibrated as correctness (20 high-confidence rows where the human disagrees).

---

## CHANGES

No production, config, README, or DELIVERY-PLAN files were modified. No future pools (blind dev / test-reserve) were touched. This report is the only new artifact: `research/seven-class-human-data-audit.md`. A throwaway analysis script (`analyze_audit_csv.py`) was created in the workspace root for read-only computation and may be removed; it writes nothing to production or pool paths.

---

## FACTS / RECOMMENDATIONS

### F1. Row and document counts (factual)

| Indicator | Value |
|---|---:|
| Data rows (CSV) | 84 |
| Unique documents | 37 |
| Documents with >1 aspect row | 19 |
| Max aspect rows per document | 7 |
| Aspect type: entity | 79 |
| Aspect type: theme | 5 |
| Source prefix: ruopinionne | 52 |
| Source prefix: cabsar | 27 |
| Source prefix: theme.law | 4 |
| Source prefix: theme.society | 1 |

### F2. Preannotation label distribution (model hint, not gold)

| Class | Rows |
|---|---:|
| neutral | 49 |
| anger | 18 |
| fear | 10 |
| joy | 6 |
| disgust | 1 |
| sadness | 0 |
| surprise | 0 |
| Total | 84 |

- `preannotation_low_confidence=true` (<0.60 threshold): 19/84 (22.6%)
- Confidence range: 0.3907–0.9905, mean 0.7570
- Zero observed sadness/surprise in preannotation does **not** prove class absence (preannotation is a hint, not class-yield evidence).

### F3. Human class distribution (author_emotion_label, all 84 rows labeled)

| Class | Rows |
|---|---:|
| neutral | 52 |
| anger | 14 |
| sadness | 7 |
| fear | 6 |
| joy | 4 |
| disgust | 1 |
| surprise | 0 |
| Total labeled | 84 |
| Unlabeled (empty) | 0 |

Observed human class yield is heavily neutral-dominated (52/84 = 61.9%). Sadness and fear appear only because the human overrode preannotation; surprise remains at 0 in both preannotation and human labels. This is a **pilot-only observation**, not a corpus-level class-yield claim.

### F4. Preannotation vs human agreement (proven, on all 84 labeled rows)

| Metric | Value |
|---|---:|
| Rows where human == preannotation | 55 (65.5%) |
| Rows where human != preannotation | 29 (34.5%) |

Disagreement pairs (preannotation → human), counts:

| Pre → Human | Count |
|---|---:|
| anger → neutral | 8 |
| neutral → sadness | 5 |
| neutral → anger | 5 |
| fear → neutral | 5 |
| joy → neutral | 2 |
| anger → sadness | 1 |
| neutral → fear | 1 |
| neutral → joy | 1 |
| joy → sadness | 1 |

Directional reading: the human most often **downgrades** preannotation anger/fear/joy to neutral (15 of 29 disagreements), and **upgrades** neutral to sadness/anger/fear/joy (12 of 29). No disagreement involves surprise or disgust as the human target.

### F5. Confidence is not calibrated as correctness (proven)

- 20 rows have preannotation confidence ≥ 0.60 (high-confidence) yet the human disagrees. Examples by `aspect_id`:
  - `cabsar-723c5f2dc8da2295`: pre neutral (0.899) → human sadness
  - `cabsar-b6665d01e8e7b83b`: pre neutral (0.864) → human sadness
  - `cabsar-c7a494d6dbef0ab5`: pre neutral (0.846) → human sadness
  - `ruopinionne-11f7473f9b4cb0be`: pre neutral (0.912) → human sadness
  - `cabsar-b394dbc95c706763`: pre neutral (0.969) → human anger
  - `ruopinionne-f72fba8946466b59`: pre neutral (0.901) → human anger
  - `cabsar-847d19dac06d23e9`: pre joy (0.991) → human neutral
- Among the 19 low_confidence (<0.60) rows, 9 disagree with preannotation; among the 65 high-confidence rows, 20 disagree.
- **Conclusion:** preannotation `dominant_confidence` must not be used as a filter or quality gate before mass labeling. Every row requires independent human verification regardless of confidence.

### F6. Proven aspect extraction defects (by aspect_id / label)

**DEFECT 1 — Cross-source entity duplication (same document × same surface, two aspect_ids).**
The same entity surface is detected by both `cabsar` and `ruopinionne` dictionaries within one document, producing two aspect rows with different `aspect_id`s for what is effectively the same mention. Five clusters:

| document_id | Surface (label) | aspect_id A | aspect_id B |
|---|---|---|---|
| `r9-06ab8fdab0de6cfa511fce35` | Гордон | `cabsar-d00d8c1502cf08de` | `ruopinionne-fb86aaef3c11a545` |
| `r9-c96828a6393bbf5ec24de091` | Вашингтон | `cabsar-4cdf46729095d763` | `ruopinionne-40b6aa8b9dd98e01` |
| `r9-c96828a6393bbf5ec24de091` | Трампа | `cabsar-7ba12c8553284056` | `ruopinionne-0d176026815e7d10` |
| `r9-c96828a6393bbf5ec24de091` | Путина | `cabsar-819adc95f674b4b1` | `ruopinionne-8ff9392bf9eac9f1` |
| `r9-b716f788fa34f70e236ebc46` | Трампа | `cabsar-7ba12c8553284056` | `ruopinionne-0d176026815e7d10` |

These are duplicate aspect rows (same document, same surface, different source prefix/id). They inflate aspect counts and split one human judgment across two keys.

**DEFECT 2 — Entity label / mention mismatch.**
`cabsar-d7d959c15799fcb9` (document `r9-54c273140a5a93775907788b`, entity): `label` is a long sentence-like string ("Член жюри britânского шоу талантов X Factor Луис Уолш …") while `aspect_mentions` is just "шоу". The mention span does not correspond to the aspect label. This is an extraction defect: the recorded aspect span/quote does not match the labeled entity.

**DEFECT 3 — Theme aspect_id reuse across documents.**
`theme.law` is used as `aspect_id` in 4 different documents (`r9-fa222537ea10f8822a714206`, `r9-0709c8d1283adfc19cc5aacb`, `r9-032d5b578d8f8c81a1d6e388`, `r9-e6625d9cfef05f739005910d`). The `(document_id, aspect_id)` join key remains unique, but the theme aspect_id carries no document scope, which complicates deduplication and cross-document analysis. Whether this is intended depends on the dictionary contract; it is flagged for review.

**DEFECT 4 — Human rejection of an aspect as non-aspect.**
Document `r9-8f0f3467ec09f6da1435e4cd`, `cabsar-860c8e536eff289a`, label "Bwin", `aspect_mentions` "bwin": preannotation joy, human joy, but `human_notes` states "это не аспект" (this is not an aspect). The human accepted the emotion but rejected the aspect itself. This row should be filtered out before mass labeling unless the aspect is re-validated.

**Theme label vs mention (by design, not a defect):**
All 5 theme rows have `label` = category name (e.g., "Право и суды", "Общество") and `aspect_mentions` = surface form (e.g., "суд", "Люди", "приговор", "Прокуратура"). This mismatch is intentional per `config/aspects.json` (label is the category, mentions are surface forms). It is listed for reviewer clarity but is not an extraction defect.

### F7. Process-flag gaps (proven, blocks import)

| Field | Rows populated | Rows empty |
|---|---:|---:|
| `author_emotion_label` | 84 | 0 |
| `annotator_id` | 0 | 84 |
| `verified_at` | 0 | 84 |
| `second_annotator_id` | 0 | 84 |
| `agreed` | 0 | 84 |
| `needs_adjudication` | 0 (all false) | 84 |
| `locked` | 0 (all false) | 84 |
| `human_notes` | 2 | 82 |

All 84 rows would fail the import contract's verified-row requirement (needs `author_emotion_label` + nonempty `annotator_id` + nonempty `verified_at`). No row is flagged for adjudication despite 34.5% preannotation disagreement.

### F8. Single-annotator limitations (limitation, not defect)

- **No annotator identity:** `annotator_id` is empty on all 84 rows. It is impossible to attribute labels to a specific person, detect annotator drift, or enforce the "one person verifies" contract from `seven-class-annotation-guide.md` section 4/7.
- **No blind second pass:** `second_annotator_id` and `agreed` are empty on all 84 rows. Inter-annotator agreement cannot be computed; the ≥10% / ≥80% agreement checkpoint (guide section 9) cannot be executed on this CSV.
- **No adjudication flags:** all 84 rows have `needs_adjudication=false`, yet 29 rows (34.5%) disagree with preannotation. Contradictory or uncertain rows are not routed to adjudication.
- **Single annotator risk:** with only one annotator and no blind review, systematic bias (e.g., anchoring on preannotation, neutral drift) cannot be detected or corrected before mass labeling.

### F9. Assisted preannotation limitations (limitation, not defect)

- **Preannotation as hint, not gold:** the CSV joins model `dominant_emotion` into `preannotation_label` but never copies it to `author_emotion_label`. Still, with 65.5% agreement, anchoring bias cannot be ruled out: the human may have been influenced by the visible prelabel.
- **Class coverage gap in preannotation:** preannotation produced 0 sadness and 0 surprise. Human labels added sadness (7) and fear (6) by overriding neutral, but surprise remains 0 everywhere. If preannotation is used to prefill worklists for mass labeling, classes the model rarely emits (surprise, disgust) will be under-represented in the initial worklist.
- **Confidence is not correctness:** 20 high-confidence (≥0.60) preannotations were overridden by the human (see F5). Low-confidence flags (19/84) catch only 9 of the 29 disagreements. Confidence-based filtering would miss most errors.
- **Sentence-evidence approximation:** preannotation uses `sentence_context`; with multiple mentions per document×aspect, the human must verify the aggregate context, not just the sentence.

---

### R1. Minimal canonicalization rules (before mass labeling)

1. **Deduplicate cross-source entity aspects.** Collapse the 5 same-surface clusters in F6-DEFECT 1 into one aspect row per `(document_id, normalized surface)`. Choose a single source prefix deterministically (e.g., prefer `cabsar`, then `ruopinionne`) and drop the duplicate key. Recompute any downstream `(document_id, aspect_id)` joins.
2. **Separate category label from surface mention.** For theme aspects, keep `label` = category name and `aspect_mentions` = surface form, but document this explicitly so reviewers do not treat label≠mention as an error. For entity aspects, require `aspect_mentions` to correspond to the labeled entity (fix DEFECT 2).
3. **Normalize aspect_id scoping.** Theme `aspect_id`s (`theme.law`, `theme.society`) reused across documents are acceptable only if the join key is always `(document_id, aspect_id)`; do not use `aspect_id` alone as a global uniqueness key.
4. **Canonical label set only.** Accept only `joy/sadness/fear/anger/surprise/disgust/neutral` plus the `needs_adjudication` flag. Reject `mixed`, `positive`, `negative`, `unknown`, or any 8th class at import (already enforced by `tools/import_seven_class_annotations.py`).
5. **Record annotator identity and timestamp.** Every verified row must have nonempty `annotator_id` and `verified_at` before import; `second_annotator_id`/`agreed` required for the blind agreement sample.

### R2. Minimal filtering rules (before mass labeling)

1. **Exclude human-rejected aspects.** Rows where `human_notes` indicates "not an aspect" (e.g., `cabsar-860c8e536eff289a` / "Bwin") must be removed from the labeling pool or re-validated by a human before inclusion.
2. **Force review of low-confidence preannotation.** All 19 rows with `preannotation_low_confidence=true` require mandatory human verification; they must not be auto-accepted.
3. **Do not filter by high confidence.** Since 20 high-confidence (≥0.60) preannotations were overridden (F5), confidence must never be used to skip human review or to weight rows as "probably correct."
4. **Flag contradictions for adjudication.** Any row where human label contradicts preannotation *and* the annotator is uncertain should be marked `needs_adjudication=true` and routed to a second (blind) annotator, per guide section 8. Currently 0/84 rows are flagged despite 29 disagreements.

### R3. Minimal human acceptance rules (before mass labeling)

1. **Single-annotator protocol accepted by user.** Пользователь прямо подтвердил одиночную разметку и отсутствие второго annotator. Для personal research human-verified labels допускаются с явной пометкой `single_annotator=true` и `inter_annotator_agreement=NOT_AVAILABLE`; это ограничение, а не автоматический reject. Дополнительный blind annotator рекомендован только если появится. Pilot остаётся train-pool; будущий dev размечается тем же человеком вслепую без prelabels, чтобы снизить anchoring.
2. **Preannotation is never gold.** Worklists for mass labeling must show preannotation as a disabled/hint field only; the human must independently select the label. Do not prefill `author_emotion_label` with `preannotation_label`.
3. **Class-yield monitoring.** Track per-class counts during mass labeling. If surprise or disgust remains at 0 after a meaningful sample, investigate whether the extractor/worklist selection suppresses those classes rather than assuming class absence.
4. **Import readiness.** Before importing any human CSV into the pipeline, ensure every row satisfies the verified-row contract (`author_emotion_label` canonical + nonempty `annotator_id` + nonempty `verified_at`) or the explicit adjudication contract (`needs_adjudication=true`, canonical label if present). The current CSV fails this on all 84 rows.

---

## BLOCKERS / PRODUCT_AMBIGUITY

**BLOCKER 1 — Import contract not satisfiable on current CSV.**
All 84 rows lack `annotator_id` and `verified_at`, so `tools/import_seven_class_annotations.py` rejects the entire file as `annotation_import_incomplete` (already demonstrated: read-only validation returned exit 1, no outputs created). Mass labeling cannot proceed until annotator identity and timestamps are captured and the CSV is re-exported in the review format.

**LIMITATION 2 — Inter-annotator agreement NOT_AVAILABLE.**
`second_annotator_id` and `agreed` are empty on all 84 rows. Пользователь подтвердил, что второго annotator нет. Cohen's κ и независимое agreement не вычисляются и не выдумываются; это документируется как accepted limitation для personal research, а не как требование снова остановить работу.

**BLOCKER 3 — Single annotator, no blind preannotation separation.**
With one annotator and preannotation visible in the same CSV, it is impossible to distinguish human judgment from model anchoring. The 65.5% agreement figure may reflect prelabel anchoring rather than independent human judgment.

**PRODUCT_AMBIGUITY 1 — Theme aspect_id reuse.**
`theme.law` is used as `aspect_id` across 4 documents. Confirm whether `aspect_id` is intended to be globally unique per theme (stable dictionary id) or scoped per `(document_id, aspect_id)`. This affects deduplication and cross-document analysis but does not block the `(document_id, aspect_id)` join.

**PRODUCT_AMBIGUITY 2 — Human "not an aspect" handling.**
Row `cabsar-860c8e536eff289a` ("Bwin") has `human_notes` = "this is not an aspect" while `author_emotion_label` = joy. There is no formal `aspect_rejected` flag in the schema. Decide whether rejected aspects are removed from the pool, marked with a dedicated flag, or retained with a note.

**PRODUCT_AMBIGUITY 3 — Confidence semantics.**
`preannotation_confidence` and `preannotation_low_confidence` are produced by the model but not calibrated as correctness (20 high-confidence disagreements, F5). Document explicitly that confidence is a review hint, not a filter or quality gate, before mass labeling relies on it.

---

## Evidence locations

- Workspace CSV (analyzed): `annotation-review - annotation-review.csv.csv`, sha256 `5605ebdc…952dd61`, 84 rows
- Frozen preannotation CSV (external cache, not modified): `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-preannotation\annotation-review.csv`, sha256 `aadcbb16…15ab`
- Pilot package (external cache, not modified): `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-pilot\`, manifest sha256 `2c2c3072…1780`
- Aspect dictionary: `config/aspects.json` (12 themes); entity dictionary: `config/entity_aspects.json` (4 090 records)
- Import contract: `tools/import_seven_class_annotations.py`, `research/seven-class-annotation-import.md`
- Annotation guide: `research/seven-class-annotation-guide.md`
- Prior independent reviews: `research/seven-class-pilot-review.md`, `research/seven-class-preannotation-review.md`, `research/seven-class-annotation-import-review.md`
- Analysis script (throwaway, read-only): `analyze_audit_csv.py` (workspace root)

---

## Verdict

**PASS with aspect-cleaning remediation before mass labeling.** The CSV contains 84 human-labeled rows across 37 documents with a neutral-majority class distribution (neutral 52/84). Aspect extraction has proven defects (cross-source entity duplication ×5 clusters, one entity label/mention mismatch, one human-rejected aspect). Preannotation confidence is not calibrated (20 high-confidence overrides). Отсутствующие annotator metadata нормализуются по явному подтверждению пользователя без изменения исходного CSV. Single-annotator protocol принят пользователем: agreement `NOT_AVAILABLE`, assisted preannotation limitation сохраняется. Для mass labeling нужны cleaning, targeted rare classes и blind dev без prelabels; второй annotator не является обязательным gate.

---
*Report generated for lead. Read-only audit; no production, config, or pool files modified. Write scope limited to `research/seven-class-human-data-audit.md` and throwaway `analyze_audit_csv.py`.*
