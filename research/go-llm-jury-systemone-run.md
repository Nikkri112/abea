# Go auxiliary LLM-jury: SystemOne transport и фактический run (task-129)

Дата: 2026-11-28.

## STATUS

**DONE — Q4/Q8 переведены на official `/v1/systemone`, фактический 24-row run и deterministic decision сохранены. Один Q8 arbitration остаётся unresolved после bounded retries.**

Это не fallback и не подмена моделей: Q4/Q8 names и pinned digests совпадают с task-128. Все judges используют structured SystemOne choice questions `source_id`, `label_correct`, `translation_ok`; `/api/chat` не вызывается.

**Важное ограничение semantics:** текущий сохранённый prompt спрашивает `dominant emotion`. После run подтверждено, что официальный dataset contract является multi-label/`emotion present`. Поэтому этот decision является фактическим результатом именно текущего prompt, **не окончательным quality verdict для intended protocol**. Prompt в task-129 больше не запускался и не изменялся; требуется отдельная задача на `emotion present` с теми же thresholds.

Training не запускался; `training_allowed=false`, `training_run=false`, human verification и statistical/model quality claims отсутствуют.

## CHANGES

[Runner](tools/run_go_llm_jury.py):

- Q4 и Q8 используют `POST http://127.0.0.1:11434/v1/systemone`; RU-JEV продолжает использовать official server на отдельном endpoint.
- Общий prompt builder создаёт ровно три non-empty structured `choice` criteria maps. Q8 получает conflicting base votes и вызывается только при валидном base conflict.
- Preflight, exact Q4/Q8 digest checks, pinned RU-JEV revision, response model/ID/yes-no validation, majority и conservative unresolved не изменены.
- Transport failures (`HTTP >=500`, network/HTTP transport) получают не более трёх attempts на **той же модели и byte-identical prompt**. HTTP 4xx, malformed responses и wrong/missing IDs не retry.
- Каждый response record сохраняет все attempts, raw structured responses/errors и recorded response hashes. Никакого fallback model нет.

[Tests](tests/test_go_llm_jury.py) добавляют SystemOne-only endpoint/criteria assertions, отсутствие `/api/chat`, actual Q8 mock arbitration, transient same-request recovery и persistent third-attempt conservative failure.

## Фактические observations

| Fact | Result |
|---|---:|
| Review rows | 24 |
| Q4 valid structured votes | 24/24 |
| Original RU-JEV valid structured votes | 24/24 |
| Q8 conflicts / valid votes | 13 / 12 |
| Response records | 61 |
| Actual HTTP attempts, включая retries | 68 |
| Q8 records, восстановленные после transient failure | 4 |
| `needs_review=yes` | 1 |
| Overall `label_correct` | 14/24 = 0.583333 |
| Overall `translation_ok` | 24/24 = 1.0 |
| `disgust.label_correct` | 5/12 = 0.416667 |
| Decision / training allowed | FAIL / false |

Per-field resolution facts:

- `label_correct`: 11 base agreements, 12 Q8 arbitrated majorities, 1 unresolved arbitration;
- `translation_ok`: 20 base agreements, 4 Q8 arbitrated majorities, unresolved нет;
- `needs_review`: 23 `no`, 1 `yes`.

Failed gates: `overall.label_correct` (`0.583333 < 0.75`) и `class.disgust.label_correct` (`0.416667 < 0.50`). Overall translation и остальные per-class gates прошли pre-registered thresholds. Это наблюдения текущего `dominant` prompt, не вывод об intended `emotion present` labels.

### Remaining runtime error

`source_id=edy84ch`: Q8 получил три HTTP 500 с llama-server/CUDA process termination (`0xc0000409`, shared object initialization failure). Все three same-model/same-prompt attempts и error bodies/hashes сохранены. Label resolution стал conservative `no` + `unresolved_arbitration`; translation остался base-agreement `yes`; row явно имеет `needs_review=yes`.

Первый SystemOne run до retry сохранил 54/61 valid responses. Bounded retry в финальном run увеличил результат до 60/61; повторные transient failures не скрыты и находятся в `attempts` четырёх успешных Q8 records.

## Прежний `/api/chat` blocker сохранён

До overwrite первый task-128 run был скопирован с hash verification в [api-chat-blocker](<C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary\api-chat-blocker\preservation-manifest.json>). Там сохранены 24 exact HTTP 400 responses: `nimble:9b-q4_K_M does not support chat`, prompts, conservative decision и model revisions.

Первый SystemOne run с семью transient unresolved также сохранён отдельно в [systemone-transient-attempt-1](<C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary\systemone-transient-attempt-1\preservation-manifest.json>).

## TESTS / RESULTS

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_go_llm_jury.py tests/test_go_quality_decision.py tests/test_train_go_auxiliary.py -q -p no:cacheprovider
# 58 passed in 3.12s

.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
# 241 passed, 1 skipped in 5.55s
# SKIP tests/test_real_smoke.py: требует ABSA_REAL_SMOKE=1

.\.venv\Scripts\python.exe -m py_compile tools/run_go_llm_jury.py tests/test_go_llm_jury.py
# exit 0
```

TDD RED зафиксирован на старом Q4 `/api/chat` endpoint, затем на отсутствующем transient retry. При реализации persistent-failure test обнаружил terminal-loop bug; после возврата final invalid record на третьей попытке весь focused/full suite прошёл.

Фактический retry-run завершился exit 0. Evaluator CLI replay с `evaluation_mode=llm_judged` byte-identical основному decision. Независимое recomputation из raw records подтвердило:

- 61 response, 60 valid, точные judge counts и 13 Q8-only-conflict calls;
- request hashes, response-hash links, source IDs, yes/no values и model identities;
- majority/conservative resolution каждой row и точное соответствие CSV;
- evaluator equality, canonical decision hash и все manifest artifact hashes;
- hashes прежнего preserved `/api/chat` evidence.

Response body hashes были записаны при получении HTTP bytes. Независимая проверка не предполагает, что parsed JSON можно сериализовать обратно в исходный HTTP byte order; она проверяет наличие и consistency recorded hashes. Request/artifact/decision hashes пересчитаны полностью.

Protected `train.jsonl`, исходный `quality-review.csv` и исходный `manifest.json` не изменились. Production `src/` и pools не изменялись.

## OUTPUT PATHS (external only)

Текущий SystemOne run:

- [quality-review-llm.csv](<C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary\quality-review-llm.csv>)
- [quality-decision.json](<C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary\quality-decision.json>)
- [quality-decision.replay.json](<C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary\quality-decision.replay.json>)
- [jury-responses.jsonl](<C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary\jury-responses.jsonl>) — prompts, all attempts, raw structured responses/errors, hashes, revisions.
- [jury-decisions.jsonl](<C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary\jury-decisions.jsonl>)
- [jury-manifest.json](<C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary\jury-manifest.json>)

## BLOCKERS / LIMITATIONS

1. **Protocol semantics follow-up:** необходимо отдельно заменить `dominant emotion` на `emotion present` в prompts и повторно выполнить jury без изменения thresholds. До этого текущие label counts нельзя выдавать за финальную проверку intended source labels.
2. **Один unresolved Q8:** `edy84ch` имеет persistent CUDA/llama-server HTTP 500 после трёх attempts. Conservative resolution сохранён; это не human judgment и не разрешение training.
3. Результат не является human verification, statistical corpus estimate, ABSA evaluation или model-quality claim. Независимый reviewer evidence необходим до любого full training.
4. Legacy trainer продолжает recompute human-mode decision и fail-safe блокирует LLM-mode inputs. Никакого training или trainer-mode expansion в task-129 не выполнялось.
