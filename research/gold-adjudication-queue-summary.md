# Gold adjudication queue summary

This is a user-adjudication queue only. No conflict was auto-adjudicated, no pass was selected as ground truth, and every queued unit remains `needs_user_decision`.

## Scope and counts

- Conflict units: **9** across **8** documents.
- Theme status disagreement units: **6**.
- Opinion span disagreement units: **3**.
- Linked unmatched Pass A mention rows: **8**.
- The unmatched Pass A mention evidence is linked into the six theme-status units rather than duplicated as separate units; no evidence row is dropped.

### Counts by conflict type

| Conflict type | Queue units | Linked evidence rows |
|---|---:|---:|
| `theme_status_disagreement` | 6 | 6 status + 8 unmatched-A mention |
| `opinion_span_disagreement` | 3 | 3 differing opinion span |
| **Total** | **9** | **6 status + 8 unmatched-A mention + 3 opinion span = 17 evidence rows** |

### Counts by document

| Document ID | Queue units | Theme-status units | Opinion-span units | Linked unmatched-A mention rows |
|---|---:|---:|---:|---:|
| `ruopinionne-train-c3030aba42105e328309` | 1 | 0 | 1 | 0 |
| `ruopinionne-train-1ab57983ed16f2dfbea2` | 1 | 0 | 1 | 0 |
| `cabsar-lenta-train-ee6a9e9d5ec21f7b4c7f` | 2 | 2 | 0 | 2 |
| `ruopinionne-train-b766a9da097f25626ccc` | 1 | 1 | 0 | 3 |
| `ruopinionne-validation-1482aadfea95e30f6cf6` | 1 | 1 | 0 | 1 |
| `cabsar-lenta-train-b84a8f30da49af6c1e3e` | 1 | 1 | 0 | 1 |
| `ruopinionne-train-d124d31558ef68ebcb57` | 1 | 1 | 0 | 1 |
| `cabsar-lenta-train-e21f9723d04b438e1adf` | 1 | 0 | 1 | 0 |

## Completeness proof

| Required population | Agreement-report count | Queue-linked count | Result |
|---|---:|---:|---|
| Theme status disagreements | 6 | 6 | complete |
| Unmatched Pass A mention rows (exact aspect-span key) | 8 | 8 | complete |
| Differing opinion spans (identical aspect-span key) | 3 | 3 | complete |

- The queue generator independently recomputed all three populations from the two pass JSONL files and required equality with `agreement-report.json` before writing.
- Every queued unit has a document ID, external source metadata, review text, aspect metadata, both complete pass variants, an exact guide reason code, linked mention IDs, evidence codes, and `status=needs_user_decision`.
- No A/B winner, merged span, averaged offset, inferred label, or third-pass arbitration is present.
- The external queue was re-parsed as JSONL after writing; every line is a JSON object and all required fields are present.
- The workspace summary contains no candidate text, mention quote, span, emotion label, annotation label row, or adjudication decision.

## Decision instructions

1. Open each queued unit in the external queue and review the exact text against the annotation guide.
2. Inspect both complete Pass A and Pass B variants; do not treat either pass as truth.
3. Select one valid variant or manually correct the relevant fields. Do not decide by majority, random choice, source labels, or offset averaging.
4. Keep the queued guide reason code unless a manual correction requires a more specific guide reason code; record the chosen code and a short explanation that does not copy the news text.
5. Explicitly resolve every low-confidence, attribution, and unresolved-tie flag before accepting a row. If no defensible decision is possible, retain `needs_user_decision`.
6. After all decisions, create a separate adjudicated gold artifact and manifest; do not edit this queue in place as if it were adjudicated gold.

## Input integrity

- `pass-a.jsonl` — SHA-256 `005d1cc5a651b57d0072a86b51fde11e7eb8074877f4cab31d69fdcd13eaa705`; bytes `221849`.
- `pass-b.jsonl` — SHA-256 `45643fc2f4b695be5d4dd9e3f258435f1d07d9c3cab2a541aff27558148d92c5`; bytes `213690`.
- `agreement-report.json` — SHA-256 `c4799391461ec28ae934029aa390049196148357abe490e3de469a9a81d91446`; bytes `138534`.
- `annotation-input.jsonl` — SHA-256 `f740156b5911b00dfeee3de2d55e7c8326b3b72095d8f332756c43b1cd1b6c51`; bytes `16390`.
- `gold-set-annotation-guide.md` — SHA-256 `eb043e80161fb87da464811fd78744764db5edfcaef4d2cb95b55d16ae2ee100`; bytes `22225`.
- `candidates.jsonl` — SHA-256 `5d1e8ad23f206a383f719141e75e18e7569df93046fbc8ca3f37a3102174d30b`; bytes `81748`.
- External queue SHA-256: `726c561949bfc45d906660748c84e9cc7ca6f3ed66001b84ca47bda9b0fef52c`; bytes `34425`.
- The queue file is the only deliverable containing review text and full annotation variants; this workspace summary contains aggregate and identification metadata only.
