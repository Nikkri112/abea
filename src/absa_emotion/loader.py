import csv
import json
from pathlib import Path

from .errors import PipelineError
from .language import ensure_russian


def _document(row: object, location: str) -> dict:
    if not isinstance(row, dict):
        raise PipelineError("invalid_input", f"{location}: expected an object.")
    document_id = row.get("document_id")
    text = row.get("text")
    if not isinstance(document_id, str) or not document_id.strip():
        raise PipelineError("invalid_input", f"{location}: document_id must be a non-empty string.")
    if not isinstance(text, str) or not text.strip():
        raise PipelineError("invalid_input", f"{location}: text must be a non-empty string.", document_id)
    if "language" in row and row["language"] != "ru":
        raise PipelineError("unsupported_language", f"{location}: language must be 'ru'.", document_id)
    if "source" in row and not isinstance(row["source"], str):
        raise PipelineError("invalid_input", f"{location}: source must be a string.", document_id)
    ensure_russian(text, document_id)
    return row


def load_documents(path: str | Path) -> list[dict]:
    path = Path(path)
    try:
        if path.suffix.casefold() == ".jsonl":
            with path.open(encoding="utf-8-sig") as stream:
                documents = [
                    _document(json.loads(line), f"line {number}")
                    for number, line in enumerate(stream, 1)
                    if line.strip()
                ]
        elif path.suffix.casefold() == ".csv":
            with path.open(encoding="utf-8-sig", newline="") as stream:
                documents = [_document(row, f"row {number}") for number, row in enumerate(csv.DictReader(stream), 2)]
        else:
            raise PipelineError("invalid_input", "Input extension must be .jsonl or .csv.")
    except json.JSONDecodeError as error:
        raise PipelineError("invalid_input", f"Malformed JSON at line {error.lineno}.") from None
    except OSError as error:
        raise PipelineError("io_error", f"Cannot read input: {path}") from None
    if not documents:
        raise PipelineError("invalid_input", "Input contains no documents.")
    return documents
