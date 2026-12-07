"""Research-only GoEmotions auxiliary trainer; full training is quality-gated."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
import unicodedata
from collections import Counter
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.aspect_encoder import LABELS

SPLIT_SEED = "go-auxiliary-r9-v1"
FIT_PER_CLASS = 350
DEV_PER_CLASS = 50
REVIEW_FIELDS = ("human_label_correct", "human_translation_ok")


class QualityGateError(ValueError):
    def __init__(self, message, code="QUALITY_REVIEW_INCOMPLETE"):
        super().__init__(message)
        self.code = code


def normalized(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).split()).casefold()


def validate_rows(rows) -> list[dict]:
    """Validate the fixed balanced noisy-auxiliary contract without reading news pools."""
    if not isinstance(rows, list) or not rows:
        raise ValueError("auxiliary input must be a non-empty JSONL list")
    counts = Counter()
    seen_ids, seen_texts = set(), set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("each auxiliary row must be a JSON object")
        row_id, text, label = row.get("id"), row.get("text"), row.get("label")
        if not isinstance(row_id, str) or not row_id.strip() or row_id != row_id.strip():
            raise ValueError("auxiliary id must be a non-empty trimmed string")
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"auxiliary text must be non-empty: {row_id}")
        if label not in LABELS:
            raise ValueError(f"non-canonical auxiliary label: {row_id}")
        if "locked" in row and row["locked"] is not False:
            raise ValueError(f"locked auxiliary row is forbidden: {row_id}")
        norm = normalized(text)
        if row_id in seen_ids:
            raise ValueError(f"duplicate auxiliary id: {row_id}")
        if norm in seen_texts:
            raise ValueError(f"duplicate normalized auxiliary text: {row_id}")
        seen_ids.add(row_id)
        seen_texts.add(norm)
        counts[label] += 1
    expected = Counter({label: FIT_PER_CLASS + DEV_PER_CLASS for label in LABELS})
    if counts != expected:
        raise ValueError(f"auxiliary data requires exactly 400 rows per canonical class; got {dict(counts)}")
    return rows


def split_rows(rows, *, seed=SPLIT_SEED) -> tuple[list[dict], list[dict]]:
    """Select 350 fit and 50 aux-dev rows per class using stable SHA-256 ranks."""
    validate_rows(rows)
    fit_train, aux_dev = [], []
    for label in LABELS:
        ranked = sorted(
            (row for row in rows if row["label"] == label),
            key=lambda row: (hashlib.sha256(f"{seed}\0{label}\0{row['id']}".encode()).hexdigest(), row["id"]),
        )
        aux_dev.extend(ranked[:DEV_PER_CLASS])
        fit_train.extend(ranked[DEV_PER_CLASS:])
    return fit_train, aux_dev


def validate_quality_review(path, train_rows, review_fields=REVIEW_FIELDS) -> dict:
    """Require 24 matching rows with explicit yes/no decisions; no answers are hidden."""
    path = Path(path)
    if not path.is_file():
        raise QualityGateError(f"quality review is incomplete: missing {path}")
    try:
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            required = {"source_id", "ru_text", "source_label", *review_fields}
            if not reader.fieldnames or not required.issubset(reader.fieldnames):
                raise QualityGateError("quality review is incomplete: required CSV columns are missing")
            review_rows = list(reader)
    except (OSError, csv.Error) as error:
        raise QualityGateError(f"quality review is unreadable: {error}") from error
    if len(review_rows) != 24:
        raise QualityGateError(f"quality review requires exactly 24 rows; got {len(review_rows)}")

    source_rows = {
        row.get("provenance", {}).get("source_id"): row
        for row in train_rows if isinstance(row, dict)
    }
    seen, answers = set(), {field: Counter() for field in review_fields}
    for row in review_rows:
        source_id = row.get("source_id", "")
        source = source_rows.get(source_id)
        if not source_id or source_id in seen or source is None:
            raise QualityGateError("quality review contains a missing, duplicate, or unknown source_id")
        if row.get("ru_text") != source["text"] or row.get("source_label") != source["label"]:
            raise QualityGateError(f"quality review does not match auxiliary source row: {source_id}")
        seen.add(source_id)
        for field in review_fields:
            value = row.get(field, "").strip().casefold()
            if value not in {"yes", "no"}:
                raise QualityGateError(f"quality review requires yes/no {field} for {source_id}")
            answers[field][value] += 1
    return {
        "status": "COMPLETE",
        "reviewed_rows": len(review_rows),
        **{field: {answer: answers[field][answer] for answer in ("no", "yes")} for field in review_fields},
        "path": str(path.resolve()),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }


def validate_quality_decision(path, train_path, review_path) -> dict:
    """Require the exact deterministic PASS decision for these current input bytes."""
    path = Path(path)
    if not path.is_file():
        raise QualityGateError(
            f"quality decision is required: missing {path}", code="QUALITY_DECISION_REQUIRED",
        )
    try:
        decision = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, UnicodeError, json.JSONDecodeError) as error:
        raise QualityGateError(
            f"quality decision is unreadable: {error}", code="QUALITY_DECISION_INVALID",
        ) from error
    from tools.evaluate_go_quality_review import evaluate_quality_review

    expected = evaluate_quality_review(train_path, review_path)
    if decision != expected:
        raise QualityGateError(
            "quality decision does not match the current train/review inputs or deterministic contract",
            code="QUALITY_DECISION_MISMATCH",
        )
    if not decision["training_allowed"]:
        raise QualityGateError(
            "quality decision FAIL: " + "; ".join(decision["reasons"]),
            code="QUALITY_DECISION_FAILED",
        )
    return decision


def load_rows(path) -> list[dict]:
    path = Path(path)
    try:
        return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]
    except json.JSONDecodeError as error:
        raise ValueError(f"invalid auxiliary JSONL at line {error.lineno}: {error.msg}") from error


def _rows_hash(rows) -> str:
    payload = "".join(
        json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
        for row in rows
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def dry_run(train_path, review_path) -> dict:
    rows = load_rows(train_path)
    fit_train, aux_dev = split_rows(rows)
    review_path = Path(review_path)
    review = validate_quality_review(review_path, rows) if review_path.exists() else None
    return {
        "status": "DRY_RUN_PASS_NOT_TRAINING",
        "training_run": False,
        "quality_claim": False,
        "news_dev_or_reserve_used": False,
        "data": {
            "path": str(Path(train_path).resolve()),
            "sha256": hashlib.sha256(Path(train_path).read_bytes()).hexdigest(),
            "rows": len(rows),
            "class_counts": {label: sum(row["label"] == label for row in rows) for label in LABELS},
        },
        "split": {
            "seed": SPLIT_SEED,
            "method": "SHA256(seed, class, id); first 50 aux_dev, remaining 350 fit_train per class",
            "fit_train_rows": len(fit_train),
            "aux_dev_rows": len(aux_dev),
            "fit_train_per_class": {label: sum(row["label"] == label for row in fit_train) for label in LABELS},
            "aux_dev_per_class": {label: sum(row["label"] == label for row in aux_dev) for label in LABELS},
            "fit_train_sha256": _rows_hash(fit_train),
            "aux_dev_sha256": _rows_hash(aux_dev),
        },
        "quality_gate": {
            "human_review_status": review["status"] if review else "PENDING",
            "training_allowed": False,
            "review": review,
            "expected_review_path": str(review_path.resolve()),
        },
    }


def _encoder_examples(rows, split) -> list[dict]:
    return [{
        "document_id": row["id"],
        "aspect_id": "comment-level",
        "text": row["text"],
        "marked_text": row["text"],
        "author_emotion_label": row["label"],
        "provenance": "newly invented for task-124 smoke; not corpus or human gold" if split.startswith("invented_") else row.get("provenance"),
        "split": split,
    } for row in rows]


def _finish_manifest(manifest, args, fit_train, aux_dev, *, smoke, review=None, decision=None) -> dict:
    manifest.update({
        "task": "task-124",
        "quality_claim": False,
        "news_dev_or_reserve_used": False,
        "quality_gate": {
            "human_review_status": "NOT_APPLICABLE_INVENTED_SMOKE" if smoke else review["status"],
            "training_allowed": not smoke,
            "review": review,
            "decision": decision,
        },
    })
    manifest["data"]["split"] = {
        "seed": SPLIT_SEED,
        "fit_train_sha256": None if smoke else _rows_hash(fit_train),
        "aux_dev_sha256": None if smoke else _rows_hash(aux_dev),
        "early_selection_data": "aux_dev only; no news dev/reserve",
    }
    manifest["checkpoint"]["selection"] = "aux_dev macro-F1, then minimum per-class recall; no news dev/reserve"
    if smoke:
        manifest["status"] = "INVENTED_SMOKE_PASS_NOT_QUALITY"
        manifest["corpus_training"] = False
        manifest["checkpoint"]["candidate_gate_eligible"] = False
    Path(args.output_dir, "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return manifest


def run_training(args, review_path, decision_path=None) -> dict:
    rows = load_rows(args.train)
    fit_train, aux_dev = split_rows(rows)
    review = validate_quality_review(review_path, rows)
    decision_path = decision_path or args.train.parent / "quality-decision.json"
    decision = validate_quality_decision(decision_path, args.train, review_path)
    from tools.train_aspect_encoder import train

    manifest = train(
        _encoder_examples(fit_train, "fit_train"),
        _encoder_examples(aux_dev, "aux_dev"),
        model_dir=args.model_dir,
        output_dir=args.output_dir,
        seed=args.seed,
        epochs=args.epochs,
        gradient_accumulation=args.gradient_accumulation,
        max_steps=args.max_steps,
        smoke=False,
        source_paths={"fit_train": args.train, "aux_dev": args.train},
    )
    return _finish_manifest(manifest, args, fit_train, aux_dev, smoke=False, review=review, decision=decision)


def invented_smoke_examples() -> tuple[list[dict], list[dict]]:
    definitions = [
        ("joy", "В несуществующем посёлке Светлый Луг автор искренне радуется открытию маленькой читальни."),
        ("sadness", "Писатель выдуманного города Тихий Край сожалеет о закрытии старой мастерской."),
        ("fear", "В придуманном посёлке Дальний Холм рассказчик боится приближения сильной грозы."),
        ("anger", "Автор истории о несуществующем городе Ровный Бор сердится на шум возле дома."),
        ("surprise", "В выдуманном месте Ясный Поворот неожиданная находка удивляет местного жителя."),
        ("disgust", "Рассказчика придуманного района Старый Канал раздражает неприятный запах из брошенной бочки."),
        ("neutral", "В несуществующем городе Новая Площадь справочник сообщает обычное время работы архива."),
    ]
    rows = [{
        "id": f"task124-invented-{label}", "text": text, "label": label,
        "provenance": {"kind": "invented smoke", "absa_gold": False},
    } for label, text in definitions]
    return (
        _encoder_examples(rows[:6], "invented_fit"),
        _encoder_examples(rows[6:], "invented_dev"),
    )


def run_smoke(args) -> dict:
    if args.epochs != 1 or args.max_steps != 1 or args.gradient_accumulation != 7:
        raise ValueError("invented smoke requires --epochs 1 --max-steps 1 --gradient-accumulation 7")
    from tools.train_aspect_encoder import train

    fit_train, aux_dev = invented_smoke_examples()
    manifest = train(
        fit_train, aux_dev,
        model_dir=args.model_dir,
        output_dir=args.output_dir,
        seed=args.seed,
        epochs=1,
        gradient_accumulation=7,
        max_steps=1,
        smoke=True,
        source_paths=None,
    )
    return _finish_manifest(manifest, args, fit_train, aux_dev, smoke=True)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", type=Path)
    parser.add_argument("--quality-review", type=Path)
    parser.add_argument("--quality-decision", type=Path)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--allow-training", action="store_true")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--model-dir", type=Path)
    parser.add_argument("--output-dir", type=Path)
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--gradient-accumulation", type=int, default=4)
    parser.add_argument("--max-steps", type=int, default=100)
    parser.add_argument("--seed", type=int, default=124)
    args = parser.parse_args(argv)
    try:
        if args.smoke:
            if args.train or args.quality_review or args.quality_decision or args.dry_run or args.allow_training:
                parser.error("--smoke is self-contained and forbids data/review/decision/training flags")
            if not args.model_dir or not args.output_dir:
                parser.error("--smoke requires --model-dir and --output-dir")
            manifest = run_smoke(args)
        else:
            if not args.train:
                parser.error("real-data mode requires --train")
            if args.dry_run and args.allow_training:
                parser.error("--dry-run and --allow-training are mutually exclusive")
            review_path = args.quality_review or args.train.parent / "quality-review-human.csv"
            decision_path = args.quality_decision or args.train.parent / "quality-decision.json"
            if args.dry_run:
                manifest = dry_run(args.train, review_path)
            else:
                if not args.allow_training:
                    raise QualityGateError(
                        "full training requires explicit --allow-training; use --dry-run for validation only",
                        code="TRAINING_ALLOW_FLAG_REQUIRED",
                    )
                if not args.model_dir or not args.output_dir:
                    parser.error("full training requires --model-dir and --output-dir")
                manifest = run_training(args, review_path, decision_path)
    except QualityGateError as error:
        print(json.dumps({"status": "ERROR", "error": {"code": error.code, "message": str(error)}},
                         ensure_ascii=False), file=sys.stderr)
        return 1
    except (OSError, ValueError, RuntimeError) as error:
        print(json.dumps({"status": "ERROR", "error": {"code": "TRAINER_ERROR", "message": str(error)}},
                         ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(manifest, ensure_ascii=False, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
