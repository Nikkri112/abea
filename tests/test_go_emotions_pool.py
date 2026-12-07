import csv
import json
from pathlib import Path

import pytest

from tools.build_annotation_pool import CSV_FIELDS, ASPECT_REVIEW_FIELDS, export_blind
from tools.build_go_emotions_pool import QuotaShortfall, build_package


CLEAN = "Архивисты условного музея неожиданно обнаружили рукопись Гордон за старой книжной полкой."
NEAR_CLEAN = CLEAN.replace("рукопись", "рукописи")
REFERENCE_NEAR = "Спасатели условного района предупреждают жителей о приближении сильного снежного циклона."
REFERENCE_VARIANT = REFERENCE_NEAR.replace("сильного ", "")


def write_jsonl(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def make_workspace(root: Path):
    workspace = root / "workspace"
    (workspace / "config").mkdir(parents=True)
    (workspace / "config/aspects.json").write_text(json.dumps({"records": [{
        "aspect_id": "theme.economy", "label": "Экономика", "type": "theme", "mentions": ["экономика"],
    }]}, ensure_ascii=False), encoding="utf-8")
    (workspace / "config/entity_aspects.json").write_text(json.dumps({"records": [{
        "aspect_id": "cabsar-synthetic", "label": "Гордон", "type": "entity", "mentions": ["Гордон"],
    }, {
        "aspect_id": "ruopinionne-synthetic", "label": "Гордон", "type": "entity", "mentions": ["Гордон"],
    }]}, ensure_ascii=False), encoding="utf-8")
    return workspace


def test_single_label_gate_and_near_dedup_report_exact_shortfall_without_output(tmp_path):
    cache = tmp_path / "cache"
    write_jsonl(cache / "old/reference.jsonl", [{"document_id": "old", "text": REFERENCE_NEAR}])
    rows = [
        {"id": "clean", "ru_text": CLEAN, "text": "ENGLISH_SOURCE_SENTINEL", "labels": [8], "labels_ekman": [3]},
        {"id": "near-clean", "ru_text": NEAR_CLEAN, "text": "other", "labels": [8], "labels_ekman": [3]},
        {"id": "near-reference", "ru_text": REFERENCE_VARIANT, "text": "other", "labels": [8], "labels_ekman": [3]},
        {"id": "multi", "ru_text": "Совершенно отдельный synthetic текст с двумя исходными метками не должен пройти.",
         "text": "other", "labels": [8, 12], "labels_ekman": [3, 4]},
    ]

    with pytest.raises(QuotaShortfall) as caught:
        build_package(rows, cache, tmp_path / "out", make_workspace(tmp_path), quotas={"joy": 3, "disgust": 1})

    assert caught.value.shortfalls == {"joy": 2, "disgust": 1}
    assert caught.value.stats["joy"]["near_reference_rejected"] == 1
    assert caught.value.stats["joy"]["near_selected_rejected"] == 1
    assert not (tmp_path / "out").exists()


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def assert_no_source_hints(value):
    if isinstance(value, dict):
        assert not ({"labels", "labels_ekman", "source", "source_record_id", "selection", "retrieval"} & set(value))
        for child in value.values():
            assert_no_source_hints(child)
    elif isinstance(value, list):
        for child in value:
            assert_no_source_hints(child)


def test_package_hides_source_fields_dedups_entities_and_rebuilds_identically(tmp_path):
    cache = tmp_path / "cache"
    cache.mkdir()
    workspace = make_workspace(tmp_path)
    source = tmp_path / "train.parquet"
    source.write_bytes(b"synthetic rows are injected through the public builder seam")
    rows = [
        {"id": "clean", "ru_text": CLEAN, "text": "ENGLISH_SOURCE_SENTINEL", "labels": [8], "labels_ekman": [3]},
        {"id": "second", "ru_text": REFERENCE_VARIANT + " Гордон", "text": "OTHER_ENGLISH_SENTINEL", "labels": [8], "labels_ekman": [3]},
        {"id": "duplicate", "ru_text": "  " + CLEAN.upper() + "  ", "text": "duplicate", "labels": [8], "labels_ekman": [3]},
        {"id": "short", "ru_text": "Коротко.", "text": "short", "labels": [8], "labels_ekman": [3]},
        {"id": "english", "ru_text": "This is an English-only source row which must not pass the language gate.",
         "text": "english", "labels": [8], "labels_ekman": [3]},
    ]
    output = cache / "seven-class-train-expansion-v3"

    manifest = build_package(rows, cache, output, workspace, quotas={"joy": 2}, source_path=source)
    blind = export_blind(output, aspect_review_fields=True)

    candidates = read_jsonl(output / "candidates.jsonl")
    worklist = read_jsonl(output / "worklist.jsonl")
    annotations = read_jsonl(output / "annotation-rows.jsonl")
    provenance = read_jsonl(output / "provenance.jsonl")
    assert manifest["counts"]["documents"] == manifest["counts"]["unique_document_ids"] == 2
    assert manifest["counts"]["by_selection_cue"] == {"joy": 2}
    assert manifest["source_integrity"]["rejections"]["duplicate_normalized_pool"] == 1
    assert manifest["source_integrity"]["rejections"]["length"] == 1
    assert manifest["source_integrity"]["rejections"]["cyrillic"] == 1
    assert manifest["aspect_extraction"]["dedup_entities"] is True
    assert manifest["aspect_extraction"]["dedup_removed_entity_candidates"] == 2
    assert len(candidates) == len(worklist) == len(provenance) == len(annotations) == 2
    assert all([aspect["aspect_id"] for aspect in row["aspect_candidates"] if aspect["aspect_type"] == "entity"]
               == ["cabsar-synthetic"] for row in candidates)
    assert all(row["aspect_valid"] == row["aspect_review_note"] == row["author_emotion_label"] == ""
               and row["locked"] is False and row["needs_adjudication"] is False for row in annotations)
    assert all(row["human_labels"] == [] and row["human_notes"] == "" for row in worklist)
    assert_no_source_hints(candidates)
    assert_no_source_hints(worklist)
    assert all(row["source"]["source_record_id"] in {"clean", "second"} for row in provenance)
    assert all(row["selection"]["selection_only_not_gold"] is True for row in provenance)
    serialized = (output / "candidates.jsonl").read_text(encoding="utf-8") + \
        (output / "worklist.jsonl").read_text(encoding="utf-8") + \
        (output / "provenance.jsonl").read_text(encoding="utf-8")
    assert "ENGLISH_SOURCE_SENTINEL" not in serialized and "OTHER_ENGLISH_SENTINEL" not in serialized
    with (output / "annotation-blind.csv").open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        assert tuple(reader.fieldnames) == CSV_FIELDS + ASPECT_REVIEW_FIELDS
        csv_rows = list(reader)
    assert len(csv_rows) == blind["counts"]["annotation_rows"] == 2
    assert all(row["aspect_valid"] == row["aspect_review_note"] == row["author_emotion_label"] == ""
               for row in csv_rows)
    assert all("clean" != row["document_id"] and "second" != row["document_id"] for row in csv_rows)
    assert "ENGLISH_SOURCE_SENTINEL" not in (output / "annotation-blind.csv").read_text(encoding="utf-8-sig")

    names = ["candidates.jsonl", "worklist.jsonl", "annotation-rows.jsonl", "provenance.jsonl",
             "manifest.json", "annotation-blind.csv", "SHA256SUMS"]
    first = {name: (output / name).read_bytes() for name in names}
    build_package(rows, cache, output, workspace, quotas={"joy": 2}, source_path=source)
    export_blind(output, aspect_review_fields=True)
    assert {name: (output / name).read_bytes() for name in names} == first
