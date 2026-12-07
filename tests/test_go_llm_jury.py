import csv
import hashlib
import io
import json
from pathlib import Path
from urllib.error import HTTPError, URLError

import pytest

from tools.evaluate_go_quality_review import evaluate_quality_review
from tools.train_go_auxiliary import QualityGateError
from tools.run_go_llm_jury import (
    Q4_MODEL,
    Q8_MODEL,
    RU_JEV_REVISION,
    parse_chat_response,
    parse_systemone_response,
    resolve_row,
    run_jury,
)


REVIEW_QUOTAS = {"disgust": 12, "surprise": 4, "anger": 4, "neutral": 4}
Q4_DIGEST = "d99f22c363cea449151cc473887de081b98ca98e8a29b1a8710e09da916f2c79"
Q8_DIGEST = "6aa3fde96874d5d9f03306e795016e232610aaa5f19efcb107bf9311c712ccd9"


def chat_bytes(answer, model=Q4_MODEL):
    return json.dumps({
        "model": model,
        "message": {"role": "assistant", "content": json.dumps(answer)},
    }).encode()


def test_chat_parser_requires_exact_id_and_structured_yes_no():
    raw = chat_bytes({
        "source_id": "source-1", "label_correct": "yes", "translation_ok": "no",
    })

    assert parse_chat_response(raw, "source-1") == {
        "source_id": "source-1", "label_correct": "yes", "translation_ok": "no",
    }


@pytest.mark.parametrize("answer", [
    {"source_id": "other", "label_correct": "yes", "translation_ok": "yes"},
    {"label_correct": "yes", "translation_ok": "yes"},
    {"source_id": "source-1", "label_correct": "maybe", "translation_ok": "yes"},
    {"source_id": "source-1", "label_correct": "yes"},
    {"source_id": "source-1", "label_correct": "yes", "translation_ok": "yes", "extra": 1},
])
def test_chat_parser_rejects_missing_mismatched_or_non_contract_answers(answer):
    with pytest.raises(ValueError):
        parse_chat_response(chat_bytes(answer), "source-1")


def systemone_bytes(source_id="source-1", label="yes", translation="no", model="ru-jev-v1.3"):
    return json.dumps({
        "model": model,
        "answers": {
            "source_id": {"type": "choice", "choice": source_id},
            "label_correct": {"type": "choice", "choice": label},
            "translation_ok": {"type": "choice", "choice": translation},
        },
    }).encode()


def test_systemone_parser_requires_structured_id_and_yes_no_choices():
    assert parse_systemone_response(systemone_bytes(), "source-1") == {
        "source_id": "source-1", "label_correct": "yes", "translation_ok": "no",
    }


@pytest.mark.parametrize("raw", [
    systemone_bytes(source_id="invalid"),
    systemone_bytes(label="maybe"),
    systemone_bytes(translation=""),
    json.dumps({"model": "ru-jev-v1.3", "answers": {}}).encode(),
])
def test_systemone_parser_rejects_missing_mismatched_or_invalid_choices(raw):
    with pytest.raises(ValueError):
        parse_systemone_response(raw, "source-1")


def vote(source_id="source-1", label="yes", translation="yes", valid=True):
    return {
        "valid": valid,
        "answer": {
            "source_id": source_id, "label_correct": label, "translation_ok": translation,
        },
    }


def test_majority_agreement_needs_no_arbitrator_and_conflict_uses_q8():
    agreed = resolve_row("source-1", vote(), vote(), q8=vote(valid=False))
    assert agreed["llm_label_correct"] == "yes"
    assert agreed["llm_translation_ok"] == "yes"
    assert agreed["needs_review"] is False
    assert agreed["q8_arbitration_required"] is False

    arbitrated = resolve_row(
        "source-1", vote(label="yes"), vote(label="no"),
        q8=vote(label="no", translation="no"),
    )
    assert arbitrated["llm_label_correct"] == "no"
    assert arbitrated["llm_translation_ok"] == "yes"
    assert arbitrated["needs_review"] is False
    assert arbitrated["q8_arbitration_required"] is True
    assert arbitrated["resolutions"]["label_correct"] == "arbitrated_majority"
    assert arbitrated["resolutions"]["translation_ok"] == "base_agreement"


def test_invalid_base_or_failed_arbitration_is_conservative_and_needs_review():
    failed_tiebreak = resolve_row(
        "source-1", vote(label="yes"), vote(label="no"), q8=vote(valid=False),
    )
    assert failed_tiebreak["llm_label_correct"] == "no"
    assert failed_tiebreak["needs_review"] is True
    assert failed_tiebreak["resolutions"]["label_correct"] == "unresolved_arbitration"

    missing_id = resolve_row("source-1", vote(source_id="wrong"), vote(), q8=vote())
    assert missing_id["llm_label_correct"] == "no"
    assert missing_id["llm_translation_ok"] == "no"
    assert missing_id["needs_review"] is True
    assert missing_id["q8_arbitration_required"] is False
    assert set(missing_id["resolutions"].values()) == {"unresolved_invalid_base"}


def write_mock_inputs(root: Path):
    train_path = root / "train.jsonl"
    review_path = root / "quality-review.csv"
    train_rows, review_rows = [], []
    for label, quota in REVIEW_QUOTAS.items():
        for index in range(quota):
            source_id = f"source-{label}-{index}"
            train_rows.append({
                "id": f"row-{label}-{index}", "text": f"Русский текст {source_id}", "label": label,
                "provenance": {"source_id": source_id},
            })
            review_rows.append({
                "source_id": source_id, "ru_text": f"Русский текст {source_id}",
                "english_text": f"English text {source_id}", "source_label": label,
                "human_label_correct": "", "human_translation_ok": "", "human_notes": "",
            })
    train_path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in train_rows), encoding="utf-8",
    )
    with review_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(review_rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(review_rows)
    return train_path, review_path


class FakeTransport:
    def __init__(self, failure=None):
        self.failure = failure
        self.calls = []
        self.q8_calls = 0

    def __call__(self, url, body, timeout):
        self.calls.append((url, body))
        if url.endswith("/api/tags"):
            return json.dumps({"models": [
                {"name": Q4_MODEL, "digest": Q4_DIGEST, "details": {"quantization_level": "Q4_K_M"}},
                {"name": Q8_MODEL, "digest": Q8_DIGEST, "details": {"quantization_level": "Q8_0"}},
            ]}).encode()
        if url.endswith("/health"):
            return json.dumps({
                "status": "ok", "path": str(Path("cache") / RU_JEV_REVISION),
                "model": "besktech/ru-jev", "device": "cpu",
            }).encode()
        request = json.loads(body)
        if url.endswith("/api/chat"):
            item = json.loads(request["messages"][1]["content"])
            source_id = item["source_id"]
            model = request["model"]
            label = "no" if model == Q8_MODEL and source_id == "source-anger-0" else "yes"
            response_id = "wrong-id" if self.failure == "missing_id" and model == Q4_MODEL \
                and source_id == "source-disgust-0" else source_id
            if self.failure == "q8_transport" and model == Q8_MODEL:
                raise URLError("invented arbitration outage")
            if self.failure == "q4_http" and model == Q4_MODEL and source_id == "source-disgust-0":
                raise HTTPError(
                    url, 400, "Bad Request", hdrs=None,
                    fp=io.BytesIO(b'{"error":"nimble does not support chat"}'),
                )
            return chat_bytes({
                "source_id": response_id, "label_correct": label, "translation_ok": "yes",
            }, model=model)
        if url.endswith("/v1/systemone") and request["model"] in {Q4_MODEL, Q8_MODEL}:
            source_id = request["state"]["source_id"]
            model = request["model"]
            label = "no" if model == Q8_MODEL and source_id == "source-anger-0" else "yes"
            response_id = "wrong-id" if self.failure == "missing_id" and model == Q4_MODEL \
                and source_id == "source-disgust-0" else source_id
            if model == Q8_MODEL:
                self.q8_calls += 1
            if self.failure == "q8_transient" and self.q8_calls == 1:
                raise HTTPError(
                    url, 500, "Internal Server Error", hdrs=None,
                    fp=io.BytesIO(b'{"error":"invented transient CUDA failure"}'),
                )
            if self.failure == "q8_transport" and model == Q8_MODEL:
                raise URLError("invented arbitration outage")
            if self.failure == "q4_http" and model == Q4_MODEL and source_id == "source-disgust-0":
                raise HTTPError(
                    url, 400, "Bad Request", hdrs=None,
                    fp=io.BytesIO(b'{"error":"nimble does not support chat"}'),
                )
            return systemone_bytes(source_id=response_id, label=label, translation="yes", model=model)
        if url.endswith("/v1/systemone"):
            source_id = request["state"]["source_id"]
            label = "no" if source_id == "source-anger-0" and self.failure not in {"missing_id", "q4_http"} else "yes"
            return systemone_bytes(source_id=source_id, label=label, translation="yes")
        raise AssertionError(url)


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def decision_hash(result):
    payload = {key: value for key, value in result.items() if key != "decision_sha256"}
    canonical = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False,
    ).encode()
    return hashlib.sha256(canonical).hexdigest()


def test_mock_run_writes_external_evidence_llm_csv_and_deterministic_decision(tmp_path):
    train_path, review_path = write_mock_inputs(tmp_path)
    output = tmp_path / "out"
    protected = {path: path.read_bytes() for path in (train_path, review_path)}
    first_transport = FakeTransport()

    first = run_jury(review_path, train_path, output, transport=first_transport)
    artifacts = {path.name: path.read_bytes() for path in output.iterdir() if path.is_file()}
    second_transport = FakeTransport()
    second = run_jury(review_path, train_path, output, transport=second_transport)

    assert first == second
    assert {path.name: path.read_bytes() for path in output.iterdir() if path.is_file()} == artifacts
    assert {path: path.read_bytes() for path in protected} == protected
    assert sum(json.loads(body)["model"] == Q8_MODEL for url, body in second_transport.calls if body and url.endswith("/v1/systemone")) == 1
    responses = read_jsonl(output / "jury-responses.jsonl")
    assert len(responses) == 49
    assert sum(row["judge"] == "q8_arbitrator" for row in responses) == 1
    assert all(row["request_sha256"] and row["raw_response_sha256"] for row in responses)
    assert all(row["model_revision"] for row in responses)
    with (output / "quality-review-llm.csv").open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        review = list(reader)
        assert not any(field.startswith("human_") for field in reader.fieldnames)
    assert len(review) == 24
    assert all(row["evaluation_mode"] == "llm_judged" for row in review)
    assert next(row for row in review if row["source_id"] == "source-anger-0")["llm_label_correct"] == "no"
    decision = json.loads((output / "quality-decision.json").read_text(encoding="utf-8"))
    assert decision["evaluation_mode"] == "llm_judged"
    assert decision["sample"]["human_verification"] is False
    assert decision["quality_claim"] is False and decision["training_run"] is False
    assert decision["counts"]["reviewed_rows"] == 24
    assert decision["decision_sha256"] == decision_hash(decision)


@pytest.mark.parametrize("failure,expected_q8_calls", [
    ("missing_id", 0), ("q8_transport", 1), ("q4_http", 0),
])
def test_mock_failures_are_explicit_conservative_and_never_fall_back(tmp_path, failure, expected_q8_calls):
    train_path, review_path = write_mock_inputs(tmp_path)
    output = tmp_path / "out"

    run_jury(review_path, train_path, output, transport=FakeTransport(failure))

    with (output / "quality-review-llm.csv").open(encoding="utf-8-sig", newline="") as stream:
        rows = {row["source_id"]: row for row in csv.DictReader(stream)}
    target = "source-disgust-0" if failure in {"missing_id", "q4_http"} else "source-anger-0"
    assert rows[target]["llm_label_correct"] == "no"
    assert rows[target]["needs_review"] == "yes"
    responses = read_jsonl(output / "jury-responses.jsonl")
    assert sum(row["judge"] == "q8_arbitrator" for row in responses) == expected_q8_calls
    invalid = next(row for row in responses if row["source_id"] == target and not row["valid"])
    assert invalid["answer"] is None and invalid["errors"]
    if failure == "q4_http":
        assert invalid["raw_response"] == {"error": "nimble does not support chat"}
        assert invalid["raw_response_sha256"]
    decision = json.loads((output / "quality-decision.json").read_text(encoding="utf-8"))
    assert decision["counts"]["needs_review"]["yes"] >= 1


def test_llm_evaluator_rejects_mode_laundering(tmp_path):
    train_path, review_path = write_mock_inputs(tmp_path)
    output = tmp_path / "out"
    run_jury(review_path, train_path, output, transport=FakeTransport())
    llm_path = output / "quality-review-llm.csv"
    with llm_path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        fields, rows = reader.fieldnames, list(reader)
    rows[0]["evaluation_mode"] = "human"
    with llm_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)

    with pytest.raises(QualityGateError):
        evaluate_quality_review(train_path, llm_path, evaluation_mode="llm_judged")


def test_all_judges_use_only_systemone_structured_choice_transport(tmp_path):
    train_path, review_path = write_mock_inputs(tmp_path)
    transport = FakeTransport()

    run_jury(review_path, train_path, tmp_path / "out", transport=transport)

    responses = read_jsonl(tmp_path / "out/jury-responses.jsonl")
    assert all(row["endpoint"].endswith("/v1/systemone") for row in responses)
    assert all(set(row["prompt"]["questions"]) == {"source_id", "label_correct", "translation_ok"} for row in responses)
    assert all(
        all(question["type"] == "choice" and question["criteria"] for question in row["prompt"]["questions"].values())
        for row in responses
    )
    assert all("/api/chat" not in url for url, _ in transport.calls)
    assert {row["model"] for row in responses} == {Q4_MODEL, Q8_MODEL, "ru-jev-v1.3"}


def test_transient_systemone_failure_retries_same_model_and_prompt(tmp_path):
    train_path, review_path = write_mock_inputs(tmp_path)
    transport = FakeTransport("q8_transient")

    run_jury(review_path, train_path, tmp_path / "out", transport=transport)

    responses = read_jsonl(tmp_path / "out/jury-responses.jsonl")
    arbitrator = next(row for row in responses if row["judge"] == "q8_arbitrator")
    assert arbitrator["valid"] is True
    assert len(arbitrator["attempts"]) == 2
    assert arbitrator["attempts"][0]["raw_response"] == {"error": "invented transient CUDA failure"}
    q8_bodies = [body for url, body in transport.calls if body and json.loads(body)["model"] == Q8_MODEL]
    assert len(q8_bodies) == 2 and q8_bodies[0] == q8_bodies[1]
    with (tmp_path / "out/quality-review-llm.csv").open(encoding="utf-8-sig", newline="") as stream:
        row = next(row for row in csv.DictReader(stream) if row["source_id"] == "source-anger-0")
    assert row["needs_review"] == "no" and row["llm_label_correct"] == "no"


def test_present_semantics_cover_non_dominant_label_and_neutral_rule(tmp_path):
    train_path, review_path = write_mock_inputs(tmp_path)
    with review_path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        fields, review_rows = reader.fieldnames, list(reader)
    review_rows[0]["english_text"] = "I am overjoyed and relieved, but I am also disgusted by the smell."
    review_rows[0]["ru_text"] = "Я в восторге и испытываю облегчение, но запах также вызывает у меня отвращение."
    with review_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(review_rows)
    train_rows = read_jsonl(train_path)
    train_rows[0]["text"] = review_rows[0]["ru_text"]
    train_path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in train_rows), encoding="utf-8",
    )

    run_jury(review_path, train_path, tmp_path / "out", transport=FakeTransport())

    responses = read_jsonl(tmp_path / "out/jury-responses.jsonl")
    first = next(row for row in responses if row["judge"] == "q4")
    instructions = first["prompt"]["questions"]["label_correct"]["instructions"]
    assert first["prompt"]["state"]["english_original"] == review_rows[0]["english_text"]
    assert first["prompt"]["state"]["source_label"] == "disgust"
    assert "relevant emotion that is present" in instructions
    assert "more salient" in instructions
    assert "dominant emotion" not in instructions
    assert "neutral=yes only when no explicit emotion is present" in instructions
    assert all(row["prompt_semantics"] == "emotion_present" for row in responses)
    decisions = read_jsonl(tmp_path / "out/jury-decisions.jsonl")
    assert all(row["prompt_semantics"] == "emotion_present" for row in decisions)
    manifest = json.loads((tmp_path / "out/jury-manifest.json").read_text(encoding="utf-8"))
    assert manifest["prompt_semantics"] == "emotion_present"
    assert manifest["prompt_contract"]["version"] == "go-llm-jury-systemone-prompt-v3"
