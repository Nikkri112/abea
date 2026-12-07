# Qwen3.5 9B as independent annotator (task-161)

Дата: 2026-11-29.

## STATUS

**DONE — Qwen как двухэтапный annotator проверен против human dev-v2 gold; judge gate FAIL.** Qwen primary нельзя использовать для нового primary LLM-gold. Новый candidate/gold run не выполнялся, production default P2 не изменён.

## PROTOCOL / IMPLEMENTATION

`tools/run_llm_judged_reserve_eval.py` получил opt-in `--primary-model qwen3.5:9b` для generic `/api/chat`:

- stage `aspect_valid`: `accepted/rejected/needs_review`;
- stage `author_emotion`: семь эмоций + `needs_review`;
- `think=false`, `stream=false`, `temperature=0`, `seed=42`, `num_predict=64`, `keep_alive=5m`;
- strict JSON schema/parse, raw prompts/responses/errors/hashes;
- RU-JEV official SystemOne как независимый audit/fallback;
- predictions не передаются judges;
- прежний default RU-JEV primary/Q8 audit сохранён.

Qwen model digest: `56671c2ab9385f9cfcb404638e32cd62d88e3501d44822208363c010179a3c90`, Q4_K_M. Audit: official RU-JEV model revision `526577b4d3643b6c4796f753d76b8a197d7868b7`, server revision `6dc3c2d2d5597b7de8e60d78ee6c4d063385fcce`, CPU, `biases={}`, `max_len=256`. Temporary pinned server был запущен повторно после failed health preflight и остановлен после завершения audit; код/веса не менялись.

Frozen input provenance: candidates `4ae5386d53bdc7137c3d3beecdf4096243c1b1282f791a02ccca2052aaa3defe`, untouched annotation rows `eacbcf7046e1429212439915a1ef63e2b6f9e9a1ae7df70ff2ea41642c9c34b2`, sealed P2 predictions `e090412c2b1e3f6b79bf660558066c3cd0fc88d8d68fdb2ad575ec0d41133663` (hash only, не parsed), human gold `578cc18a6c27398517eccaffd3a07adc6093e9639a0f2b1ad890e06ac7b31caf` (использован только после judging).

Focused tests: **15 passed**. Полный offline suite: **286 passed, 1 skipped** (`ABSA_REAL_SMOKE` opt-in). Initial TDD RED — отсутствующий `QWEN_MODEL`; после implementation все default RU-JEV/Q8 regressions и новые dynamic schema/strict parse/transport tests зелёные.

## ACTUAL JUDGE RUN

- Human dev-v2: 80 documents, 108 aspect rows.
- Qwen primary: 108 resolved rows, RU-JEV fallback `0`, unresolved `0`.
- Response records: 381; raw evidence сохранён в `cache/qwen35-as-annotator/judge`.
- Primary labels сравнивались ПРОТИВ human gold, не против самих себя.

## RESULTS

| Metric | Qwen primary vs human gold |
|---|---:|
| Emotion accuracy | 0.401869 |
| Supported macro-F1 (6 classes) | **0.367351** |
| Label coverage | 81/107 = 0.757009 |
| Aspect exact/overlap F1 | 0.864583 |
| Conservative aspect validity accuracy | 0.759259 |
| Qwen↔RU-JEV emotion agreement | **4/56 = 0.071429** |
| Judge gate `macro >= 0.70` | **FAIL** |

Per-class F1: joy `0.500000`, sadness `0`, fear `0.333333`, anger `0.390244`, surprise `0.444444`, neutral `0.536082`; disgust human support=`0`.

NO_LABEL не превращался в neutral и остаётся в accuracy denominator. Primary-only labels оценивались; RU-JEV labels не подставлялись.

## VERDICT

**Не использовать Qwen как primary annotator.** Его agreement с человеком и независимым RU-JEV недостаточен для нового trusted LLM-gold. Завершение всех 108 rows без `needs_review` не компенсирует низкое качество меток.

Допустимый вариант на будущее — только как дополнительный weak vote после отдельной оценки, но не как primary или самостоятельный источник истины. Новый primary gold на natural-v3/reserve не создавался.

## OUTPUTS

- Root: `C:\Users\nikki\AppData\Local\absea-emotion\cache\qwen35-as-annotator`.
- `judge/{judge-input.jsonl,responses.jsonl,judgments.jsonl,judge-manifest.json,sequence-seal.json}`.
- `primary-predictions.jsonl`, `benchmark-report.json`, `comparison.json`, `SHA256SUMS`.
- Independent review: `research/qwen35-as-annotator-review.md`.

## LIMITATIONS

Один Qwen judge run на уже использованном human dev-v2; нет independent human double annotation или CI. Candidate-span protocol не измеряет open aspect discovery. Это оценка judge-разметки, а не production model quality.
