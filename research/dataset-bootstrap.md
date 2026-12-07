# Setup-time dataset bootstrap: evidence

**Задача:** task-12. **Статус:** DONE. **Режим:** однократный setup; runtime downloads не добавлялись.

Все исходные тексты и производные Lenta JSONL находятся только в user cache:

`C:\Users\nikki\AppData\Local\absea-emotion\cache\datasets`

Полный machine-readable список source URL, размеров, SHA-256, лицензий, revision и counts: `checksum-manifest.json` в этом каталоге. SHA-256 манифеста: `38e65d2a78ec36700a6d1cab3f9402683433bd9976b3a96666a74d626099acd7`.

## 1. Официальные источники и лицензии

| Dataset | Статус | Официальный источник | Зафиксированная версия | Лицензия | Формат |
|---|---|---|---|---|---|
| RuOpinionNE-2024 | **downloaded** | [dialogue-evaluation/RuOpinionNE-2024](https://github.com/dialogue-evaluation/RuOpinionNE-2024), raw JSONL с GitHub | `d0c70f15b74c63de5934fa5251cda5c8cee3d9db` | [MIT](https://raw.githubusercontent.com/dialogue-evaluation/RuOpinionNE-2024/d0c70f15b74c63de5934fa5251cda5c8cee3d9db/LICENSE) | UTF-8 JSONL |
| CABSAR | **downloaded** | [sag111/CABSAR](https://github.com/sag111/CABSAR); [официальный archive URL из README](https://cloud.mail.ru/public/CdJY/znRoHyBDA) | `8623f9a906e4b2c18ad8c50512d91d74315f6104`; archive `v0.0.1` | [Apache-2.0](https://raw.githubusercontent.com/sag111/CABSAR/8623f9a906e4b2c18ad8c50512d91d74315f6104/LICENSE) | ZIP с UTF-8 JSONL; отдельные Lenta JSONL |
| CEDR | **downloaded** | [sag111/CEDR](https://github.com/sag111/CEDR); [original publisher archive](https://sagteam.ru/cedr/main.zip) | `a35edfe75e4031353743c9335066ac3b4fb651ff`; dataset `v0.1.1` | [Apache-2.0](https://raw.githubusercontent.com/sag111/CEDR/a35edfe75e4031353743c9335066ac3b4fb651ff/LICENSE) | ZIP с UTF-8 JSONL; отдельные Lenta JSONL |

Сторонние зеркала не использовались. Для каждого cached file точный pinned raw URL либо официальный archive URL записан в `files[].source_url` манифеста. Для производных файлов дополнительно записаны `derived_from`, ZIP member и фильтр `source == 'lenta'`.

## 2. Фактические counts скачанных данных

### RuOpinionNE-2024

| Split | JSONL rows | Opinion tuples |
|---|---:|---:|
| `train` | 2 556 | 2 904 |
| `validation` | 1 316 | 0 (unlabeled) |
| `validation_labeled` | 1 316 | 1 612 |
| `test` | 803 | 0 (unlabeled) |
| **Итого без повторного учёта validation** | **4 675** | **4 516 labeled** |

Фактические counts этого pinned revision отличаются от предварительных 4 676 sentences / 5 688 tuples в `DELIVERY-PLAN.md`; здесь и в манифесте зафиксированы измеренные значения, без дополнения или изменения данных.

### CABSAR и CEDR

| Dataset / split | Все rows | Lenta rows | Lenta: точные уникальные тексты |
|---|---:|---:|---:|
| CABSAR train | 5 364 | 2 103 | 1 694 |
| CABSAR test | 1 341 | 500 | 470 |
| **CABSAR total** | **6 705** | **2 603** | **1 996** (`context.text`) |
| CEDR train | 7 528 | 2 295 | 2 269 |
| CEDR test | 1 882 | 556 | 550 |
| **CEDR total** | **9 410** | **2 851** | **2 816** (`text`) |

CABSAR Lenta: NER counts `ORG=956`, `PER=1647`; sentiment counts `neutral(0)=1653`, `positive(1)=478`, `negative(2)=472`. Общее число 2 603 aspect–sentiment pairs совпадает с README. README указывает 2 050 sentences, тогда как точный `context.text` даёт 1 996 distinct values в скачанном archive; расхождение сохранено как evidence, а не скорректировано в данных.

CEDR Lenta: emotion assignments `joy=185`, `sadness=89`, `surprise=190`, `fear=115`, `anger=112`; `No emotion=2164` rows. 2 851 — число rows, из них 2 816 точных distinct `text`.

## 3. Checksums cached artifacts

Ниже пути относительны к cache root. Производные `lenta-*.jsonl` содержат verbatim selected JSONL records; новостные тексты не копировались в workspace.

| Cached path | Bytes | SHA-256 |
|---|---:|---|
| `ruopinionne-2024/train.jsonl` | 1 291 979 | `dc20424059ded7ce62eed8185ef0e6d4916444643c32e66a8343445e2f865fdd` |
| `ruopinionne-2024/validation.jsonl` | 368 114 | `02cc5acd4e35d1ad935a8480ce99339950fab2c868a184d382887615ee112b7e` |
| `ruopinionne-2024/validation_labeled.jsonl` | 690 703 | `932645869e36c4be1ac7e766e4513071e532e66380434f6c47821d6a1fea58b9` |
| `ruopinionne-2024/test.jsonl` | 217 414 | `d0a79eb3e4e785362e011da0f0168bdc617208e2769a1e2baf9b63ae5b5491ce` |
| `ruopinionne-2024/LICENSE` | 1 095 | `5c950a943bdaf03644ec13d663342a139f7f7377bd95df22472930dcbd321bb8` |
| `ruopinionne-2024/README.md` | 11 431 | `f6942dfeeed06af9d9481a55a7af355251138afecfb85c7ab57ab3bcac27c055` |
| `cabsar/cabsar_v0.0.1.zip` | 32 986 008 | `cd0ea36652c00a302fa0055813b16b028507c13dd59a92e9b0b6353575aeeb30` |
| `cabsar/lenta-train.jsonl` | 6 531 650 | `f5f94dc45fff024bfa0feba900c9f5361d294f8457cf09e8700d2c179704525b` |
| `cabsar/lenta-test.jsonl` | 1 555 188 | `937e0e14d0d650738adeabc14439a0164d2e05a6656d8ea02f070719187dc315` |
| `cabsar/LICENSE` | 11 357 | `c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4` |
| `cabsar/README.md` | 8 902 | `189b50640259c0fbf724bb80b0c74eafec17d6b3b7b32ef71833517c457ed8dc` |
| `cedr/main.zip` | 693 026 | `d81e6d19679a903773b8776c4c0f68755d55596e6b34866fbaa9d39d2e385bd3` |
| `cedr/lenta-train.jsonl` | 1 456 148 | `6c941b1231c0ab91970b226908a1ede41e313e57d32e0ec3e79f5a686f91e7a3` |
| `cedr/lenta-test.jsonl` | 348 132 | `7568b0a135b347bc415760f3a3e8a51b4ab61fbd42dd9452360ab7f525e44287` |
| `cedr/LICENSE` | 11 357 | `c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4` |
| `cedr/README.md` | 7 752 | `719c00fd0eb82ad1ab52fb1eb4b7b376c0883f3dfc59da1ba5ad3b8012e5d05e` |

## 4. Entity mention lexicon

`config/entity_aspects.json` имеет version `2026-11-24`, source revisions, input SHA-256, license URLs/checksums и ссылку на SHA-256 cache manifest.

- RuOpinionNE: извлечены строки `Target[0]` из `train` + `validation_labeled`. В исходном JSONL нет NER type, поэтому records имеют `type: "entity"` без выдуманного `ner_type`.
- CABSAR: извлечены `aspect.text` и фактические `aspect.ner` только из Lenta records; `ner_type` — `PER` либо `ORG`.
- Нормализация mentions: Unicode NFKC, trim, схлопывание whitespace; grouping — casefold внутри source и NER type. Label — наиболее частый surface, ties разрешены детерминированно. `aspect_id` — source-prefixed SHA-256-derived stable id.
- **4 090 records / 4 115 mention surfaces:** RuOpinionNE 2 190; CABSAR 1 900 (`PER=1312`, `ORG=588`). Объединение фактически доступных типов: generic `entity`, а где источник даёт NER — `PER`, `ORG`.
- Records содержат только `aspect_id`, `label`, `type`, `mentions` и опциональный `ner_type`; исходные новости, sentences, spans, opinions и sentiment labels не включены.

SHA-256 `config/entity_aspects.json`: `a570a3223d01a3978c2d2f569ebfdedece5756e928c55b2bd714b3b833a39a14`.

## 5. Выполненная проверка

- Strict JSON parse без duplicate keys: config и manifest — **PASS**.
- Все **16/16** cached files: существование, bytes и повторно вычисленный SHA-256 — **PASS**; посторонних unmanifested files нет.
- Оба ZIP: CRC `testzip()` — **PASS**; все исходные и производные JSONL parse — **PASS**.
- Все **4/4** Lenta subsets построчно совпали с результатом повторного фильтра official ZIP — **PASS**.
- Lexicon: 4 090 уникальных ids, допустимые record keys/types, непустые normalized mentions, точное покрытие source mentions и NER — **PASS**.
- Counts, status `CEDR=downloaded`, official-source hosts, licenses, revisions и manifest hash в config — **PASS**.
- Production tests не запускались: production-код не изменялся.
