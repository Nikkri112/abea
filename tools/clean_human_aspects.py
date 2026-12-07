"""Deterministic, explicitly scoped aspect cleaning for the human train pool."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import unicodedata
from collections import Counter
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.import_seven_class_annotations import EMOTIONS, file_hash, json_bytes, read_jsonl

SOURCES = ("cabsar", "ruopinionne")
REJECTED_ID = "cabsar-860c8e536eff289a"
MISMATCH_ID = "cabsar-d7d959c15799fcb9"
ARTIFACT_NAMES = (
    "canonical-human-train.jsonl", "duplicate-collapsed.jsonl",
    "rejected-aspects.jsonl", "aspect-review-queue.jsonl",
)


def normalized_surface(row):
    """NFKC/casefold/whitespace-normalize one unambiguous mention surface."""
    surfaces = {
        " ".join(unicodedata.normalize("NFKC", mention["aspect_quote"]).split()).casefold()
        for mention in row["mentions"]
    }
    return surfaces.pop() if len(surfaces) == 1 and next(iter(surfaces)) else None


def source(row):
    return row["aspect_id"].split("-", 1)[0]


def clean_human_aspects(human_verified_path, output_dir):
    """Write clean, duplicate, rejected, and review artifacts without changing input."""
    human_verified_path, output_dir = Path(human_verified_path), Path(output_dir)
    if output_dir.resolve() == human_verified_path.resolve().parent:
        raise ValueError("output directory must differ from the raw input directory")
    rows = read_jsonl(human_verified_path)
    keys = [(row["document_id"], row["aspect_id"]) for row in rows]
    if len(set(keys)) != len(keys):
        raise ValueError("duplicate human-verified document/aspect key")
    if any(row["author_emotion_label"] not in EMOTIONS for row in rows):
        raise ValueError("non-canonical human emotion label")

    groups = {}
    for index, row in enumerate(rows):
        if row["aspect_id"] in (REJECTED_ID, MISMATCH_ID):
            continue
        surface = normalized_surface(row)
        if row["aspect_type"] == "entity" and source(row) in SOURCES and surface:
            groups.setdefault((row["document_id"], surface), []).append((index, row))

    duplicate_fields, collapsed_fields, conflict_fields = {}, {}, {}
    for (document_id, surface), group in groups.items():
        if len(group) != 2 or {source(row) for _, row in group} != set(SOURCES):
            continue
        source_ids = {name: next(row["aspect_id"] for _, row in group if source(row) == name)
                      for name in SOURCES}
        if len({row["author_emotion_label"] for _, row in group}) != 1:
            for index, row in group:
                other = next(other for _, other in group if other is not row)
                conflict_fields[index] = {
                    "duplicate_aspect_ids": [other["aspect_id"]],
                    "source_aspect_ids": source_ids,
                    "normalized_surface": surface,
                }
            continue
        canonical = next(item for item in group if source(item[1]) == "cabsar")
        duplicate = next(item for item in group if source(item[1]) == "ruopinionne")
        fields = {
            "duplicate_aspect_ids": [duplicate[1]["aspect_id"]],
            "source_aspect_ids": source_ids,
            "normalized_surface": surface,
        }
        duplicate_fields[canonical[0]] = fields
        collapsed_fields[duplicate[0]] = {**fields, "canonical_aspect_id": canonical[1]["aspect_id"]}

    clean, collapsed, rejected, review = [], [], [], []
    for index, row in enumerate(rows):
        aspect_id = row["aspect_id"]
        if aspect_id == REJECTED_ID:
            if row["label"].casefold() != "bwin" or "это не аспект" not in row["human_notes"].casefold():
                raise ValueError("targeted Bwin rejection evidence differs")
            rejected.append({
                **row, "aspect_valid": "rejected", "rejection_reason": "human_note_not_an_aspect",
            })
        elif aspect_id == MISMATCH_ID:
            if normalized_surface(row) != "шоу":
                raise ValueError("targeted show review evidence differs")
            review.append({**row, "aspect_valid": "needs_review", "review_reason": "label_mention_mismatch"})
        elif index in conflict_fields:
            review.append({
                **row, **conflict_fields[index], "aspect_valid": "needs_review",
                "review_reason": "conflicting_duplicate_labels",
            })
        elif index in collapsed_fields:
            collapsed.append({**row, **collapsed_fields[index], "aspect_valid": "duplicate"})
        else:
            clean.append({**row, **duplicate_fields.get(index, {}), "aspect_valid": "clean"})

    distribution = Counter(row["author_emotion_label"] for row in clean)
    payloads = {name: b"".join(json_bytes(row) for row in rows) for name, rows in zip(
        ARTIFACT_NAMES, (clean, collapsed, rejected, review),
    )}
    manifest = {
        "status": "PASS",
        "task": "task-104",
        "counts": {
            "raw": len(rows), "collapsed": len(collapsed), "rejected": len(rejected),
            "needs_review": len(review), "clean": len(clean),
        },
        "class_distribution": {emotion: distribution[emotion] for emotion in EMOTIONS},
        "source_sha256": {"human_verified": file_hash(human_verified_path)},
        "artifact_sha256": {name: hashlib.sha256(data).hexdigest() for name, data in payloads.items()},
        "single_annotator": True,
        "inter_annotator_agreement": "NOT_AVAILABLE",
        "assisted_preannotation_review": True,
        "train_pool_only": True,
        "dev_split_created": False,
        "locked_split_created": False,
    }
    manifest_data = json_bytes(manifest)
    output_dir.mkdir(parents=True, exist_ok=True)
    for name, data in payloads.items():
        (output_dir / name).write_bytes(data)
    (output_dir / "manifest.json").write_bytes(manifest_data)
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--human-verified", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        manifest = clean_human_aspects(args.human_verified, args.output_dir)
    except (OSError, ValueError, KeyError, TypeError) as error:
        print(json.dumps({
            "status": "ERROR", "error": {"code": "aspect_cleaning_error", "message": str(error)},
        }, ensure_ascii=False, sort_keys=True), file=sys.stderr)
        return 1
    print(json.dumps(manifest, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
