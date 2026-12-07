"""Standalone, stdlib-only two-stage NVIDIA NIM annotation CLI."""

from __future__ import annotations

import argparse
import csv
import hashlib
import http.client
import json
import os
import random
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

BASE_URL = "https://integrate.api.nvidia.com/v1/chat/completions"
MODELS_URL = BASE_URL.rsplit("/", 2)[0] + "/models"
DEFAULT_MODEL = "nvidia/nemotron-3-ultra-550b-a55b"
EMOTIONS = ("joy", "sadness", "fear", "anger", "surprise", "disgust", "neutral")
INPUT_FIELDS = ("document_id", "text", "aspect_id", "label", "aspect_type", "mentions", "evidence")
OUTPUT_FIELDS = (
    "author_emotion_label", "aspect_valid", "aspect_review_note", "annotator_id", "verified_at",
    "needs_adjudication", "locked", "second_annotator_id", "agreed", "human_notes",
)


class AnnotationError(ValueError):
    pass


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def json_line(value):
    return (canonical(value) + "\n").encode("utf-8")


def file_hash(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_input(path):
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        fields = tuple(reader.fieldnames or ())
        rows = list(reader)
    missing = [field for field in INPUT_FIELDS[:5] if field not in fields]
    if any(not any(alias in fields for alias in aliases)
           for aliases in (("mentions", "aspect_mentions"), ("evidence", "sentence_evidence"))):
        missing.append("mentions|aspect_mentions and evidence|sentence_evidence")
    if missing or len(fields) != len(set(fields)):
        raise AnnotationError(f"invalid input CSV fields; missing={missing}, duplicate fields forbidden")
    keys = [(row["document_id"], row["aspect_id"]) for row in rows]
    if len(keys) != len(set(keys)):
        raise AnnotationError("duplicate (document_id, aspect_id) input key")
    if any(not row["document_id"] or not row["aspect_id"] or not row["text"] for row in rows):
        raise AnnotationError("document_id, aspect_id and text must be non-empty")
    return fields, rows


def select_rows(rows, limit):
    if limit is not None and limit <= 0:
        raise AnnotationError("--limit must be positive")
    return rows[:limit] if limit is not None else rows


def prompt_row(row):
    normalized = {field: row[field] for field in INPUT_FIELDS[:5]}
    for field, alias in (("mentions", "aspect_mentions"), ("evidence", "sentence_evidence")):
        normalized[field] = row[field] if field in row else row[alias]
    return normalized


def build_payload(row, model, stage, max_tokens=1024, enable_thinking=False):
    if stage == "aspect_valid":
        instruction = (
            "Validate the candidate aspect in the document. Return only one JSON object with exactly "
            "aspect_valid (accepted, rejected, or needs_review) and review_notes (string). "
            "Use rejected for an incorrect aspect, not for a neutral emotion."
        )
    else:
        instruction = (
            "Classify the author's/editor's emotion toward the candidate aspect, not a participant's emotion. "
            "Return only one JSON object with exactly author_emotion_label (joy, sadness, fear, anger, "
            "surprise, disgust, neutral, or an empty string), needs_review (boolean), and review_notes "
            "(string). IMPORTANT: if the text contains no explicit authorial emotion toward the aspect, "
            "that IS the label neutral: set author_emotion_label=neutral and needs_review=false. "
            "Do not use an empty label or needs_review merely because the text is factual or emotionally flat. "
            "Set needs_review=true with an empty label only when the aspect itself is invalid or the text is "
            "genuinely contradictory between two different emotions. Emotions of participants, quoted people "
            "and the negativity of the event are never the author's emotion."
        )
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": instruction},
            {"role": "user", "content": canonical(prompt_row(row))},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0,
        "max_tokens": max_tokens,
    }
    if not enable_thinking:
        # Reasoning models otherwise spend the whole timeout budget on hidden thinking.
        payload["chat_template_kwargs"] = {"enable_thinking": False}
    return payload


def message_text(message):
    content = message.get("content")
    if isinstance(content, str) and content.strip():
        return content
    if isinstance(content, list):
        text = "".join(
            part.get("text", "") for part in content
            if isinstance(part, dict) and part.get("type") == "text" and isinstance(part.get("text"), str)
        )
        if text.strip():
            return text
    reasoning = message.get("reasoning_content")
    if isinstance(reasoning, str) and reasoning.strip():
        marker = "<|close|" + "think" + "<|sep|>"
        if marker in reasoning:
            return reasoning.rsplit(marker, 1)[1].strip()
        for key in ('{"aspect_valid"', '{"author_emotion_label"'):
            index = reasoning.rfind(key)
            if index >= 0:
                return reasoning[index:]
    raise AnnotationError("chat response has no final textual answer")


def parse_response(raw, stage):
    envelope = json.loads(raw)
    choices = envelope.get("choices")
    if not isinstance(choices, list) or len(choices) != 1:
        raise AnnotationError("chat response must contain exactly one choice")
    message = choices[0].get("message", {})
    if not isinstance(message, dict):
        raise AnnotationError("chat response message must be an object")
    answer = json.loads(message_text(message))
    if not isinstance(answer, dict):
        raise AnnotationError("stage response must be a JSON object")
    if stage == "aspect_valid":
        if set(answer) != {"aspect_valid", "review_notes"} or not isinstance(answer["review_notes"], str):
            raise AnnotationError("invalid aspect response schema")
        if answer["aspect_valid"] not in {"accepted", "rejected", "needs_review"}:
            raise AnnotationError("invalid aspect_valid value")
    else:
        if set(answer) != {"author_emotion_label", "needs_review", "review_notes"}:
            raise AnnotationError("invalid emotion response schema")
        if not isinstance(answer["needs_review"], bool) or not isinstance(answer["review_notes"], str):
            raise AnnotationError("invalid emotion response field types")
        label = answer["author_emotion_label"]
        if label not in {*EMOTIONS, ""} or (not answer["needs_review"] and label not in EMOTIONS):
            raise AnnotationError("invalid author_emotion_label value")
    return answer


def redact(value, api_key):
    return str(value).replace(api_key, "[REDACTED]")


def pace_request(qps, last_request):
    if qps > 0:
        if last_request[0] is not None:
            delay = 1.0 / qps - (time.monotonic() - last_request[0])
            if delay > 0:
                time.sleep(delay)
        last_request[0] = time.monotonic()


def request_stage(row, model, stage, api_key, timeout, qps, last_request, raw_stream, error_stream, retries=3,
                  max_tokens=1024, enable_thinking=False):
    payload = build_payload(row, model, stage, max_tokens, enable_thinking)
    base = {"document_id": row["document_id"], "aspect_id": row["aspect_id"], "stage": stage, "request": payload}
    for attempt in range(1, retries + 1):
        raw = None
        status = None
        retryable = False
        error = None
        try:
            pace_request(qps, last_request)
            request = Request(
                BASE_URL,
                data=canonical(payload).encode("utf-8"),
                headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
                method="POST",
            )
            with urlopen(request, timeout=timeout) as response:
                raw = response.read()
            answer = parse_response(raw, stage)
        except HTTPError as caught:
            raw = caught.read()
            status = caught.code
            retryable = caught.code == 429 or caught.code >= 500
            error = f"HTTP {caught.code}: {caught.reason}"
        except (OSError, http.client.HTTPException) as caught:
            retryable = True
            error = f"{type(caught).__name__}: {caught}"
        except (ValueError, KeyError, TypeError) as caught:
            error = f"{type(caught).__name__}: {caught}"
        record = {
            **base, "attempt": attempt, "status": status,
            "raw_response": redact(raw.decode("utf-8", errors="replace"), api_key) if raw is not None else None,
        }
        if error is not None:
            record["error"] = redact(error, api_key)
        raw_stream.write(json_line(record))
        raw_stream.flush()
        if error is None:
            return answer
        error_stream.write(json_line(record))
        error_stream.flush()
        if not retryable or attempt == retries:
            raise AnnotationError(f"{stage} failed after {attempt} attempt(s): {record['error']}")
        time.sleep(2 ** (attempt - 1) + random.uniform(0, 0.25))


def annotate_row(row, model, api_key, timeout, qps, last_request, raw_stream, error_stream, retries=3,
                max_tokens=1024, enable_thinking=False):
    aspect = request_stage(row, model, "aspect_valid", api_key, timeout, qps, last_request, raw_stream,
                           error_stream, retries, max_tokens, enable_thinking)
    emotion = request_stage(row, model, "author_emotion", api_key, timeout, qps, last_request, raw_stream,
                            error_stream, retries, max_tokens, enable_thinking)
    needs_adjudication = aspect["aspect_valid"] == "needs_review" or emotion["needs_review"]
    label = emotion["author_emotion_label"]
    if aspect["aspect_valid"] == "rejected":
        # A rejected aspect carries no emotion at all; it is not a neutral aspect.
        label = ""
        needs_adjudication = False
    elif needs_adjudication:
        label = ""
    notes = "; ".join(note for note in (aspect["review_notes"], emotion["review_notes"]) if note)
    return {
        **row,
        "author_emotion_label": label,
        "aspect_valid": aspect["aspect_valid"],
        "aspect_review_note": notes,
        "annotator_id": f"nim:{model}",
        "verified_at": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "needs_adjudication": needs_adjudication,
        "locked": False,
        "second_annotator_id": "",
        "agreed": "",
        "human_notes": "",
    }


def write_checkpoint(path, input_sha256, model, annotations):
    # ponytail: whole-state checkpoint; use append-only rows if very large inputs make rewrites measurable.
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes((canonical({
        "input_sha256": input_sha256, "model": model, "base_url": BASE_URL, "annotations": annotations,
    }) + "\n").encode("utf-8"))
    os.replace(temporary, path)


def load_checkpoint(path, input_sha256, model):
    if not path.exists():
        return []
    state = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(state, dict) or set(state) != {"input_sha256", "model", "base_url", "annotations"}:
        raise AnnotationError("invalid checkpoint schema")
    if state["input_sha256"] != input_sha256 or state["model"] != model or state["base_url"] != BASE_URL:
        raise AnnotationError("checkpoint input hash, model, or base URL differs")
    if not isinstance(state["annotations"], list):
        raise AnnotationError("checkpoint annotations must be a list")
    keys = [(row["document_id"], row["aspect_id"]) for row in state["annotations"]]
    if len(keys) != len(set(keys)):
        raise AnnotationError("checkpoint contains duplicate aspect keys")
    return state["annotations"]


def write_outputs(output, input_path, input_sha256, model, annotations, selected_rows, resumed_rows,
                  input_fields, input_count, failed_rows=()):
    output = Path(output)
    annotated_path = output / "annotated.csv"
    output_fields = tuple(input_fields) + tuple(field for field in OUTPUT_FIELDS if field not in input_fields)
    with annotated_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=output_fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(annotations)
    annotations_path = output / "annotations.jsonl"
    annotations_path.write_bytes(b"".join(json_line(row) for row in annotations))
    distribution = {emotion: 0 for emotion in EMOTIONS}
    for row in annotations:
        if row["author_emotion_label"] in distribution:
            distribution[row["author_emotion_label"]] += 1
    names = ("annotated.csv", "annotations.jsonl", "raw-responses.jsonl", "errors.jsonl", "checkpoint.json")
    manifest = {
        "model": model,
        "base_url": BASE_URL,
        "input": str(Path(input_path).resolve()),
        "input_sha256": input_sha256,
        "output_sha256": {name: file_hash(output / name) for name in names if (output / name).exists()},
        "counts": {
            "input_rows": input_count, "selected_rows": selected_rows,
            "completed_rows": len(annotations), "resumed_rows": resumed_rows,
            "failed_rows": len(failed_rows),
        },
        "failed_rows": list(failed_rows),
        "class_distribution": distribution,
        "evaluation_mode": "llm_judged",
        "human_verification": False,
        "agreement": "NOT_AVAILABLE",
    }
    (output / "manifest.json").write_bytes((json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode())
    return manifest


def run(args, api_key):
    input_path = Path(args.input)
    input_sha256 = file_hash(input_path)
    input_fields, input_rows = read_input(input_path)
    rows = select_rows(input_rows, args.limit)
    output = Path(args.output_dir)
    output.mkdir(parents=True, exist_ok=True)
    completed = {
        (row["document_id"], row["aspect_id"]): row
        for row in load_checkpoint(output / "checkpoint.json", input_sha256, args.model)
    }
    resumed_rows = sum((row["document_id"], row["aspect_id"]) in completed for row in rows)
    (output / "raw-responses.jsonl").touch()
    (output / "errors.jsonl").touch()
    last_request = [None]
    failed_rows = []
    with (output / "raw-responses.jsonl").open("ab") as raw_stream, (output / "errors.jsonl").open("ab") as error_stream:
        for row in rows:
            key = row["document_id"], row["aspect_id"]
            if key in completed:
                continue
            try:
                completed[key] = annotate_row(
                    row, args.model, api_key, args.timeout, args.qps, last_request, raw_stream, error_stream,
                    args.retries, args.max_tokens, args.enable_thinking,
                )
            except (AnnotationError, OSError, ValueError, KeyError, TypeError) as error:
                if args.fallback_model:
                    try:
                        completed[key] = annotate_row(
                            row, args.fallback_model, api_key, args.timeout, args.qps, last_request, raw_stream,
                            error_stream, args.retries, args.max_tokens, args.enable_thinking,
                        )
                    except (AnnotationError, OSError, ValueError, KeyError, TypeError) as fallback_error:
                        error = fallback_error
                    else:
                        error = None
                if error is not None:
                    # One bad row must not discard the rest of the batch: keep going and retry it on resume.
                    # The failing attempt itself is already recorded in errors.jsonl by request_stage.
                    failed_rows.append({"document_id": key[0], "aspect_id": key[1], "error": str(error)})
                    continue
            checkpoint_rows = [
                completed[(item["document_id"], item["aspect_id"])] for item in input_rows
                if (item["document_id"], item["aspect_id"]) in completed
            ]
            write_checkpoint(output / "checkpoint.json", input_sha256, args.model, checkpoint_rows)
    if failed_rows:
        (output / "failed-rows.jsonl").write_bytes(b"".join(json_line(item) for item in failed_rows))
    annotations = [completed[(row["document_id"], row["aspect_id"])] for row in rows
                   if (row["document_id"], row["aspect_id"]) in completed]
    return write_outputs(
        output, input_path, input_sha256, args.model, annotations, len(rows), resumed_rows,
        input_fields, len(input_rows), failed_rows,
    )


def dry_run(args):
    _, input_rows = read_input(args.input)
    rows = select_rows(input_rows, args.limit)
    return {
        "status": "DRY_RUN", "model": args.model, "base_url": BASE_URL,
        "input_sha256": file_hash(args.input),
        "rows": [{
            "document_id": row["document_id"], "aspect_id": row["aspect_id"],
            "requests": [build_payload(row, args.model, "aspect_valid"),
                         build_payload(row, args.model, "author_emotion")],
        } for row in rows],
    }


def list_models(api_key, timeout):
    request = Request(MODELS_URL, headers={"Authorization": f"Bearer {api_key}", "Accept": "application/json"})
    with urlopen(request, timeout=timeout) as response:
        payload = json.loads(response.read())
    if not isinstance(payload.get("data"), list) or any(
        not isinstance(item, dict) or not isinstance(item.get("id"), str) for item in payload["data"]
    ):
        raise AnnotationError("invalid models response schema")
    return sorted(item["id"] for item in payload["data"])


def validate_args(args):
    if args.timeout <= 0 or args.qps < 0:
        raise AnnotationError("--timeout must be positive and --qps must be non-negative")
    if args.workers != 1:
        raise AnnotationError("only sequential --workers 1 is supported")
    if not 1 <= args.retries <= 10:
        raise AnnotationError("--retries must be in [1, 10]")
    if not 1 <= args.max_tokens <= 32768:
        raise AnnotationError("--max-tokens must be in [1, 32768]")
    if not args.model:
        raise AnnotationError("--model must be non-empty")
    if args.fallback_model and args.fallback_model == args.model:
        raise AnnotationError("--fallback-model must differ from --model")
    if args.dry_run and args.list_models:
        raise AnnotationError("--dry-run and --list-models are mutually exclusive")


def make_parser():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, default=Path("annotation-blind.csv"))
    parser.add_argument("--output-dir", type=Path, default=Path("nim-annotations"))
    parser.add_argument("--model", default=os.environ.get("NVIDIA_MODEL", DEFAULT_MODEL))
    parser.add_argument("--timeout", type=float, default=120.0)
    parser.add_argument("--qps", type=float, default=1.0)
    parser.add_argument("--retries", type=int, default=3)
    parser.add_argument("--max-tokens", type=int, default=1024)
    parser.add_argument("--enable-thinking", action="store_true",
                        help="keep model reasoning enabled (default: disabled to avoid timeouts)")
    parser.add_argument("--fallback-model", default=os.environ.get("NVIDIA_FALLBACK_MODEL", ""),
                        help="optional second model for rows that keep failing")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--limit", type=int)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--list-models", action="store_true")
    return parser


def main(argv=None):
    args = make_parser().parse_args(argv)
    api_key = os.environ.get("NVIDIA_API_KEY") or os.environ.get("NGC_API_KEY")
    if not args.dry_run and not api_key:
        print(canonical({"status": "ERROR", "error": {"code": "missing_api_key",
                       "message": "Set NVIDIA_API_KEY (or NGC_API_KEY) in the environment."}}), file=sys.stderr)
        return 1
    try:
        validate_args(args)
        if args.list_models:
            print(canonical({"status": "COMPLETE", "models": list_models(api_key, args.timeout)}))
            return 0
        if args.dry_run:
            print(canonical(dry_run(args)))
            return 0
        manifest = run(args, api_key)
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as error:
        message = f"{type(error).__name__}: {error}"
        print(canonical({"status": "ERROR", "error": {"code": "annotation_error",
                       "message": redact(message, api_key) if api_key else message}}), file=sys.stderr)
        return 1
    failed = manifest["counts"]["failed_rows"]
    print(canonical({
        "status": "COMPLETE" if not failed else "INCOMPLETE",
        "counts": manifest["counts"],
        "failed_rows": manifest.get("failed_rows", []),
        "hint": "Re-run the same command to retry failed rows; completed rows are skipped via checkpoint."
                if failed else "",
    }))
    return 0 if not failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
