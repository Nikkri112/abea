# Aspect-sentiment auxiliary dataset (task-133)

## STATUS

**DONE — dataset preparation only.** Созданы фактические `sentiment-fit.jsonl` и `sentiment-dev.jsonl` из pinned CABSAR/RuOpinionNE labeled splits. Training/inference не запускались. Метки ограничены `positive,negative,neutral`; `author_emotion_label` и sentiment→emotion mapping отсутствуют. Quality/transfer/all-7 claims не делаются. Production и существующие pools не изменялись.

## CHANGES

- `tools/prepare_aspect_sentiment.py`: minimal offline builder на существующих NFKC/casefold, character 5-gram Jaccard и `entity_candidates(..., dedup_entities=True)` helpers. CABSAR `0/1/2 → neutral/positive/negative`; RuOpinionNE `POS/NEG → positive/negative`.
- `tests/test_aspect_sentiment_data.py`: synthetic public-builder tests для exact CABSAR token-offset envelopes, RuOpinionNE `Target[0]` matching, mappings, conflict rejection, entity dedup preference, ID/exact/normalized/near/cross-split dedup и deterministic rebuild.
- `research/aspect-sentiment-data.md`: этот фактический отчёт.
- Output row: `document_id,aspect_id,label,aspect_type,text,mentions,sentiment_label,source,split,provenance,needs_adjudication=false,locked=false`. Exact source spans должны быть покрыты output mentions; `mark_mentions` прошёл для всех rows. Повторяющийся `document×aspect` с разными polarity полностью отбрасывается, без majority vote и fabricated neutral.

## OUTPUT PATHS / HASHES

Root: `C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\aspect-sentiment`.

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `sentiment-fit.jsonl` | 3 888 338 | `b480da60303a375573a88fecb244a3f93363899b1d988fae81bde24d2705a461` |
| `sentiment-dev.jsonl` | 1 732 098 | `e3c56ef36997320ab3e09f1738551ec341ad91dc0f95c1cea4eaff77430e58c5` |
| `manifest.json` | — | `e8c70c6d8607bfa4254c20cc0e209432dea9b18f7436055553b7ee52aa3771a7` |
| `SHA256SUMS` | 252 | `abba2025ebf2facd71753e9530f4c2b5a69be81b056e832b9669ab7e0352659c` |

Два последовательных final-code rebuild (`pwsh-3fbfef4b1b72434e`, `pwsh-1fd78949e45d47fd`) завершились exit `0`; три перечисленных в `SHA256SUMS` хеша совпали, следовательно **4/4 файла byte-identical**, включая сам `SHA256SUMS`.

Builder SHA-256: `96f8511459bd01eeeea2e2792cc9085f14f03446ba8a21ea14e5f95d6bac90d2`. Test SHA-256: `966515db4cc4cbb32a45c3a6a6a13d153c9b291bf4d802fc8aec3536ab3c3a2f`.

## ACTUAL COUNTS

| Split | Source | positive | negative | neutral | Rows |
|---|---|---:|---:|---:|---:|
| fit | CABSAR train | 318 | 296 | 1 179 | 1 793 |
| fit | RuOpinionNE train | 824 | 1 123 | 0 | 1 947 |
| **fit total** | | **1 142** | **1 419** | **1 179** | **3 740** |
| dev | CABSAR test | 100 | 101 | 290 | 491 |
| dev | RuOpinionNE validation_labeled | 550 | 588 | 0 | 1 138 |
| **dev total** | | **650** | **689** | **290** | **1 629** |

| Evidence | fit | dev |
|---|---:|---:|
| Documents / unique normalized texts | 2 898 | 1 201 |
| Rows / unique `document×aspect` keys | 3 740 / 3 740 | 1 629 / 1 629 |
| Exact aspect mentions | 3 779 | 1 658 |

Global unique `document×aspect` keys: **5 369/5 369 rows**. Blank sentiment labels: **0**. Emotion-label fields: **0**. RuOpinionNE neutral не fabricate: класс отсутствует в source mapping и имеет фактический count 0.

## SOURCE INTEGRITY

| Source | Cache path относительно `cache/datasets` | Source rows | SHA-256 |
|---|---|---:|---|
| CABSAR train | `cabsar/lenta-train.jsonl` | 2 103 | `f5f94dc45fff024bfa0feba900c9f5361d294f8457cf09e8700d2c179704525b` |
| CABSAR test | `cabsar/lenta-test.jsonl` | 500 | `937e0e14d0d650738adeabc14439a0164d2e05a6656d8ea02f070719187dc315` |
| RuOpinionNE train | `ruopinionne-2024/train.jsonl` | 2 556 | `dc20424059ded7ce62eed8185ef0e6d4916444643c32e66a8343445e2f865fdd` |
| RuOpinionNE validation_labeled | `ruopinionne-2024/validation_labeled.jsonl` | 1 316 | `932645869e36c4be1ac7e766e4513071e532e66380434f6c47821d6a1fea58b9` |

Pinned revisions: CABSAR `8623f9a906e4b2c18ad8c50512d91d74315f6104`; RuOpinionNE `d0c70f15b74c63de5934fa5251cda5c8cee3d9db`. RuOpinionNE unlabeled `test.jsonl` и `validation.jsonl` не использовались. Source path/hash/row/provenance сохранены в каждой output row и в manifest.

## DEDUP / ZERO-OVERLAP EVIDENCE

Reference inventory: designated primary, v1 dev/test-reserve, dev-v2/test-reserve-v2 и human pools; **31 JSONL**, 1 016 available document rows, **370 unique IDs / 370 normalized texts**, missing pools **0**, inventory SHA-256 `fd1818b11cb93a6625d1caf6bfea2ca8f8355acccf37c7cfa0a8743b0931c912`. Правило near: normalized character 5-gram Jaccard `>=0.85` отклоняется. Dev обрабатывается раньше fit и имеет приоритет при cross-split overlap.

| Проверка | Pairs | ID / exact / normalized / near | Max Jaccard |
|---|---:|---|---:|
| Оба output split против combined references | 1 516 630 | **0 / 0 / 0 / 0** | 0.5517241379310345 |
| fit против aux_dev | 3 480 498 | **0 / 0 / 0 / 0** | 0.8421052631578947 |

Manifest дополнительно фиксирует нули отдельно для каждой из 9 reference groups. Фактические exclusions: reference-ID documents fit/dev **87/22**; cross-split ID/near fit **169/11**; conflicting `document×aspect` groups fit/dev **83/57**; exact-mention coverage rejection RuOpinionNE fit/dev **1/1**.

`dedup_entities=True` применён через существующий helper. Actual `dedup_removed_entity_candidates=0`: после reference/conflict filters подходящих cross-source пар не осталось; synthetic test отдельно подтверждает two-row collapse и CABSAR preference. Это не заявление об отсутствии всех semantic duplicates.

Независимый read-only audit подтвердил **3 740/3 740 fit + 1 629/1 629 dev source joins**, exact CABSAR/RuOpinionNE offsets и labels, counts, keys и artifact hashes. Он повторно вычислил обе таблицы overlap выше с теми же нулевыми результатами.

## TESTS / RESULTS

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_aspect_sentiment_data.py -q -p no:cacheprovider
# 3 passed in 0.10s

.\.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider
# 253 passed, 1 skipped in 6.50s
# SKIP tests/test_real_smoke.py: set ABSA_REAL_SMOKE=1 for local q4_K_M inference

.\.venv\Scripts\python.exe -m tools.prepare_aspect_sentiment
# PASS; два final-code запуска, hashes выше; training не вызывается builder
```

TDD red был ожидаемым `ModuleNotFoundError` до создания builder; затем synthetic tests переведены в green. Baseline до изменений: 242 passed, 1 skipped. Итоговый suite включает параллельно добавленные teammate tests.

## BLOCKERS / LIMITATIONS

**Blockers для dataset preparation: нет.**

1. Это auxiliary aspect sentiment, не emotion gold; перенос на семь эмоций и качество модели не оценивались. Training и aux/no-aux сравнение не выполнялись.
2. `aux_dev` — только CABSAR test + RuOpinionNE validation_labeled после exclusions; это не news blind dev и не locked evaluation.
3. Character 5-gram Jaccard `<0.85` не исключает semantic paraphrases/theme overlap; zero-overlap относится к frozen inventory выше.
4. Strict sentiment-specific trainer loader реализуется отдельно в task-134. Здесь проверена data-side совместимость exact mentions (`mark_mentions`) и согласованное поле `sentiment_label`, но training не запускался.
