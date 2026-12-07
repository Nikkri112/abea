# Seven-class locked acceptance (task-100)

## STATUS

**DONE — offline acceptance tooling и synthetic verification.** Реализован deterministic CLI для уже сохранённых new-locked gold, candidate predictions и P2 predictions. Inference, обучение, сеть, старый held-out и real-data quality evaluation не запускались. Числа ниже относятся только к synthetic fixtures и не являются результатом качества модели.

## CHANGES

Изменены только три разрешённых файла:

- `tools/seven_class_acceptance.py` — public seam `evaluate_acceptance(...)`, CLI `main(...)`, structured report/gates и paired document bootstrap.
- `tests/test_seven_class_acceptance.py` — 12 synthetic tests для PASS/FAIL/CI, edge cases и CLI determinism.
- `research/seven-class-locked-acceptance.md` — этот contract и observed results.

Production `src`, `config`, README, DELIVERY-PLAN и чужие tools/tests не изменялись. Метрики не продублированы: полный candidate/P2 report получается через `absa_emotion.benchmark.evaluate`; resample macro-F1 и percentiles используют существующие `_emotion_metrics` и `_percentile` из того же benchmark module.

## Input и acceptance contract

CLI принимает три явных JSONL path и output report path. Он не ищет datasets, не выбирает split и не запускает модели.

1. Gold соответствует `schemas/gold.schema.json`; candidate/P2 проходят существующую prediction normalization/validation benchmark.
2. `document_id` уникален в каждом input; множества document IDs у gold/candidate/P2 совпадают точно. В каждом документе aspect IDs уникальны и также совпадают точно.
3. Для seven-class locked gold `mentioned` требует emotion, а `not_mentioned` требует `emotion=null`; таким образом `not_mentioned` не может незаметно дать emotion support.
4. Canonical classes — ровно `joy, sadness, fear, anger, surprise, disgust, neutral`.
5. Любая schema/duplicate/missing/extra ID ошибка возвращает `status=FAIL`, failed gate `schema_and_id_alignment`, structured `error`; candidate/P2/bootstrap в таком early-failure report равны `null`, а не выдуманным метрикам.

Для candidate действуют gates:

| Gate | PASS condition |
|---|---|
| `schema_and_id_alignment` | Все schema и document/aspect ID проверки выше |
| `canonical_classes` | Ровно семь canonical классов в зафиксированном порядке |
| `class_support` | Gold-mentioned support каждого класса `>=50` по умолчанию; `--min-class-support` |
| `macro_f1` | **Point** candidate macro-F1 `>=0.70` по умолчанию |
| `per_class_f1` | F1 каждого класса `>=0.50` по умолчанию; `--min-class-f1` |
| `latency_p95` | Candidate p95 `<=60000 ms` и сохранённый `elapsed_ms` есть у всех locked documents |
| `macro_f1_ci_lower` | Только с `--strict-ci`: candidate absolute macro-F1 CI lower `>=0.70` |

Primary `PASS` определяется point gates, а не CI. `--strict-ci` только добавляет отдельный gate; paired delta CI не является скрытым PASS/FAIL gate. CLI возвращает `0` при PASS и `1` при observed gate/input FAIL. Ошибки разбора CLI arguments обрабатывает `argparse` с кодом `2`.

## Report metrics

Для candidate и P2 сохраняются существующие benchmark reports:

- per-class precision/recall/F1, gold support, predicted (`predicted_support` добавлен как явный alias), TP/FP/FN;
- aspect exact/overlap metrics, emotion accuracy/macro-F1, ECE и confidence bins;
- latency p50/p95 и фактический latency support.

Дополнительно:

- `confusion.matrix[gold][predicted]` с явными `rows=gold`, `columns=predicted`; отсутствующие emotion predictions учитываются отдельно в `confusion.unpredicted[gold]`;
- `neutral_false_emotion.direction = gold_neutral_to_predicted_non_neutral`;
- numerator — только gold neutral aspects с emitted non-neutral prediction; denominator — все gold neutral aspects; unpredicted не считается emitted false emotion;
- при denominator `0` rate равен JSON `null`, а не `0`.

Существующий benchmark sentinel `NOT_AVAILABLE` сохраняется для его undefined metrics. Acceptance не превращает zero-support class F1 в `0.0`.

## Paired document bootstrap

- Unit — целый document, включая все его emotion aspect records.
- Sorted document IDs и `random.Random(seed)`; default seed `2027`, default iterations `1000`.
- На каждой итерации N документов выбираются с replacement. **Один и тот же sampled ID list** применяется к candidate и P2.
- Для каждого valid resample вычисляются candidate macro-F1, P2 macro-F1 и paired `candidate - P2` delta.
- Report содержит absolute candidate CI, absolute P2 CI и paired delta CI; границы — empirical 2.5/97.5 percentiles с существующей линейной интерполяцией benchmark.
- Resample valid только если все семь gold classes имеют support `>0` и обе macro-F1 определены. Resample с отсутствующим классом отбрасывается, а не получает искусственный нулевой F1.
- `resampled`, `valid`, `discarded`, `missing_class_resamples` явно показывают знаменатель CI. Если valid `0`, все CI bounds равны `null`; strict CI gate в этом случае FAIL.
- Если класс отсутствует уже в original gold, original support/per-class gates FAIL. Такой класс не заменяется нулём в bootstrap.

Высокая доля discarded resamples снижает effective CI sample size и должна учитываться при интерпретации; инструмент не скрывает её за requested iteration count.

## Commands

Обычная locked acceptance оценка уже сохранённых artifacts:

```powershell
& '.\.venv\Scripts\python.exe' tools/seven_class_acceptance.py `
  --gold '<new-locked-gold.jsonl>' `
  --candidate '<candidate-predictions.jsonl>' `
  --p2 '<p2-predictions-on-same-documents.jsonl>' `
  --report '<seven-class-acceptance.json>'
```

Optional strict CI и non-default synthetic/support settings:

```powershell
& '.\.venv\Scripts\python.exe' tools/seven_class_acceptance.py `
  --gold '<new-locked-gold.jsonl>' `
  --candidate '<candidate-predictions.jsonl>' `
  --p2 '<p2-predictions-on-same-documents.jsonl>' `
  --report '<seven-class-acceptance-strict.json>' `
  --min-class-support 50 --min-class-f1 0.50 `
  --bootstrap-iterations 1000 --seed 2027 --strict-ci
```

## TESTS / observed results

### Focused acceptance + existing benchmark regressions

```powershell
& '.\.venv\Scripts\python.exe' -m pytest tests/test_seven_class_acceptance.py tests/test_benchmark.py -q -p no:cacheprovider
```

**19 passed in 0.37s.** Из них 12 новых acceptance tests покрывают:

- observed CLI PASS и byte-identical repeated report;
- support gate и original zero-support structured FAIL;
- macro-F1 и configurable per-class F1 FAIL;
- observed high/missing/partial latency FAIL;
- deterministic absolute CI, paired delta CI и различие point PASS / optional strict CI FAIL;
- neutral false-emotion numerator/direction и `null` при zero denominator;
- duplicate/missing document IDs, aspect-ID mismatch и invalid gold status/emotion relation;
- aspect metrics, ECE, confusion и predicted support.

### Full offline suite

```powershell
& '.\.venv\Scripts\python.exe' -m pytest -q -p no:cacheprovider
```

**122 passed, 1 skipped in 2.58s.** Единственный skip — ожидаемый opt-in `tests/test_real_smoke.py` (`ABSA_REAL_SMOKE=1` не задавался); inference не выполнялся.

### Standalone deterministic CLI example

Standalone script был фактически запущен дважды на 14 synthetic documents (2 на класс), perfect saved candidate/P2, `--min-class-support 2 --bootstrap-iterations 40`:

- оба запуска: exit `0`, `{"failed_gates": [], "status": "PASS"}`;
- bootstrap: `valid=14`, `resampled=40`, `discarded=26`;
- candidate point macro-F1 `1.0`, absolute CI `[1.0, 1.0]`;
- paired point delta `0.0`, delta CI `[0.0, 0.0]`;
- оба report SHA-256: `535C890AC68B591FE2E42C5A7AF2425382E11B7476E065AF675E4C4D3D049A1B`.

Temporary synthetic report: `C:\Users\nikki\AppData\Local\Temp\absea-seven-class-acceptance-cli-demo\report.json`. Этот PASS проверяет только инструмент на идеальном synthetic fixture и ничего не утверждает о реальном candidate.

## BLOCKERS / limitations / residual risks

- **Blockers: none для tooling.** Реальные new-locked gold + candidate + P2 artifacts в scope не предоставлялись и не оценивались; поэтому real acceptance verdict отсутствует.
- JSON Schema gold не содержит машинно-проверяемого provenance «new / human locked». Инструмент проверяет только переданные bytes и contract; выбор действительно нового locked input и запрет повторного tuning остаются ответственностью вызывающего протокола.
- Latency — только анализ сохранённых `elapsed_ms`, не новый runtime benchmark. Candidate должен иметь замер для каждого документа; отсутствующие значения не додумываются.
- Bootstrap CI условен на valid resamples с полным seven-class support; при малых/несбалансированных corpora CI может быть `null` или использовать мало valid samples.
- Для переиспользования без production refactor применяются внутренние helpers benchmark (`_emotion_metrics`, `_emotion_prediction`, `_normalize_prediction`, `_percentile`). Их изменение должно сопровождаться запуском acceptance + benchmark regression tests.
