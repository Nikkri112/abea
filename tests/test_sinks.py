import csv
import json

import pytest

from absa_emotion.aspects import Aspect
from absa_emotion.errors import PipelineError
from absa_emotion.pipeline import analyze_document
from absa_emotion.sinks import write_csv, write_jsonl
from absa_emotion.validation import validate_result


class FakeClient:
    model = "fake-model"

    def classify(self, text, aspect, aspect_type):
        return {"emotion": "sadness", "confidence": 0.4}


def result():
    return analyze_document(
        {"document_id": "n1", "text": "Экономика пугает читателей."},
        [Aspect("theme.economy", "Экономика", "theme", ("экономика",))],
        [],
        FakeClient(),
    )


def test_schema_and_dual_view_consistency(tmp_path):
    document = result()
    validate_result(document)
    jsonl = tmp_path / "out.jsonl"
    csv_path = tmp_path / "out.csv"
    write_jsonl([document], jsonl)
    write_csv([document], csv_path)

    assert json.loads(jsonl.read_text(encoding="utf-8")) == document
    with csv_path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 1
    assert rows[0]["schema_version"] == "1.0"
    assert rows[0]["doc_id"] == "n1"
    assert rows[0]["aspect_quote"] == "Экономика"
    assert rows[0]["aspect_start"] == "0"
    assert rows[0]["aspect_end"] == "9"
    assert rows[0]["opinion_span_method"] == "sentence_context"
    assert rows[0]["opinion_span_verified"] == "False"
    assert rows[0]["low_confidence"] == "True"
    assert rows[0]["dominant_emotion"] == "sadness"


def test_schema_and_provenance_validation_reject_bad_output():
    document = result()
    document["aspects"][0]["confidence"] = 1.2
    document["aspects"][0]["dominant_confidence"] = 1.2
    with pytest.raises(PipelineError) as error:
        validate_result(document)
    assert error.value.code == "schema_validation_failed"

    document = result()
    document["aspects"][0]["mentions"][0]["aspect_quote"] = "Неверно"
    with pytest.raises(PipelineError) as error:
        validate_result(document)
    assert error.value.code == "invalid_provenance"
