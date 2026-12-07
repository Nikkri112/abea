# Balanced RU GoEmotions auxiliary dataset (task-122)

## STATUS

**DONE — dataset preparation only.** Создан deterministic balanced noisy auxiliary dataset: **2 800 rows, ровно 400 для каждого из 7 классов, включая neutral**. Shortfall нет; disgust отобран **400 из 411 eligible single-label rows**. Создан parallel RU/EN quality review на **24 rows** с полностью пустыми human fields.

**Human quality review: PENDING. Training/inference не запускались и этот артефакт не разрешает full training.** Source labels — noisy comment-level auxiliary labels, не ABSA gold. Production и существующие pools/news worklists не изменялись.

## CHANGES

- `tools/prepare_go_auxiliary.py`: minimal builder на существующих NFKC/casefold normalization, SHA-256 ranking и character 5-gram Jaccard helpers. Читает только pinned train parquet; строит `train.jsonl`, `manifest.json`, `quality-review.csv`.
- `tests/test_go_auxiliary_data.py`: synthetic public-builder tests для all-7 quotas, single-/multi-label gate, ID/exact/normalized/near dedup, clean fallback после near rejection, parallel review fields и deterministic rebuild.
- Seed: `go-auxiliary-r9-v1`. ID: `go-aux-` + первые 24 hex SHA-256(normalized Russian text). Python PRNG и wall clock не используются.
- Builder SHA-256: `45f730af0cc547a25ffad3b14c5c8972a5185ff5625ce5c68ceedc52c3fb4d08`.
- Test SHA-256: `310575e61867c9485b4a4ebbaba98de6f6d966892c0c3b1a07825b2fae04a453`.

## OUTPUT / DETERMINISTIC HASHES

Root: `C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary`.

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `train.jsonl` | 1 210 614 | `da80f459a6819961a55ede78e6ab86b6a23fc570f1e63a252f9eeb3795b9b415` |
| `manifest.json` | 13 486 | `16ef7eb620b1f1ae26e5c92c490fbd7f839620781b3e30d2cfceb6b9419ad6b5` |
| `quality-review.csv` | 6 009 | `def8cb1c475d774ef0d9575827340ca4079b8f5fbbc0abc2ab838ccb00f81510` |

Два последовательных final-code rebuild дали **3/3 byte-identical files**. Train JSONL содержит только `id,text,label,provenance`; provenance фиксирует `kind=noisy auxiliary`, `absa_gold=false`, dataset/split/revision/source ID/row. English source text в train не копируется.

Pinned input: `cache/datasets/ru-go-emotions-ekman/train.parquet`, revision `a139ea270e223d4a1d1a00555db41c545a99faef`, 43 410 rows, SHA-256 `9ced1b693a3bb1c889d2ee61741dc8bc12dd149c1a24ff902e857363cc3d474f`. Validation/test source splits не скачивались и не использовались.

## ACTUAL COUNTS / ELIGIBILITY

Gate: ровно один валидный `labels_ekman`; nonempty source ID и parallel text; trimmed Russian length 30–320 code points; Cyrillic letter ratio ≥0.60; global normalized-source dedup. Затем reference и selected near-dedup при Jaccard `<0.85`.

| Class | Eligible после gates/source dedup | Selected |
|---|---:|---:|
| anger | 3 653 | **400** |
| disgust | **411** | **400** |
| fear | 446 | **400** |
| joy | 12 409 | **400** |
| sadness | 2 042 | **400** |
| surprise | 3 387 | **400** |
| neutral | 10 357 | **400** |
| **Total** | **32 705** | **2 800** |

Sequential rejections: multi/invalid Ekman **3 855**, length **6 764**, Cyrillic **75**, global normalized source duplicates **11**. Тождество: `43 410 − 3 855 − 6 764 − 75 − 11 = 32 705`. Reference ID/exact/normalized removals и near-reference/near-selected rejections в actual build: **0**. Unique output IDs/source IDs/normalized texts: **2 800 / 2 800 / 2 800**. Независимый join к parquet подтвердил exact Russian text и exactly-one-label/class match **2 800/2 800**.

## REFERENCES / ZERO OVERLAPS

Frozen inventory: **31 JSONL files**, 1 016 available document rows, **370 unique IDs / 370 unique normalized texts**, SHA-256 `fd1818b11cb93a6625d1caf6bfea2ca8f8355acccf37c7cfa0a8743b0931c912`; missing pools **0**. Scope: primary, v1 dev, v1 test-reserve, dev-v2, test-reserve-v2, human pilot, blind human, clean human и human dev gold. Gold содержит IDs без top-level text; его тексты представлены в dev-v2/human references. Предыдущий Go v3 pool намеренно не является designated news/human reference: его 20 disgust rows пришли из тех же 411 source rows, а включение сделало бы квоту 400 невозможной.

| Проверка | Pairs | ID / exact / normalized / near ≥0.85 | Max Jaccard |
|---|---:|---|---:|
| Output против combined unique references | 1 036 000 | **0 / 0 / 0 / 0** | 0.2 |
| Внутри output | 3 918 600 | near selected pairs **0** | 0.8055555555555556 |

Manifest дополнительно содержит отдельные zero-overlap results для каждой из 9 reference groups. Независимый audit повторно вычислил все 1 036 000 reference и 3 918 600 selected pairs; значения совпали с manifest.

## 24-ROW PARALLEL QUALITY REVIEW

`quality-review.csv` имеет UTF-8 BOM и columns: `source_id,ru_text,english_text,source_label,human_label_correct,human_translation_ok,human_notes`.

- Rows: **disgust 12, surprise 4, anger 4, neutral 4 = 24**.
- Все **24 × 3 human fields пусты**; reviewed rows = 0. Source ID/RU/EN/source label заполнены только для auxiliary review.
- Каждая RU/EN/label row независимо сопоставлена с pinned parquet и selected train row: **24/24**.
- Source labels не добавлялись в news worklists и не превращались в aspect/ABSA gold.

### HUMAN QUALITY GATE — ОТДЕЛЬНО ОТ DATASET PREP

| Stage | Status |
|---|---|
| Dataset preparation, quotas, dedup, hashes | **PASS** |
| Human label + parallel translation review | **PENDING** |
| Full training | **NOT RUN / NOT ALLOWED BY THIS ARTIFACT** |

Перед любым full-training решением человек должен заполнить все 24 review rows, особенно подтвердить/отклонить 12 disgust labels и качество RU/EN translation; результат и stop/go решение должны быть зафиксированы отдельно. Пустые fields не интерпретируются как PASS. Этот task не выполняет review за человека, не выдумывает quality metrics и не запускает auxiliary/no-auxiliary training.

## TESTS / RESULTS

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_go_auxiliary_data.py -q -p no:cacheprovider
# 2 passed in 0.07s

.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
# 183 passed, 1 skipped in 2.70s
# SKIP tests/test_real_smoke.py: set ABSA_REAL_SMOKE=1 for local q4_K_M inference
```

TDD red→green: initial collection получил expected `ModuleNotFoundError`; после implementation оба tests прошли. Дополнительный regression сначала воспроизвёл ошибочный учёт rejected near candidate как selected pair, затем fix перевёл test в PASS. Initial actual launch остановился до записи output из-за косвенного `jsonschema` import в data-only runtime; локальный one-line CSV formula guard убрал ненужную dependency, без изменения venvs.

Final actual build и две deterministic rebuilds выполнены isolated data-only Python 3.12.14 + pyarrow 26.0.1. Audit job `pwsh-6c4e9c17972646af` завершился exit `0`: source joins **2 800**, review joins **24**, zero overlaps, deterministic rebuild `true`. Protected audit: **14/14** ранее зафиксированных production/config/helper/pool files и **8/8** v3 artifacts unchanged.

## LIMITATIONS / BLOCKERS

**Blockers для dataset preparation: нет. Blocker для full training: человек ещё не выполнил quality review.**

1. Reddit comment-level machine-translated data не доказывает перенос на Russian news/review ABSA; перевод не human-verified. Это noisy silver, не emotional/ABSA gold.
2. Character 5-gram Jaccard `<0.85` не гарантирует удаление semantic paraphrases. Zero-overlap result относится к frozen inventory выше.
3. Баланс 400/class искусственный и не оценивает реальную class prevalence; disgust использует почти весь eligible source (400/411).
4. Review — только 24 stratified rows, не statistical quality estimate всего corpus. Neutral false-emotion/no-neutral-collapse и supported per-class quality требуют отдельного последующего blind evaluation; disgust support в текущем blind dev отсутствует.
5. Full training, сравнение auxiliary/no-auxiliary и любые quality claims находятся вне scope и не выполнялись.
