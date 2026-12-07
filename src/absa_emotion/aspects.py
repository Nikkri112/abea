import json
import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

from .errors import PipelineError


@dataclass(frozen=True)
class Aspect:
    aspect_id: str
    label: str
    aspect_type: str
    mentions: tuple[str, ...]


def _normalized(text: str, with_offsets: bool = False):
    parts = []
    offsets = []
    index = 0
    while index < len(text):
        end = index + 1
        while end < len(text) and unicodedata.combining(text[end]):
            end += 1
        value = unicodedata.normalize("NFKC", text[index:end]).casefold()
        parts.append(value)
        offsets.extend([(index, end)] * len(value))
        index = end
    normalized = "".join(parts)
    return (normalized, offsets) if with_offsets else normalized


def find_mentions(text: str, aspect: Aspect) -> list[tuple[int, int]]:
    normalized, offsets = _normalized(text, True)
    matches = []
    for phrase in aspect.mentions:
        words = _normalized(phrase).split()
        if not words:
            continue
        pattern = r"(?<!\w)" + r"\s+".join(map(re.escape, words)) + r"(?!\w)"
        for match in re.finditer(pattern, normalized):
            start = offsets[match.start()][0]
            end = offsets[match.end() - 1][1]
            matches.append((start, end))
    selected = []
    end = -1
    for start, finish in sorted(set(matches), key=lambda span: (span[0], -span[1])):
        if start >= end:
            selected.append((start, finish))
            end = finish
    return selected


def entity_candidates(text: str, entities: list[Aspect], dedup_entities: bool = False,
                      ) -> list[tuple[Aspect, list[tuple[int, int]]]]:
    """Return mentioned entity aspects and exact spans, optionally collapsing source duplicates."""
    candidates = [(aspect, find_mentions(text, aspect)) for aspect in entities]
    candidates = [(aspect, spans) for aspect, spans in candidates if spans]
    if not dedup_entities:
        return candidates

    groups = {}
    for index, (aspect, spans) in enumerate(candidates):
        source = aspect.aspect_id.split("-", 1)[0]
        if aspect.aspect_type != "entity" or source not in {"cabsar", "ruopinionne"}:
            continue
        surfaces = {
            " ".join(unicodedata.normalize("NFKC", text[start:end]).split()).casefold()
            for start, end in spans
        }
        if len(surfaces) == 1 and (surface := surfaces.pop()):
            groups.setdefault(surface, []).append(index)

    merged_spans, collapsed = {}, set()
    for group in groups.values():
        sources = {candidates[index][0].aspect_id.split("-", 1)[0] for index in group}
        if len(group) != 2 or sources != {"cabsar", "ruopinionne"}:
            continue
        preferred = next(index for index in group if candidates[index][0].aspect_id.startswith("cabsar-"))
        duplicate = next(index for index in group if index != preferred)
        merged_spans[preferred] = sorted(set(candidates[preferred][1] + candidates[duplicate][1]))
        collapsed.add(duplicate)
    return [
        (aspect, merged_spans.get(index, spans))
        for index, (aspect, spans) in enumerate(candidates) if index not in collapsed
    ]


def sentence_context(text: str, start: int, end: int) -> tuple[int, int]:
    """Approximate opinion evidence by the original sentence containing a mention."""
    boundaries = []
    sentence_start = 0
    for match in re.finditer(r'[.!?…]+["”»)\]]*(?=\s|$)|\r\n?|\n', text):
        boundaries.append((sentence_start, match.end()))
        sentence_start = match.end()
    boundaries.append((sentence_start, len(text)))
    for left, right in boundaries:
        while left < right and text[left].isspace():
            left += 1
        while right > left and text[right - 1].isspace():
            right -= 1
        if left <= start and end <= right:
            return left, right
    raise ValueError("Mention span is outside the document")


def _load_records(path: Path, expected_type: str, optional: bool = False) -> list[Aspect]:
    if optional and not path.exists():
        return []
    try:
        with path.open(encoding="utf-8-sig") as stream:
            payload = json.load(stream)
    except (OSError, json.JSONDecodeError):
        raise PipelineError("invalid_config", f"Cannot load aspect config: {path}") from None
    records = payload.get("records", payload.get("aspects")) if isinstance(payload, dict) else None
    if not isinstance(records, list):
        raise PipelineError("invalid_config", f"Aspect config has no records list: {path}")
    aspects = []
    for record in records:
        if not isinstance(record, dict):
            raise PipelineError("invalid_config", f"Aspect record must be an object: {path}")
        aspect_type = record.get("aspect_type", record.get("type"))
        if aspect_type != expected_type:
            continue
        mentions = record.get("mentions")
        if not all(isinstance(record.get(key), str) and record[key] for key in ("aspect_id", "label")) \
                or not isinstance(mentions, list) or not mentions \
                or not all(isinstance(mention, str) and mention for mention in mentions):
            raise PipelineError("invalid_config", f"Invalid aspect record in {path}")
        aspects.append(Aspect(record["aspect_id"], record["label"], aspect_type, tuple(mentions)))
    return aspects


def load_aspects(theme_path: str | Path, entity_path: str | Path) -> tuple[list[Aspect], list[Aspect]]:
    themes = _load_records(Path(theme_path), "theme")
    entities = _load_records(Path(entity_path), "entity", optional=True)
    ids = [aspect.aspect_id for aspect in themes + entities]
    if len(ids) != len(set(ids)):
        raise PipelineError("invalid_config", "Aspect IDs must be unique.")
    return themes, entities
