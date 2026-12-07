import csv
import hashlib
import json
from collections import Counter
from pathlib import Path

from tools.prepare_go_auxiliary import (
    HUMAN_REVIEW_FIELDS,
    LABELS,
    QUOTAS,
    REVIEW_FIELDS,
    REVIEW_QUOTAS,
    build_package,
)


CLEAN = "Архивисты условного музея неожиданно обнаружили рукопись за старой книжной полкой."
NEAR_CLEAN = CLEAN.replace("рукопись", "рукописи")
REFERENCE_NEAR = "Спасатели условного района предупреждают жителей о приближении сильного снежного циклона."
REFERENCE_VARIANT = REFERENCE_NEAR.replace("сильного ", "")
EXACT_TEXT = "Точный synthetic reference текст должен быть исключён до ранжирования кандидатов."
ID_TEXT = "Совершенно отдельный synthetic текст проверяет исключение по доступному reference id."


def write_jsonl(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def synthetic_text(index):
    letters = "абвгдежзийклмнопрстуфхцчшщъыьэюя"
    tokens = []
    for token in range(10):
        value = hashlib.sha256(f"invented:{index}:{token}".encode()).digest()
        tokens.append("".join(letters[byte % len(letters)] for byte in value[:7]))
    return " ".join(tokens)


def source_row(index, label, text=None):
    return {
        "id": f"source-{index}",
        "ru_text": text or synthetic_text(index),
        "text": f"Invented parallel English sentence number {index} for human translation review.",
        "labels_ekman": [LABELS.index(label)],
    }


def normalized(text):
    import unicodedata
    return " ".join(unicodedata.normalize("NFKC", text).split()).casefold()


def test_all_seven_quotas_parallel_review_and_deterministic_rebuild(tmp_path):
    quotas = {label: 2 for label in LABELS}
    review_quotas = {"disgust": 2, "surprise": 1, "anger": 1, "neutral": 1}
    rows = [source_row(label_index * 3 + offset, label)
            for label_index, label in enumerate(LABELS) for offset in range(3)]
    cache = tmp_path / "cache"
    output = tmp_path / "runtime/encoder/go-auxiliary"
    source = tmp_path / "train.parquet"
    source.write_bytes(b"synthetic rows are injected through the public builder seam")

    manifest = build_package(rows, cache, output, quotas=quotas, review_quotas=review_quotas, source_path=source)

    train = read_jsonl(output / "train.jsonl")
    assert QUOTAS == {label: 400 for label in LABELS}
    assert REVIEW_QUOTAS == {"disgust": 12, "surprise": 4, "anger": 4, "neutral": 4}
    assert Counter(row["label"] for row in train) == Counter(quotas)
    assert len({row["id"] for row in train}) == len({normalized(row["text"]) for row in train}) == 14
    assert all(set(row) == {"id", "text", "label", "provenance"} for row in train)
    assert all(row["provenance"]["kind"] == "noisy auxiliary" for row in train)
    assert all(row["provenance"]["absa_gold"] is False for row in train)
    assert all("english_text" not in row and "text" != row["provenance"]["source_id"] for row in train)

    with (output / "quality-review.csv").open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        assert tuple(reader.fieldnames) == REVIEW_FIELDS
        review = list(reader)
    assert Counter(row["source_label"] for row in review) == Counter(review_quotas)
    assert len(review) == 5
    assert all(all(row[field] == "" for field in HUMAN_REVIEW_FIELDS) for row in review)
    assert all(row["source_id"] and row["ru_text"] and row["english_text"] for row in review)
    train_by_source = {row["provenance"]["source_id"]: row for row in train}
    assert all(train_by_source[row["source_id"]]["text"] == row["ru_text"] for row in review)
    assert all(train_by_source[row["source_id"]]["label"] == row["source_label"] for row in review)

    assert manifest["counts"]["class_counts"] == quotas
    assert manifest["counts"]["review_class_counts"] == review_quotas
    assert manifest["counts"]["documents"] == 14
    assert manifest["counts"]["quality_review_rows"] == 5
    assert manifest["quality_gate"]["human_review_required_before_training"] is True
    assert manifest["quality_gate"]["training_run"] is False
    assert manifest["leakage"]["exact_overlap_references"] == 0
    assert manifest["leakage"]["normalized_overlap_references"] == 0
    assert manifest["leakage"]["id_overlap_references"] == 0
    assert manifest["leakage"]["near_duplicate_overlap_references"] == 0
    assert manifest["leakage"]["near_duplicate_selected_pairs"] == 0

    names = ("train.jsonl", "manifest.json", "quality-review.csv")
    first = {name: (output / name).read_bytes() for name in names}
    for name, metadata in manifest["artifacts"].items():
        assert hashlib.sha256(first[name]).hexdigest() == metadata["sha256"]
    build_package(rows, cache, output, quotas=quotas, review_quotas=review_quotas, source_path=source)
    assert {name: (output / name).read_bytes() for name in names} == first


def test_single_label_reference_and_selected_dedup_allow_clean_fallback(tmp_path):
    cache = tmp_path / "cache"
    id_collision = "go-aux-" + hashlib.sha256(normalized(ID_TEXT).encode("utf-8")).hexdigest()[:24]
    write_jsonl(cache / "seven-class-pilot/candidates.jsonl", [
        {"document_id": "near-reference", "text": REFERENCE_NEAR},
        {"document_id": "exact-reference", "text": EXACT_TEXT},
        {"document_id": id_collision, "text": "Reference text with protected generated identifier."},
    ])
    rows = [
        source_row(0, "joy", CLEAN),
        source_row(1, "joy", "  " + CLEAN.upper() + "  "),
        source_row(2, "joy", NEAR_CLEAN),
        source_row(3, "joy", REFERENCE_VARIANT),
        source_row(4, "joy", EXACT_TEXT),
        source_row(5, "joy", ID_TEXT),
        {**source_row(6, "joy"), "labels_ekman": [3, 4]},
        source_row(13, "joy"),
    ]

    manifest = build_package(rows, cache, tmp_path / "out", quotas={"joy": 2}, review_quotas={})

    assert manifest["selection"]["strata"]["joy"]["near_selected_rejected"] == 1
    assert manifest["selection"]["strata"]["joy"]["near_reference_rejected"] == 1
    rejections = manifest["selection"]["source_rejections"]
    assert rejections["not_exactly_one_valid_ekman_label"] == 1
    assert rejections["duplicate_normalized_source"] == 1
    assert rejections["reference_text"] == 1
    assert rejections["reference_id"] == 1
    assert manifest["counts"]["documents"] == 2
    assert manifest["leakage"]["near_duplicate_selected_pairs"] == 0
    assert manifest["leakage"]["max_selected_pair_jaccard"] < 0.85
