"""Error analysis for a five-class emotion candidate against a blind gold file."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from tools.build_seven_class_pilot import read_jsonl, write_json

LABELS = ("joy", "sadness", "fear", "anger", "neutral")
DROPPED = ("surprise", "disgust")


def index_gold(path):
    gold = {}
    for document in read_jsonl(Path(path)):
        for aspect in document.get("aspects", []):
            if aspect.get("status") != "mentioned":
                continue
            gold[(document["document_id"], aspect["aspect_id"])] = aspect.get("emotion")
    return gold


def index_predictions(path):
    predictions = {}
    for document in read_jsonl(Path(path)):
        for aspect in document.get("aspects", []):
            if aspect.get("status") != "mentioned":
                continue
            predictions[(document["document_id"], aspect["aspect_id"])] = aspect.get("emotion")
    return predictions


def analyse(gold_path, predictions_path):
    gold = index_gold(gold_path)
    predictions = index_predictions(predictions_path)
    confusion = Counter()
    examples = []
    for key, gold_label in gold.items():
        if gold_label in DROPPED:
            continue
        predicted = predictions.get(key)
        if predicted in DROPPED:
            continue
        confusion[(gold_label, predicted)] += 1
        if gold_label != predicted:
            examples.append({
                "document_id": key[0], "aspect_id": key[1],
                "gold": gold_label, "predicted": predicted,
            })
    per_class = {}
    for label in LABELS:
        support = sum(count for (gold_label, _), count in confusion.items() if gold_label == label)
        tp = confusion[(label, label)]
        predicted_count = sum(count for (_, predicted), count in confusion.items() if predicted == label)
        recall = tp / support if support else None
        precision = tp / predicted_count if predicted_count else None
        f1 = 2 * precision * recall / (precision + recall) if precision and recall and precision + recall else None
        per_class[label] = {"support": support, "predicted": predicted_count, "tp": tp,
                            "precision": precision, "recall": recall, "f1": f1}
    return {
        "labels": list(LABELS), "dropped_labels": list(DROPPED),
        "compared_rows": sum(confusion.values()),
        "per_class": per_class,
        "confusion": {f"{gold_label}->{predicted}": count for (gold_label, predicted), count in sorted(confusion.items())},
        "errors": examples,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    report = analyse(args.gold, args.predictions)
    write_json(args.output, report, pretty=True)
    print(json.dumps({"compared_rows": report["compared_rows"],
                      "per_class": report["per_class"],
                      "confusion": report["confusion"]}, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
