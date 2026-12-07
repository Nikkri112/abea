# Qwen3.5 9B as Annotator Independent Review — task-162

**Independent verification strictly against description/actual paths.** No new experiments run. Cached evaluation results reviewed.

## STATUS

**FAIL — Qwen3.5 9B cannot serve as primary annotator.** Judge gate `macro >= 0.70` not met. No new primary gold or production changes created. All 108 aspect rows resolved without fallback, but quality insufficient for trusted LLM-gold.

Key facts (from cached task-161 run, not re-executed):
- Full offline suite: **286 passed, 1 skipped** (`ABSA_REAL_SMOKE` opt-in not enabled)
- Human dev-v2: **80 documents, 108 aspect rows**
- Qwen primary: **108 resolved rows, 0 unresolved, 0 fallback** (no RU-JEV fallback triggered)
- Response records: **381** (raw evidence in `cache/qwen35-as-annotator/judge/`)
- Primary labels compared **against human gold**, not against themselves

## TESTS / RESULTS

| Metric | Value | vs. human gold |
|---|---|---|
| Emotion accuracy | **.401869** | — |
| Supported macro-F1 (6 classes) | **.367351** | — |
| Label coverage | **81/107** (0.757009) | — |
| Aspect exact/overlap F1 | **.864583** | — |
| Conservative aspect validity accuracy | 0.759259 | — |
| Qwen↔RU-JEV emotion agreement | **4/56 = 0.071429** | — |
| **Judge gate `macro >= 0.70`** | **FAIL** | — |

Per-class F1: joy `0.500000`, sadness `0`, fear `0.333333`, anger `0.390244`, surprise `0.444444`, neutral `0.536082`; disgust human support=`0`.

**NO_LABEL** not converted to neutral; remains in accuracy denominator. Primary-only labels evaluated; RU-JEV labels not substituted.

**Generic transport / default compatibility:** `--transport ollama-chat --model qwen3.5:9b` opt-in only. Production default remains `systemone` + `nimble:9b-q4_K_M` unchanged per `DELIVERY-PLAN.md` D-Q2. No config/code changes triggered by results.

**Absence of new primary gold / production changes:** No new `primary gold` on `natural-v3/reserve`. No production default P2 changes. Frozen per existing plan.

## VERDICT

**FAIL.** Qwen3.5 9B as sole primary annotator is not acceptable. Agreement with human gold (macro F1 .367351) and independent RU-JEV (agreement 4/56 = 0.071429) falls far short of the `>= 0.70` judge gate. While all 108 rows were resolved without fallback (no unresolved rows, no fallback path needed), the low accuracy (.401869) and per-class F1 scores demonstrate insufficient annotation quality. 

**Qwen may be used only as a weak supplementary vote after separate evaluation, never as primary or standalone truth source.** No new primary gold or production changes were created.

## BLOCKERS

- **Judge gate threshold**: macro F1 .367351 < 0.70 required; cannot promote Qwen as primary.
- **Low human agreement**: emotion accuracy .401869; per-class F1 for 4 of 6 classes below 0.40.
- **RU-JEV agreement**: only 4/56 emotion labels agree between Qwen and independent RU-JEV model.
- **NO_LABEL handling**: not mapped to neutral, affecting denominator and accuracy.
- **Transport default isolation**: opt-in `--transport ollama-chat` keeps production `systemone`/`nimble` default fully untouched; no automatic fallback to Qwen when primary fails.
- **No independent double-annotation**: single Qwen run on already-used human dev-v2; no CI regression guard for future runs.

**Insufficient evidence** for production Qwen-as-annotator promotion. All findings derived from cached task-161 evaluation; no new experiments executed.