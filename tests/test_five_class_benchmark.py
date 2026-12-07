import json

import pytest

from tools.five_class_benchmark import main


def _rows(pairs):
    gold = [{"document_id": "synthetic", "aspects": [
        {"aspect_id": f"aspect-{index}", "label": "Synthetic", "aspect_type": "theme",
         "status": "mentioned", "emotion": gold_emotion, "aspect_span": [0, 1], "opinion_span": [0, 1]}
        for index, (gold_emotion, _) in enumerate(pairs)
    ]}]
    predictions = [{"document_id": "synthetic", "aspects": [
        {"aspect_id": f"aspect-{index}", "status": "mentioned", "emotion": predicted_emotion,
         "confidence": 0.9, "low_confidence": False,
         "mentions": [{"aspect_span": [0, 1], "opinion_span": [0, 1]}]}
        for index, (_, predicted_emotion) in enumerate(pairs)
    ]}]
    return gold, predictions


def _run(tmp_path, pairs):
    gold, predictions = _rows(pairs)
    gold_path = tmp_path / "gold.jsonl"
    predictions_path = tmp_path / "predictions.jsonl"
    report_path = tmp_path / "report.json"
    gold_path.write_text("".join(json.dumps(row) + "\n" for row in gold), encoding="utf-8")
    predictions_path.write_text("".join(json.dumps(row) + "\n" for row in predictions), encoding="utf-8")
    assert main(["--gold", str(gold_path), "--predictions", str(predictions_path),
                 "--report", str(report_path)]) == 0
    return json.loads(report_path.read_text(encoding="utf-8"))


def test_dropped_gold_and_predictions_only_leave_emotion_subset(tmp_path):
    report = _run(tmp_path, [
        ("joy", "joy"), ("sadness", "anger"), ("fear", "surprise"),
        ("anger", "disgust"), ("neutral", "neutral"),
        ("surprise", "joy"), ("disgust", "neutral"),
    ])

    emotion = report["subsets"]["emotion"]
    assert emotion["support"] == 3
    assert emotion["accuracy"] == pytest.approx(2 / 3)
    assert emotion["macro_f1"] == pytest.approx(2 / 3)
    assert emotion["supported_classes"] == ["joy", "sadness", "neutral"]
    assert emotion["supported_class_count"] == 3
    assert emotion["all_five_support"] is False
    assert emotion["class_support"] == {"joy": 1, "sadness": 1, "fear": 0, "anger": 0, "neutral": 1}
    assert emotion["excluded"] == {"gold_dropped": 2, "prediction_dropped": 2}
    assert set(emotion["per_class"]) == {"joy", "sadness", "fear", "anger", "neutral"}
    assert report["subsets"]["aspect"]["exact"] == {
        "support": 7, "predicted": 7, "tp": 7, "fp": 0, "fn": 0,
        "precision": 1.0, "recall": 1.0, "f1": 1.0,
    }


def test_all_five_support_is_explicit_and_supported_macro_is_not_diluted(tmp_path):
    report = _run(tmp_path, [("joy", "joy"), ("sadness", "sadness"), ("fear", "fear"),
                             ("anger", "anger"), ("neutral", "neutral")])

    emotion = report["subsets"]["emotion"]
    assert emotion["support"] == 5
    assert emotion["supported_class_count"] == 5
    assert emotion["all_five_support"] is True
    assert emotion["macro_f1"] == 1.0
