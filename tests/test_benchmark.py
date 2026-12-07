import json
from pathlib import Path

import pytest

from absa_emotion.cli import main


ARTIFACTS = Path(__file__).parent / "artifacts"


def _run_benchmark(tmp_path, gold_rows, prediction_rows):
    gold_path = tmp_path / "gold.jsonl"
    predictions_path = tmp_path / "predictions.jsonl"
    report_path = tmp_path / "report.json"
    gold_path.write_text("".join(json.dumps(row) + "\n" for row in gold_rows), encoding="utf-8")
    predictions_path.write_text("".join(json.dumps(row) + "\n" for row in prediction_rows), encoding="utf-8")

    assert main(["benchmark", "--gold", str(gold_path), "--predictions", str(predictions_path),
                 "--report", str(report_path)]) == 0
    return json.loads(report_path.read_text(encoding="utf-8"))


def test_benchmark_cli_reports_synthetic_metrics(tmp_path):
    report_path = tmp_path / "report.json"

    assert main([
        "benchmark",
        "--gold", str(ARTIFACTS / "synthetic_gold.jsonl"),
        "--predictions", str(ARTIFACTS / "synthetic_predictions.jsonl"),
        "--report", str(report_path),
    ]) == 0

    report = json.loads(report_path.read_text(encoding="utf-8"))
    aspect = report["subsets"]["aspect"]
    assert aspect["exact"] == {"support": 3, "predicted": 2, "tp": 1, "fp": 1, "fn": 2,
                               "precision": 0.5, "recall": pytest.approx(1 / 3), "f1": 0.4}
    assert aspect["overlap"] == {"support": 3, "predicted": 2, "tp": 2, "fp": 0, "fn": 1,
                                 "precision": 1.0, "recall": pytest.approx(2 / 3), "f1": 0.8}

    emotion = report["subsets"]["emotion"]
    assert emotion["support"] == 3
    assert emotion["accuracy"] == pytest.approx(1 / 3)
    assert emotion["macro_f1"] == pytest.approx(1 / 3)
    assert emotion["per_class"]["joy"] == {
        "support": 1, "predicted": 1, "tp": 1, "fp": 0, "fn": 0,
        "precision": 1.0, "recall": 1.0, "f1": 1.0,
    }
    assert emotion["per_class"]["sadness"]["f1"] == 0.0
    assert emotion["ece"] == pytest.approx(0.3)
    assert emotion["ece_support"] == 2
    assert emotion["coverage"] == pytest.approx(1 / 3)
    assert emotion["low_confidence_accuracy"] == 0.0
    assert report["latency_ms"] == {"support": 2, "p50": 20.0, "p95": 29.0}
    assert report["aggregate"]["aspect_exact_f1"] == 0.4
    assert report["aggregate"]["emotion_macro_f1"] == pytest.approx(1 / 3)


def test_benchmark_reports_top_level_elapsed_ms_from_synthetic_predictions(tmp_path):
    gold = [json.loads(line) for line in (ARTIFACTS / "synthetic_gold.jsonl").read_text(encoding="utf-8").splitlines()]
    predictions = [json.loads(line) for line in
                   (ARTIFACTS / "synthetic_predictions.jsonl").read_text(encoding="utf-8").splitlines()]
    for prediction in predictions:
        prediction["elapsed_ms"] = prediction.pop("metadata")["elapsed_ms"]

    report = _run_benchmark(tmp_path, gold, predictions)

    assert report["latency_ms"] == {"support": 2, "p50": 20.0, "p95": 29.0}


def test_benchmark_rejects_prediction_without_document_id(tmp_path, capsys):
    predictions_path = tmp_path / "predictions.jsonl"
    predictions_path.write_text('{"aspects":[{"aspect_id":"x","status":"bad","emotion":null}]}\n', encoding="utf-8")

    assert main([
        "benchmark", "--gold", str(ARTIFACTS / "synthetic_gold.jsonl"),
        "--predictions", str(predictions_path), "--report", str(tmp_path / "report.json"),
    ]) == 1

    error = json.loads(capsys.readouterr().err)
    assert error["error"]["code"] == "invalid_predictions"


def test_benchmark_marks_empty_subsets_not_available(tmp_path):
    gold_path = tmp_path / "gold.jsonl"
    predictions_path = tmp_path / "predictions.jsonl"
    report_path = tmp_path / "report.json"
    gold_path.write_text('{"document_id":"empty","aspects":[]}\n', encoding="utf-8")
    predictions_path.write_text('{"document_id":"empty","aspects":[]}\n', encoding="utf-8")

    assert main(["benchmark", "--gold", str(gold_path), "--predictions", str(predictions_path),
                 "--report", str(report_path)]) == 0

    report = json.loads(report_path.read_text(encoding="utf-8"))
    exact = report["subsets"]["aspect"]["exact"]
    assert exact["support"] == 0
    assert exact["precision"] == exact["recall"] == exact["f1"] == "NOT_AVAILABLE"
    emotion = report["subsets"]["emotion"]
    assert emotion["support"] == 0
    assert emotion["accuracy"] == emotion["macro_f1"] == "NOT_AVAILABLE"
    assert emotion["ece"] == emotion["coverage"] == emotion["low_confidence_accuracy"] == "NOT_AVAILABLE"
    assert report["latency_ms"] == {"support": 0, "p50": "NOT_AVAILABLE", "p95": "NOT_AVAILABLE"}
    assert set(report["aggregate"].values()) == {"NOT_AVAILABLE"}


def test_aspect_matching_never_crosses_documents(tmp_path):
    gold_path = tmp_path / "gold.jsonl"
    predictions_path = tmp_path / "predictions.jsonl"
    report_path = tmp_path / "report.json"
    gold_rows = [
        {"document_id": "a", "aspects": [{"aspect_id": "x", "label": "X", "aspect_type": "entity",
                                          "status": "mentioned", "emotion": None, "aspect_span": [0, 1]}]},
        {"document_id": "b", "aspects": [{"aspect_id": "x", "label": "X", "aspect_type": "entity",
                                          "status": "not_mentioned", "emotion": None}]},
    ]
    prediction = {"document_id": "b", "aspects": [{"aspect_id": "x", "status": "mentioned", "emotion": None,
                                                   "mentions": [{"aspect_span": [0, 1]}]}]}
    gold_path.write_text("".join(json.dumps(row) + "\n" for row in gold_rows), encoding="utf-8")
    predictions_path.write_text(json.dumps(prediction) + "\n", encoding="utf-8")

    assert main(["benchmark", "--gold", str(gold_path), "--predictions", str(predictions_path),
                 "--report", str(report_path)]) == 0

    exact = json.loads(report_path.read_text(encoding="utf-8"))["subsets"]["aspect"]["exact"]
    assert exact == {"support": 1, "predicted": 1, "tp": 0, "fp": 1, "fn": 1,
                     "precision": 0.0, "recall": 0.0, "f1": 0.0}


def test_benchmark_multi_mention_gold_exact_and_overlap(tmp_path):
    gold = {"document_id": "synthetic-multi", "aspects": [{
        "aspect_id": "theme.economy", "label": "Экономика", "aspect_type": "theme",
        "status": "mentioned", "emotion": "joy",
        "mentions": [
            {"mention_id": "m1", "aspect_span": [0, 4], "aspect_quote": "abcd",
             "opinion_span": [0, 5], "opinion_quote": "abcde", "emotion": "joy",
             "confidence": 0.95, "low_confidence": False},
            {"mention_id": "m2", "aspect_span": [10, 14], "aspect_quote": "abcd",
             "opinion_span": [10, 15], "opinion_quote": "abcde", "emotion": "sadness",
             "confidence": 0.8, "low_confidence": False},
        ],
    }]}
    prediction = {"document_id": "synthetic-multi", "aspects": [{
        "aspect_id": "theme.economy", "status": "mentioned", "emotion": "joy",
        "confidence": 0.9, "low_confidence": False,
        "mentions": [
            {"aspect_span": [0, 4], "opinion_span": [0, 5]},
            {"aspect_span": [11, 14], "opinion_span": [10, 15]},
        ],
    }]}

    report = _run_benchmark(tmp_path, [gold], [prediction])

    aspect = report["subsets"]["aspect"]
    assert aspect["unit"] == "mention"
    assert aspect["exact"] == {"support": 2, "predicted": 2, "tp": 1, "fp": 1, "fn": 1,
                               "precision": 0.5, "recall": 0.5, "f1": 0.5}
    assert aspect["overlap"] == {"support": 2, "predicted": 2, "tp": 2, "fp": 0, "fn": 0,
                                 "precision": 1.0, "recall": 1.0, "f1": 1.0}


def test_benchmark_guide_aggregate_emotion_has_aspect_denominator(tmp_path):
    gold = {"document_id": "synthetic-aggregate", "aspects": [{
        "aspect_id": "theme.economy", "label": "Экономика", "aspect_type": "theme",
        "status": "mentioned", "emotion": "joy", "confidence": 0.9, "low_confidence": False,
        "dominant_emotion": "joy", "dominant_confidence": 0.9,
        "mentions": [
            {"mention_id": "m1", "aspect_span": [0, 4], "aspect_quote": "abcd",
             "opinion_span": [0, 5], "opinion_quote": "abcde", "emotion": "joy",
             "confidence": 0.9, "low_confidence": False},
            {"mention_id": "m2", "aspect_span": [10, 14], "aspect_quote": "abcd",
             "opinion_span": [10, 15], "opinion_quote": "abcde", "emotion": "sadness",
             "confidence": 0.7, "low_confidence": False},
        ],
    }]}
    prediction = {"document_id": "synthetic-aggregate", "aspects": [{
        "aspect_id": "theme.economy", "status": "mentioned", "emotion": "sadness",
        "confidence": 0.9, "low_confidence": False,
        "dominant_emotion": "sadness", "dominant_confidence": 0.9,
        "mentions": [
            {"aspect_span": [0, 4], "opinion_span": [0, 5], "emotion": "joy", "confidence": 0.4},
            {"aspect_span": [10, 14], "opinion_span": [10, 15], "emotion": "sadness", "confidence": 0.9},
        ],
    }]}

    report = _run_benchmark(tmp_path, [gold], [prediction])

    emotion = report["subsets"]["emotion"]
    assert emotion["unit"] == "aspect"
    assert emotion["support"] == 1
    assert emotion["accuracy"] == 0.0
    assert emotion["per_class"]["joy"]["support"] == 1
    assert emotion["per_class"]["joy"]["predicted"] == 0
    assert emotion["per_class"]["sadness"]["support"] == 0
    assert emotion["per_class"]["sadness"]["predicted"] == 1
