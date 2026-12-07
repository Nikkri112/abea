import hashlib
import json

from tools.clean_human_aspects import clean_human_aspects


NAMES = (
    "canonical-human-train.jsonl", "duplicate-collapsed.jsonl",
    "rejected-aspects.jsonl", "aspect-review-queue.jsonl", "manifest.json",
)


def row(aspect_id, document_id, *, label="Гордон", quote="Гордон", emotion="neutral",
        aspect_type="entity", notes=""):
    return {
        "document_id": document_id,
        "aspect_id": aspect_id,
        "label": label,
        "aspect_type": aspect_type,
        "mentions": [{
            "aspect_span": [0, len(quote)], "aspect_quote": quote,
            "sentence_span": [0, len(quote)], "sentence_quote": quote,
        }],
        "text": quote,
        "author_emotion_label": emotion,
        "annotator_id": "synthetic-user",
        "verified_at": "2026-01-01",
        "second_annotator_id": "",
        "agreed": "",
        "needs_adjudication": False,
        "locked": False,
        "human_notes": notes,
    }


def write_jsonl(path, rows):
    path.write_bytes(b"".join(
        (json.dumps(item, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
        for item in rows
    ))


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_cleaning_collapses_only_cross_source_entities_and_preserves_evidence(tmp_path):
    source = tmp_path / "human-verified.jsonl"
    output = tmp_path / "clean"
    rows = [
        row("cabsar-preferred", "doc-duplicate"),
        row("ruopinionne-removed", "doc-duplicate", quote="гОрДоН"),
        row("theme.law", "doc-duplicate", label="Право", quote="ГОРДОН", emotion="anger", aspect_type="theme"),
        row("cabsar-same-source-a", "doc-same-source", label="Повтор", quote="Повтор"),
        row("cabsar-same-source-b", "doc-same-source", label="Повтор", quote="повтор", emotion="joy"),
        row("ruopinionne-generic", "doc-generic", label="Другая сущность", quote="шоу", emotion="fear",
            notes="это не аспект"),
        row("cabsar-860c8e536eff289a", "doc-rejected", label="Bwin", quote="bwin", emotion="joy",
            notes="это не аспект"),
        row("cabsar-d7d959c15799fcb9", "doc-review", label="Шоу", quote="шоу", emotion="anger"),
    ]
    write_jsonl(source, rows)
    source_before = source.read_bytes()

    manifest = clean_human_aspects(source, output)

    clean = read_jsonl(output / "canonical-human-train.jsonl")
    collapsed = read_jsonl(output / "duplicate-collapsed.jsonl")
    rejected = read_jsonl(output / "rejected-aspects.jsonl")
    review = read_jsonl(output / "aspect-review-queue.jsonl")
    assert [item["aspect_id"] for item in clean] == [
        "cabsar-preferred", "theme.law", "cabsar-same-source-a", "cabsar-same-source-b",
        "ruopinionne-generic",
    ]
    assert all(item["aspect_valid"] == "clean" for item in clean)
    preferred = clean[0]
    assert preferred["mentions"] == rows[0]["mentions"]
    assert preferred["duplicate_aspect_ids"] == ["ruopinionne-removed"]
    assert preferred["source_aspect_ids"] == {
        "cabsar": "cabsar-preferred", "ruopinionne": "ruopinionne-removed",
    }
    assert len(collapsed) == 1
    assert collapsed[0]["aspect_id"] == "ruopinionne-removed"
    assert collapsed[0]["aspect_valid"] == "duplicate"
    assert collapsed[0]["canonical_aspect_id"] == "cabsar-preferred"
    assert collapsed[0]["duplicate_aspect_ids"] == ["ruopinionne-removed"]
    assert collapsed[0]["source_aspect_ids"] == preferred["source_aspect_ids"]
    assert collapsed[0]["normalized_surface"] == "гордон"
    assert [item["aspect_id"] for item in rejected] == ["cabsar-860c8e536eff289a"]
    assert rejected[0]["aspect_valid"] == "rejected"
    assert rejected[0]["rejection_reason"] == "human_note_not_an_aspect"
    assert [item["aspect_id"] for item in review] == ["cabsar-d7d959c15799fcb9"]
    assert review[0]["aspect_valid"] == "needs_review"
    assert review[0]["review_reason"] == "label_mention_mismatch"
    assert review[0]["label"] == rows[-1]["label"] and review[0]["mentions"] == rows[-1]["mentions"]
    assert manifest["counts"] == {"raw": 8, "collapsed": 1, "rejected": 1, "needs_review": 1, "clean": 5}
    assert manifest["class_distribution"] == {
        "anger": 1, "disgust": 0, "fear": 1, "joy": 1, "neutral": 2, "sadness": 0, "surprise": 0,
    }
    assert manifest["single_annotator"] is True
    assert manifest["inter_annotator_agreement"] == "NOT_AVAILABLE"
    assert manifest["assisted_preannotation_review"] is True
    assert manifest["train_pool_only"] is True
    assert source.read_bytes() == source_before
    assert manifest["source_sha256"]["human_verified"] == hashlib.sha256(source_before).hexdigest()
    for name in NAMES[:-1]:
        assert manifest["artifact_sha256"][name] == hashlib.sha256((output / name).read_bytes()).hexdigest()
    first = {name: (output / name).read_bytes() for name in NAMES}
    clean_human_aspects(source, output)
    assert {name: (output / name).read_bytes() for name in NAMES} == first
    assert source.read_bytes() == source_before


def test_conflicting_duplicate_labels_go_to_review_without_canonical_choice(tmp_path):
    source = tmp_path / "human-verified.jsonl"
    output = tmp_path / "clean"
    rows = [
        row("cabsar-conflict", "doc-conflict", emotion="joy"),
        row("ruopinionne-conflict", "doc-conflict", quote="гОрДоН", emotion="anger"),
        row("ruopinionne-unrelated", "doc-other", label="Другое", quote="Другое", emotion="fear"),
    ]
    write_jsonl(source, rows)

    manifest = clean_human_aspects(source, output)

    clean = read_jsonl(output / "canonical-human-train.jsonl")
    review = read_jsonl(output / "aspect-review-queue.jsonl")
    assert [item["aspect_id"] for item in clean] == ["ruopinionne-unrelated"]
    assert (output / "duplicate-collapsed.jsonl").read_bytes() == b""
    assert [item["aspect_id"] for item in review] == ["cabsar-conflict", "ruopinionne-conflict"]
    assert [item["author_emotion_label"] for item in review] == ["joy", "anger"]
    assert all(item["aspect_valid"] == "needs_review" for item in review)
    assert all(item["review_reason"] == "conflicting_duplicate_labels" for item in review)
    assert all("canonical_aspect_id" not in item for item in review)
    assert review[0]["duplicate_aspect_ids"] == ["ruopinionne-conflict"]
    assert review[1]["duplicate_aspect_ids"] == ["cabsar-conflict"]
    expected_sources = {"cabsar": "cabsar-conflict", "ruopinionne": "ruopinionne-conflict"}
    assert all(item["source_aspect_ids"] == expected_sources for item in review)
    assert manifest["counts"] == {"raw": 3, "collapsed": 0, "rejected": 0, "needs_review": 2, "clean": 1}
