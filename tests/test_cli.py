import json
import math

from absa_emotion.cli import main
from absa_emotion.validation import validate_result


class FakeClient:
    instances = []

    def __init__(self, endpoint, model, timeout):
        self.model = model
        self.prompt_profiles = []
        self.instances.append(self)

    def classify(self, text, aspect, aspect_type, prompt_profile="p2"):
        self.prompt_profiles.append(prompt_profile)
        return {"emotion": "joy", "confidence": 0.9}


class FakeOllamaClient(FakeClient):
    instances = []


def test_analyze_cli_writes_valid_dual_views(tmp_path, monkeypatch):
    monkeypatch.setattr("absa_emotion.cli.SystemOneClient", FakeClient)
    input_path = tmp_path / "input.jsonl"
    jsonl = tmp_path / "result.jsonl"
    csv_path = tmp_path / "mentions.csv"
    input_path.write_text('{"document_id":"n1","text":"Экономика радует."}\n', encoding="utf-8")

    assert main(["analyze", "--input", str(input_path), "--output-jsonl", str(jsonl), "--output-csv", str(csv_path)]) == 0
    document = json.loads(jsonl.read_text(encoding="utf-8"))
    validate_result(document)
    assert math.isfinite(document["elapsed_ms"]) and document["elapsed_ms"] >= 0
    assert len(document["aspects"]) == 12
    assert sum(aspect["status"] == "mentioned" for aspect in document["aspects"]) == 1
    assert csv_path.read_text(encoding="utf-8").count("\n") == 2


def test_analyze_cli_prompt_profile_defaults_to_p2_and_p3_is_opt_in(tmp_path, monkeypatch):
    monkeypatch.setattr("absa_emotion.cli.SystemOneClient", FakeClient)
    FakeClient.instances = []
    input_path = tmp_path / "input.jsonl"
    input_path.write_text('{"document_id":"n1","text":"Экономика радует."}\n', encoding="utf-8")

    for profile in (None, "p3-document"):
        command = [
            "analyze", "--input", str(input_path),
            "--output-jsonl", str(tmp_path / f"{profile}.jsonl"),
            "--output-csv", str(tmp_path / f"{profile}.csv"),
        ]
        if profile:
            command.extend(["--prompt-profile", profile])
        assert main(command) == 0

    assert FakeClient.instances[0].prompt_profiles == ["p2"]
    assert FakeClient.instances[1].prompt_profiles == ["p3-document"]


def test_analyze_cli_transport_defaults_to_systemone_and_ollama_chat_is_opt_in(tmp_path, monkeypatch):
    monkeypatch.setattr("absa_emotion.cli.SystemOneClient", FakeClient)
    monkeypatch.setattr("absa_emotion.cli.OllamaChatClient", FakeOllamaClient)
    FakeClient.instances = []
    FakeOllamaClient.instances = []
    input_path = tmp_path / "input.jsonl"
    input_path.write_text('{"document_id":"n1","text":"Экономика радует."}\n', encoding="utf-8")

    for transport in (None, "ollama-chat"):
        command = [
            "analyze", "--input", str(input_path),
            "--output-jsonl", str(tmp_path / f"{transport}.jsonl"),
            "--output-csv", str(tmp_path / f"{transport}.csv"),
        ]
        if transport:
            command.extend(["--transport", transport, "--model", "qwen3.5:9b"])
        assert main(command) == 0

    assert len(FakeClient.instances) == 1
    assert FakeClient.instances[0].model == "nimble:9b-q4_K_M"
    assert len(FakeOllamaClient.instances) == 1
    assert FakeOllamaClient.instances[0].model == "qwen3.5:9b"


def test_cli_accepts_mixed_russian_and_latin_proper_name(tmp_path, monkeypatch):
    monkeypatch.setattr("absa_emotion.cli.SystemOneClient", FakeClient)
    input_path = tmp_path / "input.jsonl"
    jsonl = tmp_path / "result.jsonl"
    csv_path = tmp_path / "mentions.csv"
    input_path.write_text(
        '{"document_id":"n1","text":"Компания Yahoo сообщила о росте продаж."}\n',
        encoding="utf-8",
    )

    assert main(["analyze", "--input", str(input_path), "--output-jsonl", str(jsonl), "--output-csv", str(csv_path)]) == 0
    assert json.loads(jsonl.read_text(encoding="utf-8"))["text"] == "Компания Yahoo сообщила о росте продаж."


def test_cli_error_is_structured_and_contains_no_raw_text(tmp_path, capsys):
    input_path = tmp_path / "input.jsonl"
    input_path.write_text('{"document_id":"n1","text":"Secret English headline"}\n', encoding="utf-8")
    assert main(["analyze", "--input", str(input_path), "--output-jsonl", str(tmp_path / "x"), "--output-csv", str(tmp_path / "y")]) == 1
    error = json.loads(capsys.readouterr().err)
    assert error["error"]["code"] == "unsupported_language"
    assert error["error"]["document_id"] == "n1"
    assert "Secret English headline" not in json.dumps(error)
