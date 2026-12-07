# Go auxiliary LLM-jury: emotion-present run (task-130)

Дата: 2026-11-28.

## STATUS

**DONE — prompt semantics исправлены на `emotion_present`, фактический 24-row run завершён со 60/60 valid structured responses и новым deterministic decision.**

- `label_correct=yes` означает, что `source_label` является релевантной/присутствующей эмоцией автора в English original; другие эмоции могут быть также present или more salient.
- `neutral=yes` разрешён только при отсутствии явной эмоции; при любой явной эмоции `neutral=no`.
- SystemOne transport, exact pinned models/digests, Q8-only-conflicts, bounded same-model retry и majority/conservative rules сохранены.
- Pre-registered thresholds не изменены: overall label/translation `0.75`, `disgust` и каждый другой reviewed class `0.50`.
- Новый decision: **FAIL** только на `overall.label_correct`; `training_allowed=false`, `training_run=false`.
- Это не human verification, statistical corpus estimate, ABSA evaluation или model-quality claim. Full training не запускался.

## CHANGES

[Runner](tools/run_go_llm_jury.py) получил только semantic/provenance изменения:

1. Удалено требование, чтобы source label был `dominant emotion`.
2. Добавлены explicit present/relevant и multi-emotion/more-salient instructions плюс strict neutral rule.
3. `prompt_semantics=emotion_present` записывается в каждый response record, каждый per-row decision record и top-level manifest.
4. Prompt contract version обновлён до `go-llm-jury-systemone-prompt-v3`; actual runner SHA-256 отличается от historical v2.

[Tests](tests/test_go_llm_jury.py) содержат concrete multi-emotion regression: joy более salient, но disgust также явно присутствует. Проверяются original/source-label transmission, отсутствие dominant requirement, more-salient acceptance, strict neutral rule и semantics metadata. Прежние evaluator/human-mode tests не изменялись и входят в full suite.

## Фактические observations

| Fact | Emotion-present v3 |
|---|---:|
| Review rows | 24 |
| Q4 valid structured votes | 24/24 |
| Original RU-JEV valid structured votes | 24/24 |
| Q8 conflicts / valid votes | 12 / 12 |
| Response records / valid | 60 / 60 |
| Actual HTTP attempts | 61 |
| Retried records | 1, успешно со второй попытки |
| `needs_review=yes` | 0 |
| Overall `label_correct` | 14/24 = 0.583333 |
| Overall `translation_ok` | 24/24 = 1.0 |
| `disgust.label_correct` | 6/12 = 0.50 |
| `surprise.label_correct` | 2/4 = 0.50 |
| `anger.label_correct` | 3/4 = 0.75 |
| `neutral.label_correct` | 3/4 = 0.75 |
| Decision / training allowed | FAIL / false |

Per-field resolution facts:

- `label_correct`: 12 base agreements и 12 Q8 arbitrated majorities;
- `translation_ok`: 20 base agreements и 4 Q8 arbitrated majorities;
- unresolved base/arbitration нет; `needs_review`: 24 `no`.

Единственный transient HTTP 500 произошёл на Q8 `source_id=eevxyn5`; тот же model/prompt со второй попытки вернул valid structured response. Оба attempts, CUDA error body и hashes сохранены. Persistent runtime/contract blockers после финального run нет.

### Сравнение с historical dominant v2

| Observed output | Dominant v2 | Emotion-present v3 |
|---|---:|---:|
| Overall label yes | 14/24 | 14/24 |
| Overall translation yes | 24/24 | 24/24 |
| Disgust label yes | 5/12 | 6/12 |
| Surprise label yes | 3/4 | 2/4 |
| Anger label yes | 3/4 | 3/4 |
| Neutral label yes | 3/4 | 3/4 |
| `needs_review=yes` | 1 | 0 |
| Failed gates | overall label + disgust | overall label |

Это описательное сравнение двух prompt runs, не доказательство quality improvement и не model evaluation. Threshold objects в обоих decisions полностью совпадают.

## Historical preservation / hashes

До overwrite текущий v2 run был скопирован с hash verification в [systemone-dominant-v2](<C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary\systemone-dominant-v2\preservation-manifest.json>). Package содержит `prompt_semantics=dominant`, `historical=true`, raw responses/attempts, CSV, decision/replay и manifest.

Новые v3 response/decision/CSV/decision hashes отличаются от v2. Независимая проверка пересчитала hashes preserved v2 package и подтвердила, что historical bytes не изменились. Текущий [jury-manifest.json](<C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary\jury-manifest.json>) связывает `emotion_present`, prompt v3, runner hash и отдельные hashes всех новых artifacts.

## TESTS / RESULTS

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_go_llm_jury.py tests/test_go_quality_decision.py tests/test_train_go_auxiliary.py -q -p no:cacheprovider
# 59 passed in 3.19s

.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
# 242 passed, 1 skipped in 5.91s
# SKIP tests/test_real_smoke.py: требует ABSA_REAL_SMOKE=1

.\.venv\Scripts\python.exe -m py_compile tools/run_go_llm_jury.py tests/test_go_llm_jury.py
# exit 0
```

TDD RED был зафиксирован на старом `dominant emotion` instruction; после semantic correction и metadata version bump focused/full suite прошли, включая backward-compatible human evaluator tests.

Фактический v3 run завершился exit 0. Evaluator CLI replay с `evaluation_mode=llm_judged` byte-identical новому decision. Independent recomputation из raw records подтвердило:

- 60/60 valid responses, 12 Q8-only-conflicts, 61 HTTP attempt и один documented retry;
- `emotion_present` и present/neutral instructions во всех prompts;
- request hashes, response-hash links, source IDs, yes/no values и model identities;
- majority для каждой row, отсутствие unresolved и точное соответствие CSV;
- evaluator equality, canonical decision hash и все новые manifest artifact hashes;
- threshold equality с v2, различие новых artifact hashes и неизменность historical hashes.

Protected `train.jsonl`, исходный `quality-review.csv` и исходный `manifest.json` не изменились. Production `src/` и pools не изменялись.

## OUTPUT PATHS (external only)

Текущий `emotion_present` run:

- [quality-review-llm.csv](<C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary\quality-review-llm.csv>)
- [quality-decision.json](<C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary\quality-decision.json>)
- [quality-decision.replay.json](<C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary\quality-decision.replay.json>)
- [jury-responses.jsonl](<C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary\jury-responses.jsonl>) — prompts, all attempts, raw structured responses/errors, hashes, revisions, semantics.
- [jury-decisions.jsonl](<C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary\jury-decisions.jsonl>)
- [jury-manifest.json](<C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary\jury-manifest.json>)

Historical: [systemone-dominant-v2/preservation-manifest.json](<C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary\systemone-dominant-v2\preservation-manifest.json>).

## BLOCKERS / LIMITATIONS

1. `overall.label_correct=14/24=0.583333` ниже pre-registered `0.75`, поэтому decision FAIL и training запрещён. Остальные gates прошли на текущем small stratified sample.
2. До full training требуется independent review исправленной semantics и фактического decision. Этот report не является human verification или разрешением training.
3. Результат описывает только 24-row noisy auxiliary sample и не доказывает corpus-level label quality, translation quality, ABSA transfer или model quality.
4. Legacy trainer продолжает recompute human-mode decision и fail-safe блокирует LLM-mode inputs. Trainer mode не расширялся.
