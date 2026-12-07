import csv
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

from tools.evaluate_go_quality_review import main as evaluate_main


ROOT = Path(__file__).resolve().parents[1]
REVIEW_QUOTAS = {"disgust": 12, "surprise": 4, "anger": 4, "neutral": 4}


def synthetic_rows():
    return [
        {
            "id": f"invented-{label}-{index}",
            "text": f"Выдуманный комментарий класса {label}, номер {index}.",
            "label": label,
            "provenance": {"source_id": f"source-{label}-{index}"},
        }
        for label, quota in REVIEW_QUOTAS.items()
        for index in range(quota)
    ]


def write_train(path, rows):
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )


def write_review(path, rows, *, label_no=(), translation_no=(), label_value=None):
    fields = [
        "source_id", "ru_text", "english_text", "source_label",
        "human_label_correct", "human_translation_ok", "human_notes",
    ]
    label_no, translation_no = set(label_no), set(translation_no)
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            source_id = row["provenance"]["source_id"]
            writer.writerow({
                "source_id": source_id,
                "ru_text": row["text"],
                "english_text": "Invented parallel text.",
                "source_label": row["label"],
                "human_label_correct": (
                    "no" if source_id in label_no else "yes"
                ) if label_value is None else label_value,
                "human_translation_ok": "no" if source_id in translation_no else "yes",
                "human_notes": "",
            })


def decision_hash(result):
    payload = {key: value for key, value in result.items() if key != "decision_sha256"}
    canonical = json.dumps(
        payload, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def test_actual_cli_passes_exact_boundaries_and_is_deterministic(tmp_path):
    rows = synthetic_rows()
    train_path = tmp_path / "train.jsonl"
    review_path = tmp_path / "quality-review-human.csv"
    output_path = tmp_path / "quality-decision.json"
    write_train(train_path, rows)
    label_no = [row["provenance"]["source_id"] for row in rows if row["label"] == "disgust"][:6]
    translation_no = [row["provenance"]["source_id"] for row in rows[:6]]
    write_review(review_path, rows, label_no=label_no, translation_no=translation_no)
    command = [
        sys.executable, str(ROOT / "tools/evaluate_go_quality_review.py"),
        "--train", str(train_path), "--quality-review", str(review_path),
        "--output", str(output_path),
    ]

    first = subprocess.run(command, capture_output=True, text=True, check=False)
    first_bytes = output_path.read_bytes() if output_path.exists() else None
    second = subprocess.run(command, capture_output=True, text=True, check=False)

    assert first.returncode == 0, first.stderr
    assert second.returncode == 0, second.stderr
    assert output_path.read_bytes() == first_bytes
    result = json.loads(first.stdout)
    assert result == json.loads(output_path.read_text(encoding="utf-8"))
    assert result["status"] == "PASS"
    assert result["training_allowed"] is True
    assert result["training_run"] is False
    assert result["quality_claim"] is False
    assert result["failed_gates"] == []
    assert result["reasons"] == []
    assert result["thresholds"] == {
        "overall_label_correct": 0.75,
        "overall_translation_ok": 0.75,
        "class_label_correct": {"disgust": 0.50, "surprise": 0.50, "anger": 0.50, "neutral": 0.50},
    }
    assert result["rates"]["overall"] == {"label_correct": 0.75, "translation_ok": 0.75}
    assert result["rates"]["by_class"]["disgust"]["label_correct"] == 0.50
    assert result["counts"]["reviewed_rows"] == 24
    assert result["counts"]["unique_source_rows"] == 24
    assert result["counts"]["by_class"]["disgust"]["label_correct"] == {"no": 6, "yes": 6}
    assert result["decision_sha256"] == decision_hash(result)


@pytest.mark.parametrize("label", REVIEW_QUOTAS)
def test_each_reviewed_class_passes_at_exact_half(tmp_path, capsys, label):
    rows = synthetic_rows()
    train_path, review_path = tmp_path / "train.jsonl", tmp_path / "quality-review-human.csv"
    output_path = tmp_path / "quality-decision.json"
    write_train(train_path, rows)
    target_ids = [row["provenance"]["source_id"] for row in rows if row["label"] == label]
    label_no = target_ids[:len(target_ids) // 2]
    for row in rows:
        if len(label_no) == 6:
            break
        source_id = row["provenance"]["source_id"]
        if row["label"] == "disgust" and source_id not in label_no:
            label_no.append(source_id)
    write_review(review_path, rows, label_no=label_no)

    assert evaluate_main([
        "--train", str(train_path), "--quality-review", str(review_path), "--output", str(output_path),
    ]) == 0
    result = json.loads(capsys.readouterr().out)

    assert result["status"] == "PASS"
    assert result["rates"]["overall"]["label_correct"] == 0.75
    assert result["rates"]["by_class"][label]["label_correct"] == 0.50
    assert result["failed_gates"] == []


@pytest.mark.parametrize("mutation,expected_gates", [
    ("overall_label", ["overall.label_correct"]),
    ("overall_translation", ["overall.translation_ok"]),
    ("disgust", ["overall.label_correct", "class.disgust.label_correct"]),
    ("other_class", ["class.anger.label_correct"]),
    ("all", [
        "overall.label_correct", "overall.translation_ok", "class.anger.label_correct",
        "class.disgust.label_correct", "class.neutral.label_correct", "class.surprise.label_correct",
    ]),
])
def test_fail_decision_names_every_failed_gate_and_reason(tmp_path, capsys, mutation, expected_gates):
    rows = synthetic_rows()
    train_path, review_path = tmp_path / "train.jsonl", tmp_path / "quality-review-human.csv"
    output_path = tmp_path / "quality-decision.json"
    write_train(train_path, rows)
    label_no, translation_no = [], []
    if mutation == "overall_label":
        label_no = [row["provenance"]["source_id"] for row in rows if row["label"] == "disgust"][:6]
        label_no += [row["provenance"]["source_id"] for row in rows if row["label"] == "surprise"][:1]
    elif mutation == "overall_translation":
        translation_no = [row["provenance"]["source_id"] for row in rows[:7]]
    elif mutation == "disgust":
        label_no = [row["provenance"]["source_id"] for row in rows if row["label"] == "disgust"][:7]
    elif mutation == "other_class":
        label_no = [row["provenance"]["source_id"] for row in rows if row["label"] == "anger"][:3]
    elif mutation == "all":
        label_no = translation_no = [row["provenance"]["source_id"] for row in rows]
    write_review(review_path, rows, label_no=label_no, translation_no=translation_no)

    assert evaluate_main([
        "--train", str(train_path), "--quality-review", str(review_path), "--output", str(output_path),
    ]) == 0
    result = json.loads(capsys.readouterr().out)

    assert result["status"] == "FAIL"
    assert result["training_allowed"] is False
    assert result["training_run"] is False
    assert result["failed_gates"] == expected_gates
    assert len(result["reasons"]) == len(expected_gates)
    assert all("< pre-registered threshold" in reason for reason in result["reasons"])
    assert result["decision_sha256"] == decision_hash(result)
    assert json.loads(output_path.read_text(encoding="utf-8")) == result


@pytest.mark.parametrize("mutation", ["missing", "short", "duplicate", "unknown", "text", "blank", "invalid"])
def test_cli_rejects_missing_incomplete_or_mismatched_review(tmp_path, capsys, mutation):
    rows = synthetic_rows()
    train_path, review_path = tmp_path / "train.jsonl", tmp_path / "quality-review-human.csv"
    output_path = tmp_path / "must-not-exist.json"
    write_train(train_path, rows)
    if mutation != "missing":
        write_review(review_path, rows)
    if mutation == "short":
        write_review(review_path, rows[:-1])
    elif mutation == "duplicate":
        write_review(review_path, rows + rows[:1])
    elif mutation == "unknown":
        rows[0]["provenance"]["source_id"] = "changed-after-review"
        write_train(train_path, rows)
    elif mutation == "text":
        rows[0]["text"] = "Changed after human review."
        write_train(train_path, rows)
    elif mutation in {"blank", "invalid"}:
        write_review(review_path, rows, label_value="" if mutation == "blank" else "maybe")

    assert evaluate_main([
        "--train", str(train_path), "--quality-review", str(review_path), "--output", str(output_path),
    ]) == 1
    error = json.loads(capsys.readouterr().err)

    assert error["status"] == "ERROR"
    assert error["error"]["code"] == "QUALITY_REVIEW_INCOMPLETE"
    assert not output_path.exists()
