# Gold Pass A/B merge: counts, hashes, deviations

## Результат и counts

Merged JSONL и manifest находятся только во внешнем cache. Порядок обоих merged files соответствует `annotation-input.jsonl`; annotations не исправлялись и не adjudicировались.

| Показатель | Pass A | Pass B |
|---|---:|---:|
| Documents / unique IDs | 50 / 50 | 50 / 50 |
| Batches / documents per batch | 10 / 5 | 10 / 5 |
| Aspect rows | 693 | 693 |
| Theme aspect rows | 600 | 600 |
| Entity aspect rows | 93 | 93 |
| Mentioned aspect rows | 107 | 101 |
| Mention rows | 111 | 103 |
| Low-confidence aspect rows | 1 | 0 |
| Low-confidence mention rows | 1 | 0 |
| Semantic validation errors | 0 | 0 |
| Batch metadata hash mismatches | 0 / 10 | 0 / 10 |
| Merged order / deterministic reread | PASS / PASS | PASS / PASS |
| Strict shape without auxiliary fields | DEVIATION | PASS |

| Batch | Aspect rows A/B | Mention rows A/B |
|---|---:|---:|
| batch-01 | 68 / 68 | 8 / 8 |
| batch-02 | 68 / 68 | 8 / 8 |
| batch-03 | 69 / 69 | 10 / 10 |
| batch-04 | 71 / 71 | 12 / 12 |
| batch-05 | 70 / 70 | 11 / 11 |
| batch-06 | 70 / 70 | 16 / 16 |
| batch-07 | 63 / 63 | 11 / 3 |
| batch-08 | 67 / 67 | 7 / 7 |
| batch-09 | 73 / 73 | 14 / 14 |
| batch-10 | 74 / 74 | 14 / 14 |

Проверены required core shape, canonical aspect coverage/order, 12 theme rows/document, canonical entity rows без объединения, mention ID uniqueness внутри document, aspect-span uniqueness внутри aspect, enums, confidence/`low_confidence`, exact quotes/spans, containment, aggregate/tie-break и aliases. Для обоих проходов эти проверки дали 0 ошибок.

## SHA-256

| Artifact | Путь относительно external `cache\gold` | SHA-256 |
|---|---|---|
| Annotation input | `annotation-input.jsonl` | `f740156b5911b00dfeee3de2d55e7c8326b3b72095d8f332756c43b1cd1b6c51` |
| Merged Pass A | `pass-a.jsonl` | `005d1cc5a651b57d0072a86b51fde11e7eb8074877f4cab31d69fdcd13eaa705` |
| Merged Pass B | `pass-b.jsonl` | `45643fc2f4b695be5d4dd9e3f258435f1d07d9c3cab2a541aff27558148d92c5` |
| Merge manifest | `pass-merge-manifest.json` | `facd127c089cddf8bdeb7645acfb830ce72927231fb884a521762b31f2a25632` |
| Guide | workspace `research/gold-set-annotation-guide.md` | `eb043e80161fb87da464811fd78744764db5edfcaef4d2cb95b55d16ae2ee100` |
| Theme dictionary | workspace `config/aspects.json` | `16e24bf3ff6bde9b08c7fc41ed10bcb91cf4466d91876e8fd5b2835e25e4662f` |
| Entity dictionary | workspace `config/entity_aspects.json` | `a570a3223d01a3978c2d2f569ebfdedece5756e928c55b2bd714b3b833a39a14` |

| Batch | Pass A batch SHA-256 | Pass B batch SHA-256 |
|---|---|---|
| batch-01 | `33392b177c7c8d09d8b2cb469f4be29b546b900897d7eb426e7fc95e8227706d` | `15f29138efbe1c9551942d0f6af24a1765eac0c2e80a61be75b2ef9bf19cd31f` |
| batch-02 | `22d3c6719c95815c47658d0237fb846c941e678840be3b6e35da0c0aea3e2821` | `c53d8fc5b8976693627b9b42cd86121304cf1828459e2be029f08fb572555dc9` |
| batch-03 | `91944f7e673a2dab5e6187a027e2e65296f842585603555bb7764a8f54ef2ac6` | `49b739690856abdfc9e340e6152f941de8535f0384fcd7ade0b3e7ec3cdbb188` |
| batch-04 | `690d2d005c88eceb89c731e6686f56485317b5c4fde82fea28565dbd625fdec5` | `93ab4ecabedad8d774c0516ce94e92550eee64c5bdc343a778aa315b7fad9b0d` |
| batch-05 | `6b88a7a5adbdec0cd32ad854fa4f85260308b9ca52b4de5c30f46debcbc8114c` | `15b74c6858b42984fb5734d4931a6ab0993871cdd3916e4a0fea3027bd5f602f` |
| batch-06 | `481505763bd17bb577290aac86466f52cfd416a75358281c462d590bcdaacf86` | `6c00af41d53368f01bb00c39b97e40946c605d1e8c9f66a3ed4c21405370a24c` |
| batch-07 | `4ecdf46c6abc93603bd50a01ae9d96c8d05c3f2b3edfa9942f723b395e3198fc` | `0fa93d8e311d85d2aff4b4f8bb58b152074ea536fa4912c9262810752d3cb691` |
| batch-08 | `510af84d945189f36e44cdeee08057cd7d268cf9fb37aa55c14e0f3d268cd448` | `b15303bbe036eccdadc6ef490abed3a2015c208da3943ddd3977d789d2bb52fc` |
| batch-09 | `60664a47046d3fe3e0c8479398bbee3a8983adb29296f78af2e2be0bfb99dac2` | `c964f20bbd9a973c22bdb6fc0a44d42351b247be5ddbd477cd89791c11d4991a` |
| batch-10 | `ba7ee7104ae8690b351c7790af7d2efa593bcc0985990dbf063ddb406c18071f` | `a9aca72ef3108bdcdf3818f6ebcd915eef86925272fc638488fef9ed5d61eb32` |

## Deviations

1. **Pass B / batch-06 — independence integrity note.** Произошло accidental formatting-only read of `pass-b/batch-05.jsonl`. Согласно metadata, Pass A/source exposure отсутствовало; annotation impact не заявлен. Отклонение сохранено в manifest и не скрыто.
2. **Pass A — auxiliary review fields.** Дополнительно к core guide shape присутствуют `document.needs_review` — 5 rows, `document.review_reasons` — 5 rows, `aspect.needs_review` — 140 rows, `mention.needs_review` — 22 rows. Поэтому strict shape без auxiliary fields — DEVIATION; поля сохранены без изменений. Pass B таких полей не содержит.
3. **Pass A / batch-07 — worklist mention coverage.** Относительно deterministic worklist обнаружено 8 дополнительных mention rows и 0 missing. Для остальных batches и для всего Pass B расхождение coverage — 0 extra / 0 missing. Annotations не исправлялись; различие оставлено для последующего review/adjudication.
4. **Hash metadata.** Все 20 фактических batch SHA-256 совпали с declared output hashes в соответствующих metadata; mismatches — 0.

Результат: **MERGE PASS WITH DECLARED DEVIATIONS**. Это предварительные Pass A/B annotations, не adjudicated gold.
