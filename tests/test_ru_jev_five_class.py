from tools.run_ru_jev_five_class import LABELS, payload


def test_payload_contains_exactly_five_choices_and_exact_aspect_state():
    row = {"document_id": "doc", "text": "Автор осуждает проект."}
    aspect = {
        "aspect_id": "a1", "label": "проект", "aspect_type": "theme",
        "mentions": [{"aspect_quote": "проект", "aspect_span": [15, 21]}],
    }

    result = payload(row, aspect, "ru-jev-v1.3")

    question = result["questions"]["emotion"]
    assert tuple(question["criteria"]) == LABELS
    assert set(question["criteria"]) == {"joy", "sadness", "fear", "anger", "neutral"}
    assert "surprise" not in question["criteria"]
    assert "disgust" not in question["criteria"]
    assert result["state"]["aspect_mentions"] == aspect["mentions"]
    assert result["state"]["document_text"] == row["text"]
