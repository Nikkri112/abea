# Rare-emotion targeted NIM pool (task-171)

## STATUS

**DONE — 64 unannotated exact-aspect documents для последующей NIM-разметки.** Это не gold и не готовый train split. Cue keywords используются только для retrieval, не как emotion labels. NIM и training не запускались.

## COUNTS

- 64 документа / 64 aspect rows; unique document IDs и normalized texts: 64/64.
- Retrieval cue: fear 50, surprise 13, disgust 1.
- Source: RuOpinionNE train 20 + validation_labeled 15; CABSAR train 24 + test 5.
- Exact source Target spans 64; output exact mentions 65 (один аспект имеет повторный exact mention).
- **64/64 author emotion labels пустые**, как и должно быть до разметки.

## SHORTFALL

- fear: requested 50, selected 50, shortfall 0.
- surprise: requested 50, selected 13, shortfall 37.
- disgust: requested 50, selected 1, shortfall 49.

Недостающие строки не заменялись выдуманными документами или метками. Лексикон был расширен только для retrieval: fear (тревог/опасен/риск/угроз/страх/беспокой/паник), surprise (неожидан/внезап/удив/сюрприз/оказалось/не ожидал/сенсация), disgust (отвращ/брезг/мерзк/гадк/противн/позор/безобразие/скандальн). Наличие cue не гарантирует, что NIM назначит эту эмоцию.

## LEAKAGE / INTEGRITY

- References: 99 520 pairs — ID/exact/normalized/near overlaps all 0; max Jaccard 0.2864864865.
- Internal selected: 2 016 pairs — near duplicates 0; max Jaccard 0.1028037383.
- Exact spans проверены helpers; deterministic rebuild и focused tests `2 passed`.
- Actual `annotate_nim.py --dry-run --limit 1`: **PASS** без HTTP/key.
- Full suite: **318 passed, 1 skipped**.

## OUTPUT

`C:\Users\nikki\AppData\Local\absea-emotion\cache\nim-rare-emotions-pool`

- candidates SHA-256 `627eb8e728d1cc101488659fc3e853ebb74aaf716f7eee37f72064a77338c1ab`.
- annotation-blind.csv SHA-256 `5c96a5e739bc6bb1dbde6c80ab5a76245820acc137016fdf11c02e6f52499148`.
- manifest SHA-256 `e83c1bfcc63c42ccebfe65b4e21b1126faebca1d8b65aa614bebbb64cd2441a0`.
- README, worklist, annotation rows, provenance, SHA256SUMS включены.

## RUN

```powershell
$env:NVIDIA_API_KEY = Read-Host 'NVIDIA API key'
.\.venv\Scripts\python.exe .\annotate_nim.py `
  --input "C:/Users/nikki/AppData/Local/absea-emotion/cache/nim-rare-emotions-pool/annotation-blind.csv" `
  --output-dir "C:/Users/nikki/AppData/Local/absea-emotion/cache/nim-rare-emotions-annotations" `
  --timeout 300 --retries 5 --qps 1
```

## LIMITATIONS

Один exact Target на документ, cue retrieval не является emotion label. Нужен фактический NIM class coverage после разметки. Если fear/surprise/disgust останутся без support, all-seven training на этих данных запускать нельзя; нужен другой emotion-rich источник или auxiliary protocol, не подмена меток.
