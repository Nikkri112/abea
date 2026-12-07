# ABSA-Emotion-RU — MVP release 0.1.0

**Статус:** `COMPLETED_USER_ACCEPTED_WITH_QUALITY_GAP`  
**Дата freeze:** 2026-11-25  
**Назначение:** локальный personal-research пайплайн аспектно-ориентированной классификации эмоций в русскоязычных новостях через Ollama System One.

## Runtime

| Компонент | Версия / digest |
|---|---|
| Python | 3.12.10, изолированный `.venv` |
| Ollama | 0.40.17, `127.0.0.1:11434` |
| `nimble:9b-q4_K_M` | digest `d99f22c363ce449151cc473887de081b98ca98e8a29b1a8710e09da916f2c79` |
| `nimble:9b` (Q8_0) | digest `6aa3fde96874d5d9f03306e795016e232610aaa5f19efcb107bf9311c712ccd9` |
| Production prompt | P2, выбран на disjoint dev-set; frozen до единственной held-out evaluation |

## Возможности

- CLI `absa-emotion analyze` для JSONL/CSV batch.
- 12 тематических аспектов + detected entity-aspects из версионированного словаря.
- 7 author-evaluation emotions: `joy`, `sadness`, `fear`, `anger`, `surprise`, `disgust`, `neutral`.
- Exact aspect/opinion spans, original-text offsets и quotes.
- Raw HTTP `/v1/systemone`, retry ×3, exponential backoff + jitter, fail-fast.
- Canonical JSONL aggregate + flattened CSV mention view.
- Versioned input/output/gold JSON Schemas и benchmark runner.
- Strict local endpoint; runtime не скачивает модели и не обращается к cloud API.

## Проверка

```powershell
.\.venv\Scripts\python.exe -m pytest -q
# 33 passed, 1 skipped

$env:ABSA_REAL_SMOKE='1'
.\.venv\Scripts\python.exe -m pytest -q
# 34 passed

.\.venv\Scripts\python.exe -m pip check
# No broken requirements found
```

## Измеренные результаты

| Метрика | Q4 baseline | Q4 P2 final | Q8 baseline |
|---|---:|---:|---:|
| Aspect exact / overlap F1 | 0.873786 / 1.000000 | 0.873786 / 1.000000 | 0.873786 / 1.000000 |
| Emotion accuracy | 0.564356 | **0.722772** | 0.594059 |
| Emotion macro-F1 | 0.433193 | **0.512858** | 0.456696 |
| ECE ↓ | 0.210947 | **0.137150** | 0.257487 |
| Coverage | 0.712871 | **0.851485** | 0.742574 |
| p95 / document | 3.66–4.64 s | **3.61 s** | 5.59 s |

SLA `p95 ≤ 60 s/document`: **PASS**. Q4 3-run normalized determinism: **50/50 documents exact**.

## Принятый known gap

- Emotion macro-F1 P2 = **0.512858**, целевой `≥0.70` не достигнут.
- Пользователь явно выбрал зафиксировать текущий MVP с этим gap.
- Текущий held-out набор заморожен и не должен использоваться для дальнейшего prompt tuning.
- Следующая quality iteration требует нового independent dev/eval protocol, положительных примеров emotion classes и/или сравнения альтернативного JEV decision front-end.
- На held-out support только `neutral=91`, `anger=7`, `joy=3`; четыре класса имеют zero support.
- Exact dictionary matching не покрывает неизвестные сущности/падежные формы; opinion span — sentence-context approximation.

## Ключевые артефакты

| Файл | SHA-256 |
|---|---|
| `pyproject.toml` | `023b464b07014ec824c32608405c4c984c3eadf6ae3f0ebaca0d2ffd647f3fe3` |
| `README.md` | `a849165dc376561ef2f7fd6ecf8878af7845e93534924193259be21bb37b944b` |
| `src/absa_emotion/systemone.py` | `9006c1eec50ecef9f20d4b56b63bff9686dc595a895fe89a3cdc6cfdb04f3ae1` |
| `schemas/input.schema.json` | `2388fcb3a661bab34f4b57d423cb60e86ddc698fa92f0e6144b7ea24feef0fa0` |
| `schemas/output.schema.json` | `bf040e65da49838d81d927959eabb2f218d794f06d36538e534df0051c83cec9` |
| `schemas/gold.schema.json` | `9b31f785e22da511b3da0b21206c26f207c50832d431a65760aaee8ac120c340` |
| `config/aspects.json` | `16e24bf3ff6bde9b08c7fc41ed10bcb91cf4466d91876e8fd5b2835e25e4662f` |
| `config/entity_aspects.json` | `a570a3223d01a3978c2d2f569ebfdedece5756e928c55b2bd714b3b833a39a14` |
| `research/q4-q8-independent-review.md` | `d48050e859a6d6c736498e2a5d18805ec3bc77f1d7cfc5a24e055dfb52fdec54` |
| `research/heldout-p2-evaluation.md` | `7b0d7a84a674ec73fc7943584bc4ceb7729e580f2310d25ff86c2a47130b5f6a` |
| `research/final-acceptance-review.md` | `f1bf668fcf6e91a32afec6d0a229dc50486fb633f7fe07c4d6fef757ead065bc` |

Raw news texts, gold annotations, predictions и dataset cache намеренно остаются во внешнем user cache `C:\Users\nikki\AppData\Local\absea-emotion\cache`, а не в project workspace.
