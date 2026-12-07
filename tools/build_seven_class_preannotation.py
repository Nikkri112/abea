"""Join frozen annotation rows with local preannotations and export human review files."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
from collections import Counter
from pathlib import Path

from absa_emotion.errors import PipelineError
from absa_emotion.validation import validate_result

EMOTIONS = ("joy", "sadness", "fear", "anger", "surprise", "disgust", "neutral")
HUMAN_EMPTY_FIELDS = (
    "author_emotion_label", "annotator_id", "verified_at", "second_annotator_id", "agreed", "human_notes",
)
ANNOTATION_FIELDS = (
    "document_id", "aspect_id", "label", "aspect_type", "mentions", *HUMAN_EMPTY_FIELDS[:1],
    "needs_adjudication", *HUMAN_EMPTY_FIELDS[1:5], "locked", "human_notes",
)
CSV_FIELDS = (
    "document_id", "text", "aspect_id", "label", "aspect_type", "aspect_mentions", "sentence_evidence",
    "preannotation_label", "preannotation_confidence", "preannotation_low_confidence",
    "author_emotion_label", "needs_adjudication", "annotator_id", "verified_at", "second_annotator_id",
    "agreed", "locked", "human_notes",
)
FREE_TEXT_CSV_FIELDS = ("text", "label", "aspect_mentions", "sentence_evidence", "human_notes")


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def unique_index(rows, description):
    result = {}
    for row in rows:
        key = row["document_id"]
        if key in result:
            raise ValueError(f"duplicate {description} document_id: {key}")
        result[key] = row
    return result


def safe_csv_text(value: str) -> str:
    """Prevent spreadsheet formulas while preserving IDs and predefined fields."""
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value


def build_review(input_path, annotation_rows_path, predictions_path, output_dir):
    """Public deterministic join/export seam used by synthetic tests and the CLI."""
    input_path, annotation_rows_path, predictions_path = map(Path, (input_path, annotation_rows_path, predictions_path))
    output_dir = Path(output_dir)
    inputs = unique_index(read_jsonl(input_path), "input")
    predictions = unique_index(read_jsonl(predictions_path), "prediction")
    annotations = read_jsonl(annotation_rows_path)
    if inputs.keys() != predictions.keys():
        raise ValueError("input and prediction document keys differ")

    mentioned = {}
    for document_id, prediction in predictions.items():
        validate_result(prediction)
        if prediction["text"] != inputs[document_id]["text"]:
            raise ValueError(f"input and prediction text differ: {document_id}")
        for aspect in prediction["aspects"]:
            if aspect["status"] != "mentioned":
                continue
            key = (document_id, aspect["aspect_id"])
            if key in mentioned:
                raise ValueError(f"duplicate predicted mentioned aspect: {key}")
            mentioned[key] = aspect

    annotation_keys = [(row["document_id"], row["aspect_id"]) for row in annotations]
    if len(set(annotation_keys)) != len(annotation_keys):
        raise ValueError("duplicate frozen annotation aspect key")
    if set(annotation_keys) != mentioned.keys():
        raise ValueError("frozen and predicted mentioned aspect keys differ")

    joined = []
    for row in annotations:
        key = (row["document_id"], row["aspect_id"])
        aspect = mentioned[key]
        if any(row[field] != "" for field in HUMAN_EMPTY_FIELDS):
            raise ValueError(f"human fields are not empty: {key}")
        if row["needs_adjudication"] is not False or row["locked"] is not False:
            raise ValueError(f"frozen annotation flags are not false: {key}")
        if (row["label"], row["aspect_type"]) != (aspect["label"], aspect["aspect_type"]):
            raise ValueError(f"aspect metadata differs: {key}")
        evidence = [{
            "aspect_span": mention["aspect_span"], "aspect_quote": mention["aspect_quote"],
            "sentence_span": mention["opinion_span"], "sentence_quote": mention["opinion_quote"],
        } for mention in aspect["mentions"]]
        if row["mentions"] != evidence:
            raise ValueError(f"mention or sentence evidence differs: {key}")
        joined.append({
            **{field: row[field] for field in ANNOTATION_FIELDS},
            "text": predictions[key[0]]["text"],
            "preannotation_label": aspect["dominant_emotion"],
            "preannotation_confidence": aspect["dominant_confidence"],
            "preannotation_low_confidence": aspect["low_confidence"],
        })

    jsonl_bytes = b"".join((
        json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n"
    ).encode("utf-8") for row in joined)
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=CSV_FIELDS, lineterminator="\n")
    writer.writeheader()
    for row in joined:
        csv_row = {field: row.get(field, "") for field in CSV_FIELDS}
        csv_row["aspect_mentions"] = "\n".join(mention["aspect_quote"] for mention in row["mentions"])
        csv_row["sentence_evidence"] = "\n".join(mention["sentence_quote"] for mention in row["mentions"])
        for field in FREE_TEXT_CSV_FIELDS:
            csv_row[field] = safe_csv_text(csv_row[field])
        writer.writerow(csv_row)

    output_dir.mkdir(parents=True, exist_ok=True)
    jsonl_path = output_dir / "annotation-rows-preannotated.jsonl"
    csv_path = output_dir / "annotation-review.csv"
    jsonl_path.write_bytes(jsonl_bytes)
    csv_path.write_bytes(stream.getvalue().encode("utf-8-sig"))
    distribution = Counter(row["preannotation_label"] for row in joined)
    return {
        "status": "PASS",
        "counts": {
            "documents": len(predictions), "annotation_rows": len(joined),
            "preannotation_low_confidence": sum(row["preannotation_low_confidence"] for row in joined),
        },
        "preannotation_label_distribution": {emotion: distribution[emotion] for emotion in EMOTIONS},
        "source_sha256": {
            "input": file_hash(input_path), "annotation_rows": file_hash(annotation_rows_path),
            "predictions": file_hash(predictions_path),
        },
        "artifact_sha256": {
            jsonl_path.name: file_hash(jsonl_path), csv_path.name: file_hash(csv_path),
        },
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--annotation-rows", type=Path, required=True)
    parser.add_argument("--predictions", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        summary = build_review(args.input, args.annotation_rows, args.predictions, args.output_dir)
    except (OSError, ValueError, KeyError, PipelineError) as error:
        payload = error.as_dict() if isinstance(error, PipelineError) else {
            "error": {"code": "preannotation_join_error", "message": str(error)},
        }
        print(json.dumps(payload, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
