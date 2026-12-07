import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from tools.run_llm_judged_reserve_eval import (
    Q8_MODEL,
    QWEN_MODEL,
    RU_JEV_MODEL,
    RU_JEV_REVISION,
    build_gold,
    make_chat_prompt,
    parse_chat_response,
    run_judges,
)

EMOTIONS = ("joy", "sadness", "fear", "anger", "surprise", "disgust", "neutral")


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"".join(
        (json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode()
        for row in rows
    ))


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def inputs(tmp_path):
    first_sentence = "Город радует автора."
    second_sentence = "Фантом упомянут."
    text = first_sentence + " " + second_sentence
    city = {"aspect_span": [0, 5], "aspect_quote": "Город", "sentence_span": [0, len(first_sentence)], "sentence_quote": first_sentence}
    ghost_span = [text.index("Фантом"), text.index("Фантом") + len("Фантом")]
    ghost = {"aspect_span": ghost_span, "aspect_quote": "Фантом", "sentence_span": [len(first_sentence) + 1, len(text)], "sentence_quote": second_sentence}
    themes = [{"aspect_id": f"theme.{i}", "label": f"Тема {i}", "aspect_type": "theme", "status": "not_mentioned", "mentions": []} for i in range(12)]
    aspects = [
        {"aspect_id": "entity.city", "label": "Город", "aspect_type": "entity", "status": "mentioned", "mentions": [city]},
        {"aspect_id": "entity.ghost", "label": "Фантом", "aspect_type": "entity", "status": "mentioned", "mentions": [ghost]},
        *themes,
    ]
    candidate = {"document_id": "doc", "text": text, "aspect_candidates": aspects}
    annotations = []
    for aspect in aspects[:2]:
        annotations.append({
            "document_id": "doc", "aspect_id": aspect["aspect_id"], "label": aspect["label"],
            "aspect_type": "entity", "mentions": aspect["mentions"], "author_emotion_label": "",
            "aspect_valid": "", "needs_adjudication": False, "locked": False,
        })
    candidates_path = tmp_path / "candidates.jsonl"
    annotations_path = tmp_path / "annotations.jsonl"
    predictions_path = tmp_path / "predictions.jsonl"
    write_jsonl(candidates_path, [candidate])
    write_jsonl(annotations_path, annotations)
    write_jsonl(predictions_path, [{"document_id": "doc", "secret_prediction": "disgust"}])
    return candidates_path, annotations_path, predictions_path


class FakeTransport:
    def __init__(self, answers):
        self.answers = answers
        self.calls = []

    def __call__(self, url, body, timeout):
        self.calls.append((url, body))
        if body is None:
            if url.endswith("/api/tags"):
                return json.dumps({"models": [{"name": Q8_MODEL, "digest": "6aa3fde96874d5d9f03306e795016e232610aaa5f19efcb107bf9311c712ccd9", "details": {"quantization_level": "Q8_0"}}]}).encode()
            return json.dumps({"status": "ok", "path": str(Path("cache") / RU_JEV_REVISION), "device": "cpu", "biases": {}}).encode()
        request = json.loads(body)
        question = next(iter(request["questions"]))
        key = request["state"]["aspect_id"]
        judge = "primary" if request["model"] == RU_JEV_MODEL else "audit"
        value = self.answers.get((judge, key, question), "needs_review")
        if value == "MALFORMED":
            return b'{"model":"wrong","answers":{}}'
        return json.dumps({
            "model": request["model"],
            "answers": {question: {"type": "choice", "choice": value, "probabilities": {value: 1.0}}},
        }).encode()


def run_case(tmp_path, answers):
    candidates, annotations, predictions = inputs(tmp_path)
    transport = FakeTransport(answers)
    output = tmp_path / "judge"
    manifest = run_judges(candidates, annotations, predictions, output, transport=transport, timeout=1)
    return manifest, transport, output


def default_answers():
    return {
        ("primary", "entity.city", "aspect_valid"): "accepted",
        ("primary", "entity.city", "author_emotion"): "joy",
        ("primary", "entity.ghost", "aspect_valid"): "rejected",
        ("audit", "entity.city", "aspect_valid"): "accepted",
        ("audit", "entity.city", "author_emotion"): "anger",
        ("audit", "entity.ghost", "aspect_valid"): "rejected",
    }


def test_two_stage_order_blind_prompts_rejection_and_primary_precedence(tmp_path):
    manifest, transport, judge_output = run_case(tmp_path, default_answers())
    requests = [json.loads(body) for url, body in transport.calls if body is not None]
    sequence = [(request["model"], request["state"]["aspect_id"], next(iter(request["questions"]))) for request in requests]
    assert sequence == [
        (RU_JEV_MODEL, "entity.city", "aspect_valid"),
        (RU_JEV_MODEL, "entity.city", "author_emotion"),
        (RU_JEV_MODEL, "entity.ghost", "aspect_valid"),
        (Q8_MODEL, "entity.city", "aspect_valid"),
        (Q8_MODEL, "entity.city", "author_emotion"),
        (Q8_MODEL, "entity.ghost", "aspect_valid"),
    ]
    for request in requests:
        assert set(request["state"]) == {"document_id", "document_text", "aspect_id", "aspect_label", "aspect_type", "aspect_mentions"}
        assert "disgust" not in json.dumps(request["state"], ensure_ascii=False)
    judgments = read_jsonl(judge_output / "judgments.jsonl")
    city = next(row for row in judgments if row["aspect_id"] == "entity.city")
    assert city["resolved"] == {"aspect_valid": "accepted", "author_emotion_label": "joy", "source": "primary", "unresolved": False}
    assert city["agreement"] == {"aspect": True, "emotion": False}
    assert manifest["status"] == "COMPLETE"
    assert manifest["evaluation_mode"] == "llm_judged" and manifest["human_verification"] is False

    gold_output = tmp_path / "gold"
    gold_manifest = build_gold(tmp_path / "candidates.jsonl", judge_output / "judgments.jsonl", gold_output)
    gold = read_jsonl(gold_output / "gold.jsonl")[0]
    aspects = {aspect["aspect_id"]: aspect for aspect in gold["aspects"]}
    assert aspects["entity.city"]["emotion"] == "joy"
    assert aspects["entity.ghost"]["status"] == "not_mentioned"
    assert aspects["entity.ghost"]["emotion"] is None and aspects["entity.ghost"]["mentions"] == []
    schema = json.loads((Path(__file__).parents[1] / "schemas/gold.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(gold)
    assert gold_manifest["status"] == "COMPLETE"
    assert gold_manifest["evaluation_mode"] == "llm_judged"
    assert gold_manifest["human_verification"] is False
    assert gold_manifest["inter_annotator_agreement"] == "NOT_AVAILABLE"


def test_q8_only_resolves_primary_needs_review(tmp_path):
    answers = default_answers()
    answers[("primary", "entity.city", "author_emotion")] = "needs_review"
    answers[("audit", "entity.city", "author_emotion")] = "sadness"
    manifest, _, judge_output = run_case(tmp_path, answers)
    city = next(row for row in read_jsonl(judge_output / "judgments.jsonl") if row["aspect_id"] == "entity.city")
    assert city["resolved"]["source"] == "q8_fallback" and city["resolved"]["author_emotion_label"] == "sadness"
    assert manifest["counts"]["q8_fallback"] == 1 and manifest["status"] == "COMPLETE"


def test_both_unresolved_is_incomplete_without_gold_or_neutral_substitution(tmp_path):
    answers = default_answers()
    answers[("primary", "entity.ghost", "aspect_valid")] = "needs_review"
    answers[("audit", "entity.ghost", "aspect_valid")] = "MALFORMED"
    manifest, _, judge_output = run_case(tmp_path, answers)
    assert manifest["status"] == "INCOMPLETE" and manifest["counts"]["unresolved"] == 1
    gold_output = tmp_path / "gold"
    gold_manifest = build_gold(tmp_path / "candidates.jsonl", judge_output / "judgments.jsonl", gold_output)
    assert gold_manifest["status"] == "INCOMPLETE"
    assert gold_manifest["unresolved"] == [{"document_id": "doc", "aspect_id": "entity.ghost"}]
    assert not (gold_output / "gold.jsonl").exists()


def test_mock_judge_and_gold_artifacts_are_deterministic(tmp_path):
    first, _, judge_one = run_case(tmp_path / "one", default_answers())
    second, _, judge_two = run_case(tmp_path / "two", default_answers())
    assert first["counts"] == second["counts"]
    for name in ("judge-input.jsonl", "responses.jsonl", "judgments.jsonl"):
        assert (judge_one / name).read_bytes() == (judge_two / name).read_bytes()
    gold_one = tmp_path / "one/gold"
    gold_two = tmp_path / "two/gold"
    build_gold(tmp_path / "one/candidates.jsonl", judge_one / "judgments.jsonl", gold_one)
    build_gold(tmp_path / "two/candidates.jsonl", judge_two / "judgments.jsonl", gold_two)
    assert (gold_one / "gold.jsonl").read_bytes() == (gold_two / "gold.jsonl").read_bytes()


@pytest.mark.parametrize("value", ["accepted", "rejected", "needs_review"])
def test_rejected_or_unresolved_never_gets_an_emotion_request(tmp_path, value):
    answers = default_answers()
    answers[("primary", "entity.ghost", "aspect_valid")] = value
    answers[("primary", "entity.ghost", "author_emotion")] = "anger"
    _, transport, _ = run_case(tmp_path, answers)
    primary_ghost_questions = [
        next(iter(json.loads(body)["questions"])) for url, body in transport.calls
        if body is not None and json.loads(body)["model"] == RU_JEV_MODEL
        and json.loads(body)["state"]["aspect_id"] == "entity.ghost"
    ]
    assert primary_ghost_questions == (["aspect_valid", "author_emotion"] if value == "accepted" else ["aspect_valid"])


class QwenPrimaryTransport(FakeTransport):
    def __call__(self, url, body, timeout):
        self.calls.append((url, body))
        if body is None:
            if url.endswith("/api/tags"):
                return json.dumps({"models": [{
                    "name": QWEN_MODEL, "digest": "qwen-test-digest",
                    "details": {"quantization_level": "Q4_K_M"},
                }]}).encode()
            return json.dumps({"status": "ok", "path": str(Path("cache") / RU_JEV_REVISION), "device": "cpu", "biases": {}}).encode()
        request = json.loads(body)
        if url.endswith("/api/chat"):
            choices = request["format"]["properties"]["choice"]["enum"]
            question = "aspect_valid" if "accepted" in choices else "author_emotion"
            state = json.loads(request["messages"][1]["content"])
            value = self.answers.get(("primary", state["aspect_id"], question), "needs_review")
            return json.dumps({
                "model": QWEN_MODEL,
                "message": {"role": "assistant", "content": json.dumps({"choice": value})},
            }).encode()
        question = next(iter(request["questions"]))
        key = request["state"]["aspect_id"]
        value = self.answers.get(("audit", key, question), "needs_review")
        return json.dumps({
            "model": RU_JEV_MODEL,
            "answers": {question: {"type": "choice", "choice": value, "probabilities": {value: 1.0}}},
        }).encode()


def chat_row():
    return {
        "document_id": "doc", "document_text": "Город радует автора.",
        "aspect_id": "entity.city", "aspect_label": "Город", "aspect_type": "entity",
        "aspect_mentions": [{"aspect_span": [0, 5], "aspect_quote": "Город"}],
    }


def test_qwen_chat_dynamic_stage_schema_and_strict_parse():
    row = chat_row()
    aspect = make_chat_prompt(row, QWEN_MODEL, "aspect_valid")
    emotion = make_chat_prompt(row, QWEN_MODEL, "author_emotion")
    assert aspect["model"] == QWEN_MODEL
    assert aspect["think"] is False and aspect["stream"] is False
    assert aspect["options"] == {"temperature": 0, "seed": 42, "num_predict": 64}
    assert aspect["format"] == {
        "type": "object",
        "properties": {"choice": {"type": "string", "enum": ["accepted", "rejected", "needs_review"]}},
        "required": ["choice"], "additionalProperties": False,
    }
    assert emotion["format"]["properties"]["choice"]["enum"] == [*EMOTIONS, "needs_review"]
    assert aspect["format"] != emotion["format"]
    assert json.loads(aspect["messages"][1]["content"]) == row | {"document_text": row["document_text"]}
    raw = json.dumps({"model": QWEN_MODEL, "message": {"content": '{"choice":"joy"}'}}).encode()
    assert parse_chat_response(raw, QWEN_MODEL, "author_emotion") == {"choice": "joy", "probabilities": None}


@pytest.mark.parametrize("content", [
    '```json\n{"choice":"joy"}\n```',
    'Answer: {"choice":"joy"}',
    '{"choice":"accepted"}',
    '{"choice":"joy","extra":null}',
    '{"emotion":"joy"}',
])
def test_qwen_chat_rejects_markdown_prose_and_wrong_stage_schema(content):
    raw = json.dumps({"model": QWEN_MODEL, "message": {"content": content}}).encode()
    with pytest.raises((ValueError, json.JSONDecodeError)):
        parse_chat_response(raw, QWEN_MODEL, "author_emotion")


def test_qwen_primary_chat_transport_and_independent_ru_jev_audit(tmp_path):
    candidates, annotations, predictions = inputs(tmp_path)
    transport = QwenPrimaryTransport(default_answers())
    output = tmp_path / "judge"
    manifest = run_judges(
        candidates, annotations, predictions, output,
        transport=transport, timeout=1, primary_model=QWEN_MODEL,
    )
    calls = [(url, json.loads(body)) for url, body in transport.calls if body is not None]
    assert [url.rsplit("/", 2)[-2:] for url, _ in calls] == [
        ["v1", "systemone"] if request["model"] == RU_JEV_MODEL else ["api", "chat"]
        for _, request in calls
    ]
    assert [request["model"] for _, request in calls] == [
        QWEN_MODEL, QWEN_MODEL, QWEN_MODEL, RU_JEV_MODEL, RU_JEV_MODEL, RU_JEV_MODEL,
    ]
    for url, request in calls:
        if url.endswith("/api/chat"):
            state = json.loads(request["messages"][1]["content"])
            assert set(state) == {"document_id", "document_text", "aspect_id", "aspect_label", "aspect_type", "aspect_mentions"}
            assert "disgust" not in json.dumps(state, ensure_ascii=False)
    city = next(row for row in read_jsonl(output / "judgments.jsonl") if row["aspect_id"] == "entity.city")
    assert city["resolved"] == {"aspect_valid": "accepted", "author_emotion_label": "joy", "source": "primary", "unresolved": False}
    assert manifest["models"]["primary"]["model"] == QWEN_MODEL
    assert manifest["models"]["primary"]["revision"] == "qwen-test-digest"
    assert manifest["models"]["audit"]["model"] == RU_JEV_MODEL
    assert manifest["counts"]["ru_jev_fallback"] == 0


def test_qwen_needs_review_uses_ru_jev_fallback_not_q8(tmp_path):
    answers = default_answers()
    answers[("primary", "entity.city", "author_emotion")] = "needs_review"
    answers[("audit", "entity.city", "author_emotion")] = "sadness"
    transport = QwenPrimaryTransport(answers)
    output = tmp_path / "judge"
    manifest = run_judges(
        *inputs(tmp_path), output, transport=transport, timeout=1, primary_model=QWEN_MODEL,
    )
    city = next(row for row in read_jsonl(output / "judgments.jsonl") if row["aspect_id"] == "entity.city")
    assert city["resolved"]["source"] == "ru_jev_fallback"
    assert city["resolved"]["author_emotion_label"] == "sadness"
    assert manifest["counts"]["ru_jev_fallback"] == 1
    assert all(request["model"] != Q8_MODEL for url, body in transport.calls if body is not None for request in [json.loads(body)])
