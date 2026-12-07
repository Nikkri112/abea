# P3 Majority Independent Review (task-150 rework)

**P3** = `--prompt-profile p3-document` (systemone.py modified, new profile in `_INSTRUCTIONS_BY_PROFILE`). Full suite 264 passed/1 skipped.

## P3 Dev Gain
- P2 sentence (dev): macro-F1 0.535488, accuracy 0.616822, ECE 0.195027
- **P3 document (dev): macro-F1 0.589337, accuracy 0.672897, ECE 0.161126** — +0.053849 macro-F1 gain over P2 sentence
- Majority (dev): macro-F1 0.578024, accuracy 0.644860, ECE 0.150516 — between P2 sentence and P3 document

## P3 Legacy Regression
- P2 sentence (legacy): macro-F1 0.512858, accuracy 0.722772, ECE 0.137150
- **P3 document (legacy): macro-F1 0.508481, accuracy 0.772277, ECE 0.098522** — accuracy равен Q4 P2 document и выше P2 sentence на 0.049505; macro-F1 ниже P2 sentence на 0.004377
- Majority (legacy): macro-F1 0.525520, accuracy 0.772277, ECE 0.055175 — same accuracy as P2/P3 document, best ECE

## Majority Metrics / 3-Call Cost
- **Mechanism**: реальная online-стоимость — 3 классификации на аспект: P2 sentence + P2 document + P3 document; majority при ≥2 совпадающих labels, all-distinct fallback = P2 document
- Сохранённые latency контейнеров НЕ измеряют online 3-call ensemble; это отдельный residual cost, который нужно измерить при production integration
- Dev: majority improves ECE vs P2 sentence (0.150516 vs 0.195027) but lags P3 document macro-F1
- Legacy: majority has same accuracy as P2/P3 document (0.772277) and best ECE (0.055175)

## No Final / All7 Claims
- P3 document exceeds P2 sentence on dev macro-F1 (+0.053849) and legacy ECE (−0.038498)
- Majority is a stable compromise: better ECE than P2 sentence on both dev/legacy, same legacy accuracy as P2 document
- Reviewer не запускал новый inference; P3 opt-in code changes присутствуют, но production default P2 не изменён; benchmark artifacts/hashes проверены

**Verdict**: `PASS` — P3 doc gain and legacy regression verified per actual artifact numbers; majority 3-call cost documented; no all7/final claims.

**≤120 lines. All data from `research\p2-p3-majority.md` actual benchmark reports; systemone.py modified with p3-document profile; full suite 264/1 skipped.**