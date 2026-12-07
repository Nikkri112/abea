import pytest

from absa_emotion.aggregation import aggregate_mentions


def test_majority_and_deterministic_tie_break():
    majority = aggregate_mentions([
        {"emotion": "anger", "confidence": 0.7},
        {"emotion": "joy", "confidence": 0.8},
        {"emotion": "anger", "confidence": 0.6},
    ])
    assert majority == {
        "dominant_emotion": "anger",
        "dominant_confidence": pytest.approx(0.65),
        "aggregation_rule": "majority",
        "tie_break": "count>confidence_sum>taxonomy>text_order",
        "low_confidence": False,
    }

    confidence_tie = aggregate_mentions([
        {"emotion": "joy", "confidence": 0.7},
        {"emotion": "anger", "confidence": 0.8},
    ])
    assert confidence_tie["dominant_emotion"] == "anger"
    taxonomy_tie = aggregate_mentions([
        {"emotion": "anger", "confidence": 0.7},
        {"emotion": "joy", "confidence": 0.7},
    ])
    assert taxonomy_tie["dominant_emotion"] == "joy"
