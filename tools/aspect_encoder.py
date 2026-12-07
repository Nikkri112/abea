"""Data validation and aspect marking for the research-only encoder trainer."""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

LABELS = ("joy", "sadness", "fear", "anger", "surprise", "disgust", "neutral")


def mark_mentions(text: str, mentions: list[dict]) -> str:
    """Validate exact character spans and mark every target aspect mention."""
    if not isinstance(text, str) or not text:
        raise ValueError("document text must be a non-empty string")
    if not mentions:
        raise ValueError("at least one aspect mention is required")
    spans = []
    for mention in mentions:
        try:
            start, end = mention["aspect_span"]
            quote = mention["aspect_quote"]
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError("mention requires aspect_span and aspect_quote") from error
        if (
            type(start) is not int or type(end) is not int
            or not 0 <= start < end <= len(text)
            or not isinstance(quote, str) or not quote
            or text[start:end] != quote
        ):
            raise ValueError(f"inexact aspect span or quote: {mention!r}")
        spans.append((start, end, quote))
    ordered = sorted(spans)
    for previous, current in zip(ordered, ordered[1:]):
        if current[0] < previous[1]:
            raise ValueError("aspect mentions must not overlap")
    marked = text
    for start, end, quote in sorted(spans, reverse=True):
        marked = marked[:start] + f"<aspect>{quote}</aspect>" + marked[end:]
    return marked


def mean_pool(hidden_states, attention_mask):
    """Mean-pool the sequence axis without including padding positions."""
    mask = attention_mask.unsqueeze(-1)
    summed = (hidden_states * mask).sum(dim=1)
    return summed / mask.sum(dim=1).clamp_min(1)


def class_weights(train_labels: list[str]) -> dict[str, float]:
    """Compute balanced weights from train labels only; absent classes get zero."""
    if not train_labels or any(label not in LABELS for label in train_labels):
        raise ValueError("class weights require non-empty canonical train labels")
    support = Counter(train_labels)
    total = len(train_labels)
    return {
        label: total / (len(LABELS) * support[label]) if support[label] else 0.0
        for label in LABELS
    }


def validate_examples(rows, *, require_human=True, forbidden_keys=frozenset()) -> list[dict]:
    """Validate prepared rows; only the explicit invented smoke may omit human fields."""
    if not rows:
        raise ValueError("example split must not be empty")
    loaded, seen = [], set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("each example must be a JSON object")
        key = row.get("document_id"), row.get("aspect_id")
        if not all(isinstance(value, str) and value for value in key):
            raise ValueError("document_id and aspect_id are required")
        if key in seen:
            raise ValueError(f"duplicate document×aspect key: {key}")
        if key in forbidden_keys:
            raise ValueError(f"cross-split document×aspect key: {key}")
        seen.add(key)
        if row.get("locked") is not False:
            raise ValueError(f"locked or missing locked flag is forbidden: {key}")
        if row.get("needs_adjudication") is not False:
            raise ValueError(f"adjudication rows are not training gold: {key}")
        if row.get("author_emotion_label") not in LABELS:
            raise ValueError(f"missing or non-canonical author emotion label: {key}")
        if require_human and any(
            not isinstance(row.get(field), str) or not row[field].strip()
            for field in ("annotator_id", "verified_at")
        ):
            raise ValueError(f"human verification is incomplete: {key}")
        loaded.append({**row, "marked_text": mark_mentions(row.get("text"), row.get("mentions"))})
    return loaded


def load_examples(path, *, forbidden_keys=frozenset()) -> list[dict]:
    """Load human-verified train/dev rows with fail-fast split and label guards."""
    rows = [
        json.loads(line)
        for line in Path(path).read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    ]
    return validate_examples(rows, forbidden_keys=forbidden_keys)
