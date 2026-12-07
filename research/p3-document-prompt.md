# Opt-in P3 document prompt (task-149)

Дата: 2026-11-29.

## STATUS

**DONE — opt-in P3 реализован и измерен на dev-v2 и legacy regression.** P3 улучшил dev-v2 macro-F1, но не подтвердил macro-F1 на legacy. Production default P2 не изменён; final/all-seven acceptance не заявляется.

## CHANGES

- `src/absa_emotion/systemone.py`: `_INSTRUCTIONS_BY_PROFILE` с `p2` и opt-in `p3-document`; `classify(..., prompt_profile="p2")` валидирует профиль и выбирает инструкцию. Семь criteria и confidence не изменены.
- `src/absa_emotion/pipeline.py`: `prompt_profile="p2"` по умолчанию; P3 передаётся только opt-in, default payload сохранён.
- `src/absa_emotion/cli.py`: `--prompt-profile {p2,p3-document}`, default `p2`.
- Regression tests: default P2 payload, opt-in P3 и CLI wiring.

P3 инструкция оценивает отношение автора/редакции именно к аспекту по всему document context и всем exact mentions, учитывает отрицания/противопоставления, игнорирует чужие цитаты и негативность события. `neutral` выбирается при отсутствии авторской оценки, а не просто из-за неуверенности.

## TESTS / RUNS

Полный offline suite после изменений: **264 passed, 1 skipped** (`ABSA_REAL_SMOKE` opt-in skip).

Два фактических Q4 run, оба exit `0`, benchmark exit `0`, без fallback и дальнейших prompt edits:

1. Dev-v2: 80/80 documents, `classification-context=document`, `dedup-entities=true`, `prompt-profile=p3-document`, wall `143855.472 ms`.
2. Legacy regression: 50/50 documents, document context, `dedup-entities=false`, wall `107239.317 ms`.

Reserve и training не использовались.

## RESULTS

| Dataset / metric | P2 sentence | Q4 P2 document | **Q4 P3 document** |
|---|---:|---:|---:|
| Dev accuracy | 0.616822 | 0.644860 | **0.672897** |
| Dev supported macro-F1 | 0.535488 | 0.561031 | **0.589337** |
| Dev ECE | 0.195027 | 0.166034 | **0.161126** |
| Dev neutral F1 | 0.713043 | 0.733333 | **0.756303** |
| Legacy accuracy | 0.722772 | **0.772277** | **0.772277** |
| Legacy supported macro-F1 | 0.512858 | **0.525520** | 0.508481 |
| Legacy ECE | 0.137150 | **0.070217** | 0.098522 |

Dev per-class F1 P3: joy `0.666667`, sadness `0.461538`, fear `0.727273`, anger `0.590909`, surprise `0.333333`, neutral `0.756303`; disgust support=`0`.

Legacy P3: joy F1 `0.461538`, anger `0.200000`, neutral `0.863905`; остальные классы support=`0`. По сравнению с P2 document anger снизился `0.285714 → 0.200000`, а macro-F1 `0.525520 → 0.508481`.

## VERDICT

- P3 дал **+0.053849** macro-F1 над исходным P2 sentence на dev-v2 и **+0.028307** над Q4 P2 document.
- На legacy P3 macro-F1 ниже P2 sentence на `0.004377` и Q4 P2 document на `0.017039`; accuracy при этом равен Q4 P2 document.
- **P3 не принимать как устойчивую замену Q4 P2 document.** Оставить opt-in experimental profile, default P2 не менять. Q4 P2 document остаётся более устойчивым single-call candidate; P2/P3 majority описан отдельно в `research/p2-p3-majority.md`.

Нет independent/all-seven/final claim. Dev и legacy уже использовались для сравнений; требуется новый independent набор для окончательной оценки.

## OUTPUTS

- Dev: `C:\Users\nikki\AppData\Local\absea-emotion\cache\seven-class-dev-p3-document-r10`.
- Legacy: `C:\Users\nikki\AppData\Local\absea-emotion\cache\heldout-p3-document-r10`.
- Offline majority evidence: `C:\Users\nikki\AppData\Local\absea-emotion\cache\p2-p3-majority-r10`.

## LIMITATIONS

Один run на набор, без CI/repeated-run variability; dev-v2 single annotator, legacy only 3 supported classes. Latency offline majority не измеряет реальные три online model calls. Production default не изменялся; reserve не расходовался.
