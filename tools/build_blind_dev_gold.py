"""Build deterministic document-level gold from fully resolved blind aspect partitions."""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

EMOTIONS = ("joy", "sadness", "fear", "anger", "surprise", "disgust", "neutral")
INPUT_NAMES = (
    "candidates.jsonl", "human-verified.jsonl", "adjudication-queue.jsonl",
    "rejected-aspects.jsonl", "aspect-review-queue.jsonl",
)


class GoldBuildError(ValueError):
    def __init__(self, message, code="gold_build_error", details=None):
        super().__init__(message)
        self.code = code
        self.details = details or {}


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
            raise GoldBuildError(f"duplicate {source} aspect key: {row_key}")
        result[row_key] = row
    return result


def candidate_index(rows):
    if not rows:
        raise GoldBuildError("candidates must contain at least one document")
    documents = {}
    mentioned = {}
    unchanged_not_mentioned = 0
    for row in rows:
        document_id = row["document_id"]
        if not isinstance(document_id, str) or not document_id:
            raise GoldBuildError("candidate document_id must be a non-empty string")
        if document_id in documents:
            raise GoldBuildError(f"duplicate candidate document key: {document_id}")
        if not isinstance(row["text"], str):
            raise GoldBuildError(f"candidate text must be a string: {document_id}")
        aspects = {}
        for aspect in row["aspect_candidates"]:
            if not isinstance(aspect["aspect_id"], str) or not aspect["aspect_id"]:
                raise GoldBuildError(f"candidate aspect_id must be a non-empty string: {document_id}")
            if not isinstance(aspect["label"], str) or not aspect["label"]:
                raise GoldBuildError(f"candidate label must be a non-empty string: {aspect['aspect_id']}")
            aspect_key = (document_id, aspect["aspect_id"])
            if aspect_key in aspects:
                raise GoldBuildError(f"duplicate candidate aspect key: {aspect_key}")
            if aspect["status"] not in {"mentioned", "not_mentioned"}:
                raise GoldBuildError(f"invalid candidate aspect status: {aspect_key}")
            if aspect["aspect_type"] not in {"theme", "entity"}:
                raise GoldBuildError(f"invalid candidate aspect type: {aspect_key}")
            if aspect["aspect_type"] == "entity" and aspect["status"] != "mentioned":
                raise GoldBuildError(f"undetected entity candidate is forbidden: {aspect_key}")
            if aspect["status"] == "mentioned":
                mentioned[aspect_key] = aspect
            else:
                if aspect["mentions"]:
                    raise GoldBuildError(f"not-mentioned candidate has mentions: {aspect_key}")
                unchanged_not_mentioned += 1
            aspects[aspect_key] = aspect
        if sum(item["aspect_type"] == "theme" for item in aspects.values()) != 12:
            raise GoldBuildError(f"candidate document must contain exactly 12 themes: {document_id}")
        documents[document_id] = {**row, "aspects": aspects}
    return documents, mentioned, unchanged_not_mentioned


def span(value, field, row_key):
    if (not isinstance(value, list) or len(value) != 2
            or any(isinstance(item, bool) or not isinstance(item, int) for item in value)
            or not 0 <= value[0] < value[1]):
        raise GoldBuildError(f"invalid {field}: {row_key}")
    return value


def accepted_aspect(candidate, row, text):
    row_key = key(row)
    if row.get("aspect_valid") != "accepted" or row.get("needs_adjudication") is not False:
        raise GoldBuildError(f"invalid human-verified partition row: {row_key}")
    if row.get("locked") is not False:
        raise GoldBuildError(f"locked gold row is forbidden: {row_key}")
    emotion = row.get("author_emotion_label")
    if emotion not in EMOTIONS:
        raise GoldBuildError(f"human-verified row requires canonical human emotion: {row_key}")
    if any(row.get(field) != candidate[field] for field in ("label", "aspect_type", "mentions")):
        raise GoldBuildError(f"annotation/candidate evidence differs: {row_key}")
    mentions = []
    for source in candidate["mentions"]:
        aspect_span = span(source["aspect_span"], "aspect_span", row_key)
        sentence_span = span(source["sentence_span"], "sentence_span", row_key)
        if not sentence_span[0] <= aspect_span[0] < aspect_span[1] <= sentence_span[1]:
            raise GoldBuildError(f"aspect span is outside sentence context: {row_key}")
        if text[slice(*aspect_span)] != source["aspect_quote"]:
            raise GoldBuildError(f"aspect quote differs from candidate text: {row_key}")
        if text[slice(*sentence_span)] != source["sentence_quote"]:
            raise GoldBuildError(f"sentence quote differs from candidate text: {row_key}")
        mentions.append({
            "mention_id": f"m{len(mentions) + 1:04d}",
            "aspect_span": aspect_span, "aspect_quote": source["aspect_quote"],
            "opinion_span": sentence_span, "opinion_quote": source["sentence_quote"],
            "emotion": emotion, "confidence": 1.0, "low_confidence": False,
        })
    if not mentions:
        raise GoldBuildError(f"accepted aspect has no mentions: {row_key}")
    return {
        "aspect_id": candidate["aspect_id"], "label": candidate["label"],
        "aspect_type": candidate["aspect_type"], "status": "mentioned", "emotion": emotion,
        "confidence": 1.0, "low_confidence": False,
        "dominant_emotion": emotion, "dominant_confidence": 1.0, "mentions": mentions,
    }


def negative_aspect(candidate):
    return {
        "aspect_id": candidate["aspect_id"], "label": candidate["label"],
        "aspect_type": candidate["aspect_type"], "status": "not_mentioned", "emotion": None,
        "confidence": None, "low_confidence": False,
        "dominant_emotion": None, "dominant_confidence": None, "mentions": [],
    }


def build_gold(candidates_path, human_verified_path, adjudication_queue_path,
               rejected_aspects_path, aspect_review_queue_path, output_dir):
    """Validate an exact candidate-key partition and write gold.jsonl plus manifest.json."""
    paths = dict(zip(INPUT_NAMES, map(Path, (
        candidates_path, human_verified_path, adjudication_queue_path,
        rejected_aspects_path, aspect_review_queue_path,
    )), strict=True))
    output_dir = Path(output_dir)
    rows = {name: read_jsonl(path) for name, path in paths.items()}
    documents, mentioned, unchanged_not_mentioned = candidate_index(rows["candidates.jsonl"])
    partitions = {name: unique_index(rows[name], name) for name in INPUT_NAMES[1:]}
    partition_keys = [set(index) for index in partitions.values()]
    combined = set().union(*partition_keys)
    duplicates = sum(map(len, partition_keys)) - len(combined)
    if duplicates or combined != mentioned.keys():
        missing = sorted(mentioned.keys() - combined)
        unexpected = sorted(combined - mentioned.keys())
        raise GoldBuildError(
            f"blind partitions do not exactly partition candidate mentioned keys; "
            f"missing={missing}, unexpected={unexpected}, cross_partition_duplicates={duplicates}",
        )
    unresolved = {
        name: sorted(key(row) for row in rows[name])
        for name in ("adjudication-queue.jsonl", "aspect-review-queue.jsonl") if rows[name]
    }
    flagged = sorted(
        key(row) for name in ("human-verified.jsonl", "rejected-aspects.jsonl") for row in rows[name]
        if row.get("needs_adjudication") is True or row.get("aspect_valid") == "needs_review"
        or row.get("needs_review") is True
    )
    if unresolved or flagged:
        raise GoldBuildError(
            "unresolved blind annotations prevent gold construction", code="gold_build_incomplete",
            details={"unresolved_partitions": unresolved, "flagged_keys": flagged},
        )

    accepted = partitions["human-verified.jsonl"]
    rejected = partitions["rejected-aspects.jsonl"]
    for row_key, row in rejected.items():
        candidate = mentioned[row_key]
        if row.get("aspect_valid") != "rejected" or row.get("needs_adjudication") is not False:
            raise GoldBuildError(f"invalid rejected partition row: {row_key}")
        if row.get("locked") is not False:
            raise GoldBuildError(f"locked gold row is forbidden: {row_key}")
        if any(row.get(field) != candidate[field] for field in ("label", "aspect_type", "mentions")):
            raise GoldBuildError(f"annotation/candidate evidence differs: {row_key}")

    gold_documents = []
    for document_id in sorted(documents):
        document = documents[document_id]
        aspects = []
        for aspect_key in sorted(document["aspects"], key=lambda item: item[1]):
            candidate = document["aspects"][aspect_key]
            if aspect_key in accepted:
                aspects.append(accepted_aspect(candidate, accepted[aspect_key], document["text"]))
            else:
                aspects.append(negative_aspect(candidate))
        gold_documents.append({"document_id": document_id, "aspects": aspects})
    payload = b"".join(json_bytes(document) for document in gold_documents)
    distribution = Counter(row["author_emotion_label"] for row in accepted.values())
    manifest = {
        "status": "PASS", "task": "task-113", "blind": True, "dev_pool_only": True,
        "single_annotator": True, "agreement": "NOT_AVAILABLE",
        "counts": {
            "documents": len(gold_documents),
            "candidate_aspects": sum(len(document["aspects"]) for document in documents.values()),
            "mentioned_candidates": len(mentioned), "accepted": len(accepted), "rejected": len(rejected),
            "rejected_themes": sum(row["aspect_type"] == "theme" for row in rejected.values()),
            "rejected_entities": sum(row["aspect_type"] == "entity" for row in rejected.values()),
            "unchanged_not_mentioned": unchanged_not_mentioned,
            "not_mentioned": sum(
                aspect["status"] == "not_mentioned" for document in gold_documents for aspect in document["aspects"]
            ),
            "gold_aspects": sum(len(document["aspects"]) for document in gold_documents),
            "gold_mentions": sum(
                len(aspect["mentions"]) for document in gold_documents for aspect in document["aspects"]
            ),
        },
        "class_distribution": {emotion: distribution[emotion] for emotion in EMOTIONS},
        "opinion_span_method": "sentence_context", "splits_created": False,
        "dev_split_created": False, "test_split_created": False, "locked_split_created": False,
        "locked_evaluation_run": False, "quality_evaluation": False, "p2_benchmark": False,
        "source_sha256": {name: file_hash(path) for name, path in paths.items()},
        "artifact_sha256": {"gold.jsonl": hashlib.sha256(payload).hexdigest()},
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "gold.jsonl").write_bytes(payload)
    (output_dir / "manifest.json").write_bytes(json_bytes(manifest))
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    for name in INPUT_NAMES:
        parser.add_argument("--" + name.removesuffix(".jsonl"), type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        manifest = build_gold(*(getattr(args, name.removesuffix(".jsonl").replace("-", "_")) for name in INPUT_NAMES),
                              args.output_dir)
    except (OSError, ValueError, KeyError, TypeError) as error:
        code = error.code if isinstance(error, GoldBuildError) else "gold_build_error"
        payload = {
            "status": "INCOMPLETE" if code == "gold_build_incomplete" else "ERROR",
            "error": {"code": code, "message": str(error), "details": getattr(error, "details", {})},
        }
        print(json.dumps(payload, ensure_ascii=False, sort_keys=True), file=sys.stderr)
        return 1
    print(json.dumps(manifest, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
