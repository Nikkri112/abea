import logging

from .aggregation import CONFIDENCE_THRESHOLD, aggregate_mentions
from .aspects import Aspect, entity_candidates, find_mentions, sentence_context
from .errors import PipelineError

logger = logging.getLogger(__name__)
SCHEMA_VERSION = "1.0"


def _aspect(document_id: str, text: str, aspect: Aspect, spans: list[tuple[int, int]], client,
            classification_context: str, prompt_profile: str) -> dict:
    mentions = []
    aspect_mentions = [
        {"aspect_span": [start, end], "aspect_quote": text[start:end]}
        for start, end in spans
    ]
    prompt = {} if prompt_profile == "p2" else {"prompt_profile": prompt_profile}
    for start, end in spans:
        opinion_start, opinion_end = sentence_context(text, start, end)
        try:
            if classification_context == "document":
                decision = client.classify(
                    text, aspect.label, aspect.aspect_type, aspect_mentions=aspect_mentions, **prompt,
                )
            else:
                decision = client.classify(
                    text[opinion_start:opinion_end], aspect.label, aspect.aspect_type, **prompt,
                )
        except PipelineError as error:
            error.document_id = document_id
            raise
        mention_id = f"m{len(mentions) + 1:04d}"
        confidence = decision["confidence"]
        mentions.append({
            "mention_id": mention_id,
            "aspect_span": [start, end],
            "aspect_quote": text[start:end],
            "opinion_span": [opinion_start, opinion_end],
            "opinion_quote": text[opinion_start:opinion_end],
            "opinion_span_method": "sentence_context",
            "opinion_span_verified": False,
            "emotion": decision["emotion"],
            "confidence": confidence,
            "low_confidence": confidence < CONFIDENCE_THRESHOLD,
            "source": "systemone",
        })
        logger.debug("Classified document_id=%s aspect_id=%s mention_id=%s", document_id, aspect.aspect_id, mention_id)
    aggregate = aggregate_mentions(mentions)
    return {
        "aspect_id": aspect.aspect_id,
        "label": aspect.label,
        "aspect_type": aspect.aspect_type,
        "status": "mentioned" if mentions else "not_mentioned",
        "emotion": aggregate["dominant_emotion"],
        "confidence": aggregate["dominant_confidence"],
        "mentions": mentions,
        **aggregate,
    }


def analyze_document(document: dict, themes: list[Aspect], entities: list[Aspect], client,
                     classification_context: str = "sentence", dedup_entities: bool = False,
                     prompt_profile: str = "p2") -> dict:
    if classification_context not in {"sentence", "document"}:
        raise PipelineError("invalid_config", "classification_context must be sentence or document.")
    if prompt_profile not in {"p2", "p3-document"}:
        raise PipelineError("invalid_config", "prompt_profile must be p2 or p3-document.")
    document_id = document["document_id"]
    text = document["text"]
    aspects = []
    for aspect in themes:
        aspects.append(_aspect(
            document_id, text, aspect, find_mentions(text, aspect), client, classification_context,
            prompt_profile,
        ))
    for aspect, spans in entity_candidates(text, entities, dedup_entities):
        aspects.append(_aspect(
            document_id, text, aspect, spans, client, classification_context, prompt_profile,
        ))
    result = {
        "schema_version": SCHEMA_VERSION,
        "document_id": document_id,
        "text": text,
        "language": "ru",
        "model": client.model,
        "aspects": aspects,
        "errors": [],
    }
    if "source" in document:
        result["source"] = document["source"]
    return result
