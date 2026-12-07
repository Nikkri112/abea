import csv
import json

import pytest

from tools.import_seven_class_annotations import AnnotationImportError, import_annotations, main


FIELDS = (
    "document_id", "text", "aspect_id", "label", "aspect_type", "aspect_mentions", "sentence_evidence",
    "preannotation_label", "preannotation_confidence", "preannotation_low_confidence",
    "author_emotion_label", "needs_adjudication", "annotator_id", "verified_at", "second_annotator_id",
    "agreed", "locked", "human_notes",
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


def canonical_row(number=1, *, text="Синтетический город радует.", aspect_quote="город"):
    document_id = f"doc-{number}"
    aspect_id = f"theme.city.{number}"
    start = text.index(aspect_quote)
    return {
        "document_id": document_id, "aspect_id": aspect_id, "label": "Город", "aspect_type": "theme",
        "mentions": [{
            "aspect_span": [start, start + len(aspect_quote)], "aspect_quote": aspect_quote,
            "sentence_span": [0, len(text)], "sentence_quote": text,
        }],
        "author_emotion_label": "", "needs_adjudication": False, "annotator_id": "", "verified_at": "",
        "second_annotator_id": "", "agreed": "", "locked": False, "human_notes": "",
        "text": text, "preannotation_label": "joy", "preannotation_confidence": 0.7,
        "preannotation_low_confidence": False,
    }


def review_row(row):
    return {
        "document_id": row["document_id"], "text": row["text"], "aspect_id": row["aspect_id"],
        "label": row["label"], "aspect_type": row["aspect_type"],
        "aspect_mentions": "\n".join(item["aspect_quote"] for item in row["mentions"]),
        "sentence_evidence": "\n".join(item["sentence_quote"] for item in row["mentions"]),
        "preannotation_label": row["preannotation_label"],
        "preannotation_confidence": str(row["preannotation_confidence"]),
        "preannotation_low_confidence": str(row["preannotation_low_confidence"]),
        "author_emotion_label": "joy", "needs_adjudication": "False",
        "annotator_id": "synthetic-annotator", "verified_at": "2026-01-02T03:04:05Z",
        "second_annotator_id": "", "agreed": "", "locked": "False", "human_notes": "",
    }


def make_case(tmp_path, count=1, canonical=None):
    canonical = canonical or [canonical_row(number) for number in range(1, count + 1)]
    reviews = [review_row(row) for row in canonical]
    human_path = tmp_path / "annotation-review-human.csv"
    canonical_path = tmp_path / "annotation-rows-preannotated.jsonl"
    write_jsonl(canonical_path, canonical)
    write_csv(human_path, reviews)
    return human_path, canonical_path, tmp_path / "out", reviews, canonical


def test_valid_import_is_deterministic_and_separates_adjudication(tmp_path):
    human, canonical, output, reviews, source = make_case(tmp_path, count=2)
    reviews[1].update({
        "author_emotion_label": "", "needs_adjudication": "True", "annotator_id": "", "verified_at": "",
    })
    write_csv(human, reviews)

    manifest = import_annotations(human, canonical, output)

    verified = read_jsonl(output / "human-verified.jsonl")
    adjudication = read_jsonl(output / "adjudication-queue.jsonl")
    assert len(verified) == len(adjudication) == 1
    assert verified[0]["author_emotion_label"] == "joy"
    assert verified[0]["annotator_id"] == "synthetic-annotator"
    assert verified[0]["verified_at"] == "2026-01-02T03:04:05Z"
    assert verified[0]["needs_adjudication"] is False and verified[0]["locked"] is False
    assert adjudication[0]["author_emotion_label"] == ""
    assert adjudication[0]["needs_adjudication"] is True and adjudication[0]["locked"] is False
    assert verified[0]["text"] == source[0]["text"] and verified[0]["mentions"] == source[0]["mentions"]
    assert manifest["counts"] == {"canonical_rows": 2, "human_verified": 1, "needs_adjudication": 1}
    assert manifest["class_yield"] == {
        "anger": 0, "disgust": 0, "fear": 0, "joy": 1, "neutral": 0, "sadness": 0, "surprise": 0,
    }
    assert manifest["prelabel_agreement"] == {
        "compared_rows": 1, "matches": 1, "ratio": 1.0,
        "scope": "descriptive_pilot_only_not_p2_benchmark",
    }
    assert manifest["p2_benchmark"] is False
    names = ("human-verified.jsonl", "adjudication-queue.jsonl", "manifest.json")
    first = {name: (output / name).read_bytes() for name in names}
    import_annotations(human, canonical, output)
    assert {name: (output / name).read_bytes() for name in names} == first
    assert not (output / "dev.jsonl").exists() and not (output / "locked.jsonl").exists()


@pytest.mark.parametrize("missing_field", ("author_emotion_label", "annotator_id", "verified_at"))
def test_incomplete_row_fails_without_outputs(tmp_path, missing_field):
    human, canonical, output, reviews, _ = make_case(tmp_path, count=2)
    reviews[1][missing_field] = ""
    write_csv(human, reviews)

    with pytest.raises(AnnotationImportError, match="incomplete human annotation") as caught:
        import_annotations(human, canonical, output)

    assert caught.value.code == "annotation_import_incomplete"
    assert not output.exists()


@pytest.mark.parametrize("label", ("mixed", "positive", "negative", "unknown"))
def test_noncanonical_emotion_is_rejected_without_outputs(tmp_path, label):
    human, canonical, output, reviews, _ = make_case(tmp_path)
    reviews[0]["author_emotion_label"] = label
    write_csv(human, reviews)

    with pytest.raises(AnnotationImportError, match="non-canonical emotion label"):
        import_annotations(human, canonical, output)

    assert not output.exists()


def test_locked_pilot_row_is_rejected_without_outputs(tmp_path):
    human, canonical, output, reviews, _ = make_case(tmp_path)
    reviews[0]["locked"] = "True"
    write_csv(human, reviews)

    with pytest.raises(AnnotationImportError, match="locked pilot rows are forbidden"):
        import_annotations(human, canonical, output)

    assert not output.exists()


@pytest.mark.parametrize("mode", ("changed", "missing", "duplicate"))
def test_changed_missing_and_duplicate_human_keys_fail_without_outputs(tmp_path, mode):
    human, canonical, output, reviews, _ = make_case(tmp_path, count=2)
    if mode == "changed":
        reviews[0]["aspect_id"] = "changed.aspect"
    elif mode == "missing":
        reviews.pop()
    else:
        reviews.append(reviews[0].copy())
    write_csv(human, reviews)

    match = "duplicate human aspect key" if mode == "duplicate" else "aspect keys differ"
    with pytest.raises(AnnotationImportError, match=match):
        import_annotations(human, canonical, output)

    assert not output.exists()


def test_duplicate_canonical_key_fails_without_outputs(tmp_path):
    human, canonical, output, _, source = make_case(tmp_path)
    write_jsonl(canonical, [source[0], source[0]])

    with pytest.raises(AnnotationImportError, match="duplicate canonical aspect key"):
        import_annotations(human, canonical, output)

    assert not output.exists()


def test_spreadsheet_escaped_csv_never_replaces_canonical_text_or_mentions(tmp_path):
    source = canonical_row(text="  =@Город радует.", aspect_quote="@Город")
    human, canonical, output, reviews, _ = make_case(tmp_path, canonical=[source])
    reviews[0].update({
        "text": "'  =@Город радует.", "aspect_mentions": "'@Город",
        "sentence_evidence": "'  =@Город радует.",
    })
    write_csv(human, reviews)

    import_annotations(human, canonical, output)

    imported = read_jsonl(output / "human-verified.jsonl")[0]
    assert imported["text"] == "  =@Город радует."
    assert imported["mentions"] == source["mentions"]
    assert imported["mentions"][0]["aspect_quote"] == "@Город"
    assert imported["mentions"][0]["sentence_quote"] == "  =@Город радует."


def test_cli_reports_structured_incomplete_without_outputs(tmp_path, capsys):
    human, canonical, output, reviews, _ = make_case(tmp_path)
    reviews[0].update({
        "author_emotion_label": "", "annotator_id": "", "verified_at": "", "needs_adjudication": "False",
    })
    write_csv(human, reviews)

    exit_code = main([
        "--human-csv", str(human), "--annotation-rows", str(canonical), "--output-dir", str(output),
    ])

    captured = capsys.readouterr()
    payload = json.loads(captured.err)
    assert exit_code == 1 and captured.out == ""
    assert payload["status"] == "INCOMPLETE"
    assert payload["error"]["code"] == "annotation_import_incomplete"
    assert not output.exists()
