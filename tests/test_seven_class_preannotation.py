import csv
import json
from pathlib import Path

import pytest

from tools.build_seven_class_preannotation import build_review


def write_jsonl(path: Path, rows):
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def make_case(tmp_path, *, text="Город радует.", document_id="doc-1", aspect_id="theme.city",
              label="Город", aspect_quote="Город"):
    start = text.index(aspect_quote)
    mention = {
        "aspect_span": [start, start + len(aspect_quote)], "aspect_quote": aspect_quote,
        "sentence_span": [0, len(text)], "sentence_quote": text,
    }
    empty = {
        "author_emotion_label": "", "annotator_id": "", "verified_at": "",
        "second_annotator_id": "", "agreed": "", "human_notes": "",
    }
    annotation = {
        "document_id": document_id, "aspect_id": aspect_id, "label": label,
        "aspect_type": "theme", "mentions": [mention], "needs_adjudication": False,
        "locked": False, **empty,
    }
    prediction_mention = {
        "mention_id": "m0001", "aspect_span": mention["aspect_span"],
        "aspect_quote": aspect_quote, "opinion_span": [0, len(text)], "opinion_quote": text,
        "opinion_span_method": "sentence_context", "opinion_span_verified": False,
        "emotion": "joy", "confidence": 0.7, "low_confidence": False, "source": "systemone",
    }
    aspect = {
        "aspect_id": aspect_id, "label": label, "aspect_type": "theme", "status": "mentioned",
        "emotion": "joy", "confidence": 0.7, "dominant_emotion": "joy",
        "dominant_confidence": 0.7, "low_confidence": False, "mentions": [prediction_mention],
        "aggregation_rule": "majority", "tie_break": "count>confidence_sum>taxonomy>text_order",
    }
    paths = tuple(tmp_path / name for name in ("input.jsonl", "annotations.jsonl", "predictions.jsonl"))
    write_jsonl(paths[0], [{"document_id": document_id, "text": text, "language": "ru"}])
    write_jsonl(paths[1], [annotation])
    write_jsonl(paths[2], [{
        "schema_version": "1.0", "document_id": document_id, "text": text, "language": "ru",
        "model": "nimble:9b-q4_K_M", "aspects": [aspect], "errors": [],
    }])
    return (*paths, tmp_path / "out")


def test_join_uses_aspect_aggregate_and_keeps_human_fields_empty_and_deterministic(tmp_path):
    input_path, annotations_path, predictions_path, output = make_case(tmp_path)

    summary = build_review(input_path, annotations_path, predictions_path, output)

    assert summary["counts"] == {
        "documents": 1, "annotation_rows": 1, "preannotation_low_confidence": 0,
    }
    assert summary["preannotation_label_distribution"] == {
        "anger": 0, "disgust": 0, "fear": 0, "joy": 1,
        "neutral": 0, "sadness": 0, "surprise": 0,
    }
    jsonl = output / "annotation-rows-preannotated.jsonl"
    row = json.loads(jsonl.read_text(encoding="utf-8"))
    assert row["text"] == "Город радует."
    assert row["preannotation_label"] == "joy"
    assert row["preannotation_confidence"] == 0.7
    assert row["preannotation_low_confidence"] is False
    assert row["mentions"] == [{
        "aspect_span": [0, 5], "aspect_quote": "Город",
        "sentence_span": [0, 13], "sentence_quote": "Город радует.",
    }]
    assert all(row[field] == "" for field in (
        "author_emotion_label", "annotator_id", "verified_at", "second_annotator_id", "agreed", "human_notes",
    ))
    assert row["needs_adjudication"] is False and row["locked"] is False
    assert not ({"cedr", "retrieval", "source", "selection"} & set(row))
    assert jsonl.read_bytes() == (
        json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode("utf-8")
    first = (jsonl.read_bytes(), (output / "annotation-review.csv").read_bytes())
    build_review(input_path, annotations_path, predictions_path, output)
    assert first == (jsonl.read_bytes(), (output / "annotation-review.csv").read_bytes())


def test_incomplete_mentioned_aspect_join_fails_without_outputs(tmp_path):
    input_path, annotations_path, predictions_path, output = make_case(tmp_path)
    prediction = json.loads(predictions_path.read_text(encoding="utf-8"))
    prediction["aspects"] = []
    write_jsonl(predictions_path, [prediction])

    with pytest.raises(ValueError, match="mentioned aspect keys differ"):
        build_review(input_path, annotations_path, predictions_path, output)

    assert not (output / "annotation-rows-preannotated.jsonl").exists()
    assert not (output / "annotation-review.csv").exists()


def test_csv_has_bom_and_escapes_only_free_text_formula_cells(tmp_path):
    paths = make_case(
        tmp_path, text="  =@Город радует.", document_id="=doc", aspect_id="@aspect",
        label="+Город", aspect_quote="@Город",
    )
    build_review(*paths)

    csv_path = paths[-1] / "annotation-review.csv"
    assert csv_path.read_bytes().startswith(b"\xef\xbb\xbf")
    with csv_path.open(encoding="utf-8-sig", newline="") as stream:
        row = next(csv.DictReader(stream))
    assert row["document_id"] == "=doc" and row["aspect_id"] == "@aspect"
    assert row["text"] == "'  =@Город радует."
    assert row["label"] == "'+Город"
    assert row["aspect_mentions"] == "'@Город"
    assert row["sentence_evidence"] == "'  =@Город радует."
    assert row["preannotation_label"] == "joy" and row["preannotation_confidence"] == "0.7"
    assert row["preannotation_low_confidence"] == "False"
    assert row["needs_adjudication"] == "False" and row["locked"] == "False"
    assert row["author_emotion_label"] == row["annotator_id"] == row["verified_at"] == ""
