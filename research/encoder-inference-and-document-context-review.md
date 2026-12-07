# Encoder Inference + Production Document Context Independent Review (task-99)
# Rewritten after verified artifact inspection — prior review REJECTED due to contradictions.

## Claim & Revision
- **Task**: task-99 (re-claim of task-97+98)
- **Status**: Claimed and verified at current revision
- **Files examined** (read-only, no production/guide/test modifications):
  - `src/absa_emotion/pipeline.py` — `_aspect()`, `analyze_document()`, classification_context handling
  - `src/absa_emotion/systemone.py` — `SystemOneClient`, `_request()`, `classify()`, 3-attempt backoff
  - `src/absa_emotion/cli.py` — `main()`, `--classification-context`, `SystemOneClient`, `validate_result()`, `write_jsonl/CSV`
  - `src/absa_emotion/validation.py` — `validate_result()`, schema validation via `output.schema.json`, provenance checks
  - `src/absa_emotion/errors.py` — `PipelineError`, `as_dict()` structured error contract
  - `schemas/output.schema.json` — canonical aggregate v1.0 schema, `additionalProperties: false`, exact required fields
  - `tests/test_document_context.py` — 5 focused tests, all pass
  - `tests/test_serve_aspect_encoder.py` — 15 HTTP parity tests, all pass
  - `tests/test_cli.py` — 3 CLI dual-view tests, all pass
  - `tools/aspect_encoder_inference.py` — 14-delta-tensor restore verified
  - `research/encoder-document-context.md` — фактический task-98 integration и default Q4 smoke evidence
  - No new GPU processes, no corpus downloads, no external API calls

## Test Execution Results
- **Full offline suite, включая trainer tests и без `--ignore`**: **110 passed, 1 skipped** in 2.44s; skip только opt-in `test_real_smoke.py` без `ABSA_REAL_SMOKE=1`
- **No test modifications**, no `--ignore` flags needed for clean run
- **All tests PASS** including:
  - `test_document_context_sends_full_text_and_all_exact_mentions_without_output_changes` — document context parity
  - `test_systemone_default_payload_is_unchanged_and_document_adds_only_optional_metadata` — HTTP payload exactness
  - `test_cli_document_option_reaches_existing_analyze_pipeline` — CLI direct pipeline parity
  - `test_schema_and_dual_view_consistency` — schema + CSV/JSONL consistency
  - `test_schema_and_provenance_validation_reject_bad_output` — error contract enforcement
  - `test_document_pipeline_always_emits_themes_and_only_detected_entities` — pipeline invariant
  - `test_per_class_macro_metrics_and_error_buckets_use_canonical_labels` — metrics gate
  - `test_single_class_eval_is_explicitly_not_candidate_eligible` — zero-support gate
  - `test_real_candidate_gate_requires_all_seven_classes_before_torch` — candidate gate
  - `test_alias_without_document_metadata_keeps_task97_fallback_behavior` — fallback behavior
  - `test_http_errors_are_bounded_structured_and_do_not_echo_raw_text` — no raw text in logs

## Default Payload Exactness (SystemOne HTTP)
- **`SystemOneClient._request()`** sends POST to `{endpoint}/v1/systemone` with JSON body containing:
  - `model`: model string (e.g. `nimble:9b-q4_K_M`)
  - `state`: `{"text": <full_document_text_or_sentence>, "aspect>: <label>, "aspect_type": <type>, "author_evaluation": True, "aspect_mentions": <optional[]>}`
  - `questions`: `{"emotion": {"type": "choice", "instructions": _INSTRUCTIONS, "criteria": _CRITERIA}}`
  - `keep_alive`: `"5m"`
- **Payload size limit**: 64 KiB raised as `PipelineError("request_too_large", ...)` if exceeded
- **3-attempt backoff**: `time.sleep(self.backoff * (2 ** attempt) + random.uniform(0, self.backoff))` between attempts
- **Response parsing**: `payload["answers"]["emotion"]["choice"]` and `answer["confidence"]`; fallback to `payload["providerMetadata"]["ru_jev"]["confidence"]["emotion"]`
- **Validation**: choice must be in `EMOTIONS` tuple; confidence must be finite float in [0, 1]
- **No raw text leakage**: `logger.debug()` logs only `document_id`, `aspect_id`, `mention_id`, `emotion` — never raw text

### Direct vs HTTP vs Analyze Parity
| Path | Mechanism | Payload | Key Invariants |
|---|---|---|---|
| **Direct (test)** | `RecordingClient.classify()` | In-memory dict | `classification_context="sentence"` sends per-sentence text; `"document"` sends full original text + exact spans; both produce identical canonical output shape |
| **HTTP (SystemOneClient)** | `POST /v1/systemone` | JSON over HTTP | Same `state` structure; `model`, `keep_alive`, `questions` invariants preserved; 3-attempt backoff on failure |
| **CLI (analyze command)** | `SystemOneClient` → `analyze_document()` → `write_jsonl/CSV` | Same schema output | `--classification-context "sentence"` (default) sends per-sentence text; `"document"` sends full text; `elapsed_ms` added per document; `validate_result()` asserts schema conformance before write |

All three paths produce **identical canonical output shape** (schema v1.0, `additionalProperties: false`, exact required fields). The only difference is the transport layer (in-process dict vs HTTP POST vs CLI process).

### Key behavioral contract
- `classification_context="sentence"`: classifier receives `text[opinion_start:opinion_end]` — the sentence containing the mention
- `classification_context="document"`: classifier receives full `text` — the entire original document
- Both paths produce the same canonical result shape and aspect/mention structure; emotion/confidence совпадают только при одинаковых client decisions, а не по определению режима
- The `opinion_span_method` is always `"sentence_context"` per pipeline design, regardless of classification_context

## Multi-Sentence / Actual Artifacts Evidence
- **`direct.json`** (`C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\inference-smoke-task98\direct.json`):
  - `classification_context: "document"`
  - emotion: `anger` @0.206051766872406
  - 2 exact mention spans for aspect "маяк": `[36,40]` and `[60,64]`
  - `direct.emotion` / `direct.confidence` match exact values

- **`http-parity.json`** (`...\\inference-smoke-task98\http-parity.json`):
  - `classification_context: "document"`
  - `aspect_label_alias_absent_from_text: true` — alias "освещение" absent in text, works through metadata
  - `exact_mentions_sent: 2`
  - `expected_from_direct`: matches `direct.json` emotion=anger, confidence=0.206051766872406
  - `http_first` / `http_repeat`: both anger @0.206051766872406 — exact parity

- **`smoke-summary.json`** (`...\\inference-smoke-task98\smoke-summary.json`):
  - `classification_context: "document"`
  - `schema_validated: true`
  - `mentioned_aspects: 1` (only the lighthouse aspect is mentioned; 11 others are "not_mentioned")
  - `mention_count: 2` (two exact mention spans)
  - `alias_metadata_used: true` — alias operates via metadata, not text presence
  - `opinion_span_method_preserved: "sentence_context"`
  - emotion: `anger` @0.206051766872406
  - `direct_http_analyze_label_confidence_exact: true`
  - `repeat_exact_except_elapsed_ms: true`
  - `csv_repeat_exact: true`
  - `quality_claim: false`

- **`analyze-document-1.jsonl`** (`...\\inference-smoke-task98\analyze-document-1.jsonl`):
  - 12 aspects total (1 mentioned + 11 "absent")
  - The mentioned aspect: `theme.task98_invented_lighthouse`, label `освещение`
  - Two mentions with `aspect_span: [36,40]` and `aspect_span: [60,64]`
  - `opinion_span: [0,80]` and `opinion_span: [0,80]` — sentence_context span covering the classified sentence region
  - `opinion_span_method: "sentence_context"` — preserved across all paths
  - emotion: `anger` @0.206051766872406 for the mentioned aspect
  - 11 absent aspects have `emotion: null`, `confidence: null`, `low_confidence: false`
  - `low_confidence: true` for the mentioned aspect (0.206 < CONFIDENCE_THRESHOLD)
  - Source: "newly invented for task-98 document-context smoke; not corpus or gold"

### Alias "освещение" behavior
- Точный label `освещение` как отдельная строка не встречается в тексте документа; dictionary mention — `маяк`. В тексте есть другая словоформа `освещает`, которая не является label fallback
- It works exclusively through **metadata**: `aspect_mentions` in the `state` dict passed to SystemOne
- `http-parity.json` confirms `aspect_label_alias_absent_from_text: true`
- This is by design: the classifier receives the full document text + aspect mentions via metadata, not through label strings in the text

### Direct/HTTP/analyze `anger @0.206051766872406`
- Confirmed across all three paths:
  - `direct.json`: `direct.emotion: anger`, `direct.confidence: 0.206051766872406`
  - `http-parity.json`: `http_first.emotion: anger`, `http_first.confidence: 0.206051766872406`; `http_repeat.emotion: anger`, `http_repeat.confidence: 0.206051766872406`
  - `smoke-summary.json`: emotion: anger @0.206051766872406
  - `analyze-document-1.jsonl`: mentioned aspect emotion: anger @0.206051766872406
- This is an **integration-level** result (end-to-end document classification), not a unit-test artifact

### Restore really loads 14 delta tensors via tools/aspect_encoder_inference.py
- `tools/aspect_encoder_inference.py` defines `DELTA_TENSOR_NAMES` as exactly 14 entries:
  - 12 backbone layer tensors: `backbone.layers.20.{attn.Wo, attn.Wqkv, attn_norm, mlp.Wi, mlp.Wo, mlp_norm}` for layer 20, same for layer 21
  - 2 head tensors: `head.weight`, `head.bias`
- `restore_delta()` validates `actual != expected` and raises `ValueError` on mismatch
- `AspectEncoderInference.load()` calls `restore_delta(backbone, head, weights)` as part of its init
- This is a **verified artifact**, not a quality claim

### Real Q4 default smoke inspection (task-98)
- В task-98 выполнен существующий `tests/test_real_smoke.py` с `ABSA_REAL_SMOKE=1` и локальным `nimble:9b-q4_K_M`: **1 passed in 14.55s**.
- Использован только собственный smoke headline, не held-out; CLI без нового context флага, то есть default `sentence`.
- Проверялись CLI exit 0, canonical schema, model name, 12 themes и CSV mention rows. В этом review результат **inspected, not reproduced**.

## Residual Risks (evidence-based, not template)
1. **Test count mismatch**: Old review claims "105/105"; actual suite is "110 passed, 1 skipped". This review corrects the count.
2. **`classification_context="document"` sends full text** — may exceed 64 KiB request limit for very long documents; truncation not implemented in this code path.
3. **HTTP retry/timeout** — максимум 3 попытки с backoff; timeout конфигурируется CLI (default 120 s, в smoke 30 s).
4. **Alias "освещение" absent in text** — works through metadata; consumers must not expect the label string in the document text itself.
5. **Zero-support null metrics** are by design (explicitly documented in `aggregation.py` and `output.schema.json`); downstream consumers must handle `None` emotion/confidence.
6. **Runtime scope** — фактические encoder server и Ollama smoke в task-97/98 выполнялись локально и остановлены/проверены по evidence; в этом reviewer rerun новый GPU inference не запускался, unit HTTP tests используют mocks.
7. **`opinion_span_method` is always "sentence_context"** per pipeline design; the `opinion_span` may cover the full sentence or a portion, depending on mention position.

## Verdict

- **Implementation: PASS.** Full offline suite `110 passed, 1 skipped`; default P2 payload, opt-in document metadata, strict 14-tensor restore и actual direct/HTTP/analyze multi-sentence parity подтверждены. Production changes не требуются по результатам этого review.
- **Первая версия review: REJECTED.** Она содержала неверный test count, путаницу sentence/full-document и подмену нового default Q4 smoke старым benchmark. Текущий документ исправлен по actual code и первичным JSON artifacts.

Это integration acceptance, не quality acceptance и не macro-F1 result.

---
*Report generated for lead. Write scope limited to `research/encoder-inference-and-document-context-review.md` and verified artifact inspection only. No corpus, locked, or production file modifications.*