# Development-set annotation agreement

Два независимых LLM-pass выполнены на 20 новых русских новостях, не пересекающихся с adjudicated held-out gold.

| Метрика | Значение |
|---|---:|
| Документов | 20 |
| Pass A / Pass B | 20 / 20 |
| Спанов и quotes/enum/schema ошибок | 0 |
| Сравнено document×aspect | 277 |
| Status conflicts | 9 |
| Emotion conflicts | 2 |
| Opinion/span conflicts | 7 |
| Уникальных конфликтных aspect units | 18 |
| Оставлено в consensus | 261 |
| Исключено из consensus | 9 |

Consensus строится консервативно: aspect принимается только при совпадении Pass A/B по status, emotion и mention spans. Конфликтные aspects исключены, а не разрешены автоматически.

## Artifacts

- `C:\Users\nikki\AppData\Local\absea-emotion\cache\dev\pass-a.jsonl` — SHA-256 `506c0453bd875294bc27207314009e8cb6c59cb658a2e5430f904da75958c930`
- `C:\Users\nikki\AppData\Local\absea-emotion\cache\dev\pass-b.jsonl` — SHA-256 `427b91a6fb5b2b1094d4fc591db1bb44cbf3baff92375220317646b71cd02a5e`
- `C:\Users\nikki\AppData\Local\absea-emotion\cache\dev\dev-consensus.jsonl` — SHA-256 `2b95d363bae8d7b332f65cdd45dab53f50e8a3526bbd2d0844257090c85b52e1`
- `C:\Users\nikki\AppData\Local\absea-emotion\cache\dev\dev-consensus-manifest.json`

## Ограничение

Consensus содержит 23 mentioned aspects / 24 mentions, и все они имеют `neutral`. Это полезно для проверки prompt на author-vs-participant attribution и false-positive emotions, но не даёт положительных примеров для надёжной настройки отдельных emotion classes. Поэтому prompt-profile winner должен проверяться на held-out gold только один раз и не использоваться для дополнительного подбора после просмотра результата.

Raw texts и annotation labels остаются во внешнем user cache; workspace содержит только aggregate evidence.
