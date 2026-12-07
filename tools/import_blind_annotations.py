"""Fail-fast import of completed aspect-blind annotation CSV into disjoint JSONL partitions."""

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
OUTPUT_ROWS = (
    ("human-verified.jsonl", "verified"),
    ("adjudication-queue.jsonl", "adjudication"),
    ("rejected-aspects.jsonl", "rejected"),
    ("aspect-review-queue.jsonl", "review"),
)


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


def import_annotations(blind_csv_path, annotation_rows_path, candidates_path, output_dir):
    """Validate a complete blind CSV, then write each raw aspect key to exactly one partition."""
    blind_csv_path, annotation_rows_path, candidates_path, output_dir = map(
        Path, (blind_csv_path, annotation_rows_path, candidates_path, output_dir),
    )
    canonical = read_jsonl(annotation_rows_path)
    candidates = read_jsonl(candidates_path)
    canonical_index = unique_index(canonical, "canonical")
    with blind_csv_path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {
            "document_id", "aspect_id", "needs_adjudication", "locked", "aspect_valid", "aspect_review_note",
            *HUMAN_FIELDS,
        }
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            missing = sorted(required - set(reader.fieldnames or ()))
            raise AnnotationImportError(f"missing blind CSV columns: {missing}")
        reviews = list(reader)
    review_index = unique_index(reviews, "blind")
    if review_index.keys() != canonical_index.keys():
        missing = sorted(canonical_index.keys() - review_index.keys())
        unexpected = sorted(review_index.keys() - canonical_index.keys())
        raise AnnotationImportError(
            f"blind and canonical aspect keys differ; missing={missing}, unexpected={unexpected}",
        )

    texts = {}
    candidate_keys = []
    for candidate in candidates:
        document_id = candidate["document_id"]
        if document_id in texts:
            raise AnnotationImportError(f"duplicate candidate document key: {document_id}")
        texts[document_id] = candidate["text"]
        candidate_keys.extend(
            (document_id, aspect["aspect_id"])
            for aspect in candidate["aspect_candidates"] if aspect["status"] == "mentioned"
        )
    if len(candidate_keys) != len(set(candidate_keys)):
        raise AnnotationImportError("duplicate candidate aspect key")
    missing_documents = sorted({row["document_id"] for row in canonical} - texts.keys())
    if missing_documents:
        raise AnnotationImportError(f"missing candidate documents: {missing_documents}")
    if canonical_index.keys() != set(candidate_keys):
        missing = sorted(canonical_index.keys() - set(candidate_keys))
        unexpected = sorted(set(candidate_keys) - canonical_index.keys())
        raise AnnotationImportError(
            f"canonical and candidate aspect keys differ; missing={missing}, unexpected={unexpected}",
        )

    partitions = {name: [] for _, name in OUTPUT_ROWS}
    for row in sorted(canonical, key=key):
        row_key = key(row)
        review = review_index[row_key]
        aspect_valid = review["aspect_valid"].strip().casefold() or "accepted"
        if aspect_valid not in {"accepted", "rejected", "needs_review"}:
            raise AnnotationImportError(f"invalid aspect_valid {review['aspect_valid']!r}: {row_key}")
        needs_adjudication = parse_bool(review["needs_adjudication"], "needs_adjudication", row_key)
        if parse_bool(review["locked"], "locked", row_key):
            raise AnnotationImportError(f"locked pilot rows are forbidden: {row_key}")
        label = review["author_emotion_label"]
        if label and label not in EMOTIONS:
            raise AnnotationImportError(f"non-canonical emotion label {label!r}: {row_key}")
        missing = [field for field in ("annotator_id", "verified_at") if not review[field].strip()]
        if aspect_valid == "accepted" and not needs_adjudication and not label:
            missing.insert(0, "author_emotion_label")
        if missing:
            raise AnnotationImportError(
                f"incomplete blind annotation at {row_key}; missing={missing}",
                code="annotation_import_incomplete",
            )
        if aspect_valid == "rejected":
            destination = partitions["rejected"]
        elif aspect_valid == "needs_review":
            destination = partitions["review"]
        elif needs_adjudication:
            destination = partitions["adjudication"]
        else:
            destination = partitions["verified"]
        merged = {**row, **{field: review[field] for field in HUMAN_FIELDS}}
        merged.update(
            text=texts[row["document_id"]], aspect_valid=aspect_valid,
            aspect_review_note=review["aspect_review_note"],
            needs_adjudication=needs_adjudication, locked=False,
        )
        destination.append(merged)

    distribution = Counter(row["author_emotion_label"] for row in partitions["verified"])
    payloads = {filename: b"".join(json_bytes(row) for row in partitions[name]) for filename, name in OUTPUT_ROWS}
    manifest = {
        "status": "PASS", "task": "task-109", "blind": True, "pilot": True, "p2_benchmark": False,
        "counts": {
            "raw_rows": len(reviews), "canonical_rows": len(canonical),
            "human_verified": len(partitions["verified"]),
            "adjudication_queue": len(partitions["adjudication"]),
            "rejected_aspects": len(partitions["rejected"]),
            "aspect_review_queue": len(partitions["review"]),
        },
        "class_yield": {emotion: distribution[emotion] for emotion in EMOTIONS},
        "single_annotator": True, "agreement": "NOT_AVAILABLE",
        "prelabel_agreement": {"status": "NOT_AVAILABLE", "reason": "blind"},
        "train_pool_only": True, "splits_created": False,
        "dev_split_created": False, "test_split_created": False, "locked_split_created": False,
        "source_sha256": {
            "blind_csv": file_hash(blind_csv_path), "annotation_rows": file_hash(annotation_rows_path),
            "candidates": file_hash(candidates_path),
        },
        "artifact_sha256": {name: hashlib.sha256(data).hexdigest() for name, data in payloads.items()},
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, data in payloads.items():
        (output_dir / name).write_bytes(data)
    (output_dir / "manifest.json").write_bytes(json_bytes(manifest))
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--blind-csv", type=Path, required=True)
    parser.add_argument("--annotation-rows", type=Path, required=True)
    parser.add_argument("--candidates", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        manifest = import_annotations(args.blind_csv, args.annotation_rows, args.candidates, args.output_dir)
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
