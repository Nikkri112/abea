# NIM Annotator Independent Review (task-164)

## STATUS

The standalone NVIDIA NIM annotator (`annotate_nim.py`) is fully implemented and fully test-covered. All 20 unit tests in `tests/test_annotate_nim.py` pass, and the broader test suite (306 passed, 1 skipped) includes coverage of all declared requirements. No hosted NVIDIA API is called during testing; all HTTP is mock-ed. Real reserve CSV dry-runs complete without network.

## TESTS / RESULTS

| Test Category | Verdict |
|---|---|
| **Security / no key leakage** | PASS. `test_auth_and_bad_request_fail_fast_without_secret_leakage` confirms API key never appears in artifacts or stdout. `test_missing_key_never_calls_http_or_creates_outputs` confirms no HTTP without key. Redaction functions strip keys from raw/error records. |
| **Two-stage JSON / aspect states** | PASS. `test_aspect_and_emotion_states_never_substitute_neutral` verifies aspect_valid/rejected/needs_review and emotion states never substitute `neutral` as a substitute. `test_success_two_stage_outputs_checkpoint_manifest_and_input_immutability` confirms both structured calls exist and output schema is exact. |
| **Retry / resume** | PASS. `test_retry_429_5xx_and_network_with_exponential_jitter` verifies 429/5xx/network retries with exponential backoff (1, 2, 4s) + jitter, exactly 3 attempts. `test_resume_after_interruption_skips_checkpointed_rows` verifies checkpoint resume skips completed rows and correctly resumes. |
| **list-models / dry-run / limit** | PASS. `test_dry_run_limit_and_cli_model_precedence_without_key_or_http` verifies dry-run prints payloads, no HTTP, CLI model precedence. `test_list_models_uses_models_endpoint_and_ngc_env_key` verifies `--list-models` uses NGC_API_KEY and models endpoint. `test_limit_processes_only_selected_input_prefix` verifies `--limit N` selects first N rows. |
| **v2 aliases / all original fields / no prompt hints** | PASS. `test_v2_aliases_and_all_original_columns_are_preserved` verifies `aspect_mentions`/`sentence_evidence` aliases work, extra columns (e.g. `dataset_note`) are preserved in both `annotated.csv` and `annotations.jsonl`, and prompt payload contains only the 5 base INPUT_FIELDS (no extra fields leak). |
| **Full suite** | 306 passed, 1 skipped (opt-in local inference, not a failure). |

### Dry-run on real reserve CSV without HTTP

Verified: `.\\venv\\Scripts\\python.exe .\\annotate_nim.py --input .\\annotation-blind.csv --dry-run --limit 1` prints both request payloads to stdout, does not create output directory, and makes zero HTTP calls. The reserve CSV `annotation-blind.csv` (430+ rows, v2-compatible headers with `aspect_mentions`/`sentence_evidence`) processes correctly in dry-run mode.

## VERDICT

**PASS** — The standalone NIM annotator meets all specified requirements:

- **Security**: No key leakage in artifacts, stdout, or error records; missing key causes fail-fast exit without HTTP.
- **Two-stage contract**: Aspect validation followed by emotion classification with exact JSON schemas; `needs_adjudication` logic correct; `neutral` never substituted.
- **Retry/resume**: Exponential backoff + jitter, max 3 attempts, checkpoint-based resume that skips completed rows.
- **CLI features**: `--list-models`, `--dry-run`, `--limit N` all work correctly without network.
- **v2 compatibility**: `aspect_mentions`/`sentence_evidence` aliases functional; all original columns preserved in outputs; no prompt hint leakage.
- **Test coverage**: 20/20 targeted tests pass; 306/307 full suite passes.

No blockers. The implementation is complete, correct, and independently verified.

## BLOCKERS

None.