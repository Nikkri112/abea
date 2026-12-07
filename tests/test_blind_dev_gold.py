import copy
import hashlib
import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from absa_emotion.benchmark import run_benchmark
from tools.build_blind_dev_gold import GoldBuildError, build_gold, main


EMOTIONS = ("joy", "sadness", "fear", "anger", "surprise", "disgust", "neutral")
PARTITIONS = (
    "human-verified.jsonl", "adjudication-queue.jsonl", "rejected-aspects.jsonl",
    "aspect-review-queue.jsonl",
)
TEXT = "Город радует. Город вдохновляет. Банк пугает. Ложь ранит. Фантом мешает."


def write_jsonl(path, rows):
    path.write_bytes(b"".join(
        (json.dumps(row, ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
        for row in rows
    ))


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def evidence(sentence, quote):
    sentence_start = TEXT.index(sentence)
    aspect_start = TEXT.index(quote, sentence_start)
    return {
        "aspect_span": [aspect_start, aspect_start + len(quote)], "aspect_quote": quote,
        "sentence_span": [sentence_start, sentence_start + len(sentence)], "sentence_quote": sentence,
    }


def aspect(aspect_id, aspect_type="theme", mentions=()):
    return {
        "aspect_id": aspect_id, "label": aspect_id, "aspect_type": aspect_type,
        "status": "mentioned" if mentions else "not_mentioned", "mentions": list(mentions),
    }


def annotation(document_id, item, emotion, aspect_valid="accepted"):
    return {
        "document_id": document_id, "aspect_id": item["aspect_id"], "label": item["label"],
        "aspect_type": item["aspect_type"], "mentions": copy.deepcopy(item["mentions"]), "text": TEXT,
        "author_emotion_label": emotion, "needs_adjudication": False, "locked": False,
        "annotator_id": "synthetic-human", "verified_at": "2026-01-02T03:04:05Z",
        "second_annotator_id": "", "agreed": "", "human_notes": "",
        "aspect_valid": aspect_valid, "aspect_review_note": "",
    }


def make_case(tmp_path):
    themes = [aspect(f"theme.{index:02d}") for index in range(12)]
    themes[0] = aspect("theme.00", mentions=[
        evidence("Город радует.", "Город"), evidence("Город вдохновляет.", "Город"),
    ])
    themes[1] = aspect("theme.01", mentions=[evidence("Ложь ранит.", "Ложь")])
    entities = [
        aspect("entity.bank", "entity", [evidence("Банк пугает.", "Банк")]),
        aspect("entity.fake", "entity", [evidence("Фантом мешает.", "Фантом")]),
    ]
    candidate = {"document_id": "synthetic-doc", "text": TEXT, "aspect_candidates": themes + entities}
    by_id = {item["aspect_id"]: item for item in candidate["aspect_candidates"]}
    rows = {
        "human-verified.jsonl": [
            annotation(candidate["document_id"], by_id["theme.00"], "joy"),
            annotation(candidate["document_id"], by_id["entity.bank"], "fear"),
        ],
        "adjudication-queue.jsonl": [],
        "rejected-aspects.jsonl": [
            annotation(candidate["document_id"], by_id["theme.01"], "anger", "rejected"),
            annotation(candidate["document_id"], by_id["entity.fake"], "disgust", "rejected"),
        ],
        "aspect-review-queue.jsonl": [],
    }
    paths = {name: tmp_path / name for name in ("candidates.jsonl", *PARTITIONS)}
    write_jsonl(paths["candidates.jsonl"], [candidate])
    for name in PARTITIONS:
        write_jsonl(paths[name], rows[name])
    return {"paths": paths, "candidates": [candidate], "rows": rows, "output": tmp_path / "out"}


def build(case):
    paths = case["paths"]
    return build_gold(*(paths[name] for name in ("candidates.jsonl", *PARTITIONS)), case["output"])


def test_complete_gold_schema_evidence_rejections_manifest_and_determinism(tmp_path):
    case = make_case(tmp_path)
    inputs_before = {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in case["paths"].items()}

    manifest = build(case)

    gold_path = case["output"] / "gold.jsonl"
    gold = read_jsonl(gold_path)
    assert len(gold) == 1 and set(gold[0]) == {"document_id", "aspects"}
    assert gold[0]["document_id"] == "synthetic-doc"
    aspects = {item["aspect_id"]: item for item in gold[0]["aspects"]}
    assert len(aspects) == 14
    schema = json.loads((Path(__file__).parents[1] / "schemas/gold.schema.json").read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(gold[0])

    accepted = aspects["theme.00"]
    assert accepted["status"] == "mentioned"
    assert accepted["emotion"] == accepted["dominant_emotion"] == "joy"
    assert accepted["confidence"] == accepted["dominant_confidence"] == 1.0
    assert accepted["low_confidence"] is False
    assert [mention["mention_id"] for mention in accepted["mentions"]] == ["m0001", "m0002"]
    source_mentions = case["candidates"][0]["aspect_candidates"][0]["mentions"]
    for built, source in zip(accepted["mentions"], source_mentions, strict=True):
        assert built["aspect_span"] == source["aspect_span"]
        assert built["aspect_quote"] == source["aspect_quote"]
        assert built["opinion_span"] == source["sentence_span"]
        assert built["opinion_quote"] == source["sentence_quote"]
        assert built["emotion"] == "joy" and built["confidence"] == 1.0 and built["low_confidence"] is False
    for aspect_id in ("theme.01", "entity.fake", "theme.11"):
        rejected = aspects[aspect_id]
        assert rejected["status"] == "not_mentioned" and rejected["emotion"] is None
        assert rejected["confidence"] is rejected["dominant_confidence"] is None
        assert rejected["dominant_emotion"] is None and rejected["mentions"] == []

    assert manifest["status"] == "PASS" and manifest["blind"] is True and manifest["dev_pool_only"] is True
    assert manifest["single_annotator"] is True and manifest["agreement"] == "NOT_AVAILABLE"
    assert manifest["counts"] == {
        "documents": 1, "candidate_aspects": 14, "mentioned_candidates": 4,
        "accepted": 2, "rejected": 2, "rejected_themes": 1, "rejected_entities": 1,
        "unchanged_not_mentioned": 10, "not_mentioned": 12, "gold_aspects": 14, "gold_mentions": 3,
    }
    assert manifest["class_distribution"] == {
        emotion: {"joy": 1, "fear": 1}.get(emotion, 0) for emotion in EMOTIONS
    }
    assert manifest["splits_created"] is manifest["locked_evaluation_run"] is False
    assert manifest["quality_evaluation"] is manifest["p2_benchmark"] is False
    assert manifest["opinion_span_method"] == "sentence_context"
    assert manifest["source_sha256"] == inputs_before
    assert manifest["artifact_sha256"] == {"gold.jsonl": hashlib.sha256(gold_path.read_bytes()).hexdigest()}
    first = (gold_path.read_bytes(), (case["output"] / "manifest.json").read_bytes())
    assert build(case) == manifest
    assert first == (gold_path.read_bytes(), (case["output"] / "manifest.json").read_bytes())
    assert inputs_before == {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in case["paths"].items()}


def save_case(case):
    write_jsonl(case["paths"]["candidates.jsonl"], case["candidates"])
    for name in PARTITIONS:
        write_jsonl(case["paths"][name], case["rows"][name])


def cli_args(case):
    arguments = []
    for name in ("candidates.jsonl", *PARTITIONS):
        arguments.extend(("--" + name.removesuffix(".jsonl"), str(case["paths"][name])))
    return [*arguments, "--output-dir", str(case["output"])]


@pytest.mark.parametrize("queue,aspect_valid,needs_adjudication", (
    ("adjudication-queue.jsonl", "accepted", True),
    ("aspect-review-queue.jsonl", "needs_review", False),
))
def test_unresolved_queues_return_structured_incomplete_without_gold(
    tmp_path, capsys, queue, aspect_valid, needs_adjudication,
):
    case = make_case(tmp_path)
    row = case["rows"]["human-verified.jsonl"].pop()
    row.update(aspect_valid=aspect_valid, needs_adjudication=needs_adjudication)
    case["rows"][queue].append(row)
    save_case(case)

    assert main(cli_args(case)) == 1

    captured = capsys.readouterr()
    payload = json.loads(captured.err)
    assert captured.out == "" and payload["status"] == "INCOMPLETE"
    assert payload["error"]["code"] == "gold_build_incomplete"
    assert payload["error"]["details"]["unresolved_partitions"] == {
        queue: [["synthetic-doc", "entity.bank"]],
    }
    assert not case["output"].exists()


@pytest.mark.parametrize("source,field,value", (
    ("human-verified.jsonl", "needs_adjudication", True),
    ("rejected-aspects.jsonl", "aspect_valid", "needs_review"),
))
def test_unresolved_flags_cannot_hide_in_other_partitions(tmp_path, source, field, value):
    case = make_case(tmp_path)
    case["rows"][source][0][field] = value
    save_case(case)

    with pytest.raises(GoldBuildError, match="unresolved blind annotations") as caught:
        build(case)

    assert caught.value.code == "gold_build_incomplete"
    assert caught.value.details["flagged_keys"]
    assert not case["output"].exists()


@pytest.mark.parametrize("mode,match", (
    ("candidate_document_duplicate", "duplicate candidate document key"),
    ("candidate_aspect_duplicate", "duplicate candidate aspect key"),
    ("partition_duplicate", "duplicate human-verified.jsonl aspect key"),
    ("cross_partition_duplicate", "do not exactly partition"),
    ("missing_verified", "do not exactly partition"),
    ("unexpected_key", "do not exactly partition"),
    ("missing_theme", "exactly 12 themes"),
    ("undetected_entity", "undetected entity candidate"),
    ("empty_candidates", "at least one document"),
    ("blank_aspect_label", "label must be a non-empty string"),
))
def test_duplicate_missing_and_invalid_candidate_keys_fail_without_outputs(tmp_path, mode, match):
    case = make_case(tmp_path)
    if mode == "candidate_document_duplicate":
        case["candidates"].append(copy.deepcopy(case["candidates"][0]))
    elif mode == "candidate_aspect_duplicate":
        case["candidates"][0]["aspect_candidates"].append(copy.deepcopy(case["candidates"][0]["aspect_candidates"][11]))
    elif mode == "partition_duplicate":
        case["rows"]["human-verified.jsonl"].append(copy.deepcopy(case["rows"]["human-verified.jsonl"][0]))
    elif mode == "cross_partition_duplicate":
        case["rows"]["rejected-aspects.jsonl"].append(copy.deepcopy(case["rows"]["human-verified.jsonl"][0]))
    elif mode == "missing_verified":
        case["rows"]["human-verified.jsonl"].pop()
    elif mode == "unexpected_key":
        case["rows"]["human-verified.jsonl"][0]["aspect_id"] = "theme.unexpected"
    elif mode == "missing_theme":
        case["candidates"][0]["aspect_candidates"].pop(11)
    elif mode == "empty_candidates":
        case["candidates"].clear()
    elif mode == "blank_aspect_label":
        case["candidates"][0]["aspect_candidates"][0]["label"] = ""
        case["rows"]["human-verified.jsonl"][0]["label"] = ""
    else:
        fake = next(item for item in case["candidates"][0]["aspect_candidates"] if item["aspect_id"] == "entity.fake")
        fake.update(status="not_mentioned", mentions=[])
    save_case(case)

    with pytest.raises(GoldBuildError, match=match):
        build(case)

    assert not case["output"].exists()


def test_prelabels_and_retrieval_never_fill_missing_human_emotion(tmp_path):
    case = make_case(tmp_path)
    case["rows"]["human-verified.jsonl"][0].update(
        author_emotion_label="", preannotation_label="sadness", retrieval_hint="sadness", source_emotion="sadness",
    )
    save_case(case)

    with pytest.raises(GoldBuildError, match="canonical human emotion"):
        build(case)

    assert not case["output"].exists()


@pytest.mark.parametrize("field", ("aspect_quote", "sentence_quote"))
def test_exact_candidate_text_validates_accepted_evidence(tmp_path, field):
    case = make_case(tmp_path)
    candidate = case["candidates"][0]["aspect_candidates"][0]
    candidate["mentions"][0][field] = "not the source text"
    case["rows"]["human-verified.jsonl"][0]["mentions"] = copy.deepcopy(candidate["mentions"])
    save_case(case)

    with pytest.raises(GoldBuildError, match="quote differs from candidate text"):
        build(case)

    assert not case["output"].exists()


def test_rejected_entity_prediction_is_actual_benchmark_false_positive(tmp_path):
    case = make_case(tmp_path)
    build(case)
    source = next(
        item for item in case["candidates"][0]["aspect_candidates"] if item["aspect_id"] == "entity.fake"
    )["mentions"][0]
    predictions = [{
        "document_id": "synthetic-doc",
        "aspects": [{
            "aspect_id": "entity.fake", "status": "mentioned", "emotion": None,
            "mentions": [{"aspect_span": source["aspect_span"], "opinion_span": source["sentence_span"]}],
        }],
    }]
    prediction_path = tmp_path / "synthetic-predictions.jsonl"
    write_jsonl(prediction_path, predictions)

    report = run_benchmark(case["output"] / "gold.jsonl", prediction_path, tmp_path / "benchmark-report.json")

    exact = report["subsets"]["aspect"]["exact"]
    assert exact["support"] == 3 and exact["predicted"] == 1
    assert exact["tp"] == 0 and exact["fp"] == 1 and exact["fn"] == 3
