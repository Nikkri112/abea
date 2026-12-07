# RuOpinionNE 400 для NIM-разметки (task-167)

## STATUS

**DONE — создан unannotated NIM input package на 400 документов.** В каждом документе ровно один deterministic exact `Target[0]` aspect. POS/NEG по 200 использованы только для diversity selection и не скопированы в emotion labels. Все 400 `author_emotion_label` пустые.

Использованы только RuOpinionNE-2024 `train.jsonl` и `validation_labeled.jsonl`. Unlabeled `validation.jsonl`/`test.jsonl` не использовались. Source text не изменялся; polarity не преобразовывалась в emotion. NIM/hosted inference, training, split creation и production changes не выполнялись.

## CHANGES

- `tools/build_ruopinionne_nim_pool.py`: standalone offline builder. Повторно использует source-cache/reference loader, NFKC/casefold normalization, SHA256 ranking, character 5-gram Jaccard, `_aspect_id`, `entity_candidates(..., dedup_entities=True)`, `aspect_candidate` и существующий blind CSV exporter.
- `tests/test_ruopinionne_nim_pool.py`: public-builder/artifact tests для exact spans, POS/NEG quotas, ID/exact/normalized/near exclusions, invalid offsets, NIM CSV и deterministic rebuild.
- `research/ruopinionne-400-pool.md`: фактические counts/hashes/limits.
- Production `src`, configs и существующие pools не редактировались.

Selection: документы ранжируются fixed-seed SHA256 внутри POS и NEG; для выбранной polarity берётся первый валидный source-order `Target[0]`; output получает deterministic SHA256 shuffle. Python PRNG и wall clock не используются. Seed: `nim-ruopinionne-400-r12-v1`.

## OUTPUT

Root: `C:\Users\nikki\AppData\Local\absea-emotion\cache\nim-ruopinionne-400`.

| Artifact | SHA-256 |
|---|---|
| `candidates.jsonl` | `54d5342990cb28e5d06e347e251e5346034bd3cb9f67a125e0794833472f22d8` |
| `worklist.jsonl` | `c488bfa6b3c6dd85f7c81e09b5f91aeacdfc0926b54a41d50fd8cef8b2f3235c` |
| `annotation-rows.jsonl` | `3d3fe55c0377c83dd6af29dba648d72074ce3b2936524a0e9b57e53b0063c1ae` |
| `provenance.jsonl` | `fc41a449782b8b7308768ea51e740435213acabd71be46cb9052d6b601d083ca` |
| `manifest.json` | `3c1868378cff05b6cd49c3a49d0c7ab4ce06d28ca1726ce9d073e72c0b1f99e4` |
| `annotation-blind.csv` | `98578eab8d78144a14991ca2d02b7b232998649b05ca7eb5c5ea7dfd0290e1a6` |
| `SHA256SUMS` | `88c44487d843ad47832a9ade6d5933f28352589fd241b3e2911b4c93c3aaa5ed` |
| `README.md` | `803e5312b5d3d56f14f8964c45d4e775850b6b37277b78fbfd046ef7602b07c0` |

`SHA256SUMS` содержит 7 entries и не хэширует сам себя. README содержит требуемую команду `--timeout 300 --retries 5 --qps 1`; она документирована, но здесь не запускалась.

## ACTUAL COUNTS / SOURCE INTEGRITY

| Показатель | Результат |
|---|---:|
| Documents / annotation rows / CSV rows | 400 / 400 / 400 |
| Unique document IDs / normalized texts / CSV document×aspect keys | 400 / 400 / 400 |
| Aspects per document | 1 |
| POS / NEG selection only | 200 / 200 |
| train / validation_labeled | 247 / 153 |
| Exact source Target spans | 401 |
| Output exact aspect mentions | 414 |
| Blank author emotion labels | 400 |

401 source span у 400 aspects означает один discontinuous/multi-part Target; 414 output mentions включают повторные exact mentions тех же aspects. Это не дополнительные aspects.

| Source | Rows | SHA-256 |
|---|---:|---|
| `ruopinionne-2024/train.jsonl` | 2556 | `dc20424059ded7ce62eed8185ef0e6d4916444643c32e66a8343445e2f865fdd` |
| `ruopinionne-2024/validation_labeled.jsonl` | 1316 | `932645869e36c4be1ac7e766e4513071e532e66380434f6c47821d6a1fea58b9` |

Pinned revision: `d0c70f15b74c63de5934fa5251cda5c8cee3d9db`. Exact-mention helper rejection: train 2, validation_labeled 1; невалидные spans не исправлялись и не заменялись выдуманными. `dedup_entities=true`; removed cross-source entity candidates = 0, поскольку на документ отбирается один RuOpinionNE aspect.

## ZERO-OVERLAP / DETERMINISM EVIDENCE

Reference policy: все cached non-dataset JSONL вне output, консервативно включая primary, v1/v2, dev/reserve, v3, human, gold/eval и другие designated pools. Inventory: **358 files**, 6768 document rows, **1250 available IDs**, **1155 unique normalized texts**; SHA-256 `64f36f78aab9e0c295764c69516530bbff03d3ca057d9de2063e3a2008f55689`.

| Проверка | Pairs | ID / exact / normalized / near ≥0.85 | Max Jaccard |
|---|---:|---|---:|
| 400 selected против combined references | 462000 | **0 / 0 / 0 / 0** | 0.1791907514450867 |
| Внутри 400 selected | 79800 | near pairs = **0** | 0.35403726708074534 |

Нулевой combined результат покрывает каждую входящую reference group. Pre-selection exclusions: 95 reference-ID documents и 67 exact-reference documents. Eligible documents перед ranked selection: POS 1080, NEG 1315.

Actual builder запущен дважды одной командой `python -m tools.build_ruopinionne_nim_pool`: **8/8 package files byte-identical**, включая manifest, CSV, README и SHA256SUMS. Воспроизводимость относится к frozen source/reference inventory выше.

Отдельный read-only actual-package audit подтвердил **400/400 source joins**, исходные text/sent_id/opinion index/polarity, все **401 exact source offsets**, aspect IDs и helper spans, 400 blank annotation rows, 400 уникальных NIM CSV keys и 7/7 checksums. `annotate_nim.read_input` успешно прочитал фактический CSV: 400 rows; polarity/sentiment columns отсутствуют.

## TESTS / RESULTS

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_ruopinionne_nim_pool.py -q -p no:cacheprovider
# 2 passed in 0.25s

.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
# 311 passed, 1 skipped in 8.35s
# SKIP tests/test_real_smoke.py: set ABSA_REAL_SMOKE=1 for local q4_K_M inference

.\.venv\Scripts\python.exe -m py_compile tools/build_ruopinionne_nim_pool.py tests/test_ruopinionne_nim_pool.py
# exit 0
```

TDD red: отсутствующий builder (`ModuleNotFoundError`). Промежуточный fixture не гарантировал оценку near-candidate до заполнения quota; helper независимо дал Jaccard `0.8588235294`, после forcing near-first (`seed=test-0`) regression зелёный. Финальный selected-pool near audit всегда равен нулю. Opt-in real inference test специально не включался.

## BLOCKERS / LIMITS

**Blockers: нет.**

1. Package — candidates для последующей NIM-разметки, не emotional gold и не готовый train/dev/test split. NIM labels потребуют отдельной проверки aspect validity и adjudication `needs_review` перед training.
2. POS/NEG — только strata diversity; из этих данных нельзя вывести joy/sadness/fear/anger/surprise/disgust/neutral.
3. Один aspect/doc — deterministic slice, не исчерпывающая разметка всех аспектов документа. Повторные mentions относятся к тому же aspect.
4. Character 5-gram Jaccard `<0.85` не гарантирует отсутствие semantic paraphrases/theme overlap. Zero-overlap ограничен frozen local inventory и доступными top-level text/document_id rows.
5. Builder SHA-256: `a67fb52140f41b6028bca3865699b2af1fdf987c4894fe47ff7bebde1ece5fd4`; `annotate_nim.py` SHA-256: `2b940682f47d422f0992eb5800d24102c65dbf35d33ed8394c5734c24bec9280`.
