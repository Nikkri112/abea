"""Fail-fast import of completed seven-class human review CSV into canonical JSONL."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

EMOTIONS = ("joy", "sadness", "fear", "anger", "surprise", "disgust", "neutral")
HUMAN_FIELDS = (
    "author_emotion_label", "annotator_id", "verified_at", "second_annotator_id", "agreed", "human_notes",
)
OUTPUT_NAMES = ("human-verified.jsonl", "adjudication-queue.jsonl")


class AnnotationImportError(ValueError):
    def __init__(self, message, code="annotation_import_error"):
        super().__init__(message)
        self.code = code


def json_bytes(value):
    return (json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False,
    ) + "\n").encode("utf-8")


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def file_hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def key(row):
    return row["document_id"], row["aspect_id"]


def unique_index(rows, source):
    result = {}
    for row in rows:
        row_key = key(row)
        if row_key in result:
            raise AnnotationImportError(f"duplicate {source} aspect key: {row_key}")
        result[row_key] = row
    return result


def parse_bool(value, field, row_key):
    normalized = value.strip().casefold()
    if normalized == "true":
        return True
    if normalized == "false":
        return False
    raise AnnotationImportError(f"{field} must be True or False: {row_key}")


def import_annotations(human_csv_path, annotation_rows_path, output_dir):
    """Validate a complete human CSV, then deterministically write pilot-only outputs."""
    human_csv_path, annotation_rows_path, output_dir = map(
        Path, (human_csv_path, annotation_rows_path, output_dir),
    )
    canonical = read_jsonl(annotation_rows_path)
    canonical_index = unique_index(canonical, "canonical")
    with human_csv_path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {"document_id", "aspect_id", "needs_adjudication", "locked", *HUMAN_FIELDS}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            missing = sorted(required - set(reader.fieldnames or ()))
            raise AnnotationImportError(f"missing human CSV columns: {missing}")
        reviews = list(reader)
    review_index = unique_index(reviews, "human")
    if review_index.keys() != canonical_index.keys():
        missing = sorted(canonical_index.keys() - review_index.keys())
        unexpected = sorted(review_index.keys() - canonical_index.keys())
        raise AnnotationImportError(
            f"human and canonical aspect keys differ; missing={missing}, unexpected={unexpected}",
        )

    verified, adjudication = [], []
    for row in canonical:
        row_key = key(row)
        review = review_index[row_key]
        needs_adjudication = parse_bool(review["needs_adjudication"], "needs_adjudication", row_key)
        if parse_bool(review["locked"], "locked", row_key):
            raise AnnotationImportError(f"locked pilot rows are forbidden: {row_key}")
        label = review["author_emotion_label"]
        if label and label not in EMOTIONS:
            raise AnnotationImportError(f"non-canonical emotion label {label!r}: {row_key}")
        if needs_adjudication:
            destination = adjudication
        else:
            missing = [field for field in ("author_emotion_label", "annotator_id", "verified_at") if not review[field]]
            if missing:
                raise AnnotationImportError(
                    f"incomplete human annotation at {row_key}; missing={missing}",
                    code="annotation_import_incomplete",
                )
            destination = verified
        merged = {**row, **{field: review[field] for field in HUMAN_FIELDS}}
        merged.update(needs_adjudication=needs_adjudication, locked=False)
        destination.append(merged)

    distribution = Counter(row["author_emotion_label"] for row in verified)
    matches = sum(row["author_emotion_label"] == row["preannotation_label"] for row in verified)
    payloads = {name: b"".join(json_bytes(row) for row in rows) for name, rows in zip(
        OUTPUT_NAMES, (verified, adjudication),
    )}
    manifest = {
        "status": "PASS", "task": "task-87", "pilot": True, "p2_benchmark": False,
        "counts": {
            "canonical_rows": len(canonical), "human_verified": len(verified),
            "needs_adjudication": len(adjudication),
        },
        "class_yield": {emotion: distribution[emotion] for emotion in EMOTIONS},
        "prelabel_agreement": {
            "compared_rows": len(verified), "matches": matches,
            "ratio": matches / len(verified) if verified else None,
            "scope": "descriptive_pilot_only_not_p2_benchmark",
        },
        "source_sha256": {
            "human_csv": file_hash(human_csv_path), "annotation_rows": file_hash(annotation_rows_path),
        },
        "artifact_sha256": {name: hashlib.sha256(data).hexdigest() for name, data in payloads.items()},
        "dev_split_created": False, "locked_split_created": False,
    }
    manifest_data = json_bytes(manifest)
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, data in payloads.items():
        (output_dir / name).write_bytes(data)
    (output_dir / "manifest.json").write_bytes(manifest_data)
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--human-csv", type=Path, required=True)
    parser.add_argument("--annotation-rows", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        manifest = import_annotations(args.human_csv, args.annotation_rows, args.output_dir)
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as error:
        code = error.code if isinstance(error, AnnotationImportError) else "annotation_import_error"
        payload = {
            "status": "INCOMPLETE" if code == "annotation_import_incomplete" else "ERROR",
            "error": {"code": code, "message": str(error)},
        }
        print(json.dumps(payload, ensure_ascii=False, sort_keys=True), file=sys.stderr)
        return 1
    print(json.dumps(manifest, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
