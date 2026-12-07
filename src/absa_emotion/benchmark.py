import json
import math
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator

from .aggregation import CONFIDENCE_THRESHOLD, EMOTIONS
from .errors import PipelineError

NOT_AVAILABLE = "NOT_AVAILABLE"
BIN_COUNT = 10


@lru_cache
def _gold_validator() -> Draft202012Validator:
    path = Path(__file__).resolve().parents[2] / "schemas" / "gold.schema.json"
    with path.open(encoding="utf-8") as stream:
        return Draft202012Validator(json.load(stream))


def _load_jsonl(path: str | Path, kind: str) -> list[dict]:
    path = Path(path)
    rows = []
    try:
        with path.open(encoding="utf-8-sig") as stream:
            for number, line in enumerate(stream, 1):
                if not line.strip():
                    continue
                try:
                    row = json.loads(line)
                except json.JSONDecodeError:
                    raise PipelineError(f"invalid_{kind}", f"Malformed JSON at line {number}.") from None
                if not isinstance(row, dict):
                    raise PipelineError(f"invalid_{kind}", f"Line {number}: expected an object.")
                rows.append(row)
    except OSError:
        raise PipelineError("io_error", f"Cannot read {kind}: {path}") from None
    if not rows:
        raise PipelineError(f"invalid_{kind}", "Input contains no documents.")
    return rows


def _index_documents(rows: list[dict], kind: str) -> dict[str, dict]:
    documents = {}
    for row in rows:
        document_id = row.get("document_id")
        if not isinstance(document_id, str) or not document_id.strip():
            raise PipelineError(f"invalid_{kind}", "document_id must be a non-empty string.")
        if document_id in documents:
            raise PipelineError(f"invalid_{kind}", "Duplicate document_id.", document_id)
        documents[document_id] = row
    return documents


def _span(value, kind: str) -> tuple[int, int] | None:
    if value is None:
        return None
    if (not isinstance(value, list) or len(value) != 2
            or any(isinstance(item, bool) or not isinstance(item, int) for item in value)
            or not 0 <= value[0] < value[1]):
        raise PipelineError(f"invalid_{kind}", "Spans must contain two integers with start < end.")
    return tuple(value)


def _number(value, kind: str, name: str, minimum: float, maximum: float | None = None) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or value < minimum:
        raise PipelineError(f"invalid_{kind}", f"{name} must be a finite number >= {minimum}.")
    if maximum is not None and value > maximum:
        raise PipelineError(f"invalid_{kind}", f"{name} must be <= {maximum}.")
    return float(value)


def _normalize_prediction(document: dict) -> dict:
    if not isinstance(document.get("aspects"), list):
        raise PipelineError("invalid_predictions", "aspects must be an array.", document["document_id"])
    aspects = []
    for aspect in document["aspects"]:
        if not isinstance(aspect, dict):
            raise PipelineError("invalid_predictions", "Each aspect must be an object.", document["document_id"])
        aspect_id = aspect.get("aspect_id")
        status = aspect.get("status")
        emotion = aspect.get("emotion")
        if not isinstance(aspect_id, str) or not aspect_id.strip():
            raise PipelineError("invalid_predictions", "aspect_id must be a non-empty string.", document["document_id"])
        if status not in {"mentioned", "not_mentioned"}:
            raise PipelineError("invalid_predictions", "Invalid aspect status.", document["document_id"])
        if emotion not in {*EMOTIONS, None}:
            raise PipelineError("invalid_predictions", "Invalid emotion.", document["document_id"])
        confidence = _number(aspect.get("confidence"), "predictions", "confidence", 0, 1)
        low_confidence = aspect.get("low_confidence")
        if low_confidence is not None and not isinstance(low_confidence, bool):
            raise PipelineError("invalid_predictions", "low_confidence must be boolean.", document["document_id"])
        if low_confidence is None and confidence is not None:
            low_confidence = confidence < CONFIDENCE_THRESHOLD
        mentions = aspect.get("mentions", [])
        if not isinstance(mentions, list):
            raise PipelineError("invalid_predictions", "mentions must be an array.", document["document_id"])
        if not mentions and ("aspect_span" in aspect or "opinion_span" in aspect):
            mentions = [aspect]
        spans = [(_span(mention.get("aspect_span"), "predictions"),
                  _span(mention.get("opinion_span"), "predictions"))
                 for mention in mentions if isinstance(mention, dict)]
        if len(spans) != len(mentions):
            raise PipelineError("invalid_predictions", "Each mention must be an object.", document["document_id"])
        aspects.append({"aspect_id": aspect_id, "status": status, "emotion": emotion,
                        "confidence": confidence, "low_confidence": low_confidence, "spans": spans})
    metadata = document.get("metadata", {})
    if not isinstance(metadata, dict):
        raise PipelineError("invalid_predictions", "metadata must be an object.", document["document_id"])
    elapsed = document.get("elapsed_ms", metadata.get("elapsed_ms"))
    return {**document, "aspects": aspects,
            "elapsed_ms": _number(elapsed, "predictions", "elapsed_ms", 0)}


def _prf(tp: int, fp: int, fn: int, support: int, predicted: int) -> dict:
    precision = tp / (tp + fp) if tp + fp else NOT_AVAILABLE
    recall = tp / (tp + fn) if tp + fn else NOT_AVAILABLE
    f1 = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else NOT_AVAILABLE
    return {"support": support, "predicted": predicted, "tp": tp, "fp": fp, "fn": fn,
            "precision": precision, "recall": recall, "f1": f1}


def _detection_items(document: dict, gold: bool) -> list[dict]:
    items = []
    for aspect in document["aspects"]:
        if aspect.get("status") != "mentioned":
            continue
        if gold:
            mentions = aspect.get("mentions") or [aspect]
            spans = [(_span(mention.get("aspect_span"), "gold"), _span(mention.get("opinion_span"), "gold"))
                     for mention in mentions]
        else:
            spans = aspect["spans"] or [(None, None)]
        items.extend({"document_id": document["document_id"], "aspect_id": aspect["aspect_id"],
                      "aspect_span": aspect_span, "opinion_span": opinion_span}
                     for aspect_span, opinion_span in spans)
    return items


def _exact(gold: dict, prediction: dict) -> bool:
    return (gold["document_id"] == prediction["document_id"]
            and gold["aspect_id"] == prediction["aspect_id"]
            and (gold["aspect_span"] is None or gold["aspect_span"] == prediction["aspect_span"])
            and (gold["opinion_span"] is None or gold["opinion_span"] == prediction["opinion_span"]))


def _intersection(left: tuple[int, int], right: tuple[int, int]) -> int:
    return max(0, min(left[1], right[1]) - max(left[0], right[0]))


def _detection_metrics(gold: list[dict], predictions: list[dict], overlap: bool) -> dict:
    candidates = []
    for gold_index, gold_item in enumerate(gold):
        for prediction_index, prediction in enumerate(predictions):
            if not overlap:
                if _exact(gold_item, prediction):
                    candidates.append((0, gold_index, prediction_index))
                continue
            if (gold_item["document_id"] != prediction["document_id"]
                    or gold_item["aspect_id"] != prediction["aspect_id"]):
                continue
            gold_span = gold_item["aspect_span"]
            prediction_span = prediction["aspect_span"]
            if gold_span is None or prediction_span is None:
                if _exact(gold_item, prediction):
                    candidates.append((0, gold_index, prediction_index))
            else:
                intersection = _intersection(gold_span, prediction_span)
                if intersection:
                    candidates.append((-intersection, gold_index, prediction_index))
    matched_gold = set()
    matched_predictions = set()
    for _, gold_index, prediction_index in sorted(candidates):
        if gold_index not in matched_gold and prediction_index not in matched_predictions:
            matched_gold.add(gold_index)
            matched_predictions.add(prediction_index)
    tp = len(matched_gold)
    return _prf(tp, len(predictions) - tp, len(gold) - tp, len(gold), len(predictions))


def _emotion_prediction(aspect: dict, prediction_document: dict | None) -> dict | None:
    if prediction_document is None:
        return None
    prediction = next((item for item in prediction_document["aspects"]
                       if item["aspect_id"] == aspect["aspect_id"] and item["status"] == "mentioned"), None)
    if prediction is None or prediction["emotion"] is None:
        return None
    return prediction


def _emotion_metrics(records: list[tuple[dict, dict | None]]) -> dict:
    per_class = {}
    for emotion in EMOTIONS:
        tp = sum(gold["emotion"] == emotion and prediction is not None and prediction["emotion"] == emotion
                 for gold, prediction in records)
        predicted = sum(prediction is not None and prediction["emotion"] == emotion for _, prediction in records)
        support = sum(gold["emotion"] == emotion for gold, _ in records)
        per_class[emotion] = _prf(tp, predicted - tp, support - tp, support, predicted)
    support = len(records)
    correct = sum(gold["emotion"] == prediction["emotion"] for gold, prediction in records if prediction is not None)
    supported_f1 = [per_class[emotion]["f1"] for emotion in EMOTIONS if per_class[emotion]["support"]]
    macro_f1 = math.fsum(supported_f1) / len(supported_f1) if supported_f1 else NOT_AVAILABLE

    calibration = [(gold["emotion"] == prediction["emotion"], prediction["confidence"])
                   for gold, prediction in records
                   if prediction is not None and prediction["confidence"] is not None]
    bins = [[] for _ in range(BIN_COUNT)]
    for correct_label, confidence in calibration:
        bins[min(int(confidence * BIN_COUNT), BIN_COUNT - 1)].append((correct_label, confidence))
    ece = NOT_AVAILABLE
    confidence_bins = []
    for index, values in enumerate(bins):
        count = len(values)
        accuracy = sum(item[0] for item in values) / count if count else NOT_AVAILABLE
        mean_confidence = math.fsum(item[1] for item in values) / count if count else NOT_AVAILABLE
        confidence_bins.append({"bin": index, "lower": index / BIN_COUNT, "upper": (index + 1) / BIN_COUNT,
                                "support": count, "accuracy": accuracy, "mean_confidence": mean_confidence})
    if calibration:
        ece = math.fsum(len(values) / len(calibration) * abs(bin_report["accuracy"] - bin_report["mean_confidence"])
                        for values, bin_report in zip(bins, confidence_bins) if values)

    low_confidence = [(gold, prediction) for gold, prediction in records
                      if prediction is not None and prediction["low_confidence"] is True]
    covered = sum(prediction is not None and prediction["low_confidence"] is False for _, prediction in records)
    return {
        "unit": "aspect",
        "support": support,
        "accuracy": correct / support if support else NOT_AVAILABLE,
        "macro_f1": macro_f1,
        "per_class": per_class,
        "ece": ece,
        "ece_support": len(calibration),
        "confidence_bins": confidence_bins,
        "covered": covered,
        "coverage": covered / support if support else NOT_AVAILABLE,
        "low_confidence_support": len(low_confidence),
        "low_confidence_accuracy": (sum(gold["emotion"] == prediction["emotion"] for gold, prediction in low_confidence)
                                    / len(low_confidence) if low_confidence else NOT_AVAILABLE),
    }


def _percentile(values: list[float], fraction: float) -> float:
    position = (len(values) - 1) * fraction
    lower = math.floor(position)
    upper = math.ceil(position)
    return values[lower] + (values[upper] - values[lower]) * (position - lower)


def evaluate(gold_documents: list[dict], prediction_documents: list[dict]) -> dict:
    for document in gold_documents:
        errors = sorted(_gold_validator().iter_errors(document), key=lambda error: list(error.absolute_path))
        if errors:
            location = ".".join(map(str, errors[0].absolute_path)) or "document"
            raise PipelineError("invalid_gold", f"Gold schema violation at {location}.", document.get("document_id"))
    gold = _index_documents(gold_documents, "gold")
    predictions = _index_documents(prediction_documents, "predictions")
    predictions = {document_id: _normalize_prediction(document) for document_id, document in predictions.items()}

    gold_aspects = []
    predicted_aspects = []
    emotion_records = []
    for document_id, document in gold.items():
        prediction = predictions.get(document_id)
        annotated_ids = {aspect["aspect_id"] for aspect in document["aspects"]}
        gold_aspects.extend(_detection_items(document, gold=True))
        if prediction is not None:
            scoped_prediction = {**prediction, "aspects": [aspect for aspect in prediction["aspects"]
                                                           if aspect["aspect_id"] in annotated_ids]}
            predicted_aspects.extend(_detection_items(scoped_prediction, gold=False))
        for aspect in document["aspects"]:
            if aspect["emotion"] is not None:
                emotion_records.append((aspect, _emotion_prediction(aspect, prediction)))

    aspect = {"unit": "mention",
              "exact": _detection_metrics(gold_aspects, predicted_aspects, overlap=False),
              "overlap": _detection_metrics(gold_aspects, predicted_aspects, overlap=True)}
    emotion = _emotion_metrics(emotion_records)
    elapsed = sorted(document["elapsed_ms"] for document_id, document in predictions.items()
                     if document_id in gold and document["elapsed_ms"] is not None)
    latency = {"support": len(elapsed),
               "p50": _percentile(elapsed, 0.5) if elapsed else NOT_AVAILABLE,
               "p95": _percentile(elapsed, 0.95) if elapsed else NOT_AVAILABLE}
    return {
        "schema_version": "1.0",
        "gold_documents": len(gold),
        "prediction_documents": len(predictions),
        "matched_documents": len(gold.keys() & predictions.keys()),
        "subsets": {"aspect": aspect, "emotion": emotion},
        "latency_ms": latency,
        "aggregate": {
            "aspect_exact_f1": aspect["exact"]["f1"],
            "aspect_overlap_f1": aspect["overlap"]["f1"],
            "emotion_accuracy": emotion["accuracy"],
            "emotion_macro_f1": emotion["macro_f1"],
            "ece": emotion["ece"],
            "coverage": emotion["coverage"],
            "low_confidence_accuracy": emotion["low_confidence_accuracy"],
            "latency_p50_ms": latency["p50"],
            "latency_p95_ms": latency["p95"],
        },
    }


def run_benchmark(gold_path: str | Path, predictions_path: str | Path, report_path: str | Path) -> dict:
    report = evaluate(_load_jsonl(gold_path, "gold"), _load_jsonl(predictions_path, "predictions"))
    report_path = Path(report_path)
    try:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    except OSError:
        raise PipelineError("io_error", f"Cannot write benchmark report: {report_path}") from None
    return report
