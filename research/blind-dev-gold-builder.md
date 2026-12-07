# R9 blind document-level gold builder (task-113)

## STATUS

**DONE: stdlib builder + synthetic/schema/benchmark verification.** Создан отдельный builder для преобразования уже импортированных blind aspect partitions в document-level `gold.jsonl`, совместимый с `schemas/gold.schema.json` и существующим benchmark. Фактический dev-v2 gold не создавался: human labels всё ещё отсутствуют. Actual P2/quality evaluation, inference, training, split/locked operations не запускались. Raw pools, human files, production source/config/schema и существующий P2 baseline не изменялись.

## CHANGES

- `tools/build_blind_dev_gold.py` — новый stdlib-only builder и CLI.
- `tests/test_blind_dev_gold.py` — synthetic fixtures и regressions через public `build_gold(...)`, CLI и существующий `run_benchmark(...)`.
- `research/blind-dev-gold-builder.md` — этот report.

### Public seam / CLI

```python
build_gold(
    candidates_path, human_verified_path, adjudication_queue_path,
    rejected_aspects_path, aspect_review_queue_path, output_dir,
)
```

```powershell
.\.venv\Scripts\python.exe tools/build_blind_dev_gold.py `
  --candidates '<path>\candidates.jsonl' `
  --human-verified '<path>\human-verified.jsonl' `
  --adjudication-queue '<path>\adjudication-queue.jsonl' `
  --rejected-aspects '<path>\rejected-aspects.jsonl' `
  --aspect-review-queue '<path>\aspect-review-queue.jsonl' `
  --output-dir '<empty-output-dir>'
```

Success: exit `0`, deterministic `gold.jsonl` + `manifest.json`, manifest JSON в stdout. Validation error: exit `1`, structured JSON в stderr. Unresolved input даёт `status=INCOMPLETE`, `error.code=gold_build_incomplete`; остальные ошибки дают `ERROR/gold_build_error`. Все проверки завершаются до создания output directory и записи gold.

### Contract

1. Candidate `document_id` и каждый `(document_id, aspect_id)` уникальны; IDs/labels непустые. Есть хотя бы один document, ровно 12 theme candidates на document. Entity input candidates должны быть detected (`status=mentioned`); undetected entity candidate отклоняется.
2. Ключи candidate `mentioned` aspects должны быть **точным disjoint union** ключей четырёх imported partitions. Duplicate внутри partition, cross-partition duplicate, missing/unexpected key и duplicate candidate IDs останавливают build без outputs. Ни один raw reviewed key не пропускается.
3. Непустые `adjudication-queue.jsonl`/`aspect-review-queue.jsonl`, а также `needs_adjudication=true`, `aspect_valid=needs_review` или `needs_review=true` в других partitions дают structured `INCOMPLETE` с unresolved keys. Gold и manifest не создаются.
4. Accepted rows требуют `aspect_valid=accepted`, `needs_adjudication=false`, `locked=false` и canonical `author_emotion_label` из семи классов. Retrieval/source/preannotation fields не используются как fallback. Human label применяется на aspect и все его mentions; deterministic gold confidence равна `1.0`, `low_confidence=false`.
5. Candidate/annotation `label`, `aspect_type`, `mentions` обязаны совпадать. Для accepted evidence проверяются integer spans, containment aspect span в sentence context и exact quotes против **candidate text**. `sentence_span/sentence_quote` становятся gold `opinion_span/opinion_quote`; mention IDs детерминированы `m0001`, `m0002`, ... в исходном mention order.
6. По уточнению lead rejected entity **не исключается** из gold aspects: rejected entity и rejected theme сохраняются как `status=not_mentioned`, `emotion=null`, `mentions=[]`. Это не принятие аспекта как gold-mentioned; сохранение rejected entity ID позволяет существующему benchmark учесть его prediction как FP. Неизменные not-mentioned themes получают то же negative представление.
7. Gold document содержит только `document_id` и `aspects`: top-level `text` запрещён текущим gold schema (`additionalProperties=false`). Candidate text используется для exact span/quote validation, но не сериализуется. Documents/aspects сортируются по IDs; JSON keys сортируются, UTF-8 без BOM, compact separators, LF.
8. Manifest содержит accepted/rejected/rejected-type/not-mentioned/document/aspect/mention counts, семиклассовый `class_distribution` по accepted aspects, SHA-256 всех пяти inputs и `gold.jsonl`. Зафиксированы `single_annotator=true`, `agreement=NOT_AVAILABLE`, `blind=true`, `dev_pool_only=true`, `opinion_span_method=sentence_context`; split/locked/quality/P2 flags равны false.

## TESTS / RESULTS

TDD red до создания module:

```text
ModuleNotFoundError: No module named 'tools.build_blind_dev_gold'
```

Дополнительный boundary red выявил empty candidate package и blank label; после minimal validation оба случая стали зелёными. Все fixtures и predictions синтетические, реальные pools/human labels не читались builder tests.

Покрыто:

- complete multi-mention gold и валидация каждым gold JSON Schema;
- accepted human emotion/evidence, rejected theme/entity и unchanged themes;
- exact key partition, unique IDs, duplicate/missing/unexpected/cross-partition keys;
- unresolved adjudication/review queues и спрятанные unresolved flags → structured `INCOMPLETE`, outputs отсутствуют;
- отсутствие retrieval/prelabel fallback, exact candidate-text quote validation;
- deterministic rerun: byte-identical gold/manifest и неизменные input hashes;
- **существующий benchmark regression:** synthetic prediction rejected `entity.fake` даёт exact detection `support=3`, `predicted=1`, `tp=0`, **`fp=1`**, `fn=3`. Это synthetic benchmark unit regression, не actual P2 evaluation.

Фактически выполнено:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_blind_dev_gold.py -q -p no:cacheprovider
# 19 passed in 0.28s

.\.venv\Scripts\python.exe -m py_compile tools/build_blind_dev_gold.py tests/test_blind_dev_gold.py
# exit 0

Remove-Item Env:ABSA_REAL_SMOKE -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
# 179 passed, 1 skipped in 4.21s
# SKIPPED tests/test_real_smoke.py: set ABSA_REAL_SMOKE=1 for local q4_K_M inference
```

Skip — ожидаемый opt-in real-inference test; он специально не включался. Git executable недоступен, поэтому `git status/diff` не выполнялись; scoped files и tests проверены напрямую.

## BLOCKERS / residual risks

- **Tooling blockers: нет.** Фактический blind dev gold заблокирован только отсутствием human annotations; builder не должен запускаться как PASS до разрешения всех review/adjudication rows.
- Для реального запуска использовать пустой output directory. Validation failure ничего не записывает, но не удаляет ранее существовавший gold; несколько file writes не образуют транзакцию при внешнем I/O failure.
- Confidence `1.0` обозначает deterministic accepted human gold, не model calibration. Agreement остаётся `NOT_AVAILABLE` для single-annotator protocol.
- Builder не добавляет новые aspects, которых нет в candidates, и не превращает rejected rows в positive gold. Actual P2 quality/class-yield можно оценивать только после реального human-labelled gold отдельной явной задачей.
