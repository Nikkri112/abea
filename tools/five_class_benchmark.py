"""Re-score saved predictions for five emotions without changing aspect detection."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from absa_emotion.benchmark import (
    _emotion_metrics,
    _emotion_prediction,
    _index_documents,
    _load_jsonl,
    _normalize_prediction,
    evaluate,
)
from absa_emotion.errors import PipelineError

SUPPORTED_CLASSES = ("joy", "sadness", "fear", "anger", "neutral")
DROPPED_CLASSES = ("surprise", "disgust")


def evaluate_five_class(gold_documents, prediction_documents):
    """Drop either-sided surprise/disgust only from emotion records."""
    report = evaluate(gold_documents, prediction_documents)
    predictions = {document_id: _normalize_prediction(document)
                   for document_id, document in _index_documents(prediction_documents, "predictions").items()}
    records = []
    excluded = {"gold_dropped": 0, "prediction_dropped": 0}
    for document in gold_documents:
        prediction_document = predictions.get(document["document_id"])
        for aspect in document["aspects"]:
            if aspect["emotion"] is None:
                continue
            prediction = _emotion_prediction(aspect, prediction_document)
            if aspect["emotion"] in DROPPED_CLASSES:
                excluded["gold_dropped"] += 1
                continue
            if prediction is not None and prediction["emotion"] in DROPPED_CLASSES:
                excluded["prediction_dropped"] += 1
                continue
            records.append((aspect, prediction))

    emotion = _emotion_metrics(records)
    emotion["per_class"] = {label: emotion["per_class"][label] for label in SUPPORTED_CLASSES}
    supported = [label for label in SUPPORTED_CLASSES if emotion["per_class"][label]["support"]]
    emotion["class_support"] = {label: emotion["per_class"][label]["support"] for label in SUPPORTED_CLASSES}
    emotion["supported_classes"] = supported
    emotion["supported_class_count"] = len(supported)
    emotion["all_five_support"] = len(supported) == len(SUPPORTED_CLASSES)
    emotion["excluded"] = excluded
    report["class_policy"] = {"supported": list(SUPPORTED_CLASSES), "dropped": list(DROPPED_CLASSES),
                              "filter": "exclude gold or predicted dropped labels from emotion only"}
    report["subsets"]["emotion"] = emotion
    report["aggregate"].update({
        "emotion_accuracy": emotion["accuracy"], "emotion_macro_f1": emotion["macro_f1"],
        "ece": emotion["ece"], "coverage": emotion["coverage"],
        "low_confidence_accuracy": emotion["low_confidence_accuracy"],
    })
    return report


def run_five_class_benchmark(gold_path, predictions_path, report_path):
    report = evaluate_five_class(_load_jsonl(gold_path, "gold"), _load_jsonl(predictions_path, "predictions"))
    report_path = Path(report_path)
    try:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                               encoding="utf-8")
    except OSError:
        raise PipelineError("io_error", f"Cannot write benchmark report: {report_path}") from None
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = run_five_class_benchmark(args.gold, args.predictions, args.report)
    except PipelineError as error:
        print(json.dumps(error.as_dict()), file=sys.stderr)
        return 1
    emotion = report["subsets"]["emotion"]
    print(json.dumps({"status": "DONE", "support": emotion["support"],
                      "supported_class_count": emotion["supported_class_count"],
                      "all_five_support": emotion["all_five_support"], "macro_f1": emotion["macro_f1"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
