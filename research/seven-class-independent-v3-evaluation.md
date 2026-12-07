# Independent natural-v3 candidate evaluation (task-153)

Дата: 2026-11-29.

## STATUS

**DONE — evaluation protocol COMPLETE; seven-class acceptance FAIL для P2 document и majority.**

- Frozen natural-v3 pool: 50 documents, 108 mentioned candidates, 699 total aspect keys; zero exact/normalized/ID/near overlaps подтверждены pool manifest.
- Production predictions выполнены последовательно: **P2 sentence → P2 document → P3 document**. Затем создан только frozen offline majority; новые variants, training и reserve data не использовались.
- Blind judge: RU-JEV primary для всех строк до Q8 audit; 70 primary resolutions, 38 Q8 fallbacks, **0 unresolved**. Gold COMPLETE, `evaluation_mode=llm_judged`, `human_verification=false`.
- Ровно один benchmark CLI и один acceptance CLI для каждого из P2 document и majority. Оба benchmark exit 0; оба acceptance exit 1 с наблюдаемым **FAIL**: `class_support`, `macro_f1`, `per_class_f1`.
- Это не human-verified quality claim и не production PASS. Кандидаты, параметры и gold после результатов не менялись.

External root: [seven-class-independent-v3-natural-eval](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-independent-v3-natural-eval>).

## FROZEN INPUTS AND PROTOCOL

Pool: [seven-class-independent-v3-natural](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-independent-v3-natural>).

| Frozen artifact | SHA-256 |
|---|---|
| `candidates.jsonl` | `fe0bedc90cc309a38589435821f83b30720447821cd778ed49ce9816535f823c` |
| `annotation-rows.jsonl` | `ae0ab1ff989a1842949ea8445a90e74070059028919680186c13bda9d634d085` |
| `manifest.json` | `34aecffc8d019981d89e4cb8d2714467c4ab576fa55798bd4ec38266d0a45cca` |
| Pool `SHA256SUMS` | `15934fb2d6dc1499ae569abb9ec7dc82deaf281eda84d9fa69d80f755933b6ff` |
| Sanitized `input.jsonl` | `a0c2c8e604632d5e2f34ec537dca7c5ccef07b49c3d7240555339b2425d414e2` |
| Pre-result `protocol.json` | `cfda572711ca0ae66a6444a13c560336e2b35ca3f5fe240979b77bc602f3ab52` |

Общие inference parameters: `nimble:9b-q4_K_M`, digest `d99f22c363cea449151cc473887de081b98ca98e8a29b1a8710e09da916f2c79`, Q4_K_M, local Ollama, timeout 180 s, `dedup_entities=true`. P2 sentence использует default P2/sentence; P2 document — P2/document; P3 document — opt-in `p3-document`/document. Production/config не редактировались.

[protocol.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-independent-v3-natural-eval/protocol.json>) записан до predictions. [predictions-seal.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-independent-v3-natural-eval/predictions-seal.json>) и [provenance.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-independent-v3-natural-eval/provenance.json>) подтверждают порядок и неизменность 19 protected input/source/config hashes.

### Prediction evidence

| Variant | Наблюдаемый run result | Predictions SHA-256 |
|---|---|---|
| P2 sentence | Один inference; wrapper упал только при последующей записи run-meta; artifact validation PASS | `4babf69bc69f06c8ad48ff82bb5f2fe960de0bb74543afd679674792301e3024` |
| P2 document | exit 0, wall 86,612.672 ms | `6d18ae90a77a9b517b95d35950b45f8d953b9c2246b0276dcff703ce2afba32d` |
| P3 document | exit 0, wall 105,046.005 ms | `bc0ef53fa9cf0fe8e5eb6428a41d99d4cc6d231ce99bce0dbfd2253efd3f43c1` |
| Offline majority | Новый inference отсутствует; 108 majority, 0 all-distinct fallback | `e653fe0cfd01f4aa6149032af96943180037f45ce6aa76d6dbb188b5fbb73e0f` |

Каждый prediction set прошёл output schema, 50/50 ID/order, 699 exact aspect keys, 108 mentioned keys, CSV/JSONL и candidate text/status/aspect/span/quote validation. Три набора также имеют одинаковые non-emotion signatures. P2 sentence **не перезапускался**: Windows PowerShell 5.1 не принял `utf8NoBOM` при записи метаданных после inference. Поэтому его exact process exit/wall time записаны как `NOT_CAPTURED_WRAPPER_ERROR`/null, а не выдуманы; сохранённые predictions/CSV/log валидны и sealed. Подробности: [P2 sentence run-meta](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-independent-v3-natural-eval/p2-sentence/run-meta.json>).

### Frozen offline majority

Порядок voters: P2 document, P3 document, P2 sentence. Label с ≥2 votes выбран; при all-distinct — P2 document. Confidence = arithmetic mean supporters выбранной метки; fallback использует только P2 document confidence. `low_confidence` пересчитан с frozen threshold 0.60. Gold до aggregation не читался.

Все 108 строк решены большинством; all-distinct fallback не понадобился. [decisions.jsonl](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-independent-v3-natural-eval/majority/decisions.jsonl>) SHA-256 `0630dd8578e385233fba8d2fc33cda3e9c17a1adb1ce8da0280bf7cf1a357135`. Majority `elapsed_ms` — сумма трёх constituent document latencies, **не измеренная online wall time** трёхcalls ensemble.

## BLIND JUDGE AND GOLD

Primary: official `ru-jev-v1.3`, revision `526577b4d3643b6c4796f753d76b8a197d7868b7`, server revision `6dc3c2d2d5597b7de8e60d78ee6c4d063385fcce`, CPU, `biases={}`, `max_len=256`. Audit: `nimble:9b`, Q8_0, digest `6aa3fde96874d5d9f03306e795016e232610aaa5f19efcb107bf9311c712ccd9`.

| Fact | Result |
|---|---:|
| Reviewed rows | 108 |
| Primary / Q8 fallback / unresolved | 70 / 38 / **0** |
| Responses / valid / records with errors / attempts | 404 / 404 / 0 / 404 |
| Primary aspect/emotion responses | 108 / 80 |
| Q8 aspect/emotion responses | 108 / 108 |
| Accepted / rejected | 108 / 0 |
| Gold documents / total aspects | 50 / 699 |

Все primary records предшествуют всем Q8 records. Judge prompt state содержит только document/aspect evidence; predictions не передавались. Majority predictions hash помещён в sequence seal, но файл не парсился в prompts. Q8 fallback допустим только после primary `needs_review`. Rejected не подменяется neutral; unresolved дал бы INCOMPLETE. Наблюдаемых rejected/unresolved нет, rejected behavior дополнительно покрыт synthetic tests.

Gold: [gold.jsonl](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-independent-v3-natural-eval/gold/gold.jsonl>), SHA-256 `79611d33b1fd60c6a8600e8d29a3489714f69150d20e9bff259f5ec0c665519d`. Полные model/input/artifact hashes: [judge-manifest.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-independent-v3-natural-eval/judge/judge-manifest.json>) и [gold-manifest.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-independent-v3-natural-eval/gold/gold-manifest.json>).

**Audit limitation:** на 70 comparable rows aspect agreement 70/70, но emotion agreement только **3/70 = 0.042857**. Это LLM audit agreement, не human inter-annotator agreement. Q8 audit и Q4 candidates принадлежат одной base family, поэтому Q8 не является independent-family validation.

## RESULTS

Gold support: joy 27, sadness 2, fear 1, anger 1, surprise **0**, disgust 38, neutral 39. Macro-F1 ниже — supported macro по шести классам с ненулевым support; zero-support класс не подменяется нулём в average.

| Metric | P2 document | Majority |
|---|---:|---:|
| Emotion accuracy | 35/108 = 0.324074 | 35/108 = 0.324074 |
| Supported macro-F1 (6 classes) | 0.134684 | **0.137714** |
| Point delta majority − P2 document | — | +0.0030303030 |
| ECE, 10 bins / support | 0.500080 / 108 | 0.503240 / 108 |
| Neutral false-emotion, gold neutral → non-neutral | 7/39 = 0.179487 | 7/39 = 0.179487 |
| Aspect exact / overlap F1 | 1.000000 / 1.000000 | 1.000000 / 1.000000 |
| Prediction coverage | 96/108 = 0.888889 | 96/108 = 0.888889 |
| Latency p50 / p95, ms | 1,338.833 / 3,506.496 | 4,047.523 / 12,967.098 |
| Latency support | 50/50 | 50/50 |
| **Acceptance** | **FAIL** | **FAIL** |

### Per-class results

| Class | Gold support | P2 document F1 | Majority F1 |
|---|---:|---:|---:|
| joy | 27 | 0.114286 | 0.114286 |
| sadness | 2 | 0.000000 | 0.000000 |
| fear | 1 | 0.000000 | 0.000000 |
| anger | 1 | 0.181818 | 0.200000 |
| surprise | **0** | NOT_AVAILABLE | NOT_AVAILABLE |
| disgust | 38 | 0.000000 | 0.000000 |
| neutral | 39 | 0.512000 | 0.512000 |

Majority имеет тот же accuracy и лишь +0.003030 supported macro-F1 point delta, при немного худшем ECE. Это **не подтверждённое improvement**: paired CI недоступен, а оба результата далеки от порогов.

### Acceptance gates

| Gate | P2 document | Majority |
|---|---|---|
| Schema/document/aspect ID alignment | PASS | PASS |
| Canonical seven classes | PASS | PASS |
| Every class support ≥1 | **FAIL: surprise=0** | **FAIL: surprise=0** |
| Macro-F1 ≥0.70 | **FAIL** | **FAIL** |
| Every class F1 ≥0.50 | **FAIL** | **FAIL** |
| Latency p95 ≤60,000 ms и support 50/50 | PASS | PASS |

### Paired document bootstrap CI

Frozen configuration: 1000 iterations, seed 2027, document resampling, 2.5/97.5 percentiles, no strict-CI gate. P2 document acceptance сравнивает P2 document с самим собой (point delta 0); majority acceptance сравнивает majority с тем же frozen P2 document.

**Valid=0, discarded=1000 для обоих.** `surprise` отсутствует в каждом resample (1000/1000); дополнительно отсутствовали anger в 371, fear в 345 и sadness в 151 resamples. Поэтому candidate macro-F1 CI, P2 macro-F1 CI и paired delta CI сохранены как `null`/NOT_AVAILABLE, а не нули или альтернативный post-hoc interval. Majority point delta `+0.0030303030` остаётся descriptive.

Полные reports: [P2 acceptance](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-independent-v3-natural-eval/p2-document/seven-class-acceptance.json>) и [majority acceptance](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-independent-v3-natural-eval/majority/seven-class-acceptance.json>).

## COMMANDS AND TESTS

Exact argv, timestamps, exit codes и wall times сохранены в variant `run-meta.json`, [judge-run-meta.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-independent-v3-natural-eval/judge-run-meta.json>), [gold-run-meta.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-independent-v3-natural-eval/gold-run-meta.json>) и [metrics-run-meta.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-independent-v3-natural-eval/metrics-run-meta.json>).

Выполненные стадии:

1. Три `.venv\Scripts\absa-emotion.exe analyze` с frozen flags выше; P2 document/P3 document exit 0, P2 sentence artifact PASS при задокументированном wrapper incident.
2. `.venv\Scripts\python.exe <external-root>\offline_eval.py majority` — exit 0, 108 majority/0 fallback; synthetic self-check majority и all-distinct fallback PASS.
3. `.venv\Scripts\python.exe -m tools.run_llm_judged_reserve_eval judge ...` — exit 0, COMPLETE, 108 rows/0 unresolved.
4. `.venv\Scripts\python.exe -m tools.run_llm_judged_reserve_eval build-gold ...` — exit 0, COMPLETE.
5. Один `absa-emotion.exe benchmark` для P2 document и один для majority — оба exit 0; independent `evaluate(...)` exact object equality с каждым saved report PASS.
6. Один `tools/seven_class_acceptance.py` для каждого candidate с frozen thresholds/bootstrap — оба exit 1, observed FAIL; не перезапускались.
7. `.venv\Scripts\python.exe -m pytest tests/test_llm_judged_reserve_eval.py tests/test_seven_class_acceptance.py tests/test_benchmark.py -q` — **26 passed in 1.06 s**, exit 0.
8. Final [SHA256SUMS](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-independent-v3-natural-eval/SHA256SUMS>) — независимо перепроверен post-seal: **53/53 hashes PASS**. Temporary RU-JEV server остановлен; listener отсутствует.

Full pytest suite: **NOT RUN** — repo production/test code не менялся; выполнен risk-matched focused suite и фактические artifact/metric recalculations.

## OUTPUTS / HASHES

| Evidence | SHA-256 |
|---|---|
| P2 document benchmark | `62eb3ea8717f0452d196069b1b411f5aa77fc9a8fe198390fccc2abd926dfd68` |
| P2 document acceptance | `fec941339b1c3ce0a95a07df423b2b13d5119930ac4329466b087b84b812742e` |
| Majority benchmark | `9e92195e749ae4941c13fefdd40f883bc7a27d1cc39a57c3f0b5feffe996de1c` |
| Majority acceptance | `4f119ef22eb1ca68ca78c1dcaa47044d8886f661b5bc2c5e1d24da196748d341` |
| Judge responses | `8d5426b7f7514e8df96e9630f091e7b0da8c90241fcf364408b75b9451a472fc` |
| Judge judgments | `8dba24f599431eac8d593e33738c06fd312ef00dead319fa30b5dbecb67ee814` |
| [evaluation-summary.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-independent-v3-natural-eval/evaluation-summary.json>) | `3bbd948e4aec44efa2d62d67fe6440de76c2c03af15a179b8778ffa4258d8ff1` |
| [final-validation.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-independent-v3-natural-eval/final-validation.json>) | `2951efa190dbbea5640490454a0bfd69c09f903de3ad6d85c2e1dd2715d328c0` |
| [provenance.json](<C:/Users/nikki/AppData/Local/absea-emotion/cache/seven-class-independent-v3-natural-eval/provenance.json>) | `0bb74c88719ba18d56444889216a4b03daacc202ab8a36904e9d7ceea5bb2cd4` |
| External `SHA256SUMS` | `aa90257dbc2ad6868934c1b709620dad4a80da92b053b9224fad57754d3f2d6f` |

## CLAIMS / BLOCKERS / LIMITS

**Execution blockers после завершения: нет. Quality verdict: FAIL.** Сохранённый P2 sentence timing metadata gap не мешает оценке sealed artifact, но ограничивает operational run provenance.

Поддерживается только узкий claim: на этом конкретном natural-v3 LLM-judged reference P2 document и majority не проходят predefined seven-class acceptance; majority даёт лишь небольшой descriptive point delta без CI. Human-labeled accuracy, устойчивое улучшение и production readiness не установлены.

Остаточные ограничения:

1. Gold не human-verified; 38/108 разрешены Q8 fallback, comparable emotion agreement 3/70 крайне низок, Q8/Q4 одна base family.
2. `surprise=0`; anger/fear по 1, sadness 2. Class estimates нестабильны, all-seven support отсутствует, paired CI NOT_AVAILABLE.
3. Все 108 candidates accepted, gold spans происходят из candidates. Aspect F1=1.0 не измеряет open aspect-discovery recall.
4. RU-JEV official runtime имеет `max_len=256`; full document input подвергается его fixed truncation behavior.
5. Majority latency — сумма трёх сохранённых constituent runs, не online wall benchmark. Реальная стоимость — три классификации на аспект.
6. Real judging выполнен один раз; repeated-run variability не измерялась. Reserve/training, tuning, threshold selection, новые variants и post-result gold/candidate edits не выполнялись.
