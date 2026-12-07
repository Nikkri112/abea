import json

import pytest

from tools.seven_class_acceptance import EMOTIONS, evaluate_acceptance, main


def make_rows(labels_by_document, candidate=None, p2=None):
    gold = []
    for document_id, labels in labels_by_document.items():
        gold.append({"document_id": document_id, "aspects": [
            {"aspect_id": f"aspect-{index}", "label": "Synthetic", "aspect_type": "theme",
             "status": "mentioned", "emotion": emotion, "aspect_span": [0, 1], "opinion_span": [0, 1]}
            for index, emotion in enumerate(labels)
        ]})

    def predictions(overrides):
        overrides = overrides or {}
        rows = []
        for document in gold:
            document_id = document["document_id"]
            labels = overrides.get(document_id, [aspect["emotion"] for aspect in document["aspects"]])
            rows.append({"document_id": document_id, "elapsed_ms": 1000, "aspects": [
                {"aspect_id": aspect["aspect_id"], "status": "mentioned", "emotion": emotion,
                 "confidence": 0.9, "low_confidence": False,
                 "mentions": [{"aspect_span": [0, 1], "opinion_span": [0, 1]}]}
                for aspect, emotion in zip(document["aspects"], labels)
            ]})
        return rows

    return gold, predictions(candidate), predictions(p2)


def balanced_rows(per_class=2):
    return {f"{emotion}-{index}": [emotion] for emotion in EMOTIONS for index in range(per_class)}


def write_jsonl(path, rows):
    path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")


def test_acceptance_cli_observed_pass_and_deterministic_bootstrap(tmp_path):
    gold, candidate, p2 = make_rows(balanced_rows())
    paths = [tmp_path / name for name in ("gold.jsonl", "candidate.jsonl", "p2.jsonl")]
    for path, rows in zip(paths, (gold, candidate, p2)):
        write_jsonl(path, rows)
    report_path = tmp_path / "acceptance.json"
    argv = ["--gold", str(paths[0]), "--candidate", str(paths[1]), "--p2", str(paths[2]),
            "--report", str(report_path), "--min-class-support", "2", "--bootstrap-iterations", "40"]

    assert main(argv) == 0
    first = report_path.read_bytes()
    report = json.loads(first)
    assert main(argv) == 0
    assert report_path.read_bytes() == first

    assert report["status"] == "PASS"
    assert report["failed_gates"] == []
    assert report["gates"]["schema_and_id_alignment"]["pass"] is True
    assert report["gates"]["canonical_classes"] == {
        "pass": True, "observed": list(EMOTIONS), "expected": list(EMOTIONS),
    }
    assert report["gates"]["macro_f1"]["observed"] == 1.0
    assert report["candidate"]["subsets"]["aspect"]["exact"]["f1"] == 1.0
    assert report["candidate"]["subsets"]["aspect"]["overlap"]["f1"] == 1.0
    emotion = report["candidate"]["subsets"]["emotion"]
    assert emotion["macro_f1"] == 1.0
    assert emotion["ece"] == pytest.approx(0.1)
    assert emotion["confusion"]["matrix"]["neutral"]["neutral"] == 2
    assert all(count == 0 for label, count in emotion["confusion"]["matrix"]["neutral"].items()
               if label != "neutral")
    assert all(item["support"] == item["predicted_support"] == 2 for item in emotion["per_class"].values())
    assert emotion["neutral_false_emotion"] == {
        "direction": "gold_neutral_to_predicted_non_neutral", "numerator": 0, "denominator": 2, "rate": 0.0,
    }
    bootstrap = report["bootstrap"]
    assert bootstrap["resampled"] == 40 and bootstrap["valid"] > 0
    assert bootstrap["candidate_macro_f1"] == {"point": 1.0, "ci_lower": 1.0, "ci_upper": 1.0}
    assert bootstrap["delta_candidate_minus_p2"] == {"point": 0.0, "ci_lower": 0.0, "ci_upper": 0.0}


def test_zero_original_class_support_is_structured_fail_not_fake_zero():
    labels = balanced_rows(1)
    del labels["disgust-0"]
    gold, candidate, p2 = make_rows(labels)

    report = evaluate_acceptance(gold, candidate, p2, min_class_support=1, bootstrap_iterations=12)

    assert report["status"] == "FAIL"
    assert report["gates"]["class_support"]["pass"] is False
    assert report["gates"]["class_support"]["observed"]["disgust"] == 0
    assert report["candidate"]["subsets"]["emotion"]["per_class"]["disgust"]["f1"] == "NOT_AVAILABLE"
    bootstrap = report["bootstrap"]
    assert bootstrap["resampled"] == 12
    assert bootstrap["valid"] == 0 and bootstrap["discarded"] == 12
    assert bootstrap["missing_class_resamples"]["disgust"] == 12
    assert bootstrap["candidate_macro_f1"]["ci_lower"] is None
    assert bootstrap["delta_candidate_minus_p2"]["ci_lower"] is None


def test_macro_and_latency_gates_use_observed_candidate_values():
    labels = balanced_rows(1)
    wrong = {document_id: ["neutral"] for document_id in labels}
    gold, candidate, p2 = make_rows(labels, candidate=wrong)
    for row in candidate:
        row["elapsed_ms"] = 70000

    report = evaluate_acceptance(gold, candidate, p2, min_class_support=1, bootstrap_iterations=10)

    assert report["status"] == "FAIL"
    assert report["gates"]["macro_f1"]["pass"] is False
    assert report["gates"]["macro_f1"]["observed"] < 0.70
    assert report["gates"]["latency_p95"]["pass"] is False
    assert report["gates"]["latency_p95"]["observed"] == 70000
    assert report["gates"]["latency_p95"]["threshold"] == 60000


def test_per_class_gate_can_fail_while_point_macro_passes():
    labels = balanced_rows(10)
    wrong = {f"disgust-{index}": ["joy"] for index in range(10)}
    gold, candidate, p2 = make_rows(labels, candidate=wrong)

    report = evaluate_acceptance(gold, candidate, p2, min_class_support=10, bootstrap_iterations=10)

    assert report["gates"]["macro_f1"]["pass"] is True
    assert report["gates"]["class_support"]["pass"] is True
    assert report["gates"]["per_class_f1"]["pass"] is False
    assert report["gates"]["per_class_f1"]["observed"]["disgust"] == 0.0
    assert report["status"] == "FAIL"


def test_point_pass_is_primary_and_optional_strict_ci_gate_is_independent():
    labels = balanced_rows(2)
    gold, candidate, p2 = make_rows(
        labels,
        candidate={"joy-0": ["sadness"], "sadness-0": ["fear"], "fear-0": ["joy"]},
        p2={"joy-1": ["sadness"], "sadness-1": ["fear"], "fear-1": ["joy"]},
    )

    point = evaluate_acceptance(gold, candidate, p2, min_class_support=2, bootstrap_iterations=400)
    strict = evaluate_acceptance(
        gold, candidate, p2, min_class_support=2, bootstrap_iterations=400, strict_ci=True,
    )

    assert point["status"] == "PASS"
    assert point["gates"]["per_class_f1"]["pass"] is True
    assert "macro_f1_ci_lower" not in point["gates"]
    assert point["bootstrap"]["candidate_macro_f1"]["ci_lower"] < 0.70
    assert strict["gates"]["macro_f1_ci_lower"] == {
        "pass": False, "observed": point["bootstrap"]["candidate_macro_f1"]["ci_lower"], "threshold": 0.70,
    }
    assert strict["status"] == "FAIL"
    assert point["bootstrap"] == strict["bootstrap"]
    delta = point["bootstrap"]["delta_candidate_minus_p2"]
    assert delta["point"] == pytest.approx(0.0)
    assert delta["ci_lower"] < 0.0 < delta["ci_upper"]
    assert 0 < point["bootstrap"]["valid"] <= point["bootstrap"]["resampled"] == 400


def test_neutral_false_emotion_rate_is_null_for_zero_denominator():
    gold, candidate, p2 = make_rows({"joy": ["joy"], "sadness": ["sadness"]})

    report = evaluate_acceptance(gold, candidate, p2, min_class_support=1, bootstrap_iterations=2)

    assert report["candidate"]["subsets"]["emotion"]["neutral_false_emotion"] == {
        "direction": "gold_neutral_to_predicted_non_neutral", "numerator": 0, "denominator": 0, "rate": None,
    }


def test_duplicate_document_id_returns_structured_failure():
    gold, candidate, p2 = make_rows(balanced_rows(1))
    candidate.append(candidate[0])

    report = evaluate_acceptance(gold, candidate, p2, min_class_support=1, bootstrap_iterations=2)

    assert report["status"] == "FAIL"
    assert report["failed_gates"] == ["schema_and_id_alignment"]
    assert report["gates"]["schema_and_id_alignment"]["pass"] is False
    assert report["error"]["code"] == "invalid_predictions"
    assert report["candidate"] is None and report["p2"] is None and report["bootstrap"] is None


def test_missing_document_id_returns_structured_failure_from_cli(tmp_path):
    gold, candidate, p2 = make_rows(balanced_rows(1))
    p2.pop()
    paths = [tmp_path / name for name in ("gold.jsonl", "candidate.jsonl", "p2.jsonl")]
    for path, rows in zip(paths, (gold, candidate, p2)):
        write_jsonl(path, rows)
    report_path = tmp_path / "failure.json"

    exit_code = main(["--gold", str(paths[0]), "--candidate", str(paths[1]), "--p2", str(paths[2]),
                      "--report", str(report_path), "--min-class-support", "1", "--bootstrap-iterations", "2"])

    assert exit_code == 1
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["status"] == "FAIL"
    assert report["error"]["code"] == "document_id_mismatch"
    alignment = report["gates"]["schema_and_id_alignment"]
    assert alignment["pass"] is False
    assert alignment["observed"]["p2_missing_documents"] == ["neutral-0"]


def test_aspect_id_mismatch_returns_structured_failure():
    gold, candidate, p2 = make_rows(balanced_rows(1))
    candidate[0]["aspects"][0]["aspect_id"] = "unannotated-aspect"

    report = evaluate_acceptance(gold, candidate, p2, min_class_support=1, bootstrap_iterations=2)

    assert report["status"] == "FAIL"
    assert report["error"]["code"] == "aspect_id_mismatch"
    assert report["gates"]["schema_and_id_alignment"]["observed"]["document_id"] == "joy-0"


def test_neutral_false_emotion_counts_gold_neutral_to_non_neutral_only():
    gold, candidate, p2 = make_rows(
        {"neutral": ["neutral"], "joy": ["joy"]},
        candidate={"neutral": ["joy"], "joy": ["neutral"]},
    )

    report = evaluate_acceptance(gold, candidate, p2, min_class_support=1, bootstrap_iterations=2)

    assert report["candidate"]["subsets"]["emotion"]["neutral_false_emotion"] == {
        "direction": "gold_neutral_to_predicted_non_neutral", "numerator": 1, "denominator": 1, "rate": 1.0,
    }


def test_missing_candidate_latency_fails_gate_without_fabricating_duration():
    gold, candidate, p2 = make_rows(balanced_rows(1))
    for row in candidate:
        del row["elapsed_ms"]

    report = evaluate_acceptance(gold, candidate, p2, min_class_support=1, bootstrap_iterations=2)

    assert report["gates"]["latency_p95"]["pass"] is False
    assert report["gates"]["latency_p95"]["observed"] == "NOT_AVAILABLE"
    assert report["candidate"]["latency_ms"]["support"] == 0

    gold, candidate, p2 = make_rows(balanced_rows(1))
    del candidate[0]["elapsed_ms"]
    partial = evaluate_acceptance(gold, candidate, p2, min_class_support=1, bootstrap_iterations=2)
    assert partial["gates"]["latency_p95"]["pass"] is False
    assert partial["gates"]["latency_p95"]["observed_support"] == len(gold) - 1


def test_not_mentioned_gold_aspect_cannot_supply_emotion_support():
    gold, candidate, p2 = make_rows(balanced_rows(1))
    gold[0]["aspects"][0]["status"] = "not_mentioned"

    report = evaluate_acceptance(gold, candidate, p2, min_class_support=1, bootstrap_iterations=2)

    assert report["status"] == "FAIL"
    assert report["failed_gates"] == ["schema_and_id_alignment"]
    assert report["error"]["code"] == "invalid_gold"
    assert report["candidate"] is None
