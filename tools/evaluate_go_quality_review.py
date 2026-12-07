"""Deterministic stop/go decision for the 24-row Go auxiliary quality review."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.train_go_auxiliary import (
    REVIEW_FIELDS, QualityGateError, load_rows, validate_quality_review,
)

OVERALL_THRESHOLDS = {"label_correct": 0.75, "translation_ok": 0.75}
CLASS_LABEL_THRESHOLD = 0.50
LLM_REVIEW_FIELDS = ("llm_label_correct", "llm_translation_ok")


def _canonical_hash(value) -> str:
    payload = json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _counts(rows, field) -> dict:
    answers = Counter(row[field].strip().casefold() for row in rows)
    return {answer: answers[answer] for answer in ("no", "yes")}


def evaluate_quality_review(train_path, review_path, evaluation_mode="human") -> dict:
    """Return a decision bound to both input hashes; no training or statistical claim."""
    if evaluation_mode not in {"human", "llm_judged"}:
        raise ValueError("evaluation_mode must be human or llm_judged")
    train_path, review_path = Path(train_path), Path(review_path)
    train_rows = load_rows(train_path)
    review_fields = REVIEW_FIELDS if evaluation_mode == "human" else LLM_REVIEW_FIELDS
    review = validate_quality_review(review_path, train_rows, review_fields=review_fields)
    with review_path.open(encoding="utf-8-sig", newline="") as stream:
        review_rows = list(csv.DictReader(stream))
    if evaluation_mode == "llm_judged":
        for row in review_rows:
            if row.get("evaluation_mode") != "llm_judged":
                raise QualityGateError("LLM review requires evaluation_mode=llm_judged on every row")
            if row.get("needs_review") not in {"yes", "no"}:
                raise QualityGateError("LLM review requires explicit yes/no needs_review on every row")

    labels = sorted({row["source_label"] for row in review_rows})
    by_class_rows = {
        label: [row for row in review_rows if row["source_label"] == label] for label in labels
    }
    counts = {
        "reviewed_rows": len(review_rows),
        "unique_source_rows": len({row["source_id"] for row in review_rows}),
        "overall": {
            field.split("_", 1)[1]: _counts(review_rows, field) for field in review_fields
        },
        "by_class": {
            label: {
                "rows": len(rows),
                **{field.split("_", 1)[1]: _counts(rows, field) for field in review_fields},
            } for label, rows in by_class_rows.items()
        },
    }
    if evaluation_mode == "llm_judged":
        counts["needs_review"] = _counts(review_rows, "needs_review")
    rates = {
        "overall": {
            field: counts["overall"][field]["yes"] / len(review_rows)
            for field in OVERALL_THRESHOLDS
        },
        "by_class": {
            label: {
                field: counts["by_class"][label][field]["yes"] / len(rows)
                for field in OVERALL_THRESHOLDS
            } for label, rows in by_class_rows.items()
        },
    }
    thresholds = {
        "overall_label_correct": OVERALL_THRESHOLDS["label_correct"],
        "overall_translation_ok": OVERALL_THRESHOLDS["translation_ok"],
        "class_label_correct": {label: CLASS_LABEL_THRESHOLD for label in labels},
    }
    gates = [
        ("overall.label_correct", rates["overall"]["label_correct"], OVERALL_THRESHOLDS["label_correct"],
         counts["overall"]["label_correct"]["yes"], len(review_rows)),
        ("overall.translation_ok", rates["overall"]["translation_ok"], OVERALL_THRESHOLDS["translation_ok"],
         counts["overall"]["translation_ok"]["yes"], len(review_rows)),
        *[
            (f"class.{label}.label_correct", rates["by_class"][label]["label_correct"], CLASS_LABEL_THRESHOLD,
             counts["by_class"][label]["label_correct"]["yes"], len(by_class_rows[label]))
            for label in labels
        ],
    ]
    failed = [gate for gate in gates if gate[1] < gate[2]]
    result = {
        "schema_version": "go-quality-decision-v1",
        "evaluation_mode": evaluation_mode,
        "status": "FAIL" if failed else "PASS",
        "training_allowed": not failed,
        "training_run": False,
        "quality_claim": False,
        "sample": {
            "kind": "small stratified human quality review" if evaluation_mode == "human"
                else "small stratified autonomous LLM-jury quality review",
            "human_verification": evaluation_mode == "human",
            "statistical_corpus_estimate": False,
            "model_quality": False,
        },
        "thresholds": thresholds,
        "counts": counts,
        "rates": rates,
        "failed_gates": [gate[0] for gate in failed],
        "reasons": [
            f"{name}: rate {observed:.6f} < pre-registered threshold {threshold:.2f} "
            f"({yes}/{total} yes)"
            for name, observed, threshold, yes, total in failed
        ],
        "inputs": {
            "train": {
                "path": str(train_path.resolve()),
                "sha256": hashlib.sha256(train_path.read_bytes()).hexdigest(),
            },
            "quality_review": {
                "path": str(review_path.resolve()),
                "sha256": review["sha256"],
            },
        },
    }
    result["decision_sha256"] = _canonical_hash(result)
    return result


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", type=Path, required=True)
    parser.add_argument("--quality-review", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--evaluation-mode", choices=("human", "llm_judged"), default="human")
    args = parser.parse_args(argv)
    review_path = args.quality_review or args.train.parent / "quality-review-human.csv"
    output_path = args.output or args.train.parent / "quality-decision.json"
    try:
        result = evaluate_quality_review(args.train, review_path, evaluation_mode=args.evaluation_mode)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(
            json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n",
            encoding="utf-8",
        )
    except QualityGateError as error:
        print(json.dumps({"status": "ERROR", "error": {"code": error.code, "message": str(error)}},
                         ensure_ascii=False), file=sys.stderr)
        return 1
    except (OSError, ValueError, csv.Error) as error:
        print(json.dumps({"status": "ERROR", "error": {"code": "QUALITY_DECISION_ERROR", "message": str(error)}},
                         ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
