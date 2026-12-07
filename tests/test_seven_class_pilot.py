import hashlib
import json
from pathlib import Path

import pytest

from tools.build_seven_class_pilot import build_package


JOY_OLD = "Синтетическая радостная заметка описывает праздник в условном городе без реальных событий."
JOY_NEW = "Молодые изобретатели условного города получили приз за необычный фонарь и устроили праздник."
SADNESS_NEAR = "Печальная новость сообщает о закрытии старой городской больницы после длинного общественного обсуждения."
SADNESS_NEW = "Жители вымышленного посёлка прощаются со старым маяком, который демонтируют после шторма."
FEAR_ID = "Спасатели условного района предупреждают жителей о приближении сильного снежного циклона."
FEAR_NEW = "Путешественники вымышленной экспедиции ожидают улучшения погоды в палатке у подножия горы."
ANGER = "Депутат вымышленного округа резко раскритиковал новые правила поездок на междугородних автобусах."
SURPRISE = "Архивисты условного музея неожиданно обнаружили неизвестную рукопись за старой книжной полкой."
DISGUST = "Герой синтетического репортажа почувствовал отвращение к испорченным продуктам на складе."
NATURAL = "Экономика условного региона получила новый прогноз, а Город опубликовал расписание ярмарки."
FEAR_REFERENCE = "Совершенно другой архивный текст нужен только для проверки пересечения идентификаторов."


def write_jsonl(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def make_inputs(tmp_path: Path, sadness_alternative=True, fear_alternative=True):
    cache = tmp_path / "cache"
    datasets = cache / "datasets"
    for relative in (
        "cabsar/lenta-test.jsonl",
        "ruopinionne-2024/train.jsonl",
        "ruopinionne-2024/validation.jsonl",
        "ruopinionne-2024/test.jsonl",
        "cedr/lenta-test.jsonl",
    ):
        write_jsonl(datasets / relative, [])
    cedr = [
        {"text": JOY_OLD, "labels": ["joy"], "source": "lenta"},
        {"text": JOY_NEW, "labels": ["joy"], "source": "lenta"},
        {"text": SADNESS_NEAR, "labels": ["sadness"], "source": "lenta"},
        {"text": FEAR_ID, "labels": ["fear"], "source": "lenta"},
        {"text": ANGER, "labels": ["anger"], "source": "lenta"},
        {"text": SURPRISE, "labels": ["surprise"], "source": "lenta"},
    ]
    if sadness_alternative:
        cedr.append({"text": SADNESS_NEW, "labels": ["sadness"], "source": "lenta"})
    if fear_alternative:
        cedr.append({"text": FEAR_NEW, "labels": ["fear"], "source": "lenta"})
    write_jsonl(datasets / "cedr/lenta-train.jsonl", cedr)
    write_jsonl(datasets / "cabsar/lenta-train.jsonl", [
        {"context": {"text": DISGUST}, "label": 0, "source": "lenta"},
        {"context": {"text": NATURAL}, "label": 0, "source": "lenta"},
    ])
    fear_id = "r9-" + hashlib.sha256(" ".join(FEAR_ID.split()).casefold().encode()).hexdigest()[:24]
    write_jsonl(cache / "gold/old.jsonl", [
        {"document_id": "old-joy", "text": JOY_OLD},
        {"document_id": "old-sadness", "text": SADNESS_NEAR.replace("старой ", "")},
        {"document_id": fear_id, "text": FEAR_REFERENCE},
    ])

    workspace = tmp_path / "workspace"
    (workspace / "config").mkdir(parents=True)
    (workspace / "config/aspects.json").write_text(json.dumps({"records": [{
        "aspect_id": "theme.economy", "label": "Экономика", "type": "theme", "mentions": ["экономика"]
    }]}, ensure_ascii=False), encoding="utf-8")
    (workspace / "config/entity_aspects.json").write_text(json.dumps({"records": [{
        "aspect_id": "entity.city", "label": "Город", "type": "entity", "mentions": ["Город"]
    }]}, ensure_ascii=False), encoding="utf-8")
    return cache, workspace


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_build_is_deterministic_disjoint_and_leaves_human_fields_empty(tmp_path):
    cache, workspace = make_inputs(tmp_path)
    output = cache / "seven-class-pilot"

    manifest = build_package(cache, output, workspace, per_cue=1, natural_count=1)

    assert manifest["counts"]["documents"] == 7
    assert manifest["counts"]["by_selection_bucket"] == {"enriched": 6, "natural_random": 1}
    assert manifest["leakage"]["normalized_overlap_references"] == 0
    assert manifest["leakage"]["id_overlap_references"] == 0
    assert manifest["leakage"]["near_duplicate_overlap_references"] == 0
    assert manifest["annotation"]["emotional_gold_documents"] == 0
    assert manifest["counts"]["annotation_rows"] == 2
    candidates = read_jsonl(output / "candidates.jsonl")
    worklist = read_jsonl(output / "worklist.jsonl")
    annotation_rows = read_jsonl(output / "annotation-rows.jsonl")
    assert len(annotation_rows) == 2
    assert all(
        row["author_emotion_label"] == "" and row["needs_adjudication"] is False
        and row["annotator_id"] == row["verified_at"] == row["second_annotator_id"] == row["agreed"] == ""
        and row["locked"] is False and row["human_notes"] == ""
        for row in annotation_rows
    )
    mentioned = {
        (row["document_id"], aspect["aspect_id"]): aspect["mentions"]
        for row in candidates for aspect in row["aspect_candidates"] if aspect["status"] == "mentioned"
    }
    assert {(row["document_id"], row["aspect_id"]) for row in annotation_rows} == set(mentioned)
    assert all(row["mentions"] == mentioned[row["document_id"], row["aspect_id"]] for row in annotation_rows)
    texts = {row["text"] for row in candidates}
    assert JOY_OLD not in texts and SADNESS_NEAR not in texts and FEAR_ID not in texts
    assert {JOY_NEW, SADNESS_NEW, FEAR_NEW, ANGER, SURPRISE, DISGUST, NATURAL} == texts
    assert all(row["human_labels"] == [] and row["human_notes"] == "" for row in worklist)
    assert all(not ({"labels", "selection", "retrieval", "cue"} & set(row)) for row in worklist)
    natural = next(row for row in candidates if row["text"] == NATURAL)
    assert any(item["mentions"] for item in natural["aspect_candidates"])
    for row in candidates:
        for aspect in row["aspect_candidates"]:
            for mention in aspect["mentions"]:
                start, end = mention["aspect_span"]
                assert row["text"][start:end] == mention["aspect_quote"]

    names = ["candidates.jsonl", "worklist.jsonl", "annotation-rows.jsonl", "provenance.jsonl", "manifest.json", "SHA256SUMS"]
    first = {name: (output / name).read_bytes() for name in names}
    build_package(cache, output, workspace, per_cue=1, natural_count=1)
    assert {name: (output / name).read_bytes() for name in names} == first


def test_broad_keyword_cues_are_opt_in_and_do_not_become_labels(tmp_path):
    cache, workspace = make_inputs(tmp_path)
    default = build_package(cache, tmp_path / "default", workspace, per_cue=1, natural_count=1)
    default_provenance = read_jsonl(tmp_path / "default/provenance.jsonl")
    default_methods = {row["document_id"]: row["selection"]["method"] for row in default_provenance}
    default_texts = {row["document_id"]: row["text"] for row in read_jsonl(tmp_path / "default/candidates.jsonl")}
    assert default["selection"]["strata"]["joy"]["selected"] == 1
    assert default_methods[next(key for key, text in default_texts.items() if text == JOY_NEW)] == \
        "cedr_single_label_retrieval"

    cedr_path = cache / "datasets/cedr/lenta-train.jsonl"
    cedr = read_jsonl(cedr_path)
    for row in cedr:
        if row["text"] == JOY_NEW:
            row["labels"] = ["sadness"]
        elif row["text"] == SURPRISE:
            row["labels"] = ["fear"]
    write_jsonl(cedr_path, cedr)
    output = tmp_path / "broad"
    manifest = build_package(
        cache, output, workspace, per_cue=1, natural_count=1, broad_keyword_cues=True,
    )

    candidates = read_jsonl(output / "candidates.jsonl")
    provenance = read_jsonl(output / "provenance.jsonl")
    methods = {row["document_id"]: row["selection"]["method"] for row in provenance}
    texts = {row["document_id"]: row["text"] for row in candidates}
    for text, method in (
        (JOY_NEW, "keyword_joy_cues"),
        (SURPRISE, "keyword_surprise_cues"),
        (DISGUST, "keyword_disgust_cues"),
    ):
        document_id = next(key for key, value in texts.items() if value == text)
        assert methods[document_id] == method
    assert manifest["selection"]["broad_keyword_cues"] is True
    assert manifest["selection"]["quota_deviation_from_default"] == {
        "default_per_emotion_cue_quota": 10, "actual_per_emotion_cue_quota": 1,
    }
    assert set(manifest["selection"]["exhausted_broad_cues"]) == {"joy", "surprise", "disgust"}
    assert all(row["author_emotion_label"] == "" for row in read_jsonl(output / "annotation-rows.jsonl"))
    assert all(
        row["human_labels"] == [] and row["human_notes"] == ""
        and not ({"labels", "selection", "retrieval", "cue", "cedr_labels"} & set(row))
        for row in read_jsonl(output / "worklist.jsonl")
    )


def test_aspect_review_fields_are_opt_in_and_blank(tmp_path):
    cache, workspace = make_inputs(tmp_path)
    default_output = tmp_path / "default-fields"
    default = build_package(cache, default_output, workspace, per_cue=1, natural_count=1)
    default_rows = read_jsonl(default_output / "annotation-rows.jsonl")
    assert default_rows
    assert all(not ({"aspect_valid", "aspect_review_note"} & set(row)) for row in default_rows)
    assert not ({"aspect_valid", "aspect_review_note"} & set(default["annotation"]["annotation_row_fields"]))

    output = tmp_path / "review-fields"
    manifest = build_package(
        cache, output, workspace, per_cue=1, natural_count=1, aspect_review_fields=True,
    )
    rows = read_jsonl(output / "annotation-rows.jsonl")
    assert rows
    assert all(row["aspect_valid"] == row["aspect_review_note"] == "" for row in rows)
    assert {"aspect_valid", "aspect_review_note"} <= set(manifest["annotation"]["annotation_row_fields"])


def test_custom_seed_changes_selection_without_changing_default(tmp_path):
    cache, workspace = make_inputs(tmp_path)

    default = build_package(cache, tmp_path / "default", workspace, per_cue=1, natural_count=1)
    custom = build_package(
        cache, tmp_path / "custom", workspace, per_cue=1, natural_count=1,
        seed="test-custom-seed",
    )

    assert default["seed"] == default["version"] == "seven-class-pilot-r9-v1"
    assert custom["seed"] == custom["version"] == "test-custom-seed"
    assert (tmp_path / "custom/candidates.jsonl").read_bytes() != (
        tmp_path / "default/candidates.jsonl"
    ).read_bytes()


def test_near_duplicate_only_sadness_candidate_is_rejected(tmp_path):
    cache, workspace = make_inputs(tmp_path, sadness_alternative=False)
    with pytest.raises(ValueError, match="insufficient candidates for sadness"):
        build_package(cache, cache / "out", workspace, per_cue=1, natural_count=1)


def test_available_reference_id_is_an_exclusion_boundary(tmp_path):
    cache, workspace = make_inputs(tmp_path, fear_alternative=False)
    with pytest.raises(ValueError, match="insufficient candidates for fear"):
        build_package(cache, cache / "out", workspace, per_cue=1, natural_count=1)
