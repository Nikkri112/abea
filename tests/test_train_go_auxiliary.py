import csv
import json
from collections import Counter
from types import SimpleNamespace

import pytest

from tools.aspect_encoder import LABELS
from tools.evaluate_go_quality_review import main as evaluate_quality_main
from tools.train_go_auxiliary import (
    QualityGateError,
    invented_smoke_examples,
    main,
    run_smoke,
    split_rows,
    validate_quality_review,
    validate_rows,
)


def synthetic_rows(per_class=400):
    return [
        {
            "id": f"invented-{label}-{index}",
            "text": f"Новый выдуманный комментарий класса {label}, номер {index}.",
            "label": label,
            "provenance": {
                "kind": "noisy auxiliary",
                "absa_gold": False,
                "source_id": f"source-{label}-{index}",
            },
        }
        for label in LABELS
        for index in range(per_class)
    ]


def test_split_is_deterministic_stratified_and_disjoint():
    rows = synthetic_rows()

    fit_train, aux_dev = split_rows(rows)
    repeated_fit, repeated_dev = split_rows(list(reversed(rows)))

    assert len(fit_train) == 7 * 350
    assert len(aux_dev) == 7 * 50
    assert Counter(row["label"] for row in fit_train) == Counter({label: 350 for label in LABELS})
    assert Counter(row["label"] for row in aux_dev) == Counter({label: 50 for label in LABELS})
    assert {row["id"] for row in fit_train}.isdisjoint(row["id"] for row in aux_dev)
    assert fit_train == repeated_fit
    assert aux_dev == repeated_dev


@pytest.mark.parametrize("mutation,message", [
    ("label", "non-canonical"),
    ("id", "duplicate auxiliary id"),
    ("text", "duplicate normalized auxiliary text"),
    ("locked", "locked auxiliary row"),
    ("balance", "exactly 400"),
])
def test_validation_rejects_invalid_duplicate_locked_or_unbalanced_data(mutation, message):
    rows = synthetic_rows()
    if mutation == "label":
        rows[0]["label"] = "mixed"
    elif mutation == "id":
        rows[1]["id"] = rows[0]["id"]
    elif mutation == "text":
        rows[1]["text"] = "  " + rows[0]["text"].upper() + "  "
    elif mutation == "locked":
        rows[0]["locked"] = True
    else:
        rows.pop()

    with pytest.raises(ValueError, match=message):
        validate_rows(rows)


def write_review(path, source_rows, value="yes"):
    fields = [
        "source_id", "ru_text", "english_text", "source_label",
        "human_label_correct", "human_translation_ok", "human_notes",
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        for row in source_rows:
            writer.writerow({
                "source_id": row["provenance"]["source_id"],
                "ru_text": row["text"],
                "english_text": "Invented parallel text for the synthetic quality gate.",
                "source_label": row["label"],
                "human_label_correct": value,
                "human_translation_ok": value,
                "human_notes": "",
            })


def test_quality_gate_accepts_exact_24_complete_yes_no_reviews(tmp_path):
    rows = synthetic_rows(per_class=4)
    path = tmp_path / "quality-review-human.csv"
    write_review(path, rows[:24])

    result = validate_quality_review(path, rows)

    assert result["status"] == "COMPLETE"
    assert result["reviewed_rows"] == 24
    assert result["human_label_correct"] == {"no": 0, "yes": 24}
    assert result["human_translation_ok"] == {"no": 0, "yes": 24}


@pytest.mark.parametrize("mutation", ["missing", "blank", "invalid", "short", "unknown"])
def test_quality_gate_rejects_missing_incomplete_or_mismatched_review(tmp_path, mutation):
    rows = synthetic_rows(per_class=4)
    path = tmp_path / "quality-review-human.csv"
    if mutation != "missing":
        write_review(path, rows[:24], value={"blank": "", "invalid": "maybe"}.get(mutation, "yes"))
    if mutation == "short":
        write_review(path, rows[:23])
    elif mutation == "unknown":
        rows[0]["provenance"]["source_id"] = "changed-after-review"

    with pytest.raises(QualityGateError, match="quality review"):
        validate_quality_review(path, rows)


def write_train(path, rows):
    path.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows),
        encoding="utf-8",
    )


def test_cli_dry_run_validates_split_without_review_or_training(tmp_path, capsys):
    train_path = tmp_path / "train.jsonl"
    write_train(train_path, synthetic_rows())

    exit_code = main(["--train", str(train_path), "--dry-run"])

    assert exit_code == 0
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "DRY_RUN_PASS_NOT_TRAINING"
    assert result["training_run"] is False
    assert result["quality_claim"] is False
    assert result["news_dev_or_reserve_used"] is False
    assert result["split"]["fit_train_rows"] == 2450
    assert result["split"]["aux_dev_rows"] == 350
    assert result["split"]["fit_train_per_class"] == {label: 350 for label in LABELS}
    assert result["split"]["aux_dev_per_class"] == {label: 50 for label in LABELS}
    assert result["quality_gate"]["human_review_status"] == "PENDING"
    assert result["quality_gate"]["training_allowed"] is False


@pytest.mark.parametrize("allow_training,error_code", [
    (False, "TRAINING_ALLOW_FLAG_REQUIRED"),
    (True, "QUALITY_REVIEW_INCOMPLETE"),
])
def test_cli_blocks_full_training_before_torch_without_flag_or_review(
    tmp_path, capsys, allow_training, error_code,
):
    train_path = tmp_path / "train.jsonl"
    write_train(train_path, synthetic_rows())
    output = tmp_path / "must-not-exist"
    args = [
        "--train", str(train_path), "--model-dir", str(tmp_path / "unused-model"),
        "--output-dir", str(output),
    ]
    if allow_training:
        args.append("--allow-training")

    assert main(args) == 1

    error = json.loads(capsys.readouterr().err)
    assert error["status"] == "ERROR"
    assert error["error"]["code"] == error_code
    assert not output.exists()


def test_invented_smoke_reuses_last2_trainer_with_exactly_seven_examples(tmp_path, monkeypatch):
    import tools.train_aspect_encoder as base_trainer

    captured = {}

    def fake_train(fit_train, aux_dev, **kwargs):
        captured.update(fit_train=fit_train, aux_dev=aux_dev, **kwargs)
        kwargs["output_dir"].mkdir()
        return {"data": {}, "checkpoint": {"candidate_gate_eligible": True}}

    monkeypatch.setattr(base_trainer, "train", fake_train)
    args = SimpleNamespace(
        model_dir=tmp_path / "model", output_dir=tmp_path / "out", seed=124,
        epochs=1, gradient_accumulation=7, max_steps=1,
    )

    manifest = run_smoke(args)

    fit_train, aux_dev = invented_smoke_examples()
    assert len(fit_train) == 6 and len(aux_dev) == 1
    assert Counter(row["author_emotion_label"] for row in fit_train + aux_dev) == Counter({label: 1 for label in LABELS})
    assert len({row["document_id"] for row in fit_train + aux_dev}) == 7
    assert captured["fit_train"] == fit_train
    assert captured["aux_dev"] == aux_dev
    assert captured["smoke"] is True
    assert captured["epochs"] == 1 and captured["max_steps"] == 1
    assert captured["gradient_accumulation"] == 7
    assert captured["source_paths"] is None
    assert manifest["status"] == "INVENTED_SMOKE_PASS_NOT_QUALITY"
    assert manifest["quality_claim"] is False
    assert manifest["news_dev_or_reserve_used"] is False
    assert manifest["checkpoint"]["candidate_gate_eligible"] is False


def test_smoke_cli_rejects_default_multi_epoch_bounds_before_torch(tmp_path, capsys):
    exit_code = main([
        "--smoke", "--model-dir", str(tmp_path / "unused-model"),
        "--output-dir", str(tmp_path / "must-not-exist"),
    ])

    assert exit_code == 1
    assert json.loads(capsys.readouterr().err)["error"]["code"] == "TRAINER_ERROR"
    assert not (tmp_path / "must-not-exist").exists()


def stratified_review_rows(rows):
    quotas = {"disgust": 12, "surprise": 4, "anger": 4, "neutral": 4}
    return [
        row
        for label, quota in quotas.items()
        for row in [item for item in rows if item["label"] == label][:quota]
    ]


def generate_decision(train_path, review_path, capsys):
    decision_path = train_path.parent / "quality-decision.json"
    assert evaluate_quality_main([
        "--train", str(train_path), "--quality-review", str(review_path),
        "--output", str(decision_path),
    ]) == 0
    capsys.readouterr()
    return decision_path


@pytest.mark.parametrize("mode,error_code", [
    ("missing", "QUALITY_DECISION_REQUIRED"),
    ("fail", "QUALITY_DECISION_FAILED"),
    ("mismatch", "QUALITY_DECISION_MISMATCH"),
])
def test_cli_blocks_full_training_without_current_pass_decision(
    tmp_path, capsys, mode, error_code,
):
    rows = synthetic_rows()
    train_path = tmp_path / "train.jsonl"
    review_path = tmp_path / "quality-review-human.csv"
    output = tmp_path / "must-not-exist"
    write_train(train_path, rows)
    write_review(review_path, stratified_review_rows(rows), value="no" if mode == "fail" else "yes")
    if mode != "missing":
        generate_decision(train_path, review_path, capsys)
    if mode == "mismatch":
        write_review(review_path, stratified_review_rows(rows), value="no")

    assert main([
        "--train", str(train_path), "--quality-review", str(review_path),
        "--allow-training", "--model-dir", str(tmp_path / "unused-model"),
        "--output-dir", str(output),
    ]) == 1
    error = json.loads(capsys.readouterr().err)

    assert error["status"] == "ERROR"
    assert error["error"]["code"] == error_code
    assert not output.exists()


def test_cli_pass_decision_reaches_existing_trainer_without_real_fitting(tmp_path, capsys, monkeypatch):
    import tools.train_aspect_encoder as base_trainer

    rows = synthetic_rows()
    train_path = tmp_path / "train.jsonl"
    review_path = tmp_path / "quality-review-human.csv"
    output = tmp_path / "out"
    write_train(train_path, rows)
    write_review(review_path, stratified_review_rows(rows))
    decision_path = generate_decision(train_path, review_path, capsys)
    captured = {}

    def fake_train(fit_train, aux_dev, **kwargs):
        captured.update(fit_train=fit_train, aux_dev=aux_dev, **kwargs)
        kwargs["output_dir"].mkdir()
        return {"data": {}, "checkpoint": {"candidate_gate_eligible": True}}

    monkeypatch.setattr(base_trainer, "train", fake_train)

    assert main([
        "--train", str(train_path), "--quality-review", str(review_path),
        "--quality-decision", str(decision_path), "--allow-training",
        "--model-dir", str(tmp_path / "unused-model"), "--output-dir", str(output),
    ]) == 0
    result = json.loads(capsys.readouterr().out)

    assert len(captured["fit_train"]) == 2450
    assert len(captured["aux_dev"]) == 350
    assert captured["smoke"] is False
    assert result["quality_gate"]["human_review_status"] == "COMPLETE"
    assert result["quality_gate"]["training_allowed"] is True
    assert result["quality_gate"]["decision"]["status"] == "PASS"
    assert result["quality_gate"]["decision"]["training_run"] is False
