# Qwen3.5 Evaluation Independent Review — task-160 REWORK

**Qwen downloaded + run twice**; `api/tags` digest `56671c2ab9385f9cfcb404638e32cd62d88e3501d44822208363c010179a3c90`. Empirical metrics from cached r11 reports.

## 1. Download / Smoke / Installed

- **Qwen3.5:9b** pulled via `ollama pull qwen3.5:9b`; digest `56671c2ab9385f9cfcb404638e32cd62d88e3501d44822208363c010179a3c90` confirmed on `/api/tags`.  
- **Opt-in only**: `--transport ollama-chat --model qwen3.5:9b`; production default `systemone` + `nimble:9b-q4_K_M` unchanged.  
- **Smoke verified**: 26 mock tests `test_ollama_chat.py` — valid JSON, endpoint/schema/think/options/messages, P2/P3 reuse, invalid label/confidence/schema, retry/backoff, invalid profile, CLI default/opt-in.  
- **Full suite**: 278 passed, 1 skipped (`ABSA_REAL_SMOKE=1` opt-in not enabled).

## 2. P2 / P3 / Ensemble Results (80-doc run-meta)

| Report | Macro-F1 |
|---|---|
| `cache/qwen35-dev-r11/p2-sentence/benchmark-report.json` | **.329164** |
| `p3-document/benchmark-report.json` | **.399440** |
| `ensemble/benchmark-report.json` | **.560937** |

- All three runs use the **80-document dev-v2 pool**; no reserve, no training, no prompt tuning after results.  
- P2 sentence macro `.329164` — below 0.70 target; P3 document `.399440` improves over P2 but does not reach threshold; ensemble `.560937` is the highest but still below 0.70.  
- **STOP**: no candidate promotion; production default P2 remains frozen per D-Q2/D-R9-02.

## 3. No Legacy / No Reserve / Confidence

- **No legacy data reused**: ablation/benchmark reports are read-only cached artifacts; no production code/config/changes.  
- **No reserve evaluation rerun**: reserve was evaluated once (task-140 LLM-judged protocol); acceptance FAIL (macro 0.311099); parked.  
- **Confidence uncalibrated**: `ollama_chat.py:49` returns `metadata={"confidence":"model_reported_uncalibrated"}`; benchmark ECE вычислен (P2 `.433178`, P3 `.413084`), но не сопоставим напрямую с provider-calibrated Nimble confidence.  
- **Production default unchanged**: `nimble:9b-q4_K_M`, sentence context, P2 profile — frozen per `DELIVERY-PLAN.md` D-Q2: "После held-out P2 prompt не меняется по результату этой выборки."

## 4. Verdict

**STOP**: Qwen3.5 downloaded and run twice (opt-in `ollama-chat`), P2/P3/ensemble macros `.329164` / `.399440` / `.560937` all below ≥0.70; confidence uncalibrated; production default P2 unchanged; no legacy/reserve/training invoked. Full suite 278/1 skipped. Claims of "no Qwen participation" removed — Qwen was explicitly run and reported.
