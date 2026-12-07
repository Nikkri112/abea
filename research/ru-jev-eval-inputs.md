# RU-JEV neutral-FPR и CEDR auxiliary eval inputs

**Задача:** task-64. **Статус:** DONE.

Подготовлены только external baseline inputs для официального RU-JEV scorer. Raw texts и per-record labels находятся исключительно в user cache; этот отчёт содержит только пути, агрегированные counts, параметры выборки и SHA-256. Production/config/tests/gold не изменялись; inference, training и downloads не запускались.

## External artifacts

Root: `C:\Users\nikki\AppData\Local\absea-emotion\cache\ru-jev-eval`.

| Artifact | Records | Bytes | SHA-256 |
|---|---:|---:|---|
| `neutral-fpr.jsonl` | 24 | 11 487 | `cc6f3db34a78075b552a82d257afe5dbae9f7a8cd340eb7a13a9922e60687ed6` |
| `cedr-input.jsonl` | 70 | 18 548 | `36e24a73bacc180b316ef587daded4ef81de4a3e36cd23f63c3ff2b1c40e9feb` |
| `cedr-gold.jsonl` | 70 | 5 520 | `32030c4f07305e97acd119e4bbdcafb94e5fa102151c61ab7dce915af675f577` |
| `manifest.json` | — | 39 113 | `d913c792cdd11d144af19cb44397e274fd0955c419022c37e60614ec884c7dba` |

Сериализация JSONL: UTF-8, `ensure_ascii=false`, compact separators, LF terminator. Manifest содержит SHA-256 и bytes каждого JSONL, selected-document hash evidence, source/license provenance и результаты проверок.

## Neutral-FPR input

- Использованы все **24/24 mentions** из существующего `dev-consensus`: 23 mentioned aspects в 14 документах; 24 уникальных `(document_id, aspect_id, mention_id)`.
- Model input содержит только `document_id`, `mention_id`, `aspect_id`, `aspect_label`, `aspect_type`, `context`; source emotion/sentiment/ABSA labels, confidence и status не копировались.
- `context` — `opinion_quote` соответствующего mention. Все **24/24** значения независимо сверены с `dev-input` по `opinion_span`.
- Порядок записей — исходный детерминированный document/aspect/mention order из consensus. Отдельный neutral gold не дублировался; provenance указывает на существующий consensus.

## CEDR auxiliary input

- Источник: только **CEDR Lenta train**, 2 295 rows / 2 269 normalized unique texts.
- Seed: `ru-jev-aux-v1`.
- Нормализация для dedupe/leakage/ID: Unicode NFKC → trim → whitespace collapse → casefold.
- Для каждого normalized text rank = `SHA-256(UTF-8(seed + "\0" + normalized_text))`, hex, ascending. Внутри каждого stratum выбраны первые записи по rank; общий output отсортирован тем же rank.
- `document_id = "cedr-lenta-train-" + SHA-256(normalized_text)[:24]`; representative при exact normalized duplicates — наименьший source line.
- Распределение gold: `joy=10`, `sadness=10`, `fear=10`, `anger=10`, `surprise=10`, `neutral=20`; пустой source label list отображён в `neutral`, `disgust=0`.
- Четыре normalized texts с multi-label annotations исключены; ambiguous label-history texts — 0. CEDR используется только как emotion-only auxiliary diagnostic, **не как ABSA target**.
- `cedr-input.jsonl` содержит только `document_id`, `text`; labels отсутствуют. `cedr-gold.jsonl` отдельно содержит `document_id`, `emotion`; порядок и IDs полностью совпадают с input.

## Provenance и pinned hashes

| Input | SHA-256 |
|---|---|
| Dev consensus | `2b95d363bae8d7b332f65cdd45dab53f50e8a3526bbd2d0844257090c85b52e1` |
| Dev input | `27b35d111fe06bb39a6dac3daa59ee2b65a82d51832a6b8c6c6251bf7eacbaed` |
| Held-out annotation input (50 docs) | `f740156b5911b00dfeee3de2d55e7c8326b3b72095d8f332756c43b1cd1b6c51` |
| CEDR Lenta train | `6c941b1231c0ab91970b226908a1ede41e313e57d32e0ec3e79f5a686f91e7a3` |
| CEDR source archive | `d81e6d19679a903773b8776c4c0f68755d55596e6b34866fbaa9d39d2e385bd3` |
| CEDR Apache-2.0 LICENSE | `c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4` |
| CEDR README | `719c00fd0eb82ad1ab52fb1eb4b7b376c0883f3dfc59da1ba5ad3b8012e5d05e` |
| Dataset checksum manifest | `38e65d2a78ec36700a6d1cab3f9402683433bd9976b3a96666a74d626099acd7` |

CEDR revision: `a35edfe75e4031353743c9335066ac3b4fb651ff`; repository: `https://github.com/sag111/CEDR`; license: Apache-2.0. Source URL и derived-from metadata сохранены в external manifest. Все четыре pinned CEDR source/license files повторно проверены по bytes и SHA-256 против существующего checksum manifest.

## Verification и leakage checks

Отдельный Python-процесс после записи выполнил strict JSON parse с запретом duplicate keys, повторно построил CEDR selection из pinned source и сравнил полные input/gold records с созданными файлами.

| Проверка | Результат |
|---|---|
| External files / artifact hashes | PASS, 4 / 4 |
| Neutral mention coverage и opinion spans | PASS, 24 / 24 |
| CEDR deterministic regeneration | PASS, 70 / 70 exact records |
| CEDR input/gold ID alignment | PASS, 70 / 70 |
| CEDR unique document IDs / normalized texts | PASS, 70 / 70 |
| Source labels absent from both model-input files | PASS |
| Held-out exact normalized overlap: neutral full documents | 0 |
| Held-out exact normalized overlap: neutral opinion contexts | 0 |
| Held-out exact normalized overlap: CEDR selected documents | 0 |
| CEDR selected ↔ existing dev exact normalized overlap | 0 |
| Max char 5-gram Jaccard: neutral full documents ↔ held-out | 0.05907172995780591 |
| Max char 5-gram Jaccard: neutral opinion contexts ↔ held-out | 0.05063291139240506 |
| Max char 5-gram Jaccard: CEDR selected ↔ held-out | 0.11486486486486487 |
| Max char 5-gram Jaccard: CEDR internal selected pairs | 0.1111111111111111 |
| Near-duplicate gate | PASS, все значения `< 0.85` |
| Pinned CEDR source/license hashes | PASS, 4 / 4 |
| Disgust records / CEDR as ABSA target | 0 / false |

**Фактически выполненные проверки:** inline Python через `C:\Users\nikki\Downloads\absea\.venv\Scripts\python.exe -` — генерация (exit 0), затем независимый strict/determinism/leakage validator (exit 0). Production test suite не запускался, поскольку production-код и тесты не изменялись.

**BLOCKERS:** нет.
