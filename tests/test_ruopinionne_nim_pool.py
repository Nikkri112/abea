import csv
import hashlib
import json
from pathlib import Path

import annotate_nim
from tools.build_ruopinionne_nim_pool import build_package
from tools.build_seven_class_pilot import normalized


PACKAGE_FILES = (
    "candidates.jsonl", "worklist.jsonl", "annotation-rows.jsonl", "provenance.jsonl",
    "manifest.json", "annotation-blind.csv", "SHA256SUMS", "README.md",
)


def row(sent_id, text, opinions):
    return {"sent_id": sent_id, "text": text, "opinions": opinions}


def opinion(text, phrases, polarity, *, invalid=False):
    if isinstance(phrases, str):
        phrases = [phrases]
    spans = []
    cursor = 0
    for phrase in phrases:
        start = text.index(phrase, cursor)
        spans.append(f"{start}:{start + len(phrase)}")
        cursor = start + len(phrase)
    if invalid:
        spans[0] = "0:1"
    return {"Target": [phrases, spans], "Polarity": polarity}


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def test_exact_target_quotas_nim_csv_and_deterministic_rebuild(tmp_path):
    positive = "Гордон радует читателей."
    negative = "Тихий Берег огорчил гостей."
    sources = {
        "train": [row(10, positive, [opinion(positive, "Гордон", "POS")])],
        "validation_labeled": [row(20, negative, [opinion(negative, "Тихий Берег", "NEG")])],
    }
    output = tmp_path / "out"

    manifest = build_package(sources, tmp_path / "cache", output, quotas={"POS": 1, "NEG": 1})

    candidates = read_jsonl(output / "candidates.jsonl")
    annotations = read_jsonl(output / "annotation-rows.jsonl")
    provenance = read_jsonl(output / "provenance.jsonl")
    assert len(candidates) == len(annotations) == len(provenance) == 2
    assert manifest["counts"]["documents"] == 2
    assert manifest["counts"]["unique_document_ids"] == 2
    assert manifest["counts"]["unique_normalized_texts"] == 2
    assert manifest["counts"]["by_selection_polarity"] == {"NEG": 1, "POS": 1}
    assert all(len(row["aspect_candidates"]) == 1 for row in candidates)
    assert all(row["aspect_candidates"][0]["status"] == "mentioned" for row in candidates)
    assert all("author_emotion_label" not in row for row in candidates)
    assert all(row["author_emotion_label"] == "" for row in annotations)
    assert all("polarity" not in row and "sentiment_label" not in row for row in annotations)
    by_document = {row["document_id"]: row for row in provenance}
    for annotation in annotations:
        source = by_document[annotation["document_id"]]["source"]
        for phrase, span in zip(source["target_phrases"], source["target_spans"]):
            text = next(row["text"] for row in candidates if row["document_id"] == annotation["document_id"])
            assert text[slice(*span)] == phrase
            assert span in [mention["aspect_span"] for mention in annotation["mentions"]]
    fields, csv_rows = annotate_nim.read_input(output / "annotation-blind.csv")
    assert len(csv_rows) == 2
    assert "aspect_mentions" in fields and "sentence_evidence" in fields
    assert "--timeout 300 --retries 5 --qps 1" in (output / "README.md").read_text(encoding="utf-8")
    assert manifest["aspect_extraction"]["dedup_entities"] is True
    assert manifest["source_integrity"]["ruopinionne_unlabeled_test_used"] is False
    assert manifest["source_integrity"]["source_polarity_mapped_to_emotion"] is False
    for name in PACKAGE_FILES[:-1]:
        assert (output / name).is_file()
    checksums = (output / "SHA256SUMS").read_text(encoding="utf-8").splitlines()
    assert len(checksums) == len(PACKAGE_FILES) - 1
    for line in checksums:
        expected, name = line.split("  ")
        assert hashlib.sha256((output / name).read_bytes()).hexdigest() == expected

    first = {name: (output / name).read_bytes() for name in PACKAGE_FILES}
    build_package(sources, tmp_path / "cache", output, quotas={"POS": 1, "NEG": 1})
    assert {name: (output / name).read_bytes() for name in PACKAGE_FILES} == first


def test_all_reference_overlap_types_and_invalid_targets_are_rejected(tmp_path):
    exact = "Точный reference текст исключается без изменения."
    normalized_text = "Нормализация  проверяется   отдельно."
    near = "Спасатели условного района предупреждают жителей о приближении сильного снежного циклона."
    id_text = "Совершенно отдельный synthetic текст проверяет исключение по reference id."
    id_collision = "r9-" + hashlib.sha256(normalized(id_text).encode()).hexdigest()[:24]
    write_jsonl(tmp_path / "cache/seven-class-pilot/candidates.jsonl", [
        {"document_id": "exact-ref", "text": exact},
        {"document_id": "norm-ref", "text": normalized_text},
        {"document_id": "near-ref", "text": near},
        {"document_id": id_collision, "text": "Другой reference текст с generated id."},
    ])
    clean_pos = "Чистый positive synthetic документ остаётся после всех проверок."
    clean_pos2 = "Второй чистый positive synthetic документ нужен для полной квоты."
    clean_neg = "Чистый negative synthetic документ также остаётся после проверок."
    rejected = [exact, "нормализация проверяется отдельно.", near.replace("сильного ", ""), id_text]
    sources = {
        "train": [row(index, text, [opinion(text, text.split()[0], "POS")])
                  for index, text in enumerate([*rejected, clean_pos, clean_pos2], 1)],
        "validation_labeled": [
            row(20, clean_neg, [opinion(clean_neg, "Чистый", "NEG")]),
            row(21, "Невалидный target не должен пройти.", [opinion("Невалидный target не должен пройти.", "target", "NEG", invalid=True)]),
        ],
    }

    manifest = build_package(
        sources, tmp_path / "cache", tmp_path / "out", quotas={"POS": 2, "NEG": 1}, seed="test-0",
    )

    selected = read_jsonl(tmp_path / "out/candidates.jsonl")
    assert {row["text"] for row in selected} == {clean_pos, clean_pos2, clean_neg}
    rejections = manifest["selection"]["rejections"]
    assert rejections["reference_exact_documents"] == 1
    assert rejections["reference_normalized_documents"] == 1
    assert rejections["reference_id_documents"] == 1
    assert rejections["near_reference_documents"] == 1
    assert manifest["source_integrity"]["sources"]["validation_labeled"]["rejections"]["invalid_target"] == 1
    overlap = manifest["leakage"]["references"]
    assert overlap["id_overlap"] == overlap["exact_overlap"] == 0
    assert overlap["normalized_overlap"] == overlap["near_overlap"] == 0
    assert manifest["leakage"]["near_duplicate_selected_pairs"] == 0
    with (tmp_path / "out/annotation-blind.csv").open(encoding="utf-8-sig", newline="") as stream:
        assert len(list(csv.DictReader(stream))) == 3
