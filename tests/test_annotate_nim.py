import csv
import hashlib
import io
import json
from pathlib import Path
from urllib.error import HTTPError, URLError

import pytest

import annotate_nim


INPUT_FIELDS = ("document_id", "text", "aspect_id", "label", "aspect_type", "mentions", "evidence")
OUTPUT_FIELDS = (
    "author_emotion_label", "aspect_valid", "aspect_review_note", "annotator_id", "verified_at",
    "needs_adjudication", "locked", "second_annotator_id", "agreed", "human_notes",
)
EMOTIONS = ("joy", "sadness", "fear", "anger", "surprise", "disgust", "neutral")


def source_row(number=1):
    return {
        "document_id": f"doc-{number}",
        "text": f"Город {number} радует автора.",
        "aspect_id": f"theme.city.{number}",
        "label": "Город",
        "aspect_type": "theme",
        "mentions": json.dumps([{"aspect_quote": "Город"}], ensure_ascii=False),
        "evidence": f"Город {number} радует автора.",
    }


def write_input(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=INPUT_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def chat_response(answer):
    return io.BytesIO(json.dumps({"choices": [{"message": {"content": json.dumps(answer)}}]}).encode())


def accepted_answers(emotion="joy"):
    return [
        {"aspect_valid": "accepted", "review_notes": ""},
        {"author_emotion_label": emotion, "needs_review": False, "review_notes": ""},
    ]


def run_cli(input_path, output_dir, *extra):
    return annotate_nim.main([
        "--input", str(input_path), "--output-dir", str(output_dir), "--qps", "0", *extra,
    ])


def test_success_two_stage_outputs_checkpoint_manifest_and_input_immutability(tmp_path, monkeypatch, capsys):
    secret = "test-only-nvidia-secret"
    monkeypatch.setenv("NVIDIA_API_KEY", secret)
    monkeypatch.delenv("NGC_API_KEY", raising=False)
    monkeypatch.delenv("NVIDIA_MODEL", raising=False)
    source = tmp_path / "annotation-blind.csv"
    write_input(source, [source_row()])
    before = source.read_bytes()
    requests = []

    def fake_urlopen(request, timeout):
        requests.append((request, timeout))
        answers = accepted_answers()
        return chat_response(answers[len(requests) - 1])

    monkeypatch.setattr(annotate_nim, "urlopen", fake_urlopen)
    output = tmp_path / "out"

    assert run_cli(source, output) == 0

    assert len(requests) == 2
    for request, timeout in requests:
        assert request.full_url == "https://integrate.api.nvidia.com/v1/chat/completions"
        assert request.get_method() == "POST"
        assert request.headers["Authorization"] == f"Bearer {secret}"
        assert timeout == 120.0
        payload = json.loads(request.data)
        assert payload["model"] == "nvidia/nemotron-3-ultra-550b-a55b"
        assert payload["response_format"] == {"type": "json_object"}
        assert payload["temperature"] == 0
        assert payload["max_tokens"] == 1024
        assert payload["chat_template_kwargs"] == {"enable_thinking": False}
        assert len(payload["messages"]) == 2
    with output.joinpath("annotated.csv").open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        assert tuple(reader.fieldnames) == INPUT_FIELDS + OUTPUT_FIELDS
        annotated = list(reader)
    assert len(annotated) == 1
    assert annotated[0]["author_emotion_label"] == "joy"
    assert annotated[0]["aspect_valid"] == "accepted"
    assert annotated[0]["needs_adjudication"] == "False"
    assert annotated[0]["locked"] == "False"
    assert annotated[0]["annotator_id"] == "nim:nvidia/nemotron-3-ultra-550b-a55b"
    assert annotated[0]["verified_at"].endswith("Z")
    annotations = read_jsonl(output / "annotations.jsonl")
    assert len(annotations) == 1
    assert annotations[0]["needs_adjudication"] is False
    assert annotations[0]["locked"] is False
    assert annotations[0]["author_emotion_label"] == "joy"
    assert len(read_jsonl(output / "raw-responses.jsonl")) == 2
    assert (output / "errors.jsonl").read_bytes() == b""
    assert (output / "checkpoint.json").is_file()
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["model"] == "nvidia/nemotron-3-ultra-550b-a55b"
    assert manifest["base_url"] == "https://integrate.api.nvidia.com/v1/chat/completions"
    assert manifest["input_sha256"] == hashlib.sha256(before).hexdigest()
    assert set(manifest["output_sha256"]) >= {"annotated.csv", "annotations.jsonl"}
    assert manifest["counts"] == {"input_rows": 1, "selected_rows": 1, "completed_rows": 1, "resumed_rows": 0,
                                 "failed_rows": 0}
    assert manifest["class_distribution"] == {emotion: int(emotion == "joy") for emotion in EMOTIONS}
    assert manifest["evaluation_mode"] == "llm_judged"
    assert manifest["human_verification"] is False
    assert manifest["agreement"] == "NOT_AVAILABLE"
    assert source.read_bytes() == before
    captured = capsys.readouterr()
    for path in output.iterdir():
        assert secret not in path.read_text(encoding="utf-8")
    assert secret not in captured.out + captured.err


def test_retry_429_5xx_and_network_with_exponential_jitter(tmp_path, monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "retry-test-key")
    source = tmp_path / "annotation-blind.csv"
    write_input(source, [source_row()])
    output = tmp_path / "out"
    aspect, emotion = accepted_answers()
    attempts = iter([
        HTTPError(annotate_nim.BASE_URL, 429, "rate limited", hdrs=None, fp=io.BytesIO(b'{"error":"slow down"}')),
        HTTPError(annotate_nim.BASE_URL, 500, "server", hdrs=None, fp=io.BytesIO(b'{"error":"temporary"}')),
        chat_response(aspect),
        URLError("temporary network outage"),
        chat_response(emotion),
    ])
    requests = []

    def fake_urlopen(request, timeout):
        requests.append(request)
        attempt = next(attempts)
        if isinstance(attempt, BaseException):
            raise attempt
        return attempt

    monkeypatch.setattr(annotate_nim, "urlopen", fake_urlopen)
    sleeps = []
    monkeypatch.setattr(annotate_nim.time, "sleep", sleeps.append)
    monkeypatch.setattr(annotate_nim.random, "uniform", lambda low, high: 0.25)

    assert run_cli(source, output) == 0

    assert len(requests) == 5
    assert sleeps == [1.25, 2.25, 1.25]
    assert len(read_jsonl(output / "raw-responses.jsonl")) == 5
    errors = read_jsonl(output / "errors.jsonl")
    assert [error["status"] for error in errors] == [429, 500, None]
    assert [error["attempt"] for error in errors] == [1, 2, 1]
    assert read_jsonl(output / "annotations.jsonl")[0]["author_emotion_label"] == "joy"


@pytest.mark.parametrize("status", [400, 401, 403])
def test_auth_and_bad_request_fail_fast_without_secret_leakage(tmp_path, monkeypatch, capsys, status):
    secret = f"secret-for-{status}"
    monkeypatch.setenv("NVIDIA_API_KEY", secret)
    source = tmp_path / "annotation-blind.csv"
    write_input(source, [source_row()])
    output = tmp_path / "out"
    calls = []

    def unauthorized(request, timeout):
        calls.append(request)
        body = json.dumps({"error": f"rejected Bearer {secret}"}).encode()
        raise HTTPError(request.full_url, status, "denied", hdrs=None, fp=io.BytesIO(body))

    monkeypatch.setattr(annotate_nim, "urlopen", unauthorized)
    monkeypatch.setattr(annotate_nim.time, "sleep", lambda seconds: pytest.fail("fail-fast HTTP must not sleep"))

    assert run_cli(source, output) == 1

    assert len(calls) == 1
    assert not (output / "checkpoint.json").exists()
    # A failing row no longer aborts the batch: outputs exist but contain no annotation.
    assert read_jsonl(output / "annotations.jsonl") == []
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["counts"]["completed_rows"] == 0
    assert manifest["counts"]["failed_rows"] == 1
    assert len(read_jsonl(output / "raw-responses.jsonl")) == 1
    assert len(read_jsonl(output / "errors.jsonl")) == 1
    artifacts = "".join(path.read_text(encoding="utf-8") for path in output.iterdir())
    assert "[REDACTED]" in artifacts
    assert secret not in artifacts
    assert secret not in capsys.readouterr().err


def chat_content(content):
    return io.BytesIO(json.dumps({"choices": [{"message": {"content": content}}]}).encode())


@pytest.mark.parametrize("content", [
    "not JSON",
    '```json\n{"aspect_valid":"accepted","review_notes":""}\n```',
    'prefix {"aspect_valid":"accepted","review_notes":""}',
    '{"aspect_valid":"accepted"}',
    '{"aspect_valid":"maybe","review_notes":""}',
])
def test_invalid_or_nonexact_json_fails_without_fake_annotation(tmp_path, monkeypatch, content):
    monkeypatch.setenv("NVIDIA_API_KEY", "invalid-json-test-key")
    source = tmp_path / "annotation-blind.csv"
    write_input(source, [source_row()])
    output = tmp_path / "out"
    calls = []
    monkeypatch.setattr(annotate_nim, "urlopen", lambda request, timeout: calls.append(request) or chat_content(content))
    monkeypatch.setattr(annotate_nim.time, "sleep", lambda seconds: pytest.fail("invalid JSON must not be retried"))

    assert run_cli(source, output) == 1

    assert len(calls) == 1
    assert len(read_jsonl(output / "raw-responses.jsonl")) == 1
    assert len(read_jsonl(output / "errors.jsonl")) == 1
    assert not (output / "checkpoint.json").exists()
    assert read_jsonl(output / "annotations.jsonl") == []
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["counts"]["completed_rows"] == 0
    assert manifest["counts"]["failed_rows"] == 1


def test_missing_key_never_calls_http_or_creates_outputs(tmp_path, monkeypatch):
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    monkeypatch.delenv("NGC_API_KEY", raising=False)
    source = tmp_path / "annotation-blind.csv"
    write_input(source, [source_row()])
    monkeypatch.setattr(annotate_nim, "urlopen", lambda *args: pytest.fail("HTTP without a key is forbidden"))

    assert run_cli(source, tmp_path / "out") == 1

    assert not (tmp_path / "out").exists()


@pytest.mark.parametrize("aspect_state,emotion,emotion_review,expected_label,expected_adjudication", [
    ("accepted", "joy", False, "joy", False),
    ("accepted", "neutral", False, "neutral", False),
    ("rejected", "anger", False, "", False),
    ("needs_review", "neutral", False, "", True),
    ("accepted", "", True, "", True),
])
def test_aspect_and_emotion_states_never_substitute_neutral(
    tmp_path, monkeypatch, aspect_state, emotion, emotion_review, expected_label, expected_adjudication,
):
    monkeypatch.setenv("NVIDIA_API_KEY", "states-test-key")
    source = tmp_path / "annotation-blind.csv"
    write_input(source, [source_row()])
    output = tmp_path / "out"
    answers = iter([
        {"aspect_valid": aspect_state, "review_notes": "aspect note"},
        {"author_emotion_label": emotion, "needs_review": emotion_review, "review_notes": "emotion note"},
    ])
    calls = []
    monkeypatch.setattr(
        annotate_nim, "urlopen",
        lambda request, timeout: calls.append(request) or chat_response(next(answers)),
    )

    assert run_cli(source, output) == 0

    assert len(calls) == 2, "every aspect must have both structured calls"
    row = read_jsonl(output / "annotations.jsonl")[0]
    assert row["aspect_valid"] == aspect_state
    assert row["author_emotion_label"] == expected_label
    assert row["needs_adjudication"] is expected_adjudication
    assert row["aspect_review_note"] == "aspect note; emotion note"
    assert row["locked"] is False


def test_factual_text_without_author_emotion_is_labelled_neutral_not_refused(tmp_path, monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "neutral-default-test-key")
    source = tmp_path / "annotation-blind.csv"
    write_input(source, [source_row()])
    output = tmp_path / "out"
    requests = []
    answers = iter([
        {"aspect_valid": "accepted", "review_notes": "aspect ok"},
        {"author_emotion_label": "neutral", "needs_review": False, "review_notes": "factual report"},
    ])

    def fake_urlopen(request, timeout):
        requests.append(json.loads(request.data))
        return chat_response(next(answers))

    monkeypatch.setattr(annotate_nim, "urlopen", fake_urlopen)

    assert run_cli(source, output) == 0

    row = read_jsonl(output / "annotations.jsonl")[0]
    assert row["author_emotion_label"] == "neutral"
    assert row["needs_adjudication"] is False
    emotion_prompt = requests[1]["messages"][0]["content"]
    assert "that IS the label neutral" in emotion_prompt
    assert "Do not use an empty label" in emotion_prompt


def test_resume_after_interruption_skips_checkpointed_rows(tmp_path, monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "resume-test-key")
    source = tmp_path / "annotation-blind.csv"
    write_input(source, [source_row(1), source_row(2)])
    output = tmp_path / "out"
    first_aspect, first_emotion = accepted_answers("joy")
    interrupted = iter([
        chat_response(first_aspect), chat_response(first_emotion),
        HTTPError(annotate_nim.BASE_URL, 400, "bad row", hdrs=None, fp=io.BytesIO(b'{"error":"bad request"}')),
    ])

    def first_urlopen(request, timeout):
        attempt = next(interrupted)
        if isinstance(attempt, BaseException):
            raise attempt
        return attempt

    monkeypatch.setattr(annotate_nim, "urlopen", first_urlopen)
    assert run_cli(source, output) == 1
    checkpoint = json.loads((output / "checkpoint.json").read_text(encoding="utf-8"))
    assert [row["document_id"] for row in checkpoint["annotations"]] == ["doc-1"]
    assert len(read_jsonl(output / "raw-responses.jsonl")) == 3

    resumed_calls = []
    second_answers = iter(accepted_answers("sadness"))

    def second_urlopen(request, timeout):
        resumed_calls.append(request)
        return chat_response(next(second_answers))

    monkeypatch.setattr(annotate_nim, "urlopen", second_urlopen)
    assert run_cli(source, output) == 0

    assert len(resumed_calls) == 2
    resumed_documents = [json.loads(json.loads(request.data)["messages"][1]["content"])["document_id"]
                         for request in resumed_calls]
    assert resumed_documents == ["doc-2", "doc-2"]
    annotations = read_jsonl(output / "annotations.jsonl")
    assert [(row["document_id"], row["author_emotion_label"]) for row in annotations] == [
        ("doc-1", "joy"), ("doc-2", "sadness"),
    ]
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["counts"] == {"input_rows": 2, "selected_rows": 2, "completed_rows": 2, "resumed_rows": 1,
                                 "failed_rows": 0}
    assert len(read_jsonl(output / "raw-responses.jsonl")) == 5
    assert len(read_jsonl(output / "errors.jsonl")) == 1


def test_dry_run_limit_and_cli_model_precedence_without_key_or_http(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    monkeypatch.delenv("NGC_API_KEY", raising=False)
    monkeypatch.setenv("NVIDIA_MODEL", "environment-model")
    source = tmp_path / "annotation-blind.csv"
    write_input(source, [source_row(1), source_row(2)])
    output = tmp_path / "out"
    monkeypatch.setattr(annotate_nim, "urlopen", lambda *args: pytest.fail("dry-run must not call HTTP"))

    assert run_cli(source, output, "--dry-run", "--limit", "1", "--model", "cli-model") == 0

    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "DRY_RUN"
    assert result["model"] == "cli-model"
    assert result["base_url"] == annotate_nim.BASE_URL
    assert len(result["rows"]) == 1
    assert result["rows"][0]["document_id"] == "doc-1"
    assert len(result["rows"][0]["requests"]) == 2
    assert all(request["model"] == "cli-model" for request in result["rows"][0]["requests"])
    assert all(request["response_format"] == {"type": "json_object"}
               for request in result["rows"][0]["requests"])
    assert not output.exists()


def test_limit_processes_only_selected_input_prefix(tmp_path, monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "limit-test-key")
    source = tmp_path / "annotation-blind.csv"
    write_input(source, [source_row(1), source_row(2), source_row(3)])
    output = tmp_path / "out"
    answers = iter([answer for _ in range(2) for answer in accepted_answers()])
    calls = []
    monkeypatch.setattr(
        annotate_nim, "urlopen", lambda request, timeout: calls.append(request) or chat_response(next(answers)),
    )

    assert run_cli(source, output, "--limit", "2") == 0

    assert len(calls) == 4
    annotations = read_jsonl(output / "annotations.jsonl")
    assert [row["document_id"] for row in annotations] == ["doc-1", "doc-2"]
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["counts"] == {"input_rows": 3, "selected_rows": 2, "completed_rows": 2, "resumed_rows": 0,
                                 "failed_rows": 0}


def test_list_models_uses_models_endpoint_and_ngc_env_key(tmp_path, monkeypatch, capsys):
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    monkeypatch.setenv("NGC_API_KEY", "ngc-list-test-key")
    calls = []

    def fake_urlopen(request, timeout):
        calls.append(request)
        return io.BytesIO(b'{"data":[{"id":"model-b"},{"id":"model-a"}]}')

    monkeypatch.setattr(annotate_nim, "urlopen", fake_urlopen)

    assert annotate_nim.main(["--list-models"]) == 0

    assert len(calls) == 1
    assert calls[0].full_url == "https://integrate.api.nvidia.com/v1/models"
    assert calls[0].get_method() == "GET"
    assert calls[0].headers["Authorization"] == "Bearer ngc-list-test-key"
    assert json.loads(capsys.readouterr().out) == {"status": "COMPLETE", "models": ["model-a", "model-b"]}
    assert not (tmp_path / "nim-annotations").exists()


def test_v2_aliases_and_all_original_columns_are_preserved(tmp_path, monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "v2-schema-test-key")
    original = source_row()
    v2_row = {
        "document_id": original["document_id"], "text": original["text"],
        "aspect_id": original["aspect_id"], "label": original["label"], "aspect_type": original["aspect_type"],
        "aspect_mentions": original["mentions"], "sentence_evidence": original["evidence"],
        "author_emotion_label": "", "needs_adjudication": "False", "annotator_id": "", "verified_at": "",
        "second_annotator_id": "", "agreed": "", "locked": "False", "human_notes": "",
        "aspect_valid": "", "aspect_review_note": "", "dataset_note": "preserve-this-extra-column",
    }
    source = tmp_path / "annotation-blind.csv"
    with source.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=tuple(v2_row), lineterminator="\n")
        writer.writeheader()
        writer.writerow(v2_row)
    output = tmp_path / "out"
    answers = iter(accepted_answers())
    requests = []
    monkeypatch.setattr(
        annotate_nim, "urlopen", lambda request, timeout: requests.append(request) or chat_response(next(answers)),
    )

    assert run_cli(source, output) == 0

    with (output / "annotated.csv").open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        assert tuple(reader.fieldnames) == tuple(v2_row)
        annotated = list(reader)[0]
    assert annotated["dataset_note"] == "preserve-this-extra-column"
    assert annotated["aspect_mentions"] == original["mentions"]
    assert annotated["sentence_evidence"] == original["evidence"]
    assert annotated["author_emotion_label"] == "joy"
    assert annotated["aspect_valid"] == "accepted"
    json_row = read_jsonl(output / "annotations.jsonl")[0]
    assert json_row["dataset_note"] == "preserve-this-extra-column"
    for request in requests:
        prompt_row = json.loads(json.loads(request.data)["messages"][1]["content"])
        assert set(prompt_row) == set(INPUT_FIELDS)
        assert prompt_row["mentions"] == original["mentions"]
        assert prompt_row["evidence"] == original["evidence"]
        assert "dataset_note" not in request.data.decode("utf-8")


def test_custom_retries_allows_more_than_default_three_attempts(tmp_path, monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "custom-retries-test-key")
    source = tmp_path / "annotation-blind.csv"
    write_input(source, [source_row()])
    output = tmp_path / "out"
    aspect, emotion = accepted_answers()
    attempts = iter([
        TimeoutError("timeout-1"), TimeoutError("timeout-2"),
        TimeoutError("timeout-3"), TimeoutError("timeout-4"),
        chat_response(aspect), chat_response(emotion),
    ])
    requests = []

    def fake_urlopen(request, timeout):
        requests.append(request)
        attempt = next(attempts)
        if isinstance(attempt, BaseException):
            raise attempt
        return attempt

    monkeypatch.setattr(annotate_nim, "urlopen", fake_urlopen)
    monkeypatch.setattr(annotate_nim.time, "sleep", lambda seconds: None)

    assert run_cli(source, output, "--retries", "5") == 0

    assert len(requests) == 6
    assert [record["attempt"] for record in read_jsonl(output / "errors.jsonl")] == [1, 2, 3, 4]
    assert read_jsonl(output / "annotations.jsonl")[0]["author_emotion_label"] == "joy"


def test_reasoning_content_and_text_parts_are_supported(tmp_path, monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "reasoning-content-test-key")
    source = tmp_path / "annotation-blind.csv"
    write_input(source, [source_row()])
    output = tmp_path / "out"
    aspect, emotion = accepted_answers()
    marker = "<|close|" + "think" + "<|sep|>"
    responses = iter([
        {"content": None, "reasoning_content": "analysis" + marker + json.dumps(aspect)},
        {"content": [{"type": "text", "text": json.dumps(emotion)}]},
    ])

    def fake_urlopen(request, timeout):
        return io.BytesIO(json.dumps({"choices": [{"message": next(responses)}]}).encode())

    monkeypatch.setattr(annotate_nim, "urlopen", fake_urlopen)

    assert run_cli(source, output) == 0

    annotated = read_jsonl(output / "annotations.jsonl")[0]
    assert annotated["aspect_valid"] == "accepted"
    assert annotated["author_emotion_label"] == "joy"


def test_reasoning_without_final_answer_fails_without_fake_annotation(tmp_path, monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "reasoning-without-answer-test-key")
    source = tmp_path / "annotation-blind.csv"
    write_input(source, [source_row()])
    output = tmp_path / "out"
    response = {"content": None, "reasoning_content": "analysis without a final answer"}
    monkeypatch.setattr(
        annotate_nim, "urlopen",
        lambda request, timeout: io.BytesIO(json.dumps({"choices": [{"message": response}]}).encode()),
    )

    assert run_cli(source, output) == 1
    assert read_jsonl(output / "annotations.jsonl") == []
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["counts"]["completed_rows"] == 0
    assert manifest["counts"]["failed_rows"] == 1


def test_one_failing_row_does_not_discard_the_rest_of_the_batch(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("NVIDIA_API_KEY", "partial-batch-test-key")
    source = tmp_path / "annotation-blind.csv"
    write_input(source, [source_row(1), source_row(2)])
    output = tmp_path / "out"
    calls = []

    def fake_urlopen(request, timeout):
        payload = json.loads(request.data)
        calls.append(payload)
        if payload["messages"][1]["content"].find('"document_id":"doc-1"') >= 0:
            raise TimeoutError("simulated read timeout")
        stage = "aspect_valid" if "aspect_valid" in payload["messages"][0]["content"] else "author_emotion"
        answer = {"aspect_valid": "accepted", "review_notes": ""} if stage == "aspect_valid" else {
            "author_emotion_label": "joy", "needs_review": False, "review_notes": "",
        }
        return chat_response(answer)

    monkeypatch.setattr(annotate_nim, "urlopen", fake_urlopen)
    monkeypatch.setattr(annotate_nim.time, "sleep", lambda seconds: None)

    assert run_cli(source, output, "--retries", "1") == 1

    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["counts"]["completed_rows"] == 1
    assert manifest["counts"]["failed_rows"] == 1
    assert manifest["failed_rows"][0]["document_id"] == "doc-1"
    annotations = read_jsonl(output / "annotations.jsonl")
    assert len(annotations) == 1
    assert annotations[0]["document_id"] == "doc-2"
    assert read_jsonl(output / "failed-rows.jsonl")[0]["aspect_id"] == "theme.city.1"
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "INCOMPLETE"
    assert result["counts"]["failed_rows"] == 1

    # Resume retries only the failed row and keeps the successful one.
    def resumed_urlopen(request, timeout):
        payload = json.loads(request.data)
        stage = "aspect_valid" if "aspect_valid" in payload["messages"][0]["content"] else "author_emotion"
        answer = {"aspect_valid": "accepted", "review_notes": ""} if stage == "aspect_valid" else {
            "author_emotion_label": "joy", "needs_review": False, "review_notes": "",
        }
        return chat_response(answer)

    monkeypatch.setattr(annotate_nim, "urlopen", resumed_urlopen)
    assert run_cli(source, output, "--retries", "1") == 0
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["counts"]["completed_rows"] == 2
    assert manifest["counts"]["failed_rows"] == 0
    assert manifest["counts"]["resumed_rows"] == 1


def test_fallback_model_is_used_for_a_failing_row(tmp_path, monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "fallback-model-test-key")
    source = tmp_path / "annotation-blind.csv"
    write_input(source, [source_row(1)])
    output = tmp_path / "out"
    models = []

    def fake_urlopen(request, timeout):
        payload = json.loads(request.data)
        models.append(payload["model"])
        if payload["model"] == "primary-model":
            raise TimeoutError("simulated primary timeout")
        stage = "aspect_valid" if "aspect_valid" in payload["messages"][0]["content"] else "author_emotion"
        answer = {"aspect_valid": "accepted", "review_notes": ""} if stage == "aspect_valid" else {
            "author_emotion_label": "joy", "needs_review": False, "review_notes": "",
        }
        return chat_response(answer)

    monkeypatch.setattr(annotate_nim, "urlopen", fake_urlopen)
    monkeypatch.setattr(annotate_nim.time, "sleep", lambda seconds: None)

    assert run_cli(source, output, "--retries", "1", "--model", "primary-model",
                  "--fallback-model", "backup-model") == 0

    assert "primary-model" in models
    assert "backup-model" in models
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["counts"]["completed_rows"] == 1
    assert manifest["counts"]["failed_rows"] == 0
    assert read_jsonl(output / "annotations.jsonl")[0]["annotator_id"] == "nim:backup-model"


def test_thinking_can_be_enabled_and_max_tokens_configured(tmp_path, monkeypatch):
    monkeypatch.setenv("NVIDIA_API_KEY", "thinking-test-key")
    source = tmp_path / "annotation-blind.csv"
    write_input(source, [source_row()])
    output = tmp_path / "out"
    requests = []
    answers = iter(accepted_answers())

    def fake_urlopen(request, timeout):
        requests.append(json.loads(request.data))
        return chat_response(next(answers))

    monkeypatch.setattr(annotate_nim, "urlopen", fake_urlopen)

    assert run_cli(source, output, "--enable-thinking", "--max-tokens", "256") == 0

    assert all(payload["max_tokens"] == 256 for payload in requests)
    assert all("chat_template_kwargs" not in payload for payload in requests)
