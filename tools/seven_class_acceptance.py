"""Offline locked-set acceptance for saved candidate and P2 prediction JSONL files."""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
from pathlib import Path

from absa_emotion.aggregation import EMOTIONS
from absa_emotion.benchmark import (
    _emotion_metrics,
    _emotion_prediction,
    _index_documents,
    _load_jsonl,
    _normalize_prediction,
    _percentile,
    evaluate,
)
from absa_emotion.errors import PipelineError

CANONICAL_CLASSES = ("joy", "sadness", "fear", "anger", "surprise", "disgust", "neutral")
DEFAULT_SEED = 2027


def _number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _records_by_document(gold_documents, prediction_documents):
    predictions = {document_id: _normalize_prediction(document)
                   for document_id, document in _index_documents(prediction_documents, "predictions").items()}
    records = {}
    for document in gold_documents:
        prediction = predictions.get(document["document_id"])
        rows = [(aspect, _emotion_prediction(aspect, prediction))
                for aspect in document["aspects"] if aspect["emotion"] is not None]
        records[document["document_id"]] = rows
    return records


def _enrich(report, records):
    emotion = report["subsets"]["emotion"]
    matrix = {gold: {predicted: 0 for predicted in EMOTIONS} for gold in EMOTIONS}
    unpredicted = {gold: 0 for gold in EMOTIONS}
    for rows in records.values():
        for gold, prediction in rows:
            if prediction is None:
                unpredicted[gold["emotion"]] += 1
            else:
                matrix[gold["emotion"]][prediction["emotion"]] += 1
    for values in emotion["per_class"].values():
        values["predicted_support"] = values["predicted"]
    emotion["confusion"] = {
        "classes": list(EMOTIONS), "rows": "gold", "columns": "predicted",
        "matrix": matrix, "unpredicted": unpredicted,
    }
    denominator = emotion["per_class"]["neutral"]["support"]
    numerator = sum(matrix["neutral"][label] for label in EMOTIONS if label != "neutral")
    emotion["neutral_false_emotion"] = {
        "direction": "gold_neutral_to_predicted_non_neutral",
        "numerator": numerator,
        "denominator": denominator,
        "rate": numerator / denominator if denominator else None,
    }
    return report


def _interval(values):
    if not values:
        return {"ci_lower": None, "ci_upper": None}
    ordered = sorted(values)
    return {"ci_lower": _percentile(ordered, 0.025), "ci_upper": _percentile(ordered, 0.975)}


def _bootstrap(document_ids, candidate_records, p2_records, iterations, seed):
    document_ids = sorted(document_ids)
    rng = random.Random(seed)
    candidate_values, p2_values, delta_values = [], [], []
    missing_class_resamples = {emotion: 0 for emotion in EMOTIONS}
    discarded = 0
    for _ in range(iterations):
        sampled = [document_ids[rng.randrange(len(document_ids))] for _ in document_ids]
        candidate_rows = [row for document_id in sampled for row in candidate_records[document_id]]
        p2_rows = [row for document_id in sampled for row in p2_records[document_id]]
        candidate_metric = _emotion_metrics(candidate_rows)
        p2_metric = _emotion_metrics(p2_rows)
        missing = [emotion for emotion in EMOTIONS
                   if candidate_metric["per_class"][emotion]["support"] == 0]
        if missing or not _number(candidate_metric["macro_f1"]) or not _number(p2_metric["macro_f1"]):
            discarded += 1
            for emotion in missing:
                missing_class_resamples[emotion] += 1
            continue
        candidate_values.append(candidate_metric["macro_f1"])
        p2_values.append(p2_metric["macro_f1"])
        delta_values.append(candidate_metric["macro_f1"] - p2_metric["macro_f1"])

    candidate_point = _emotion_metrics([row for rows in candidate_records.values() for row in rows])["macro_f1"]
    p2_point = _emotion_metrics([row for rows in p2_records.values() for row in rows])["macro_f1"]
    return {
        "method": "paired_document_bootstrap",
        "unit": "document",
        "seed": seed,
        "iterations": iterations,
        "resampled": iterations,
        "valid": len(delta_values),
        "discarded": discarded,
        "discard_reason": "resample_missing_at_least_one_canonical_class",
        "missing_class_resamples": missing_class_resamples,
        "percentiles": [2.5, 97.5],
        "candidate_macro_f1": {"point": candidate_point, **_interval(candidate_values)},
        "p2_macro_f1": {"point": p2_point, **_interval(p2_values)},
        "delta_candidate_minus_p2": {
            "point": candidate_point - p2_point if _number(candidate_point) and _number(p2_point) else None,
            **_interval(delta_values),
        },
    }


def _failure(code, message, configuration, observed=None, document_id=None):
    gate = {"pass": False}
    if observed is not None:
        gate["observed"] = observed
    error = {"code": code, "message": message}
    if document_id is not None:
        error["document_id"] = document_id
    return {
        "schema_version": "1.0", "status": "FAIL", "canonical_classes": list(EMOTIONS),
        "configuration": configuration, "candidate": None, "p2": None, "bootstrap": None,
        "gates": {"schema_and_id_alignment": gate}, "failed_gates": ["schema_and_id_alignment"],
        "error": error,
    }


def evaluate_acceptance(gold_documents, candidate_documents, p2_documents, *, min_class_support=50,
                        min_class_f1=0.50, min_macro_f1=0.70, max_latency_p95_ms=60000,
                        bootstrap_iterations=1000, seed=DEFAULT_SEED, strict_ci=False):
    """Evaluate only supplied rows; no inference, training, split creation, or held-out lookup."""
    configuration = {
        "min_class_support": min_class_support, "min_class_f1": min_class_f1,
        "min_macro_f1": min_macro_f1, "max_latency_p95_ms": max_latency_p95_ms,
        "bootstrap_iterations": bootstrap_iterations, "seed": seed, "strict_ci": strict_ci,
    }
    try:
        gold = _index_documents(gold_documents, "gold")
        candidate_index = _index_documents(candidate_documents, "predictions")
        p2_index = _index_documents(p2_documents, "predictions")
    except PipelineError as error:
        return _failure(error.code, error.message, configuration, document_id=error.document_id)
    if not gold:
        return _failure("invalid_gold", "Input contains no documents.", configuration)
    if gold.keys() != candidate_index.keys() or gold.keys() != p2_index.keys():
        observed = {
            "gold_documents": len(gold),
            "candidate_missing_documents": sorted(gold.keys() - candidate_index.keys()),
            "candidate_extra_documents": sorted(candidate_index.keys() - gold.keys()),
            "p2_missing_documents": sorted(gold.keys() - p2_index.keys()),
            "p2_extra_documents": sorted(p2_index.keys() - gold.keys()),
        }
        return _failure("document_id_mismatch", "Gold, candidate, and P2 document IDs must match.",
                        configuration, observed)
    try:
        candidate = evaluate(gold_documents, candidate_documents)
        p2 = evaluate(gold_documents, p2_documents)
    except PipelineError as error:
        return _failure(error.code, error.message, configuration, document_id=error.document_id)
    for document_id, gold_document in gold.items():
        for aspect in gold_document["aspects"]:
            if (aspect["status"] == "mentioned") != (aspect["emotion"] is not None):
                observed = {"document_id": document_id, "aspect_id": aspect["aspect_id"]}
                return _failure(
                    "invalid_gold", "Mentioned gold aspects require an emotion; not_mentioned aspects require null.",
                    configuration, observed, document_id,
                )
        gold_ids = [aspect["aspect_id"] for aspect in gold_document["aspects"]]
        if len(gold_ids) != len(set(gold_ids)):
            return _failure("invalid_gold", "Duplicate gold aspect_id.", configuration,
                            {"document_id": document_id}, document_id)
        for name, documents in (("candidate", candidate_index), ("p2", p2_index)):
            predicted_ids = [aspect["aspect_id"] for aspect in documents[document_id]["aspects"]]
            if len(predicted_ids) != len(set(predicted_ids)) or set(predicted_ids) != set(gold_ids):
                observed = {"document_id": document_id, "predictions": name,
                            "gold_aspect_ids": gold_ids, "predicted_aspect_ids": predicted_ids}
                return _failure("aspect_id_mismatch", "Gold and prediction aspect IDs must match exactly.",
                                configuration, observed, document_id)
    candidate_records = _records_by_document(gold_documents, candidate_documents)
    p2_records = _records_by_document(gold_documents, p2_documents)
    candidate = _enrich(candidate, candidate_records)
    p2 = _enrich(p2, p2_records)
    bootstrap = _bootstrap(gold, candidate_records, p2_records, bootstrap_iterations, seed)
    emotion = candidate["subsets"]["emotion"]
    per_class = emotion["per_class"]
    supports = {emotion: values["support"] for emotion, values in per_class.items()}
    class_f1 = {emotion: values["f1"] for emotion, values in per_class.items()}
    macro = emotion["macro_f1"]
    latency = candidate["latency_ms"]["p95"]
    latency_support = candidate["latency_ms"]["support"]
    canonical = tuple(EMOTIONS) == CANONICAL_CLASSES and tuple(per_class) == CANONICAL_CLASSES
    gates = {
        "schema_and_id_alignment": {"pass": True, "observed": {"documents": len(gold)}},
        "canonical_classes": {
            "pass": canonical, "observed": list(per_class), "expected": list(CANONICAL_CLASSES),
        },
        "class_support": {
            "pass": all(support > 0 and support >= min_class_support for support in supports.values()),
            "observed": supports, "threshold": min_class_support,
        },
        "macro_f1": {"pass": _number(macro) and macro >= min_macro_f1,
                     "observed": macro, "threshold": min_macro_f1},
        "per_class_f1": {
            "pass": all(_number(value) and value >= min_class_f1 for value in class_f1.values()),
            "observed": class_f1, "threshold": min_class_f1,
        },
        "latency_p95": {
            "pass": latency_support == len(gold) and _number(latency) and latency <= max_latency_p95_ms,
            "observed": latency, "threshold": max_latency_p95_ms, "unit": "ms",
            "observed_support": latency_support, "expected_support": len(gold),
        },
    }
    if strict_ci:
        lower = bootstrap["candidate_macro_f1"]["ci_lower"]
        gates["macro_f1_ci_lower"] = {
            "pass": _number(lower) and lower >= 0.70, "observed": lower, "threshold": 0.70,
        }
    failed = [name for name, gate in gates.items() if not gate["pass"]]
    return {
        "schema_version": "1.0",
        "status": "PASS" if not failed else "FAIL",
        "canonical_classes": list(EMOTIONS),
        "configuration": configuration,
        "candidate": candidate,
        "p2": p2,
        "bootstrap": bootstrap,
        "gates": gates,
        "failed_gates": failed,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gold", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--p2", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--min-class-support", type=int, default=50)
    parser.add_argument("--min-class-f1", type=float, default=0.50)
    parser.add_argument("--min-macro-f1", type=float, default=0.70)
    parser.add_argument("--max-latency-p95-ms", type=float, default=60000)
    parser.add_argument("--bootstrap-iterations", type=int, default=1000)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--strict-ci", action="store_true")
    args = parser.parse_args(argv)
    if (args.min_class_support < 1 or args.bootstrap_iterations < 1
            or not 0 <= args.min_class_f1 <= 1 or not 0 <= args.min_macro_f1 <= 1
            or not _number(args.max_latency_p95_ms) or args.max_latency_p95_ms < 0):
        parser.error("support/iterations must be positive, F1 thresholds must be in [0,1], and latency must be >=0")
    configuration = {
        "min_class_support": args.min_class_support, "min_class_f1": args.min_class_f1,
        "min_macro_f1": args.min_macro_f1, "max_latency_p95_ms": args.max_latency_p95_ms,
        "bootstrap_iterations": args.bootstrap_iterations, "seed": args.seed, "strict_ci": args.strict_ci,
    }
    try:
        report = evaluate_acceptance(
            _load_jsonl(args.gold, "gold"), _load_jsonl(args.candidate, "predictions"),
            _load_jsonl(args.p2, "predictions"), **configuration,
        )
    except PipelineError as error:
        report = _failure(error.code, error.message, configuration, document_id=error.document_id)
    try:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(
            json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8",
        )
    except OSError as error:
        print(json.dumps({"error": {"code": "io_error", "message": str(error)}}), file=sys.stderr)
        return 1
    print(json.dumps({"status": report["status"], "failed_gates": report["failed_gates"]}, sort_keys=True))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
