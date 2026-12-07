"""Autonomous three-model jury for the 24-row Go auxiliary quality sample."""

from __future__ import annotations

import argparse
import csv
import hashlib
import http.client
import json
import sys
import time
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.evaluate_go_quality_review import evaluate_quality_review

Q4_MODEL = "nimble:9b-q4_K_M"
Q8_MODEL = "nimble:9b"
RU_JEV_MODEL = "ru-jev-v1.3"
RU_JEV_REVISION = "526577b4d3643b6c4796f753d76b8a197d7868b7"
RU_SERVER_REVISION = "6dc3c2d2d5597b7de8e60d78ee6c4d063385fcce"
PROMPT_SEMANTICS = "emotion_present"
OLLAMA_ENDPOINT = "http://127.0.0.1:11434"
RU_JEV_ENDPOINT = "http://127.0.0.1:8765"
EXPECTED_DIGESTS = {
    Q4_MODEL: "d99f22c363cea449151cc473887de081b98ca98e8a29b1a8710e09da916f2c79",
    Q8_MODEL: "6aa3fde96874d5d9f03306e795016e232610aaa5f19efcb107bf9311c712ccd9",
}
ANSWER_FIELDS = {"source_id", "label_correct", "translation_ok"}
VOTE_FIELDS = ("label_correct", "translation_ok")
LLM_CSV_FIELDS = (
    "source_id", "ru_text", "english_text", "source_label",
    "llm_label_correct", "llm_translation_ok", "llm_notes",
    "evaluation_mode", "needs_review",
)
DEFAULT_ROOT = Path(r"C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary")
LABEL_DEFINITIONS = {
    "joy": "joy, happiness, amusement, approval or satisfaction",
    "sadness": "sadness, grief, disappointment or loneliness",
    "fear": "fear, anxiety, worry or nervousness",
    "anger": "anger, irritation, annoyance or hostility",
    "surprise": "surprise, astonishment or unexpected realization",
    "disgust": "disgust, revulsion or strong distaste, distinct from ordinary anger",
    "neutral": "no explicitly expressed emotion",
}
INSTRUCTIONS = (
    "Judge comment-level meaning, not aspect-based sentiment and not ABSA. "
    "label_correct=yes when source_label is a relevant emotion that is present in the author's "
    "expression in the English original, even if other emotions are also present or more salient; "
    "otherwise no. neutral=yes only when no explicit emotion is present; neutral=no whenever any "
    "explicit emotion is present. Definitions: "
    + "; ".join(f"{key}={value}" for key, value in LABEL_DEFINITIONS.items())
    + ". translation_ok=yes only when the Russian translation preserves the original "
    "meaning and emotion without material omission, addition or distortion; minor style "
    "or grammar issues are acceptable when meaning and emotion remain intact. "
    "Return only the requested structured answer with the exact source_id."
)


def _canonical(value) -> bytes:
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False,
    ).encode("utf-8")


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _file_hash(path) -> str:
    return _sha256_bytes(Path(path).read_bytes())


def parse_chat_response(raw: bytes, expected_source_id: str) -> dict:
    """Parse an Ollama /api/chat response without accepting prose or fallbacks."""
    payload = json.loads(raw)
    content = payload["message"]["content"]
    if not isinstance(content, str):
        raise ValueError("chat response content must be a string")
    answer = json.loads(content)
    if not isinstance(answer, dict) or set(answer) != ANSWER_FIELDS:
        raise ValueError("judge answer must contain exactly source_id/label_correct/translation_ok")
    if answer["source_id"] != expected_source_id:
        raise ValueError("judge source_id does not match the requested row")
    for field in VOTE_FIELDS:
        if answer[field] not in {"yes", "no"}:
            raise ValueError(f"judge {field} must be exactly yes or no")
    return answer


def parse_systemone_response(raw: bytes, expected_source_id: str) -> dict:
    """Map the official RU-JEV choice response to the common judge contract."""
    payload = json.loads(raw)
    answers = payload["answers"]
    if not isinstance(answers, dict) or set(answers) != ANSWER_FIELDS:
        raise ValueError("SystemOne response must contain exactly the three judge answers")
    result = {}
    for field in ANSWER_FIELDS:
        answer = answers[field]
        if answer.get("type") != "choice" or answer.get("abstain") is True:
            raise ValueError(f"SystemOne {field} must be a non-abstained choice")
        result[field] = answer.get("choice")
    if result["source_id"] != expected_source_id:
        raise ValueError("SystemOne source_id does not match the requested row")
    for field in VOTE_FIELDS:
        if result[field] not in {"yes", "no"}:
            raise ValueError(f"SystemOne {field} must be exactly yes or no")
    return result


def _valid_vote(record, expected_source_id: str) -> bool:
    if not isinstance(record, dict) or record.get("valid") is not True:
        return False
    answer = record.get("answer")
    if not isinstance(answer, dict) or set(answer) != ANSWER_FIELDS:
        return False
    return answer["source_id"] == expected_source_id and all(
        answer[field] in {"yes", "no"} for field in VOTE_FIELDS
    )


def resolve_row(source_id: str, q4: dict, ru_jev: dict, q8: dict | None = None) -> dict:
    """Resolve each field by majority; invalid/tied evidence becomes conservative no."""
    base_valid = _valid_vote(q4, source_id) and _valid_vote(ru_jev, source_id)
    arbitration_required = base_valid and any(
        q4["answer"][field] != ru_jev["answer"][field] for field in VOTE_FIELDS
    )
    arbitrator_valid = arbitration_required and _valid_vote(q8, source_id)
    result, resolutions, needs_review = {}, {}, False
    for field in VOTE_FIELDS:
        output_field = "llm_" + field
        if not base_valid:
            result[output_field] = "no"
            resolutions[field] = "unresolved_invalid_base"
            needs_review = True
        elif q4["answer"][field] == ru_jev["answer"][field]:
            result[output_field] = q4["answer"][field]
            resolutions[field] = "base_agreement"
        elif arbitrator_valid:
            result[output_field] = q8["answer"][field]
            resolutions[field] = "arbitrated_majority"
        else:
            result[output_field] = "no"
            resolutions[field] = "unresolved_arbitration"
            needs_review = True
    return {
        **result,
        "needs_review": needs_review,
        "q8_arbitration_required": arbitration_required,
        "resolutions": resolutions,
    }


def http_transport(url: str, body: bytes | None, timeout: float) -> bytes:
    request = Request(
        url, data=body, method="POST" if body is not None else "GET",
        headers={"Content-Type": "application/json; charset=utf-8"} if body is not None else {},
    )
    with urlopen(request, timeout=timeout) as response:
        return response.read()


def _preflight(transport, timeout: float) -> dict:
    tags = json.loads(transport(OLLAMA_ENDPOINT + "/api/tags", None, timeout))
    available = {item.get("name"): item for item in tags.get("models", [])}
    metadata = {}
    for key, model in (("q4", Q4_MODEL), ("q8_arbitrator", Q8_MODEL)):
        item = available.get(model)
        if not item:
            raise RuntimeError(f"required model is unavailable: {model}")
        if item.get("digest") != EXPECTED_DIGESTS[model]:
            raise RuntimeError(f"required model digest mismatch: {model}")
        metadata[key] = {
            "model": model, "revision": item["digest"],
            "quantization": item.get("details", {}).get("quantization_level"),
        }
    health = json.loads(transport(RU_JEV_ENDPOINT + "/health", None, timeout))
    if health.get("status") != "ok" or Path(health.get("path", "")).name != RU_JEV_REVISION:
        raise RuntimeError("official RU-JEV v1.3 pinned runtime is unavailable")
    metadata["ru_jev"] = {
        "model": RU_JEV_MODEL, "revision": RU_JEV_REVISION,
        "server_revision": RU_SERVER_REVISION, "health": health,
    }
    return metadata


def _systemone_prompt(row: dict, model: str, q4=None, ru_jev=None) -> dict:
    source_id = row["source_id"]
    state = {
        "source_id": source_id, "english_original": row["english_text"],
        "russian_translation": row["ru_text"], "source_label": row["source_label"],
    }
    arbitration = ""
    if model == Q8_MODEL:
        state["conflicting_votes"] = {"q4": q4["answer"], "ru_jev": ru_jev["answer"]}
        arbitration = " Act only as the tie-breaking arbitrator for the conflicting votes."
    return {
        "model": model,
        "state": state,
        "questions": {
            "source_id": {
                "type": "choice",
                "instructions": "Select the exact source_id supplied in state; select invalid for any other identifier.",
                "criteria": {
                    source_id: f"Return the exact requested identifier {source_id}.",
                    "invalid": "The requested identifier is absent or different.",
                },
            },
            "label_correct": {
                "type": "choice", "instructions": INSTRUCTIONS + arbitration + " Answer for label_correct.",
                "criteria": {"yes": "The source label is semantically correct.", "no": "The source label is semantically incorrect."},
            },
            "translation_ok": {
                "type": "choice", "instructions": INSTRUCTIONS + arbitration + " Answer for translation_ok.",
                "criteria": {"yes": "The Russian translation preserves meaning and emotion.", "no": "The Russian translation materially distorts meaning or emotion."},
            },
        },
    }


def _call_judge_once(judge: str, row: dict, prompt: dict, metadata: dict, transport, timeout: float) -> dict:
    body = _canonical(prompt)
    is_ru = judge == "ru_jev"
    url = (RU_JEV_ENDPOINT if is_ru else OLLAMA_ENDPOINT) + "/v1/systemone"
    expected_model = prompt["model"]
    raw, answer, errors, retryable = None, None, [], False
    try:
        raw = transport(url, body, timeout)
        payload = json.loads(raw)
        if payload.get("model") != expected_model:
            raise ValueError(f"response model mismatch: expected {expected_model}")
        answer = parse_systemone_response(raw, row["source_id"])
    except HTTPError as error:
        raw = error.read()
        retryable = error.code >= 500
        errors.append(f"{type(error).__name__}: {error}")
    except (OSError, http.client.HTTPException) as error:
        retryable = True
        errors.append(f"{type(error).__name__}: {error}")
    except (ValueError, KeyError, TypeError) as error:
        errors.append(f"{type(error).__name__}: {error}")
    if raw is None:
        raw_response = None
    else:
        try:
            raw_response = json.loads(raw)
        except (ValueError, TypeError):
            raw_response = raw.decode("utf-8", errors="replace")
    return {
        "schema_version": "go-llm-jury-response-v1",
        "prompt_semantics": PROMPT_SEMANTICS,
        "source_id": row["source_id"], "judge": judge,
        "model": expected_model, "model_revision": metadata[judge]["revision"],
        "endpoint": url, "prompt": prompt, "request_sha256": _sha256_bytes(body),
        "raw_response": raw_response,
        "raw_response_sha256": _sha256_bytes(raw) if raw is not None else None,
        "answer": answer, "valid": answer is not None, "errors": errors,
        "retryable": retryable,
    }


def _call_judge(judge: str, row: dict, prompt: dict, metadata: dict, transport, timeout: float) -> dict:
    """Retry only transport failures, preserving every same-model/same-prompt attempt."""
    attempts, errors = [], []
    for attempt in range(1, 4):
        record = _call_judge_once(judge, row, prompt, metadata, transport, timeout)
        retryable = record.pop("retryable")
        attempts.append({
            "attempt": attempt, "raw_response": record["raw_response"],
            "raw_response_sha256": record["raw_response_sha256"], "errors": record["errors"],
        })
        errors.extend(record["errors"])
        record["errors"] = list(errors)
        record["attempts"] = list(attempts)
        if record["valid"] or not retryable or attempt == 3:
            return record
        time.sleep(0.5 * (2 ** (attempt - 1)))
    raise AssertionError("bounded judge retry loop must return an attempt record")


def _load_input(path) -> list[dict]:
    with Path(path).open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        required = {"source_id", "ru_text", "english_text", "source_label"}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError("quality review input is missing required columns")
        rows = list(reader)
    if len(rows) != 24 or len({row["source_id"] for row in rows}) != 24:
        raise ValueError("quality jury requires exactly 24 unique source_id rows")
    if any(not all(row.get(field) for field in required) for row in rows):
        raise ValueError("quality jury input contains an empty required field")
    return rows


def run_jury(review_path, train_path, output_dir, transport=http_transport, timeout=600.0) -> dict:
    """Run the actual or injected-transport jury; evidence cannot be written into the repo."""
    review_path, train_path, output_dir = Path(review_path), Path(train_path), Path(output_dir)
    if output_dir.resolve().is_relative_to(Path(__file__).resolve().parents[1]):
        raise ValueError("jury evidence and outputs must be external to the repository")
    rows = _load_input(review_path)
    metadata = _preflight(transport, timeout)
    output_dir.mkdir(parents=True, exist_ok=True)
    responses_path = output_dir / "jury-responses.jsonl"
    decisions_path = output_dir / "jury-decisions.jsonl"
    llm_review_path = output_dir / "quality-review-llm.csv"
    decision_path = output_dir / "quality-decision.json"
    final_rows, response_count = [], 0
    with responses_path.open("wb") as response_stream, decisions_path.open("wb") as decision_stream:
        for row in rows:
            q4 = _call_judge("q4", row, _systemone_prompt(row, Q4_MODEL), metadata, transport, timeout)
            response_stream.write(_canonical(q4) + b"\n")
            response_count += 1
            ru_jev = _call_judge("ru_jev", row, _systemone_prompt(row, RU_JEV_MODEL), metadata, transport, timeout)
            response_stream.write(_canonical(ru_jev) + b"\n")
            response_count += 1
            provisional = resolve_row(row["source_id"], q4, ru_jev)
            q8 = None
            if provisional["q8_arbitration_required"]:
                q8 = _call_judge(
                    "q8_arbitrator", row, _systemone_prompt(row, Q8_MODEL, q4, ru_jev),
                    metadata, transport, timeout,
                )
                response_stream.write(_canonical(q8) + b"\n")
                response_count += 1
            resolved = resolve_row(row["source_id"], q4, ru_jev, q8)
            final_rows.append({**row, **resolved})
            decision_record = {
                "prompt_semantics": PROMPT_SEMANTICS,
                "source_id": row["source_id"], "source_label": row["source_label"], **resolved,
                "response_hashes": {
                    "q4": q4["raw_response_sha256"], "ru_jev": ru_jev["raw_response_sha256"],
                    "q8_arbitrator": q8["raw_response_sha256"] if q8 else None,
                },
            }
            decision_stream.write(_canonical(decision_record) + b"\n")
    with llm_review_path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=LLM_CSV_FIELDS, lineterminator="\n")
        writer.writeheader()
        for row in final_rows:
            writer.writerow({
                **{field: row[field] for field in LLM_CSV_FIELDS[:4]},
                "llm_label_correct": row["llm_label_correct"],
                "llm_translation_ok": row["llm_translation_ok"],
                "llm_notes": "Autonomous LLM jury; not human verification.",
                "evaluation_mode": "llm_judged",
                "needs_review": "yes" if row["needs_review"] else "no",
            })
    decision = evaluate_quality_review(train_path, llm_review_path, evaluation_mode="llm_judged")
    decision_path.write_text(
        json.dumps(decision, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    manifest = {
        "schema_version": "go-llm-jury-manifest-v1",
        "prompt_semantics": PROMPT_SEMANTICS,
        "evaluation_mode": "llm_judged", "human_verification": False,
        "quality_claim": False, "training_run": False,
        "models": metadata,
        "inputs": {
            "quality_review": {"path": str(review_path.resolve()), "sha256": _file_hash(review_path)},
            "train": {"path": str(train_path.resolve()), "sha256": _file_hash(train_path)},
        },
        "prompt_contract": {"version": "go-llm-jury-systemone-prompt-v3", "runner_sha256": _file_hash(__file__)},
        "counts": {
            "reviewed_rows": len(rows), "response_records": response_count,
            "q8_arbitrations": sum(row["q8_arbitration_required"] for row in final_rows),
            "needs_review": sum(row["needs_review"] for row in final_rows),
        },
        "artifacts": {
            path.name: {"path": str(path.resolve()), "sha256": _file_hash(path)}
            for path in (responses_path, decisions_path, llm_review_path, decision_path)
        },
    }
    (output_dir / "jury-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return manifest


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--quality-review", type=Path, default=DEFAULT_ROOT / "quality-review.csv")
    parser.add_argument("--train", type=Path, default=DEFAULT_ROOT / "train.jsonl")
    parser.add_argument("--output", type=Path, default=DEFAULT_ROOT)
    parser.add_argument("--timeout", type=float, default=600.0)
    args = parser.parse_args(argv)
    try:
        manifest = run_jury(args.quality_review, args.train, args.output, timeout=args.timeout)
    except (OSError, ValueError, RuntimeError, csv.Error) as error:
        print(json.dumps({
            "status": "ERROR", "error": {"code": "LLM_JURY_ERROR", "message": f"{type(error).__name__}: {error}"},
        }, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(manifest, ensure_ascii=False, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
