from collections import Counter
from math import fsum

EMOTIONS = ("joy", "sadness", "fear", "anger", "surprise", "disgust", "neutral")
CONFIDENCE_THRESHOLD = 0.60
TIE_BREAK = "count>confidence_sum>taxonomy>text_order"


def aggregate_mentions(mentions: list[dict]) -> dict:
    if not mentions:
        return {
            "dominant_emotion": None,
            "dominant_confidence": None,
            "aggregation_rule": "majority",
            "tie_break": TIE_BREAK,
            "low_confidence": False,
        }
    counts = Counter(mention["emotion"] for mention in mentions)
    confidence_sums = {
        emotion: fsum(mention["confidence"] for mention in mentions if mention["emotion"] == emotion)
        for emotion in counts
    }
    first_positions = {emotion: EMOTIONS.index(emotion) for emotion in counts}
    winner = min(counts, key=lambda emotion: (-counts[emotion], -confidence_sums[emotion], first_positions[emotion]))
    confidence = confidence_sums[winner] / counts[winner]
    return {
        "dominant_emotion": winner,
        "dominant_confidence": confidence,
        "aggregation_rule": "majority",
        "tie_break": TIE_BREAK,
        "low_confidence": confidence < CONFIDENCE_THRESHOLD,
    }
