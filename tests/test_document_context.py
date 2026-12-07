import io
import json

import pytest

from absa_emotion.aspects import Aspect
from absa_emotion.errors import PipelineError
from absa_emotion.pipeline import analyze_document
from absa_emotion.systemone import SystemOneClient


TEXT = (
    "В несуществующем городе Тихий Берег маяк освещает причал, и маяк виден издалека. "
    "Автор с искренним восхищением называет это место чудесным."
)
FIRST_SENTENCE = "В несуществующем городе Тихий Берег маяк освещает причал, и маяк виден издалека."
ASPECT = Aspect("theme.invented_lighthouse", "освещение", "theme", ("маяк",))
DOCUMENT = {"document_id": "task98-invented-multisentence", "text": TEXT}


class RecordingClient:
    model = "recording-model"

    def __init__(self):
        self.calls = []

    def classify(self, text, aspect, aspect_type, **metadata):
        self.calls.append((text, aspect, aspect_type, metadata))
        return {"emotion": "fear", "confidence": 0.75}


def test_document_context_sends_full_text_and_all_exact_mentions_without_output_changes():
    default_client = RecordingClient()
    document_client = RecordingClient()

    default = analyze_document(DOCUMENT, [ASPECT], [], default_client)
    document = analyze_document(
        DOCUMENT, [ASPECT], [], document_client, classification_context="document",
    )

    assert default == document
    assert len(default_client.calls) == len(document_client.calls) == 2
    assert [call[0] for call in default_client.calls] == [FIRST_SENTENCE, FIRST_SENTENCE]
    assert all(call[3] == {} for call in default_client.calls)
    expected_mentions = [
        {"aspect_span": [call_span, call_span + 4], "aspect_quote": "маяк"}
        for call_span in (TEXT.index("маяк"), TEXT.rindex("маяк"))
    ]
    for text, aspect, aspect_type, metadata in document_client.calls:
        assert text == TEXT
        assert aspect == "освещение" and aspect_type == "theme"
        assert metadata == {"aspect_mentions": expected_mentions}
    assert all(
        mention["opinion_quote"] == FIRST_SENTENCE
        and mention["opinion_span_method"] == "sentence_context"
        for mention in document["aspects"][0]["mentions"]
    )


def test_pipeline_rejects_unknown_classification_context():
    with pytest.raises(PipelineError) as error:
        analyze_document(DOCUMENT, [ASPECT], [], RecordingClient(), classification_context="paragraph")

    assert error.value.code == "invalid_config"


def test_systemone_default_payload_is_unchanged_and_document_adds_only_optional_metadata(monkeypatch):
    requests = []

    def fake_urlopen(request, timeout):
        requests.append(json.loads(request.data))
        return io.BytesIO(b'{"answers":{"emotion":{"choice":"fear","confidence":0.75}}}')

    monkeypatch.setattr("absa_emotion.systemone.urlopen", fake_urlopen)
    client = SystemOneClient("http://127.0.0.1:11434", "model", 5)
    client.classify(FIRST_SENTENCE, "освещение", "theme")
    mentions = [
        {"aspect_span": [start, start + 4], "aspect_quote": "маяк"}
        for start in (TEXT.index("маяк"), TEXT.rindex("маяк"))
    ]
    client.classify(TEXT, "освещение", "theme", aspect_mentions=mentions)

    default, document = requests
    assert default["state"] == {
        "text": FIRST_SENTENCE, "aspect": "освещение", "aspect_type": "theme",
        "author_evaluation": True,
    }
    assert "aspect_mentions" not in default["state"]
    assert document["state"] == {
        "text": TEXT, "aspect": "освещение", "aspect_type": "theme",
        "author_evaluation": True, "aspect_mentions": mentions,
    }
    assert document["questions"] == default["questions"]
    assert document["keep_alive"] == default["keep_alive"]


class CliClient:
    calls = []

    def __init__(self, endpoint, model, timeout):
        self.model = model

    def classify(self, text, aspect, aspect_type, aspect_mentions=None):
        self.calls.append((text, aspect, aspect_type, aspect_mentions))
        return {"emotion": "fear", "confidence": 0.75}


def test_cli_document_option_reaches_existing_analyze_pipeline(tmp_path, monkeypatch):
    monkeypatch.setattr("absa_emotion.cli.SystemOneClient", CliClient)
    CliClient.calls = []
    input_path = tmp_path / "input.jsonl"
    input_path.write_text(json.dumps(DOCUMENT, ensure_ascii=False) + "\n", encoding="utf-8")
    records = [{
        "aspect_id": ASPECT.aspect_id, "label": ASPECT.label,
        "aspect_type": "theme", "mentions": list(ASPECT.mentions),
    }] + [{
        "aspect_id": f"theme.absent_{index}", "label": f"отсутствующий{index}",
        "aspect_type": "theme", "mentions": [f"отсутствующий{index}"],
    } for index in range(11)]
    aspects_path = tmp_path / "aspects.json"
    aspects_path.write_text(json.dumps({"records": records}, ensure_ascii=False), encoding="utf-8")
    entities_path = tmp_path / "entities.json"
    entities_path.write_text('{"records": []}', encoding="utf-8")
    output_jsonl = tmp_path / "output.jsonl"

    from absa_emotion.cli import main
    result = main([
        "analyze", "--input", str(input_path), "--output-jsonl", str(output_jsonl),
        "--output-csv", str(tmp_path / "output.csv"), "--aspects", str(aspects_path),
        "--entity-aspects", str(entities_path), "--classification-context", "document",
    ])

    assert result == 0
    assert len(CliClient.calls) == 2
    assert all(call[0] == TEXT for call in CliClient.calls)
    assert all(len(call[3]) == 2 for call in CliClient.calls)
    assert len(json.loads(output_jsonl.read_text(encoding="utf-8"))["aspects"]) == 12


def test_cli_rejects_unknown_classification_context():
    from absa_emotion.cli import main
    with pytest.raises(SystemExit) as error:
        main([
            "analyze", "--input", "unused", "--output-jsonl", "unused",
            "--output-csv", "unused", "--classification-context", "paragraph",
        ])

    assert error.value.code == 2
