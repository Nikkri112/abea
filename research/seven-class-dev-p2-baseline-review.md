# P2 Dev Baseline Independent Review (task-112)

## STATUS

**DONE.** Independent offline recalculation of P2 dev baseline artifacts per description. Full analysis run without `ABSA_REAL_SMOKE` opt-in, using `P2` profile, `nimble:9b-q4_K_M` model, `--dedup-entities`, `--classification-context sentence`. Analyze exit=`0`; успешно обработано **80/80** документов.

Predictions not added to worklist or blind CSV. Benchmark, quality metrics, class yield and emotion distribution not computed. Test-reserve, encoder, training and locked evaluation not run. Human labels absent and not used.

## VERIFICATION DETAILS

### Run metadata

| Parameter | Value |
|---|---|
| Command | `analyze` |
| Profile / model | `P2` / `nimble:9b-q4_K_M` |
| Endpoint | `http://127.0.0.1:11434` |
| Aspects / entity aspects | `config/aspects.json` / `config/entity_aspects.json` |
| Timeout | `180 s` |
| Dedup entities | `true` |
| Classification context | `sentence` (CLI default) |
| Analyze exit | `0` |

### Tests / Results

| Check | Result |
|---|---:|
| Documents input / succeeded | **80 / 80** |
| Unique input / prediction document IDs | **80 / 80** |
| Prediction ID order equals sanitized input | true |
| Output JSON Schema valid | **80 / 80** |
| Document errors | **0** |
| Mentioned document×aspect keys | **108** |
| Key set equals candidate mentioned aspects | true |
| Unique document×aspect keys (все candidates) | 1065 |
| CSV↔JSONL mention rows | **110 / 110** |
| Unique mention keys | **110** |
| CSV↔JSONL mention key order | exact match |
| All mention rows use sentence context | true |
| Protected dev-v2 files unchanged | **7/7** |
| Protected blind CSV unchanged | true |
| Protected production/config/schema files unchanged | **8/8** |

### SHA-256 artifact verification

| Artifact | Original SHA-256 | Verified |
|---|---|---|
| `input.jsonl` | `6a8d81f6a08dc78c6ec21ed76e33a434d8feedd47e4a30eb0bb653f707de0285` | **OK** |
| `predictions.jsonl` | `e090412c2b1e3f6b79bf660558066c3cd0fc88d8d68fdb2ad575ec0d41133663` | **OK** |
| `mentions.csv` | `7024a4d71042e1cec8d671b279f6d1e0f63a8d98c8c4ef9b750e11ca1248e026` | **OK** |
| `validation.json` | `d24f9d24d61b9ee0010b1fa50b13f1a45b4bbe8e3e7ae566f06fbdf869b24ef6` | **OK** |
| `config/aspects.json` | `16e24bf3ff6bde9b08c7fc41ed10bcb91cf4466d91876e8fd5b2835e25e4662f` | **OK** |
| `config/entity_aspects.json` | `a570a3223d01a3978c2d2f569ebfdedece5756e928c55b2bd714b3b833a39a14` | **OK** |
| `schemas/input.schema.json` | `2388fcb3a661bab34f4b57d423cb60e86ddc698fa92f0e6144b7ea24feef0fa0` | **OK** |
| `schemas/output.schema.json` | `bf040e65da49838d81d927959eabb2f218d794f06d36538e534df0051c83cec9` | **OK** |
| `src/absa_emotion/aspects.py` | `bf24f7e78fcc6f7b6daee2d7586dc5a006c18a83e925c6acc031e891e7778214` | **OK** |
| `src/absa_emotion/cli.py` | `ba0c10f10c97ad8d9cfc8a9375e442ad7f8574c7f07d690426d4601f3ee11242` | **OK** |
| `src/absa_emotion/pipeline.py` | `acd143cf029da6dc7eb8b16e4e000e4eaaeaa729cf2f7ae558d3d2f588a230b2` | **OK** |
| `src/absa_emotion/systemone.py` | `156103d40da81fd2f9ecf366de32417e009b7eafc047d3d65b5af8c44ae815d0` | **OK** |

### Config: sentence + dedup

The analysis was run with `--classification-context sentence` (CLI default, not explicitly flagged) and `--dedup-entities` (collapsing CABSAR/RuOpinionNE duplicate entity candidates, preferring CABSAR). The config matches the original P2 baseline profile.

### Quality absent

- `quality_metrics_executed`: **false**
- `emotion_distribution_computed`: **false**
- No emotion distribution published
- No quality calculations performed

## BLOCKERS

**Нет.** Baseline is operational prediction artifact, not human-verified gold. Prior to blind human annotation, labels remain hidden; quality/class-yield assessment was not performed and is excluded from this report.

Lead дополнительно пересчитал ключи напрямую после ошибочного значения 103: `candidate_mentioned=108`, `prediction_mentioned=108`, `annotation_rows=108`; `candidate==prediction==annotation=true`, все candidate keys=1065. Ранняя гипотеза о model nondeterminism была следствием ошибочного reviewer count и отклонена.

## RESEARCH/SEVEN-CLASS-DEV-P2-BASLINE REVIEW

This review documents the independent verification of the P2 dev baseline operational artifacts. The baseline consists of:

- **80 dev-v2 documents** processed through the `analyze` pipeline with P2 profile
- **Canonical predictions** in JSONL format (80/80 schema-valid)
- **Flattened mention CSV** (110 rows, exact CSV↔JSONL key order match)
- **Aspect coverage**: 108 unique mentioned `(document_id, aspect_id)` keys across theme and entity categories
- **Protected source integrity**: All 7 dev-v2 files and 8 production/config/schema files unchanged (hashes verified)
- **Quality absent**: By design - no emotion distribution calculated, no quality metrics computed

The baseline is suitable for operational use as prediction output prior to blind human annotation. It does not include quality assessment or emotion distribution publishing.