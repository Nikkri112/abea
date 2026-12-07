import json

import pytest

from absa_emotion.errors import PipelineError
from absa_emotion.loader import load_documents


def test_load_jsonl_and_csv_with_required_fields(tmp_path):
    jsonl = tmp_path / "input.jsonl"
    jsonl.write_text(json.dumps({"document_id": "n1", "text": "Цены выросли.", "source": "test"}) + "\n", encoding="utf-8")
    csv = tmp_path / "input.csv"
    csv.write_text("document_id,text\nn2,Экономика растёт\n", encoding="utf-8")

    assert load_documents(jsonl) == [{"document_id": "n1", "text": "Цены выросли.", "source": "test"}]
    assert load_documents(csv) == [{"document_id": "n2", "text": "Экономика растёт"}]


@pytest.mark.parametrize("row", [{"text": "Цены выросли."}, {"document_id": "n1"}, {"document_id": "n1", "text": "English news"}])
def test_loader_rejects_missing_or_non_russian_fields(tmp_path, row):
    path = tmp_path / "input.jsonl"
    path.write_text(json.dumps(row, ensure_ascii=False) + "\n", encoding="utf-8")
    with pytest.raises(PipelineError) as error:
        load_documents(path)
    assert error.value.code in {"invalid_input", "unsupported_language"}
