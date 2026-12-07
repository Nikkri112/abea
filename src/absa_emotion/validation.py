import json
from functools import lru_cache
from pathlib import Path

from jsonschema import Draft202012Validator

from .aggregation import CONFIDENCE_THRESHOLD
from .errors import PipelineError


@lru_cache
def _validator() -> Draft202012Validator:
    path = Path(__file__).resolve().parents[2] / "schemas" / "output.schema.json"
    with path.open(encoding="utf-8") as stream:
        return Draft202012Validator(json.load(stream))


def validate_result(document: dict) -> None:
    errors = sorted(_validator().iter_errors(document), key=lambda error: list(error.absolute_path))
    if errors:
        location = ".".join(map(str, errors[0].absolute_path)) or "document"
        raise PipelineError("schema_validation_failed", f"Output schema violation at {location}.")
    for aspect in document["aspects"]:
        for mention in aspect["mentions"]:
            aspect_start, aspect_end = mention["aspect_span"]
            opinion_start, opinion_end = mention["opinion_span"]
            valid = (
                0 <= aspect_start < aspect_end <= len(document["text"])
                and 0 <= opinion_start <= aspect_start
                and aspect_end <= opinion_end <= len(document["text"])
                and document["text"][aspect_start:aspect_end] == mention["aspect_quote"]
                and document["text"][opinion_start:opinion_end] == mention["opinion_quote"]
            )
            if not valid:
                raise PipelineError("invalid_provenance", "Mention offsets or quotes do not match original text.", document["document_id"])
            if mention["low_confidence"] != (mention["confidence"] < CONFIDENCE_THRESHOLD):
                raise PipelineError("schema_validation_failed", "Mention low_confidence is inconsistent.")
        confidence = aspect["dominant_confidence"]
        if aspect["emotion"] != aspect["dominant_emotion"] or aspect["confidence"] != confidence:
            raise PipelineError("schema_validation_failed", "Aspect aggregate aliases are inconsistent.")
        if aspect["low_confidence"] != (confidence is not None and confidence < CONFIDENCE_THRESHOLD):
            raise PipelineError("schema_validation_failed", "Aspect low_confidence is inconsistent.")
