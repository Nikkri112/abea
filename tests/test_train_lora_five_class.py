import json

from tools.train_lora_five_class import LABELS, prepare_data


def write_jsonl(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def example(document_id, aspect_id, text, quote, label, **extra):
    start = text.index(quote)
    return {
        "document_id": document_id, "aspect_id": aspect_id, "text": text,
        "mentions": [{"aspect_quote": quote, "aspect_span": [start, start + len(quote)]}],
        "author_emotion_label": label, "locked": False, "needs_adjudication": False,
        "annotator_id": "test", "verified_at": "2026-12-01", **extra,
    }


def test_prepare_data_uses_exact_spans_and_drops_two_classes(tmp_path):
    nim_dir = tmp_path / "nim"
    original = []
    annotations = []
    for index, label in enumerate(("joy", "sadness", "anger", "neutral", "disgust", "surprise"), 1):
        text = f"Текст {index} про Гордона."
        original.append(example(f"doc-{index}", f"aspect-{index}", text, "Гордона", ""))
        annotations.append({
            **example(f"doc-{index}", f"aspect-{index}", text, "Гордона", label),
            "aspect_valid": "accepted", "annotator_id": "nim:test", "verified_at": "2026-12-01",
        })
    rejected = example("doc-rejected", "aspect-rejected", "Текст про Гордона.", "Гордона", "")
    original.append(rejected)
    annotations.append({**rejected, "text": rejected["text"], "aspect_valid": "rejected",
                        "annotator_id": "nim:test", "verified_at": "2026-12-01"})
    write_jsonl(nim_dir / "annotation-rows.jsonl", original)
    annotation_path = tmp_path / "annotations.jsonl"
    write_jsonl(annotation_path, annotations)
    clean_dir = tmp_path / "clean77"
    fear = example("human-fit", "human-aspect", "Человек боится Гордона.", "Гордона", "fear")
    dropped = example("human-drop", "human-drop-aspect", "Текст про Гордона.", "Гордона", "disgust")
    dev = example("human-dev", "human-dev-aspect", "Автор грустит о Гордоне.", "Гордоне", "sadness")
    write_jsonl(clean_dir / "fit.jsonl", [fear, dropped])
    write_jsonl(clean_dir / "aux-dev.jsonl", [dev])

    train, dev, manifest = prepare_data(
        tmp_path / "out", nim_dir=nim_dir, nim_annotations=annotation_path, clean77_dir=clean_dir,
    )

    assert len(train) == 5
    assert len(dev) == 1
    assert {row["author_emotion_label"] for row in train} == set(LABELS)
    assert manifest["counts"]["fit_by_label"]["fear"] == 1
    assert manifest["counts"]["fit_by_source"] == {"nim_v2_llm_judged": 4, "clean77_human": 1}
    assert all(row["author_emotion_label"] not in {"surprise", "disgust"} for row in [*train, *dev])
    nim_row = next(row for row in train if row["document_id"] == "doc-1")
    assert nim_row["evaluation_mode"] == "llm_judged"
    assert nim_row["human_verification"] is False
    assert "<aspect>Гордона</aspect>" in nim_row["marked_text"]
    assert manifest["counts"]["document_overlap"] == 0
    assert manifest["test_reserve_used"] is False
