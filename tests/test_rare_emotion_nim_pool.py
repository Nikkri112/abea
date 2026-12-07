import hashlib
import json

import annotate_nim
from tools.build_rare_emotion_nim_pool import CUE_PATTERNS, PACKAGE_FILES, build_package
from tools.build_seven_class_pilot import normalized


def ru_row(sent_id, text, phrase, polarity="NEG"):
    start = text.index(phrase)
    return {
        "sent_id": sent_id, "text": text,
        "opinions": [{"Target": [[phrase], [f"{start}:{start + len(phrase)}"]], "Polarity": polarity}],
    }


def cabsar_row(text, phrase, *, invalid=False):
    start = text.index(phrase)
    return {
        "context": {"text": text},
        "aspect": {"text": phrase, "aspect_loc": [{"pos_start": 0 if invalid else start, "pos_end": start + len(phrase)}]},
        "label": 2, "source": "lenta",
    }


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def read_jsonl(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_cue_retrieval_exact_aspects_shortfalls_and_deterministic_rebuild(tmp_path):
    fear = "Тревожный риск не изменил решение Гордона."
    surprise = "Неожиданно Гордон объявил о решении."
    disgust = "Мерзкое решение Гордона обсудили дома."
    ignored = "Футбол с участием Гордона не является disgust cue."
    sources = {
        "train": [ru_row(1, fear, "Гордона"), ru_row(2, disgust, "Гордона"), ru_row(3, ignored, "Гордона")],
        "validation_labeled": [],
        "cabsar_train": [cabsar_row(surprise, "Гордон")],
        "cabsar_test": [],
    }
    output = tmp_path / "out"

    manifest = build_package(sources, tmp_path / "cache", output, per_cue=2, seed="rare-test")

    candidates = read_jsonl(output / "candidates.jsonl")
    annotations = read_jsonl(output / "annotation-rows.jsonl")
    provenance = read_jsonl(output / "provenance.jsonl")
    assert len(candidates) == len(annotations) == len(provenance) == 3
    assert manifest["counts"]["by_retrieval_cue"] == {"disgust": 1, "fear": 1, "surprise": 1}
    assert manifest["selection"]["shortfalls"] == {
        cue: {"requested": 2, "selected": 1, "shortfall": 1,
              "reason": "insufficient eligible non-overlapping exact-aspect documents"}
        for cue in ("fear", "surprise", "disgust")
    }
    assert CUE_PATTERNS["disgust"].search(normalized(ignored)) is None
    assert all(set(row) == {"document_id", "text", "aspect_candidates"} for row in candidates)
    assert all(len(row["aspect_candidates"]) == 1 for row in candidates)
    assert all(row["author_emotion_label"] == "" for row in annotations)
    assert all("polarity" not in row and "sentiment_label" not in row for row in annotations)
    by_document = {row["document_id"]: row for row in provenance}
    for candidate in candidates:
        source = by_document[candidate["document_id"]]["source"]
        for phrase, span in zip(source["target_phrases"], source["target_spans"]):
            assert candidate["text"][slice(*span)] == phrase
    fields, csv_rows = annotate_nim.read_input(output / "annotation-blind.csv")
    assert len(csv_rows) == 3
    assert "aspect_mentions" in fields and "sentence_evidence" in fields
    assert manifest["aspect_extraction"]["dedup_entities"] is True
    assert manifest["source_integrity"]["cue_keywords_mapped_to_emotion"] is False
    assert manifest["source_integrity"]["source_polarity_mapped_to_emotion"] is False
    first = {name: (output / name).read_bytes() for name in PACKAGE_FILES}
    build_package(sources, tmp_path / "cache", output, per_cue=2, seed="rare-test")
    assert {name: (output / name).read_bytes() for name in PACKAGE_FILES} == first
    for line in (output / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        expected, name = line.split("  ")
        assert hashlib.sha256((output / name).read_bytes()).hexdigest() == expected


def test_all_reference_overlap_types_are_excluded_without_raising_shortfall(tmp_path):
    exact = "Страх точного reference документа исключается."
    normalized_text = "Тревога  normalized reference исключается."
    near = "Риск сильного циклона угрожает жителям условного района сегодня."
    id_text = "Угроза synthetic id collision не должна пройти."
    clean = "Опасен ли новый порядок для Гордона, обсуждали отдельно."
    id_collision = "r9-" + hashlib.sha256(normalized(id_text).encode()).hexdigest()[:24]
    write_jsonl(tmp_path / "cache/nim-ruopinionne-400/candidates.jsonl", [
        {"document_id": "exact-ref", "text": exact},
        {"document_id": "norm-ref", "text": normalized_text},
        {"document_id": "near-ref", "text": near},
        {"document_id": id_collision, "text": "Другой reference текст с generated id."},
    ])
    sources = {
        "train": [
            ru_row(1, exact, "Страх"),
            ru_row(2, "Тревога normalized reference исключается.", "Тревога"),
            ru_row(3, near.replace("Риск", "Риск!"), "Риск"),
            ru_row(4, id_text, "Угроза"),
            ru_row(5, clean, "Гордона"),
        ],
        "validation_labeled": [],
        "cabsar_train": [cabsar_row("Отвращение к Гордону имеет неверный span.", "Гордону", invalid=True)],
    }

    manifest = build_package(sources, tmp_path / "cache", tmp_path / "out", per_cue=1, seed="rare-test")

    selected = read_jsonl(tmp_path / "out/candidates.jsonl")
    assert [row["text"] for row in selected] == [clean]
    rejections = manifest["selection"]["rejections"]
    assert rejections["reference_exact_documents"] == 1
    assert rejections["reference_normalized_documents"] == 1
    assert rejections["reference_id_documents"] == 1
    assert rejections["near_reference_documents"] == 1
    assert manifest["source_integrity"]["sources"]["cabsar_train"]["rejections"]["invalid_target"] == 1
    assert manifest["leakage"]["references"] == {
        "id_overlap": 0, "exact_overlap": 0, "normalized_overlap": 0, "near_overlap": 0,
        "pairs_checked": 4, "max_jaccard": manifest["leakage"]["references"]["max_jaccard"],
    }
    assert manifest["leakage"]["near_duplicate_selected_pairs"] == 0
    assert set(manifest["selection"]["shortfalls"]) == {"surprise", "disgust"}
