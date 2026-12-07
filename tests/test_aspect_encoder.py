import json

import pytest

from tools.aspect_encoder import LABELS, class_weights, load_examples, mark_mentions, mean_pool


def test_mark_mentions_marks_every_exact_span_from_right_to_left():
    text = "Автор хвалит сад. Сад и второй сад вызывают радость."
    mentions = [
        {"aspect_span": [13, 16], "aspect_quote": "сад"},
        {"aspect_span": [18, 21], "aspect_quote": "Сад"},
        {"aspect_span": [31, 34], "aspect_quote": "сад"},
    ]

    assert mark_mentions(text, mentions) == (
        "Автор хвалит <aspect>сад</aspect>. <aspect>Сад</aspect> и второй "
        "<aspect>сад</aspect> вызывают радость."
    )


@pytest.mark.parametrize(
    "mention",
    [
        {"aspect_span": [0, 4], "aspect_quote": "не сад"},
        {"aspect_span": [-1, 3], "aspect_quote": "сад"},
        {"aspect_span": [0, 99], "aspect_quote": "сад"},
    ],
)
def test_mark_mentions_rejects_inexact_or_invalid_spans(mention):
    with pytest.raises(ValueError):
        mark_mentions("сад", [mention])


def test_mark_mentions_rejects_overlaps_and_empty_mentions():
    with pytest.raises(ValueError, match="overlap"):
        mark_mentions("садик", [
            {"aspect_span": [0, 3], "aspect_quote": "сад"},
            {"aspect_span": [2, 5], "aspect_quote": "дик"},
        ])
    with pytest.raises(ValueError, match="at least one"):
        mark_mentions("сад", [])


class FakeTensor:
    """Small list-backed tensor double; no torch import in the offline suite."""

    def __init__(self, data):
        self.data = data

    def unsqueeze(self, dim):
        assert dim == -1
        return FakeTensor([[[value] for value in row] for row in self.data])

    def __mul__(self, other):
        return FakeTensor([
            [[value * other.data[b][s][0] for value in values] for s, values in enumerate(row)]
            for b, row in enumerate(self.data)
        ])

    def sum(self, dim):
        assert dim == 1
        return FakeTensor([[sum(values) for values in zip(*row)] for row in self.data])

    def clamp_min(self, minimum):
        return FakeTensor([[max(minimum, value) for value in row] for row in self.data])

    def __truediv__(self, other):
        return FakeTensor([
            [value / other.data[b][0] for value in row]
            for b, row in enumerate(self.data)
        ])


def test_mean_pool_averages_only_nonpadding_hidden_states():
    hidden = FakeTensor([
        [[1, 2], [3, 4], [90, 90]],
        [[2, 4], [80, 80], [8, 12]],
    ])
    attention = FakeTensor([[1, 1, 0], [1, 0, 1]])

    pooled = mean_pool(hidden, attention)

    assert pooled.data == [[2.0, 3.0], [5.0, 8.0]]


def test_class_weights_use_only_given_train_labels_and_zero_for_missing_support():
    weights = class_weights(["joy", "joy", "sadness", "neutral"])

    assert LABELS == ("joy", "sadness", "fear", "anger", "surprise", "disgust", "neutral")
    assert weights == pytest.approx({
        "joy": 2 / 7, "sadness": 4 / 7, "fear": 0.0, "anger": 0.0,
        "surprise": 0.0, "disgust": 0.0, "neutral": 4 / 7,
    })


def valid_row():
    text = "Автор радуется саду. Сад прекрасен."
    return {
        "document_id": "invented-offline-doc",
        "aspect_id": "theme.garden",
        "text": text,
        "mentions": [
            {"aspect_span": [15, 19], "aspect_quote": "саду"},
            {"aspect_span": [21, 24], "aspect_quote": "Сад"},
        ],
        "author_emotion_label": "joy",
        "needs_adjudication": False,
        "locked": False,
        "annotator_id": "offline-test-double",
        "verified_at": "2026-01-02T03:04:05Z",
    }


def write_rows(path, rows):
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def test_human_verified_loader_returns_exactly_marked_rows(tmp_path):
    path = tmp_path / "train.jsonl"
    row = valid_row()
    write_rows(path, [row])

    loaded = load_examples(path)

    assert loaded[0]["marked_text"] == (
        "Автор радуется <aspect>саду</aspect>. <aspect>Сад</aspect> прекрасен."
    )
    assert loaded[0]["author_emotion_label"] == "joy"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("locked", True),
        ("needs_adjudication", True),
        ("author_emotion_label", ""),
        ("author_emotion_label", "positive"),
        ("annotator_id", ""),
        ("verified_at", ""),
    ],
)
def test_human_verified_loader_rejects_unusable_rows(tmp_path, field, value):
    path = tmp_path / "bad.jsonl"
    row = valid_row()
    row[field] = value
    write_rows(path, [row])

    with pytest.raises(ValueError):
        load_examples(path)


def test_human_verified_loader_rejects_duplicate_and_cross_split_keys(tmp_path):
    path = tmp_path / "duplicate.jsonl"
    row = valid_row()
    write_rows(path, [row, row.copy()])

    with pytest.raises(ValueError, match="duplicate document.*aspect"):
        load_examples(path)

    write_rows(path, [row])
    with pytest.raises(ValueError, match="cross-split"):
        load_examples(path, forbidden_keys={("invented-offline-doc", "theme.garden")})
