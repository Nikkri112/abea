import csv
import json
from pathlib import Path

from tools.build_annotation_pool import CSV_FIELDS, compare_packages, export_blind


def write_jsonl(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"".join(
        (json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
        for row in rows
    ))


def make_package(root: Path, text="  =@Город радует.", document_id="=doc"):
    mention = {
        "aspect_span": [3, 9], "aspect_quote": "@Город",
        "sentence_span": [0, len(text)], "sentence_quote": text,
    }
    empty = {
        "author_emotion_label": "", "annotator_id": "", "verified_at": "",
        "second_annotator_id": "", "agreed": "", "human_notes": "",
    }
    annotation = {
        "document_id": document_id, "aspect_id": "@aspect", "label": "+Город",
        "aspect_type": "theme", "mentions": [mention], "needs_adjudication": False,
        "locked": False, **empty,
    }
    candidate = {
        "document_id": document_id, "text": text,
        "aspect_candidates": [{
            "aspect_id": "@aspect", "label": "+Город", "aspect_type": "theme",
            "status": "mentioned", "mentions": [mention],
        }, {
            "aspect_id": "theme.other", "label": "Другое", "aspect_type": "theme",
            "status": "not_mentioned", "mentions": [],
        }],
    }
    write_jsonl(root / "candidates.jsonl", [candidate])
    write_jsonl(root / "worklist.jsonl", [{**candidate, "human_labels": [], "human_notes": ""}])
    write_jsonl(root / "annotation-rows.jsonl", [annotation])
    (root / "SHA256SUMS").write_text("", encoding="utf-8")
    return annotation


def test_blind_csv_is_bom_formula_safe_and_leaves_canonical_jsonl_exact(tmp_path):
    package = tmp_path / "package"
    annotation = make_package(package)
    jsonl = package / "annotation-rows.jsonl"
    canonical = (
        json.dumps(annotation, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
    ).encode("utf-8")
    assert jsonl.read_bytes() == canonical

    summary = export_blind(package)

    assert summary["counts"] == {"documents": 1, "annotation_rows": 1}
    assert jsonl.read_bytes() == canonical
    csv_path = package / "annotation-blind.csv"
    assert csv_path.read_bytes().startswith(b"\xef\xbb\xbf")
    with csv_path.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        assert tuple(reader.fieldnames) == CSV_FIELDS
        rows = list(reader)
    assert len(rows) == 1
    row = rows[0]
    assert row["document_id"] == "=doc" and row["aspect_id"] == "@aspect"
    assert row["text"] == "'  =@Город радует."
    assert row["label"] == "'+Город" and row["aspect_mentions"] == "'@Город"
    assert row["sentence_evidence"] == "'  =@Город радует."
    assert row["needs_adjudication"] == row["locked"] == "False"
    assert all(row[field] == "" for field in (
        "author_emotion_label", "annotator_id", "verified_at",
        "second_annotator_id", "agreed", "human_notes",
    ))
    assert not ({"source", "cedr", "retrieval", "preannotation_label"} & set(row))
    assert csv_path.name in (package / "SHA256SUMS").read_text(encoding="utf-8")


def test_combined_comparison_is_disjoint_and_deterministic(tmp_path):
    packages = {}
    for name, text in (
        ("primary", "  =@Город радует."),
        ("dev", "  =@Город печалит."),
        ("reserve", "  =@Город удивляет."),
    ):
        package = tmp_path / name
        make_package(package, text=text, document_id=name)
        export_blind(package)
        packages[name] = package
    output = tmp_path / "comparison/comparison.json"

    report = compare_packages(packages, output)

    assert report["status"] == "PASS"
    assert set(report["pairs"]) == {"primary_vs_dev", "primary_vs_reserve", "dev_vs_reserve"}
    for pair in report["pairs"].values():
        assert pair["id_overlap"] == pair["exact_overlap"] == 0
        assert pair["normalized_overlap"] == pair["near_overlap"] == 0
        assert pair["pairs_checked"] == 1
    assert report["packages"]["primary"]["counts"]["documents"] == 1
    assert "annotation-blind.csv" in report["packages"]["dev"]["artifact_sha256"]
    first = output.read_bytes()
    assert compare_packages(packages, output) == report
    assert output.read_bytes() == first


def test_opt_in_review_fields_export_blank_and_compare_with_default(tmp_path):
    review_package = tmp_path / "review"
    annotation = make_package(review_package)
    annotation.update(aspect_valid="", aspect_review_note="")
    write_jsonl(review_package / "annotation-rows.jsonl", [annotation])

    export_blind(review_package, aspect_review_fields=True)

    with (review_package / "annotation-blind.csv").open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        assert tuple(reader.fieldnames) == CSV_FIELDS + ("aspect_valid", "aspect_review_note")
        rows = list(reader)
    assert rows[0]["aspect_valid"] == rows[0]["aspect_review_note"] == ""

    default_package = tmp_path / "default"
    make_package(default_package, text="Другой текст без совпадений.", document_id="default")
    export_blind(default_package)
    report = compare_packages(
        {"v1": default_package, "v2": review_package}, tmp_path / "mixed-comparison.json",
    )
    assert report["status"] == "PASS"
    assert report["pairs"]["v1_vs_v2"]["normalized_overlap"] == 0
