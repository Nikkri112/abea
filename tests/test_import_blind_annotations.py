import csv
import hashlib
import json

import pytest

from tools.import_blind_annotations import AnnotationImportError, import_annotations, main


FIELDS = (
    "document_id", "text", "aspect_id", "label", "aspect_type", "aspect_mentions", "sentence_evidence",
    "author_emotion_label", "needs_adjudication", "annotator_id", "verified_at", "second_annotator_id",
    "agreed", "locked", "human_notes", "aspect_valid", "aspect_review_note",
)
EMOTIONS = ("joy", "sadness", "fear", "anger", "surprise", "disgust", "neutral")
OUTPUT_NAMES = (
    "human-verified.jsonl", "adjudication-queue.jsonl", "rejected-aspects.jsonl",
    "aspect-review-queue.jsonl", "manifest.json",
)


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def write_csv(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def source_row(number=1, *, text=None):
    text = text or f"Синтетический текст {number} про город."
    quote = "Город" if "Город" in text else "город"
    start = text.index(quote)
    document_id = f"doc-{number}"
    aspect_id = f"theme.city.{number}"
    mention = {
        "aspect_span": [start, start + len(quote)], "aspect_quote": quote,
        "sentence_span": [0, len(text)], "sentence_quote": text,
    }
    annotation = {
        "document_id": document_id, "aspect_id": aspect_id, "label": "Город", "aspect_type": "theme",
        "mentions": [mention], "author_emotion_label": "", "needs_adjudication": False,
        "annotator_id": "", "verified_at": "", "second_annotator_id": "", "agreed": "",
        "locked": False, "human_notes": "", "aspect_valid": "", "aspect_review_note": "",
    }
    candidate = {
        "document_id": document_id, "text": text,
        "aspect_candidates": [{**{key: annotation[key] for key in ("aspect_id", "label", "aspect_type", "mentions")},
                               "status": "mentioned"}],
    }
    review = {
        "document_id": document_id, "text": text, "aspect_id": aspect_id, "label": "Город",
        "aspect_type": "theme", "aspect_mentions": quote, "sentence_evidence": text,
        "author_emotion_label": "joy", "needs_adjudication": "False",
        "annotator_id": "synthetic-annotator", "verified_at": "2026-01-02T03:04:05Z",
        "second_annotator_id": "", "agreed": "", "locked": "False", "human_notes": "",
        "aspect_valid": "accepted", "aspect_review_note": "",
    }
    return annotation, candidate, review


def make_case(tmp_path, count=1):
    source = [source_row(number) for number in range(1, count + 1)]
    annotations = [item[0] for item in source]
    candidates = [item[1] for item in source]
    reviews = [item[2] for item in source]
    blind = tmp_path / "annotation-blind.csv"
    annotation_rows = tmp_path / "annotation-rows.jsonl"
    candidate_rows = tmp_path / "candidates.jsonl"
    write_csv(blind, reviews)
    write_jsonl(annotation_rows, annotations)
    write_jsonl(candidate_rows, candidates)
    return blind, annotation_rows, candidate_rows, tmp_path / "out", reviews, annotations, candidates


def test_partitions_exact_text_metadata_yield_and_determinism(tmp_path):
    escaped = "  =@Город радует."
    source = [source_row(1, text=escaped), source_row(2), source_row(3), source_row(4)]
    annotations, candidates, reviews = ([item[index] for item in source] for index in range(3))
    reviews[1].update(aspect_valid="rejected", author_emotion_label="")
    reviews[2].update(aspect_valid="needs_review", author_emotion_label="")
    reviews[3].update(aspect_valid="", needs_adjudication="True", author_emotion_label="")
    for review in reviews:
        review["text"] = "'" + review["text"]
        review["aspect_mentions"] = "spreadsheet-escaped"
    blind = tmp_path / "annotation-blind.csv"
    annotation_rows = tmp_path / "annotation-rows.jsonl"
    candidate_rows = tmp_path / "candidates.jsonl"
    write_csv(blind, reviews)
    write_jsonl(annotation_rows, annotations)
    write_jsonl(candidate_rows, candidates)
    output = tmp_path / "out"
    inputs_before = {path: hashlib.sha256(path.read_bytes()).hexdigest()
                     for path in (blind, annotation_rows, candidate_rows)}

    manifest = import_annotations(blind, annotation_rows, candidate_rows, output)

    partitions = {name: read_jsonl(output / name) for name in OUTPUT_NAMES[:-1]}
    assert [[(row["document_id"], row["aspect_id"]) for row in rows] for rows in partitions.values()] == [
        [("doc-1", "theme.city.1")], [("doc-4", "theme.city.4")],
        [("doc-2", "theme.city.2")], [("doc-3", "theme.city.3")],
    ]
    raw_keys = {(row["document_id"], row["aspect_id"]) for row in reviews}
    output_keys = [(row["document_id"], row["aspect_id"]) for rows in partitions.values() for row in rows]
    assert len(output_keys) == len(set(output_keys)) and set(output_keys) == raw_keys
    verified = partitions["human-verified.jsonl"][0]
    assert verified["text"] == escaped and verified["mentions"] == annotations[0]["mentions"]
    assert verified["aspect_valid"] == "accepted"
    for rows in partitions.values():
        assert all(row["annotator_id"] == "synthetic-annotator" for row in rows)
        assert all(row["verified_at"] == "2026-01-02T03:04:05Z" for row in rows)
        assert all(row["locked"] is False for row in rows)
    assert partitions["adjudication-queue.jsonl"][0]["author_emotion_label"] == ""
    assert manifest["class_yield"] == {emotion: int(emotion == "joy") for emotion in EMOTIONS}
    assert manifest["single_annotator"] is True
    assert manifest["agreement"] == "NOT_AVAILABLE"
    assert manifest["prelabel_agreement"] == {"status": "NOT_AVAILABLE", "reason": "blind"}
    assert manifest["train_pool_only"] is True
    assert manifest["dev_split_created"] is manifest["test_split_created"] is False
    assert manifest["locked_split_created"] is False
    assert set(manifest["artifact_sha256"]) == set(OUTPUT_NAMES[:-1])
    assert {path: hashlib.sha256(path.read_bytes()).hexdigest() for path in inputs_before} == inputs_before
    first = {name: (output / name).read_bytes() for name in OUTPUT_NAMES}
    assert import_annotations(blind, annotation_rows, candidate_rows, output) == manifest
    assert {name: (output / name).read_bytes() for name in OUTPUT_NAMES} == first


@pytest.mark.parametrize("missing_field", ("annotator_id", "verified_at"))
@pytest.mark.parametrize("aspect_valid,needs_adjudication", (
    ("accepted", "False"), ("accepted", "True"), ("rejected", "False"), ("needs_review", "False"),
))
def test_every_partition_requires_annotator_and_timestamp(
    tmp_path, missing_field, aspect_valid, needs_adjudication,
):
    blind, canonical, candidates, output, reviews, _, _ = make_case(tmp_path)
    reviews[0].update({
        "aspect_valid": aspect_valid, "needs_adjudication": needs_adjudication,
        "author_emotion_label": "joy" if needs_adjudication == "False" and aspect_valid == "accepted" else "",
        missing_field: "",
    })
    write_csv(blind, reviews)

    with pytest.raises(AnnotationImportError, match="incomplete blind annotation") as caught:
        import_annotations(blind, canonical, candidates, output)

    assert caught.value.code == "annotation_import_incomplete"
    assert not output.exists()


def test_accepted_without_adjudication_requires_human_emotion(tmp_path):
    blind, canonical, candidates, output, reviews, _, _ = make_case(tmp_path)
    reviews[0]["author_emotion_label"] = ""
    write_csv(blind, reviews)

    with pytest.raises(AnnotationImportError, match="incomplete blind annotation") as caught:
        import_annotations(blind, canonical, candidates, output)

    assert caught.value.code == "annotation_import_incomplete"
    assert not output.exists()


@pytest.mark.parametrize("field,value,match", (
    ("aspect_valid", "unknown", "invalid aspect_valid"),
    ("author_emotion_label", "mixed", "non-canonical emotion label"),
    ("locked", "True", "locked pilot rows are forbidden"),
))
def test_invalid_values_fail_without_outputs(tmp_path, field, value, match):
    blind, canonical, candidates, output, reviews, _, _ = make_case(tmp_path)
    reviews[0][field] = value
    write_csv(blind, reviews)

    with pytest.raises(AnnotationImportError, match=match):
        import_annotations(blind, canonical, candidates, output)

    assert not output.exists()


@pytest.mark.parametrize("mode,match", (
    ("blind_duplicate", "duplicate blind aspect key"),
    ("canonical_duplicate", "duplicate canonical aspect key"),
    ("candidate_document_duplicate", "duplicate candidate document key"),
    ("candidate_aspect_duplicate", "duplicate candidate aspect key"),
    ("missing_document", "missing candidate documents"),
    ("missing_blind_row", "blind and canonical aspect keys differ"),
    ("changed_blind_key", "blind and canonical aspect keys differ"),
    ("candidate_not_mentioned", "canonical and candidate aspect keys differ"),
))
def test_strict_unique_key_and_document_joins_fail_without_outputs(tmp_path, mode, match):
    blind, canonical, candidates_path, output, reviews, annotations, candidates = make_case(tmp_path)
    if mode == "blind_duplicate":
        reviews.append(reviews[0].copy())
        write_csv(blind, reviews)
    elif mode == "canonical_duplicate":
        write_jsonl(canonical, annotations + annotations)
    elif mode == "candidate_document_duplicate":
        write_jsonl(candidates_path, candidates + candidates)
    elif mode == "candidate_aspect_duplicate":
        candidates[0]["aspect_candidates"].append(candidates[0]["aspect_candidates"][0].copy())
        write_jsonl(candidates_path, candidates)
    elif mode == "missing_document":
        write_jsonl(candidates_path, [])
    elif mode == "missing_blind_row":
        write_csv(blind, [])
    elif mode == "changed_blind_key":
        reviews[0]["aspect_id"] = "changed.aspect"
        write_csv(blind, reviews)
    else:
        candidates[0]["aspect_candidates"][0]["status"] = "not_mentioned"
        write_jsonl(candidates_path, candidates)

    with pytest.raises(AnnotationImportError, match=match):
        import_annotations(blind, canonical, candidates_path, output)

    assert not output.exists()


def test_zero_verified_yield_excludes_all_other_partitions(tmp_path):
    blind, canonical, candidates, output, reviews, _, _ = make_case(tmp_path, count=3)
    reviews[0].update(aspect_valid="rejected", author_emotion_label="anger")
    reviews[1].update(aspect_valid="needs_review", author_emotion_label="sadness")
    reviews[2].update(aspect_valid="accepted", needs_adjudication="True", author_emotion_label="fear")
    write_csv(blind, reviews)

    manifest = import_annotations(blind, canonical, candidates, output)

    assert (output / "human-verified.jsonl").read_bytes() == b""
    assert len(read_jsonl(output / "adjudication-queue.jsonl")) == 1
    assert len(read_jsonl(output / "rejected-aspects.jsonl")) == 1
    assert len(read_jsonl(output / "aspect-review-queue.jsonl")) == 1
    assert manifest["class_yield"] == {emotion: 0 for emotion in EMOTIONS}
    assert manifest["counts"] == {
        "raw_rows": 3, "canonical_rows": 3, "human_verified": 0,
        "adjudication_queue": 1, "rejected_aspects": 1, "aspect_review_queue": 1,
    }


def test_prelabel_and_retrieval_hints_never_fill_missing_human_label(tmp_path):
    blind, canonical, candidates, output, reviews, annotations, _ = make_case(tmp_path)
    annotations[0].update(preannotation_label="joy", retrieval_hint="joy", source_emotion="joy")
    reviews[0]["author_emotion_label"] = ""
    write_jsonl(canonical, annotations)
    write_csv(blind, reviews)

    with pytest.raises(AnnotationImportError, match="incomplete blind annotation"):
        import_annotations(blind, canonical, candidates, output)

    assert not output.exists()


def test_cli_reports_structured_incomplete_without_outputs(tmp_path, capsys):
    blind, canonical, candidates, output, reviews, _, _ = make_case(tmp_path)
    reviews[0].update(annotator_id="", verified_at="")
    write_csv(blind, reviews)

    exit_code = main([
        "--blind-csv", str(blind), "--annotation-rows", str(canonical),
        "--candidates", str(candidates), "--output-dir", str(output),
    ])

    captured = capsys.readouterr()
    payload = json.loads(captured.err)
    assert exit_code == 1 and captured.out == ""
    assert payload["status"] == "INCOMPLETE"
    assert payload["error"]["code"] == "annotation_import_incomplete"
    assert not output.exists()
