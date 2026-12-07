# NIM-v2 400 label audit vs source polarity (task-170)

## STATUS

**PASS with observations.** Independent read-only audit of the actual NIM-v2 400 label set completed. All 400 annotation rows join 400/400 to source provenance by `document_id`; no data was modified and no training was run.

**Evidence (read-only, host cache outside the repo checkout):**
- Actual v2 annotations: `C:\Users\nikki\AppData\Local\absea-emotion\cache\nim-ruopinionne-400-annotations-v2\annotations.jsonl` — 400 completed rows, 0 failed, model `nvidia/nemotron-3-ultra-550b-a55b`, `evaluation_mode=llm_judged`, `human_verification=false`, input `annotation-blind.csv` SHA-256 `98578eab8d78144a14991ca2d02b7b232998649b05ca7eb5c5ea7dfd0290e1a6`.
- Source provenance: `...\nim-ruopinionne-400\provenance.jsonl` — 400 rows, RuOpinionNE-2024 revision `d0c70f15b74c63de5934fa5251cda5c8cee3d9db`, train 247 / validation_labeled 153.
- Selection provenance polarity: POS 200 / NEG 200, `selection.emotion_label=false`, `selection_diversity_only=true` (source polarity is selection diversity, NOT an emotion label — per `tools/build_ruopinionne_nim_pool.py` and `research/ruopinionne-400-pool.md`).
- Join: 400 annotation rows ↔ 400 provenance rows, 0 unmatched, 0 duplicate document ids.

**Class distribution (400 rows):**

| Emotion | Count | Share |
|---|---:|---:|
| neutral | 354 | 88.5% |
| joy | 16 | 4.0% |
| anger | 5 | 1.2% |
| sadness | 4 | 1.0% |
| disgust | 1 | 0.2% |
| fear | 0 | 0.0% |
| surprise | 0 | 0.0% |
| blank (rejected) | 20 | 5.0% |

Non-neutral labelled: 26/400 = 6.5%. Neutral dominates (88.5%).

### 1. Neutral-dominance — CONFIRMED, by design

- Overall neutral 354/400 = 88.5%.
- By source polarity stratum: POS 172/200 = 86.0% neutral; NEG 182/200 = 91.0% neutral.
- Non-neutral by stratum: POS 19/200 (9.5%: joy 15, sadness 3, disgust 1); NEG 7/200 (3.5%: anger 5, sadness 1, joy 1).
- Cause: the annotation prompt requires `neutral` + `needs_review=false` for factual text without explicit authorial emotion toward the aspect, and `needs_review`/empty label only for invalid aspects or genuine contradictions. RuOpinionNE source texts are factual news reports, so most aspects received `neutral`. This matches the earlier 71-row reserve run (neutral 53/71, fear=0, sadness=0).

Neutral dominance is expected for this construction; it is not a labelling defect. It does mean this set cannot support a meaningful all-seven-class evaluation (fear/surprise unsupported, see §4).

### 2. Class errors vs source polarity — NO HARD ERRORS; 5 description-level divergences

Source polarity (POS/NEG) is explicitly **not** an emotion label ("selection_diversity_only"), so there is no hard polarity→emotion contract to violate. Measured against a *naive* polarity→emotion expectation (POS→joy, NEG→anger/disgust/fear/sadness), 5 of 400 rows diverge; all are defensible authorial-emotion judgements on the description, not polarity mistakes:

| # | document_id | source polarity | split | NIM label | aspect | basis |
|---|---|---|---|---|---|---|
| 1 | r9-3a73dffe1ab7c5bda7f530a5 | POS | validation_labeled | sadness | prematurely departed brother | bereavement context in a POS-stratum doc |
| 2 | r9-ffe5b8e1a61626fe3c9d9df8 | POS | train | sadness | talented deceased person | obituary-style text |
| 3 | r9-fab0dbd2106f3c21f920f2fa | POS | validation_labeled | sadness | Norway | negative phrasing about the country |
| 4 | r9-21d14e5facc872aac0d8d4b9 | POS | validation_labeled | disgust | scare-quoted entity | "contrary to public opinion" framing |
| 5 | r9-1146ca5c3607c7a9dc183b4d | NEG | validation_labeled | joy | team saved by Emenike's goal | "saved" + goal = author approves, despite NEG stratum |

Verdict: no mislabelled class errors attributable to source polarity; the 5 divergences reflect document-level authorial emotion overriding source sentiment polarity, which is correct because polarity ≠ emotion.

### 3. Rejected ≠ neutral — CONFIRMED

- aspect_valid: accepted 380, rejected 20, needs_adjudication 0.
- All 20 rejected rows carry `author_emotion_label=""` (empty); 0 rejected rows carry a non-empty label; 0 rejected rows are labelled `neutral`.
- `needs_adjudication=false` on every row (0/400).
- Contract from `annotate_nim.py` holds: a rejected aspect carries no emotion and is not a neutral aspect; no error/uncertain/rejected path is substituted with `neutral`.

### 4. Why fear = 0 and surprise = 0

- nemotron-3-ultra-550b-a55b emitted `fear` and `surprise` zero times across all 400 rows (also `sadness=0` in the earlier 71-row reserve run).
- Root causes:
  1. Prompt rule: factual text without explicit authorial emotion → `neutral`, not a guessed emotion.
  2. RuOpinionNE source texts report events factually; explicit authorial fear/surprise toward the aspect is rare in this slice.
  3. 32 neutral rows contain fear/surprise-suggestive lexis (cyberterrorism, massacre, shooting, threat, terror, death) but were labelled `neutral` because no explicit authorial emotion toward the aspect was expressed. Examples:
     - r9-47ac8c0108c9f75682d29f1d (NEG) — USA cyberterrorism accusation → neutral.
     - r9-c351b0348125dc09d60d7f19 (NEG) — terrorist organisations allegedly supported by Doha → neutral.
     - r9-97935629a89a1d58cd178c04 (NEG) — Oscar Grant shooting victim → neutral.
     - r9-de47c798a91072be72eae950 (NEG) — Jackson/propofol doctor → neutral.
     - r9-20ef474ba8e058ef44c92e56 (NEG) — Hermitage/Magnitsky prosecution → neutral.
- Consequence: fear and surprise have no support in this set; per-class F1 for them cannot be computed and they must not be fabricated or force-added (same conclusion as `research/nim-gold-evaluation.md` for the 71-row set).

## RECOMMENDATION

Accept the NIM-v2 400 labels as **LLM-judged, single-annotator evidence only** (not human-verified gold, not training/evaluation gold). Do not use for seven-class model acceptance: fear/surprise are unsupported and neutral dominance (88.5%) makes macro-F1 a five-class, neutral-biased metric. If seven-class evaluation is required, obtain an emotion-balanced set (e.g., emotion-rich synthetic/human pilot rows) rather than re-labelling this polarity-stratified slice. Before any training use, adjudicate the 20 rejected aspects and confirm aspect validity; do not map source POS/NEG polarity into emotion labels.

## TRADE_OFFS

| Option | Benefit | Cost / risk |
|---|---|---|
| Keep 400 labels as-is (LLM-judged) | Zero cost; already produced, deterministic, fully provenance-tracked | Neutral-dominant; fear/surprise = 0; not human-verified; single annotator (nemotron-3-ultra) |
| Re-label for emotion balance | Supports all seven classes | Requires new NIM runs (cost, API key), new emotion-balanced source selection; not done here |
| Map source polarity POS/NEG → emotion | Simple label source | Incorrect: polarity ≠ emotion; would fabricate class errors (the 5 divergences prove polarity and authorial emotion diverge) |
| Use as five-class (drop fear/surprise) | Matches actual support | Loses two classes; not comparable to all-seven target |

## RISKS

1. **Label quality risk**: single LLM annotator, no inter-annotator agreement (`agreement=NOT_AVAILABLE`), `human_verification=false`. Errors in the 26 non-neutral labels (including the 5 polarity divergences) are undetected without human review.
2. **Evaluation-incompatibility risk**: fear/surprise unsupported → any all-seven macro-F1/per-class acceptance on this set is undefined or misleading. Neutral bias inflates accuracy-like metrics.
3. **Provenance staleness risk**: reproducibility anchored to the frozen source/reference inventory (SHA-256 `64f36f78aab9e0c295764c69516530bbff03d3ca057d9de2063e3a2008f55689`); if the cache inventory changes, the deterministic rebuild and zero-overlap claims may not reproduce.
4. **Scope risk**: one aspect per document, deterministic Target[0] slice — not exhaustive aspect coverage; results do not generalize to all aspects of a document.
5. **Lexicon/label mismatch risk**: 32 neutral rows contain fear/surprise-suggestive lexis; keyword-based post-hoc checks may falsely flag "missed" emotions where the contract correctly demands neutral.

## ACCEPTANCE

| # | Criterion | Result | Evidence |
|---|---|---|---|
| A1 | 400 v2 annotation rows present and complete | PASS | `annotations.jsonl`: completed_rows=400, failed_rows=0, input_rows=400 |
| A2 | 400/400 join to provenance by document_id, no dupes/unmatched | PASS | join matched=400, unmatched=0, provenance unique ids=400 |
| A3 | Source polarity provenance present (POS/NEG 200/200, emotion_label=false) | PASS | `provenance.jsonl` `selection.polarity`, `selection.emotion_label=false`, `selection_diversity_only=true` |
| A4 | Neutral dominance quantified | PASS | neutral 354/400 = 88.5%; POS 86.0%, NEG 91.0% |
| A5 | Class errors vs source polarity audited | PASS | 0 hard errors (polarity≠emotion); 5 description-level divergences documented, all defensible |
| A6 | Rejected aspects not neutral | PASS | rejected=20, 100% empty `author_emotion_label`, 0 non-empty, 0 neutral, needs_adjudication=0 |
| A7 | fear=0 and surprise=0 explained | PASS | fear=0, surprise=0; prompt-driven neutral-for-factual rule + 32 neutral rows with fear/surprise lexis documented |
| A8 | No data modified, no training run | PASS | Read-only cache reads; report artifact `research/nim-v2-label-audit.md` only |

**Overall verdict: PASS.** The NIM-v2 400 labels are internally consistent and provenance-complete, but neutral-dominant and unsupported for fear/surprise; suitable only as LLM-judged reference evidence, not as seven-class training/gold.

---
*Independent analyst audit (analyst-30, NVIDIA Orchestra). Read-only: no source data modified, no training/inference executed. Source hashes: v2 annotations input `98578eab...`, builder `a67fb521...`, annotate_nim `2b940682...` (see `research/ruopinionne-400-pool.md` §5–6).*
