# RU GoEmotions Ekman: pinned train bootstrap и validation

**Задача:** task-118. **Дата:** 2026-11-28. **Статус:** DONE.

Скачан и проверен **только train split** `SkyWater21/ru_go_emotions_ekman`, config `simplified_ekman`, на pinned revision `a139ea270e223d4a1d1a00555db41c545a99faef`. Validation/test не скачивались. Pool, training и inference не запускались; source labels не использовались как ABSA gold. Тексты датасета и производные текстовые rows в repo не копировались.

## 1. Output и изолированный reader

- Data artifact: `C:\Users\nikki\AppData\Local\absea-emotion\cache\datasets\ru-go-emotions-ekman\train.parquet`.
- Cache inventory после завершения: ровно **1 файл**, `train.parquet`; `.part`-файлов **0**. Других splits в этом dataset cache нет.
- Parquet reader: отдельный data-only runtime `C:\Users\nikki\AppData\Local\absea-emotion\cache\runtimes\data-bootstrap`, Python **3.12.14**, pyarrow **26.0.1**. Он создан вне workspace и вне project/RU-JEV/encoder venvs; эти venvs не изменялись.

## 2. Pinned source manifest

| Поле | Зафиксированное значение / evidence |
|---|---|
| Official dataset | `SkyWater21/ru_go_emotions_ekman` |
| Revision | `a139ea270e223d4a1d1a00555db41c545a99faef` |
| Pinned dataset API | https://huggingface.co/api/datasets/SkyWater21/ru_go_emotions_ekman/revision/a139ea270e223d4a1d1a00555db41c545a99faef — HTTP 200, response `sha` равен pinned revision, `lastModified=2025-10-06T19:48:04.000Z`, `private=false`, `gated=false` |
| Pinned card | https://huggingface.co/datasets/SkyWater21/ru_go_emotions_ekman/raw/a139ea270e223d4a1d1a00555db41c545a99faef/README.md — HTTP 200 |
| Official train URL | https://huggingface.co/datasets/SkyWater21/ru_go_emotions_ekman/resolve/a139ea270e223d4a1d1a00555db41c545a99faef/simplified_ekman/train-00000-of-00001.parquet |
| Pinned tree metadata | https://huggingface.co/api/datasets/SkyWater21/ru_go_emotions_ekman/tree/a139ea270e223d4a1d1a00555db41c545a99faef/simplified_ekman?expand=true — HTTP 200 |
| Train path | `simplified_ekman/train-00000-of-00001.parquet` |
| API LFS size / SHA-256 OID | **6 142 963 bytes** / `9ced1b693a3bb1c889d2ee61741dc8bc12dd149c1a24ff902e857363cc3d474f` |
| API Xet hash | `31148c54dfee6047cdb5acca5aad8209d3077dcd8a113f4db72228210a08cb77` |
| Declared license | **MIT**: pinned card front matter `license: mit`, API `cardData.license=mit` и tag `license:mit` |
| API train declaration | `num_examples=43410`; features и order: `ru_text,text,labels,labels_ekman,id` |

Сторонние зеркала не использовались. Под `source manifest` здесь зафиксированы первичные API/card/tree metadata и локальный integrity result; отдельный производный manifest-файл не создавался.

## 3. HTTP, content и file integrity

Фактические наблюдения:

1. Initial pinned `HEAD`: **HTTP 302**, `x-repo-commit=a139ea270e223d4a1d1a00555db41c545a99faef`; redirect вёл на official HF CDN `us.aws.cdn.hf.co`. Content-Type самого redirect — `text/plain; charset=utf-8`, это не payload.
2. Final `HEAD`: **HTTP 200**, `Content-Type: application/octet-stream`, `Content-Length: 6142963`, `ETag="31148c54dfee6047cdb5acca5aad8209d3077dcd8a113f4db72228210a08cb77"`. Этот ETag совпадает с API Xet hash и **не подменяет** SHA-256 проверку.
3. Pinned `GET`: **HTTP 200**; streaming download завершён в `.part`, затем atomic rename в `train.parquet`.
4. Local file: **6 142 963 bytes**, SHA-256 `9ced1b693a3bb1c889d2ee61741dc8bc12dd149c1a24ff902e857363cc3d474f`. Оба значения точно совпали с pinned API LFS metadata.
5. SHA-256 повторно вычислен двумя путями: Python `hashlib` и PowerShell `Get-FileHash -Algorithm SHA256`; результаты совпали.
6. File signature: первые и последние 4 bytes — `PAR1` (`50 41 52 31`). PyArrow дополнительно прочитал файл: Parquet format **2.6**, **44 row groups**, `created_by=parquet-cpp-arrow version 15.0.2`.

**Integrity result: PASS.**

## 4. Rows и фактическая схема

`ParquetFile.metadata.num_rows` и полное `read().to_pylist()` дали **43 410 rows**, как в pinned card/API.

| Column, в фактическом порядке | Arrow type | Actual null rows |
|---|---|---:|
| `ru_text` | `string` | 0 |
| `text` | `string` | 0 |
| `labels` | `list<element: int64>` | 0 |
| `labels_ekman` | `list<element: int64>` | 0 |
| `id` | `string` | 0 |

Дополнительные проверки:

- Все **43 410 `id` уникальны**, пустых/whitespace-only `id` **0**.
- Пустых/whitespace-only `ru_text` **0**, пустых/whitespace-only English `text` **0**.
- `labels_ekman`: пустых lists **0**, null lists **0**, значений вне `0..6` **0**, duplicate values внутри одного list **0**.
- Исходные `labels`: null lists **0**, значений вне `0..27` **0**.
- Multi-label Ekman rows: **3 855**; single-label rows: **39 555**; сумма равна **43 410**.

**Rows/schema result: PASS.**

## 5. Class distribution и eligibility по классам

Классы из pinned card: `0=anger, 1=disgust, 2=fear, 3=joy, 4=sadness, 5=surprise, 6=neutral`.

Ниже `rows with class` — **multi-label presence**, то есть row учитывается в каждом своём классе. `single-label rows` — только rows ровно с одним Ekman label. Eligibility определена в следующем разделе; она вычислена по `ru_text` до dedup/reference exclusions и без построения pool.

| Class | Rows with class | Short `<30` | Long `>320` | Cyrillic reject | Eligible rows with class | Single-label rows | Eligible single-label |
|---|---:|---:|---:|---:|---:|---:|---:|
| anger | 5 579 | 773 | 0 | 4 | **4 802** | 4 293 | 3 653 |
| **disgust** | **793** | 123 | 0 | 1 | **669** | **498** | **411** |
| fear | 726 | 109 | 0 | 1 | **616** | 541 | 446 |
| joy | 17 410 | 2 967 | 1 | 36 | **14 406** | 15 216 | 12 415 |
| sadness | 3 263 | 344 | 0 | 5 | **2 914** | 2 326 | 2 046 |
| surprise | 5 367 | 584 | 0 | 4 | **4 779** | 3 858 | 3 388 |
| neutral | 14 219 | 2 654 | 3 | 34 | **11 528** | 12 823 | 10 357 |

Из-за multi-label presence class counts не должны суммироваться как независимые rows: сумма raw presence **47 357**, eligible presence **39 714**. Single-label counts дают **39 555 raw / 32 716 eligible**; остальные **3 855 raw / 3 455 eligible** — multi-label rows.

**Disgust больше не является нулевым в этом новом source:** наблюдено **793 raw rows**, **669 current-eligible rows**, из них **498 raw / 411 eligible strictly single-label**. Это только retrieval evidence, не ABSA ground truth и не решение строить pool.

## 6. Current language/length eligibility counts

Gate воспроизводит текущий builder [tools/build_seven_class_pilot.py](../tools/build_seven_class_pilot.py#L107-L110) и [load_pool](../tools/build_seven_class_pilot.py#L146-L192):

1. `ru_text.strip()`;
2. длина в Python Unicode code points: **30 ≤ len ≤ 320**;
3. `cyrillic_ratio ≥ 0.60`, где знаменатель — все Unicode letters, числитель — letters с `CYRILLIC` в Unicode name; при отсутствии letters ratio = `0.0`.

| Diagnostic / sequential gate | Rows |
|---|---:|
| Всего | **43 410** |
| `ru_text=null` | 0 |
| Пустой/whitespace-only `ru_text` | **0** |
| Nonempty, слишком короткий `<30` | **7 155** |
| Слишком длинный `>320` | **4** |
| Прошёл length `[30,320]` | **36 251** |
| Reject `cyrillic_ratio<0.60` после length gate | **80** |
| **Current length + language eligible** | **36 171** |

Контрольное тождество: `7 155 + 4 + 80 + 36 171 = 43 410`. Среди nonempty trimmed `ru_text` наблюденные min/max codepoint lengths — **2 / 703**. Пустых rows нет, поэтому отдельного empty rejection в сумме нет.

Эти counts **не включают** normalized-pool dedup, reference ID/exact/near dedup, cue retrieval, aspect discovery или human review. Они не являются готовым pool; никакой pool не создавался.

## 7. License, machine translation и domain caveats

1. **License scope.** MIT — заявленная лицензия этого HF derivative в pinned card/API. Это зафиксированная metadata, а не юридический audit всей цепочки прав на исходный GoEmotions и перевод.
2. **Machine translation.** Pinned card прямо указывает перевод на русский через free Google Translate API и `deep-translator`. При пустом результате переводчик в author script подставляет исходный English text. Human verification качества перевода в card не заявлена. Наблюдено **11 rows**, где `ru_text.strip() == text.strip()`; это факт exact equality, но само по себе не доказывает ошибку перевода и не использовалось как дополнительный rejection.
3. **Reddit/domain mismatch.** Official [GoEmotions README](https://raw.githubusercontent.com/google-research/google-research/master/goemotions/README.md) описывает Reddit comments, предупреждает о bias, potentially problematic content и нерепрезентативности global diversity; annotators были native English speakers from India. Соответствие целевым news/review domains проекта и русской языковой норме **не доказано**.
4. **Не ABSA gold.** `labels`/`labels_ekman` — comment-level emotion annotations, не aspect-conditioned labels, spans или opinion targets. Mapping 28→7 задаётся card и сохраняет multi-label cases. Допустимое будущее применение — retrieval текстов с последующей независимой human ABSA-разметкой; исходные labels нельзя считать ABSA gold.
5. **Только train.** Все counts относятся исключительно к фактически скачанному train. Validation/test contents, checksums и distributions не проверялись и не скачивались.

## 8. Commands / observed results

| Выполненная операция | Result |
|---|---|
| Official pinned API/card/tree `GET` через read-only web fetch | Все HTTP 200; revision/schema/license/LFS metadata зафиксированы выше |
| Bundled Python stdlib `urllib.request`, streaming pinned train `GET` в external `.part`, signature check, `os.replace` | HTTP 200; 6 142 963 bytes; `PAR1` prefix/suffix; final train создан |
| `data-bootstrap\Scripts\python.exe -m pip install --disable-pip-version-check pyarrow` | Успешно установлен только isolated reader pyarrow 26.0.1; project/RU-JEV/encoder venvs не использовались для установки |
| Isolated Python + `pyarrow.parquet.ParquetFile`/`read().to_pylist()` со assertions на 43 410 rows и exact columns | PASS; фактические null/id/label/domain counts приведены выше |
| Initial и final pinned `HEAD` через stdlib `urllib` | 302 с точным `x-repo-commit`; final 200 `application/octet-stream`, length 6 142 963 |
| PowerShell `Get-FileHash` и `Get-ChildItem` external dataset directory | SHA-256 совпал; только `train.parquet`, 1 file, 0 `.part` |

Production tests не запускались: production code не изменялся. Training/inference не выполнялись. Следующее решение о pool остаётся за lead.
