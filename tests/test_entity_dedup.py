import json

import pytest

from absa_emotion.aspects import Aspect, entity_candidates
from absa_emotion.cli import main
from absa_emotion.pipeline import analyze_document
from absa_emotion.validation import validate_result
from tools.build_seven_class_pilot import SOURCE_SPECS, build_package, main as pilot_main


TEXT = "Гордон радует читателей. Гордон остаётся спокоен."
SPANS = [(TEXT.index("Гордон"), TEXT.index("Гордон") + 6),
         (TEXT.rindex("Гордон"), TEXT.rindex("Гордон") + 6)]


def _pair(left="Гордон", right="ГОРДОН"):
    return [
        Aspect("cabsar-synthetic", left, "entity", (left,)),
        Aspect("ruopinionne-synthetic", right, "entity", (right,)),
    ]


@pytest.mark.parametrize("left,right", [
    ("Гордон", "ГОРДОН"),
    ("Вашингтон", "вашингтон"),
    ("Ｔｒｕｍｐ", "Trump"),
    ("Тихий Берег", "тихий   берег"),
    ("Путина", "путИна"),
])
def test_helper_default_is_exact_and_dedup_prefers_cabsar_with_all_spans(left, right):
    aspects = _pair(left, right)
    text = f"{left} и {right}."
    spans = [(0, len(left)), (len(left) + 3, len(left) + 3 + len(right))]
    expected_default = [(aspects[0], spans), (aspects[1], spans)]

    assert entity_candidates(text, aspects) == expected_default
    assert entity_candidates(text, aspects, dedup_entities=False) == expected_default
    assert entity_candidates(text, aspects, dedup_entities=True) == [(aspects[0], spans)]


def test_helper_preserves_theme_same_source_cardinality_and_generic_groups():
    text = "Гордон."
    same_source = _pair()
    same_source[1] = Aspect("cabsar-other", "Гордон", "entity", ("Гордон",))
    assert [aspect.aspect_id for aspect, _ in entity_candidates(text, same_source, True)] == [
        "cabsar-synthetic", "cabsar-other",
    ]

    cardinality = [*_pair(), Aspect("ruopinionne-other", "Гордон", "entity", ("Гордон",))]
    assert len(entity_candidates(text, cardinality, True)) == 3

    with_theme = [*_pair(), Aspect("theme.same", "Тема", "theme", ("Гордон",))]
    themed = entity_candidates(text, with_theme, True)
    assert [aspect.aspect_id for aspect, _ in themed] == ["cabsar-synthetic", "theme.same"]

    generic = [*_pair(), Aspect("other-source", "Гордон", "entity", ("Гордон",))]
    assert [aspect.aspect_id for aspect, _ in entity_candidates(text, generic, True)] == [
        "cabsar-synthetic", "other-source",
    ]


class RecordingClient:
    model = "synthetic-model"

    def __init__(self, *args):
        self.calls = []

    def classify(self, text, aspect, aspect_type, **metadata):
        self.calls.append((text, aspect, aspect_type, metadata))
        return {"emotion": "joy", "confidence": 0.9}


def test_mock_pipeline_default_two_rows_dedup_one_with_two_spans_and_document_metadata():
    document = {"document_id": "synthetic-dedup", "text": TEXT}
    aspects = _pair()
    default_client, sentence_client, document_client = (RecordingClient() for _ in range(3))

    default = analyze_document(document, [], aspects, default_client)
    sentence = analyze_document(document, [], aspects, sentence_client, dedup_entities=True)
    document_result = analyze_document(
        document, [], aspects, document_client,
        classification_context="document", dedup_entities=True,
    )

    assert [row["aspect_id"] for row in default["aspects"]] == [
        "cabsar-synthetic", "ruopinionne-synthetic",
    ]
    assert len(default["aspects"]) == 2
    assert len(sentence["aspects"]) == 1
    preferred = sentence["aspects"][0]
    assert preferred["aspect_id"] == "cabsar-synthetic"
    assert [mention["aspect_span"] for mention in preferred["mentions"]] == [list(span) for span in SPANS]
    assert [mention["aspect_quote"] for mention in preferred["mentions"]] == ["Гордон", "Гордон"]
    assert "dedup_entities" not in sentence
    assert sentence == document_result
    for result in (default, sentence, document_result):
        validate_result(result)
    assert len(default_client.calls) == 4
    assert len(sentence_client.calls) == len(document_client.calls) == 2
    assert all(call[3] == {} for call in sentence_client.calls)
    expected_metadata = {
        "aspect_mentions": [
            {"aspect_span": list(span), "aspect_quote": TEXT[slice(*span)]} for span in SPANS
        ],
    }
    assert all(call[0] == TEXT and call[3] == expected_metadata for call in document_client.calls)


def _write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def _aspect_records():
    themes = [{
        "aspect_id": f"theme.absent_{index}", "label": f"отсутствующий{index}",
        "aspect_type": "theme", "mentions": [f"отсутствующий{index}"],
    } for index in range(12)]
    entities = [{
        "aspect_id": aspect.aspect_id, "label": aspect.label,
        "aspect_type": aspect.aspect_type, "mentions": list(aspect.mentions),
    } for aspect in _pair()]
    return themes, entities


def test_analyze_cli_propagates_opt_in_without_schema_or_default_change(tmp_path, monkeypatch):
    themes, entities = _aspect_records()
    aspects_path = tmp_path / "aspects.json"
    entities_path = tmp_path / "entities.json"
    input_path = tmp_path / "input.jsonl"
    aspects_path.write_text(json.dumps({"records": themes}, ensure_ascii=False), encoding="utf-8")
    entities_path.write_text(json.dumps({"records": entities}, ensure_ascii=False), encoding="utf-8")
    _write_jsonl(input_path, [{"document_id": "synthetic-cli", "text": TEXT}])
    clients = []

    def client(*args):
        instance = RecordingClient(*args)
        clients.append(instance)
        return instance

    monkeypatch.setattr("absa_emotion.cli.SystemOneClient", client)
    common = [
        "analyze", "--input", str(input_path), "--aspects", str(aspects_path),
        "--entity-aspects", str(entities_path),
    ]
    default_jsonl, default_csv = tmp_path / "default.jsonl", tmp_path / "default.csv"
    dedup_jsonl, dedup_csv = tmp_path / "dedup.jsonl", tmp_path / "dedup.csv"

    assert main([*common, "--output-jsonl", str(default_jsonl), "--output-csv", str(default_csv)]) == 0
    assert main([
        *common, "--output-jsonl", str(dedup_jsonl), "--output-csv", str(dedup_csv),
        "--classification-context", "document", "--dedup-entities",
    ]) == 0

    default = json.loads(default_jsonl.read_text(encoding="utf-8"))
    dedup = json.loads(dedup_jsonl.read_text(encoding="utf-8"))
    validate_result(default)
    validate_result(dedup)
    assert len(default["aspects"]) == 14
    assert len(dedup["aspects"]) == 13
    assert [row["aspect_id"] for row in default["aspects"][-2:]] == [
        "cabsar-synthetic", "ruopinionne-synthetic",
    ]
    assert dedup["aspects"][-1]["aspect_id"] == "cabsar-synthetic"
    assert len(dedup["aspects"][-1]["mentions"]) == 2
    assert default_csv.read_text(encoding="utf-8").count("\n") == 5
    assert dedup_csv.read_text(encoding="utf-8").count("\n") == 3
    assert len(clients[0].calls) == 4
    assert len(clients[1].calls) == 2
    assert all(call[0] == TEXT and len(call[3]["aspect_mentions"]) == 2 for call in clients[1].calls)


def _builder_inputs(tmp_path):
    cache = tmp_path / "cache"
    for relative, *_ in SOURCE_SPECS:
        _write_jsonl(cache / "datasets" / relative, [])
    _write_jsonl(cache / "datasets/cedr/lenta-train.jsonl", [{"text": TEXT, "labels": []}])
    workspace = tmp_path / "workspace"
    _, entities = _aspect_records()
    themes = [{
        "aspect_id": "theme.same", "label": "Тема", "aspect_type": "theme", "mentions": ["Гордон"],
    }]
    (workspace / "config").mkdir(parents=True)
    (workspace / "config/aspects.json").write_text(
        json.dumps({"records": themes}, ensure_ascii=False), encoding="utf-8",
    )
    (workspace / "config/entity_aspects.json").write_text(
        json.dumps({"records": entities}, ensure_ascii=False), encoding="utf-8",
    )
    return cache, workspace


def test_pilot_builder_and_cli_propagate_opt_in_to_new_synthetic_package(tmp_path, monkeypatch, capsys):
    cache, workspace = _builder_inputs(tmp_path)
    default_output = tmp_path / "default-package"
    dedup_output = tmp_path / "dedup-package"

    default_manifest = build_package(cache, default_output, workspace, per_cue=0, natural_count=1)
    monkeypatch.setattr("sys.argv", [
        "build_seven_class_pilot.py", "--cache", str(cache), "--workspace", str(workspace),
        "--output", str(dedup_output), "--per-cue", "0", "--natural", "1", "--dedup-entities",
    ])
    pilot_main()
    capsys.readouterr()

    default_rows = [json.loads(line) for line in (default_output / "candidates.jsonl").read_text(
        encoding="utf-8").splitlines()]
    dedup_rows = [json.loads(line) for line in (dedup_output / "candidates.jsonl").read_text(
        encoding="utf-8").splitlines()]
    default_entities = [row for row in default_rows[0]["aspect_candidates"] if row["aspect_type"] == "entity"]
    dedup_aspects = dedup_rows[0]["aspect_candidates"]
    dedup_entities = [row for row in dedup_aspects if row["aspect_type"] == "entity"]
    assert [row["aspect_id"] for row in default_entities] == ["cabsar-synthetic", "ruopinionne-synthetic"]
    assert [row["aspect_id"] for row in dedup_aspects] == ["theme.same", "cabsar-synthetic"]
    assert len(dedup_entities) == 1
    assert [mention["aspect_span"] for mention in dedup_entities[0]["mentions"]] == [list(span) for span in SPANS]
    assert default_manifest["aspect_extraction"]["dedup_entities"] is False
    dedup_manifest = json.loads((dedup_output / "manifest.json").read_text(encoding="utf-8"))
    assert dedup_manifest["aspect_extraction"]["dedup_entities"] is True
    assert default_manifest["counts"]["annotation_rows"] == 3
    assert dedup_manifest["counts"]["annotation_rows"] == 2
