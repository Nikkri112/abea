"""Export blind annotation CSV and compare independent candidate packages."""

from __future__ import annotations

import argparse
import csv
import io
import json
from itertools import combinations
from pathlib import Path

from tools.build_seven_class_pilot import (
    THRESHOLD, file_hash, grams, jaccard, normalized, read_jsonl, write_json,
)
from tools.build_seven_class_preannotation import HUMAN_EMPTY_FIELDS, safe_csv_text

CSV_FIELDS = (
    "document_id", "text", "aspect_id", "label", "aspect_type", "aspect_mentions", "sentence_evidence",
    "author_emotion_label", "needs_adjudication", "annotator_id", "verified_at", "second_annotator_id",
    "agreed", "locked", "human_notes",
)
ASPECT_REVIEW_FIELDS = ("aspect_valid", "aspect_review_note")
FREE_TEXT_CSV_FIELDS = ("text", "label", "aspect_mentions", "sentence_evidence", "human_notes")


def export_blind(package_dir, aspect_review_fields=False):
    """Export mentioned aspects without source, retrieval, or emotion prelabels."""
    package_dir = Path(package_dir)
    fields = CSV_FIELDS + ASPECT_REVIEW_FIELDS if aspect_review_fields else CSV_FIELDS
    candidates = read_jsonl(package_dir / "candidates.jsonl")
    worklist = read_jsonl(package_dir / "worklist.jsonl")
    annotations = read_jsonl(package_dir / "annotation-rows.jsonl")
    texts = {row["document_id"]: row["text"] for row in candidates}
    if len(texts) != len(candidates) or texts.keys() != {row["document_id"] for row in worklist}:
        raise ValueError("candidate/worklist document keys differ")
    if any(row["human_labels"] or row["human_notes"] for row in worklist):
        raise ValueError("worklist human fields are not empty")
    mentioned = {
        (row["document_id"], aspect["aspect_id"])
        for row in candidates for aspect in row["aspect_candidates"] if aspect["status"] == "mentioned"
    }
    keys = [(row["document_id"], row["aspect_id"]) for row in annotations]
    if len(set(keys)) != len(keys) or set(keys) != mentioned:
        raise ValueError("annotation rows do not exactly match mentioned aspects")
    if any(
        any(row[field] for field in HUMAN_EMPTY_FIELDS)
        or any(row.get(field) for field in ASPECT_REVIEW_FIELDS)
        or row["needs_adjudication"] is not False or row["locked"] is not False
        for row in annotations
    ):
        raise ValueError("annotation human fields or flags are not blank/false")

    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
    writer.writeheader()
    for row in annotations:
        csv_row = {field: row.get(field, "") for field in fields}
        csv_row["text"] = texts[row["document_id"]]
        csv_row["aspect_mentions"] = "\n".join(mention["aspect_quote"] for mention in row["mentions"])
        csv_row["sentence_evidence"] = "\n".join(mention["sentence_quote"] for mention in row["mentions"])
        for field in FREE_TEXT_CSV_FIELDS:
            csv_row[field] = safe_csv_text(csv_row[field])
        writer.writerow(csv_row)
    csv_path = package_dir / "annotation-blind.csv"
    csv_path.write_bytes(stream.getvalue().encode("utf-8-sig"))

    checksum_path = package_dir / "SHA256SUMS"
    lines = checksum_path.read_text(encoding="utf-8").splitlines()
    checksums = {line.split("  ", 1)[1]: line.split("  ", 1)[0] for line in lines if line}
    checksums[csv_path.name] = file_hash(csv_path)
    checksum_path.write_text(
        "".join(f"{checksums[name]}  {name}\n" for name in sorted(checksums)), encoding="utf-8", newline="\n",
    )
    return {
        "status": "PASS",
        "counts": {"documents": len(candidates), "annotation_rows": len(annotations)},
        "human_fields_empty_documents": len(worklist),
        "annotation_rows_with_empty_human_fields": len(annotations),
        "artifact_sha256": {csv_path.name: file_hash(csv_path), checksum_path.name: file_hash(checksum_path)},
    }


def compare_packages(packages, output_path):
    """Independently compare all package pairs and write a deterministic audit."""
    loaded = {}
    for name, package_dir in packages.items():
        package_dir = Path(package_dir)
        candidates = read_jsonl(package_dir / "candidates.jsonl")
        worklist = read_jsonl(package_dir / "worklist.jsonl")
        annotations = read_jsonl(package_dir / "annotation-rows.jsonl")
        blind_path = package_dir / "annotation-blind.csv"
        blind_rows = []
        if blind_path.exists():
            with blind_path.open(encoding="utf-8-sig", newline="") as stream:
                reader = csv.DictReader(stream)
                if tuple(reader.fieldnames) not in (CSV_FIELDS, CSV_FIELDS + ASPECT_REVIEW_FIELDS):
                    raise ValueError(f"blind CSV fields differ: {name}")
                blind_rows = list(reader)
        ids = [row["document_id"] for row in candidates]
        texts = [row["text"] for row in candidates]
        norms = [normalized(text) for text in texts]
        if len(set(ids)) != len(ids) or len(set(norms)) != len(norms):
            raise ValueError(f"duplicate candidate ID or normalized text: {name}")
        if any(row["human_labels"] or row["human_notes"] for row in worklist):
            raise ValueError(f"worklist human fields are not empty: {name}")
        if any(
            any(row[field] for field in HUMAN_EMPTY_FIELDS)
            or any(row.get(field) for field in ASPECT_REVIEW_FIELDS)
            for row in annotations + blind_rows
        ):
            raise ValueError(f"annotation human fields are not empty: {name}")
        manifest_path = package_dir / "manifest.json"
        manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
        loaded[name] = {
            "rows": candidates, "ids": set(ids), "texts": set(texts), "norms": set(norms),
            "grams": [grams(text) for text in texts],
        }
        loaded[name]["summary"] = {
            "path": str(package_dir.resolve()), "seed": manifest.get("seed"),
            "counts": {
                "documents": len(candidates), "unique_document_ids": len(set(ids)),
                "unique_normalized_texts": len(set(norms)), "annotation_rows": len(annotations),
                "blind_csv_rows": len(blind_rows) if blind_path.exists() else None,
                "human_fields_empty_documents": len(worklist),
                "annotation_rows_with_empty_human_fields": len(annotations),
            },
            "reference_leakage": manifest.get("leakage"),
            "artifact_sha256": {
                path.name: file_hash(path) for path in sorted(package_dir.iterdir(), key=lambda item: item.name)
                if path.is_file()
            },
        }

    pairs = {}
    for left_name, right_name in combinations(loaded, 2):
        left, right = loaded[left_name], loaded[right_name]
        scores = [jaccard(left_grams, right_grams) for left_grams in left["grams"] for right_grams in right["grams"]]
        pair = {
            "id_overlap": len(left["ids"] & right["ids"]),
            "exact_overlap": len(left["texts"] & right["texts"]),
            "normalized_overlap": len(left["norms"] & right["norms"]),
            "near_overlap": sum(score >= THRESHOLD for score in scores),
            "pairs_checked": len(scores), "max_jaccard": max(scores, default=0.0),
        }
        if any(pair[key] for key in ("id_overlap", "exact_overlap", "normalized_overlap", "near_overlap")):
            raise ValueError(f"cross-pool overlap: {left_name} vs {right_name}: {pair}")
        pairs[f"{left_name}_vs_{right_name}"] = pair
    report = {
        "status": "PASS", "task": "task-92", "threshold": THRESHOLD,
        "near_duplicate_rule": "character 5-gram Jaccard of normalized text < 0.85",
        "packages": {name: item["summary"] for name, item in loaded.items()}, "pairs": pairs,
        "inference": False, "split_created": False, "locked_evaluation_run": False, "quality_evaluation": False,
    }
    write_json(Path(output_path), report, pretty=True)
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--package", type=Path, help="export annotation-blind.csv in this package")
    action.add_argument("--compare", type=Path, nargs=3, metavar=("PRIMARY", "DEV", "RESERVE"))
    parser.add_argument("--output", type=Path, help="comparison JSON output")
    parser.add_argument("--aspect-review-fields", action="store_true")
    args = parser.parse_args(argv)
    if args.package:
        if args.output:
            parser.error("--output is only valid with --compare")
        summary = export_blind(args.package, aspect_review_fields=args.aspect_review_fields)
    else:
        if not args.output:
            parser.error("--compare requires --output")
        if args.aspect_review_fields:
            parser.error("--aspect-review-fields is only valid with --package")
        packages = dict(zip(("primary", "dev", "reserve"), args.compare))
        report = compare_packages(packages, args.output)
        summary = {
            "status": report["status"], "output": str(args.output.resolve()),
            "comparison_sha256": file_hash(args.output), "pairs": report["pairs"],
        }
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
