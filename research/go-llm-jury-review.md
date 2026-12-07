# Go auxiliary LLM-jury: фактический run и runtime blocker (task-128)

Дата: 2026-11-28.

## STATUS

**DONE — фактический run выполнен, exact runtime blocker и fail-closed decision сохранены. Полноценное двух-judge/majority jury не состоялось.**

- Original RU-JEV v1.3 через official SystemOne вернул **24/24 valid structured responses** с совпадающими `source_id` и explicit `yes/no` для обоих checks.
- Точный `nimble:9b-q4_K_M` через требуемый `/api/chat` вернул **24/24 HTTP 400**. Минимальный diagnostic request без JSON-schema получил тот же ответ: модель `does not support chat`.
- Q8 не вызывался: при invalid Q4 нет валидного base-judge conflict для arbitration. Это не silent skip и не замена judge.
- Все 24 rows получили conservative `no` и `needs_review=yes`; существующий evaluator создал `FAIL`, `training_allowed=false`, `training_run=false`.
- **Эти нули не являются измерением качества labels или translations.** Human verification и corpus/model quality claims отсутствуют. Training не запускался.

## Реализованный протокол

[Runner](tools/run_go_llm_jury.py) использует только stdlib и существующий evaluator:

1. Preflight требует точные Q4/Q8 model names и pinned digests из `/api/tags`, а также pinned RU-JEV revision из official server `/health`. Model/digest mismatch блокирует run до создания outputs.
2. Judge A — Q4 `POST /api/chat`, `stream=false`, temperature/seed fixed, JSON-schema с exact `source_id`, `label_correct=yes|no`, `translation_ok=yes|no`, без дополнительных полей.
3. Judge B — неизменённый official RU-JEV `serve.app` `POST /v1/systemone`; три structured choice answers проходят те же ID/yes-no проверки. Каждый judge получает English original, Russian translation и source label; prompt оценивает comment-level semantic label correctness и translation fidelity, явно не ABSA.
4. Q8 `/api/chat` разрешён только при конфликте двух валидных base votes. Valid base agreement решается без Q8; conflict с valid Q8 даёт 2/3 majority.
5. Invalid base response или unresolved/failed arbitration даёт conservative `no` для training gate и явный `needs_review`. Другого model fallback нет.
6. Prompt objects, raw response objects/HTTP error bodies, request/response hashes, model revisions и per-field resolutions сохраняются только во внешнем runtime. Runner отклоняет output path внутри repository.

[Evaluator](tools/evaluate_go_quality_review.py) получил обратносовместимый `evaluation_mode=human|llm_judged` (default `human`). LLM mode использует `llm_label_correct`/`llm_translation_ok`, требует per-row `evaluation_mode=llm_judged` и `needs_review=yes|no`, записывает `human_verification=false`. [Общий validator](tools/train_go_auxiliary.py) принимает optional `review_fields`; прежний human default и trainer behavior не изменены.

## Фактические observations

| Fact | Observed result |
|---|---:|
| Review input rows / unique IDs | 24 / 24 |
| Q4 structured valid votes | 0 |
| Q4 HTTP 400 responses с exact external body/hash | 24 |
| RU-JEV structured valid votes | 24 |
| Q8 arbitration calls | 0 |
| Rows `needs_review=yes` | 24 |
| Conservative overall `label_correct` | 0/24 |
| Conservative overall `translation_ok` | 0/24 |
| Decision | FAIL |
| Training allowed / run | false / false |

Evaluator применил прежние thresholds: overall label/translation `0.75`, `disgust` и каждый другой reviewed class `0.50`. Failed gates: `overall.label_correct`, `overall.translation_ok`, `class.anger.label_correct`, `class.disgust.label_correct`, `class.neutral.label_correct`, `class.surprise.label_correct`. Причины и counts находятся в decision artifact.

Protected `train.jsonl`, исходный `quality-review.csv` и исходный `manifest.json` имеют те же SHA-256 до и после работы; сами hash values и model revisions находятся во внешнем [jury-manifest.json](<C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary\jury-manifest.json>). Production `src/` и существующие pools не изменялись.

## TESTS / RESULTS

TDD red был зафиксирован сначала на отсутствующем runner, затем на потерянном HTTP error body (`raw_response=None`); после минимальной реализации оба прошли.

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_go_llm_jury.py tests/test_go_quality_decision.py tests/test_train_go_auxiliary.py -q -p no:cacheprovider
# 56 passed in 1.12s

.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
# 239 passed, 1 skipped in 4.84s
# SKIP tests/test_real_smoke.py: требует ABSA_REAL_SMOKE=1

.\.venv\Scripts\python.exe -m py_compile tools/run_go_llm_jury.py tools/evaluate_go_quality_review.py tools/train_go_auxiliary.py tests/test_go_llm_jury.py
# exit 0
```

Mock coverage: exact structured parsing, wrong/missing ID, invalid/extra answers, base agreement, Q8 majority tie-break, failed arbitration, Q4 HTTP error body/hash, no fallback, deterministic rerun, LLM-only CSV columns, evaluator mode-laundering rejection и decision hash.

Два фактических runner invocation завершились exit 0. Второй сохранил exact HTTP 400 bodies. Отдельная artifact assertion проверила 48 response records, 24 exact Q4 errors, 24 valid RU-JEV answers, отсутствие Q8, 24 CSV rows, все manifest artifact hashes и recomputed evaluator equality: **PASS**. Повторный evaluator CLI с `--evaluation-mode llm_judged` создал byte-identical decision; совпадение SHA-256 подтверждено. `git` в среде недоступен, поэтому финальная changed-file область проверена прямым чтением и full suite, а не `git diff`.

## OUTPUTS (external only)

- [quality-review-llm.csv](<C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary\quality-review-llm.csv>) — LLM fields, без `human_*` columns; conservative unresolved values.
- [quality-decision.json](<C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary\quality-decision.json>) — deterministic evaluator decision.
- [quality-decision.replay.json](<C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary\quality-decision.replay.json>) — независимый повторный evaluator output, byte-identical основному decision.
- [jury-responses.jsonl](<C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary\jury-responses.jsonl>) — prompts, raw structured responses/errors, hashes, revisions.
- [jury-decisions.jsonl](<C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary\jury-decisions.jsonl>) — per-row resolution и response-hash links.
- [jury-manifest.json](<C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary\jury-manifest.json>) — model/input/artifact hashes и run counts.

## BLOCKERS / LIMITATIONS

1. **Exact runtime blocker:** установленный official Ollama `0.40.17` сообщает, что `nimble:9b-q4_K_M` `does not support chat`; это воспроизводится без structured schema. Для полноценного jury нужен runtime, поддерживающий `/api/chat` для той же pinned Q4, либо отдельное пользовательское изменение протокола. Подмена Q4 на SystemOne или другую модель не выполнялась.
2. Majority и Q8 arbitration на фактических rows не проверены, потому что Q4 invalid. Q8 проверен только mock calls и digest preflight, не фактическим inference.
3. RU-JEV votes не объединялись в самостоятельный quality verdict. Нельзя интерпретировать conservative 0/24 как плохой dataset, translation или model quality.
4. Это не human verification, не statistical corpus estimate и не ABSA evaluation. Независимый reviewer jury ещё должен проверить evidence до любого full training.
5. Legacy trainer по-прежнему recomputes human-mode decision и поэтому fail-safe отклонит LLM review/decision. Разрешение LLM-gated training потребует отдельного явного изменения после independent review; в этой задаче оно не выполнялось и training не запускался.
