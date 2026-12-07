import csv
import json
from pathlib import Path

from .errors import PipelineError

CSV_FIELDS = [
    "schema_version", "doc_id", "aspect_id", "label", "aspect_type", "status", "mention_id",
    "aspect_start", "aspect_end", "aspect_quote", "opinion_start", "opinion_end", "opinion_quote",
    "opinion_span_method", "opinion_span_verified", "emotion", "confidence", "low_confidence",
    "dominant_emotion", "dominant_confidence",
]


def write_jsonl(documents: list[dict], path: str | Path) -> None:
    path = Path(path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="\n") as stream:
            for document in documents:
                stream.write(json.dumps(document, ensure_ascii=False, separators=(",", ":")) + "\n")
    except OSError:
        raise PipelineError("io_error", f"Cannot write JSONL output: {path}") from None


def write_csv(documents: list[dict], path: str | Path) -> None:
    path = Path(path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=CSV_FIELDS, lineterminator="\n")
            writer.writeheader()
            for document in documents:
                for aspect in document["aspects"]:
                    for mention in aspect["mentions"]:
                        writer.writerow({
                            "schema_version": document["schema_version"],
                            "doc_id": document["document_id"],
                            "aspect_id": aspect["aspect_id"],
                            "label": aspect["label"],
                            "aspect_type": aspect["aspect_type"],
                            "status": aspect["status"],
                            "mention_id": mention["mention_id"],
                            "aspect_start": mention["aspect_span"][0],
                            "aspect_end": mention["aspect_span"][1],
                            "aspect_quote": mention["aspect_quote"],
                            "opinion_start": mention["opinion_span"][0],
                            "opinion_end": mention["opinion_span"][1],
                            "opinion_quote": mention["opinion_quote"],
                            "opinion_span_method": mention["opinion_span_method"],
                            "opinion_span_verified": mention["opinion_span_verified"],
                            "emotion": mention["emotion"],
                            "confidence": mention["confidence"],
                            "low_confidence": mention["low_confidence"],
                            "dominant_emotion": aspect["dominant_emotion"],
                            "dominant_confidence": aspect["dominant_confidence"],
                        })
    except OSError:
        raise PipelineError("io_error", f"Cannot write CSV output: {path}") from None
