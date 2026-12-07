"""Blind two-stage RU-JEV primary/Q8 audit and benchmark-compatible LLM gold."""

from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import sys
import time
from collections import Counter
from pathlib import Path
from urllib.error import HTTPError

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.build_blind_dev_gold import accepted_aspect, candidate_index, file_hash, negative_aspect, read_jsonl
from tools.run_go_llm_jury import http_transport

RU_JEV_MODEL = "ru-jev-v1.3"
RU_JEV_REVISION = "526577b4d3643b6c4796f753d76b8a197d7868b7"
RU_SERVER_REVISION = "6dc3c2d2d5597b7de8e60d78ee6c4d063385fcce"
Q8_MODEL = "nimble:9b"
Q8_DIGEST = "6aa3fde96874d5d9f03306e795016e232610aaa5f19efcb107bf9311c712ccd9"
QWEN_MODEL = "qwen3.5:9b"
RU_ENDPOINT = "http://127.0.0.1:8765"
OLLAMA_ENDPOINT = "http://127.0.0.1:11434"
EMOTIONS = ("joy", "sadness", "fear", "anger", "surprise", "disgust", "neutral")
JUDGES = (
    ("primary", RU_JEV_MODEL, RU_ENDPOINT),
    ("audit", Q8_MODEL, OLLAMA_ENDPOINT),
)
EMOTION_CRITERIA = {
    "joy": "Радость, удовлетворение или одобрение автора/редакции к аспекту.",
    "sadness": "Печаль, грусть или сожаление автора/редакции к аспекту.",
    "fear": "Страх, тревога или опасение автора/редакции касательно аспекта.",
    "anger": "Гнев, раздражение или осуждение автором/редакцией аспекта.",
    "surprise": "Удивление или неожиданность автора/редакции касательно аспекта.",
    "disgust": "Отвращение или брезгливость автора/редакции к аспекту, не просто гнев.",
    "neutral": "Нет явной авторской/редакционной эмоции к аспекту; фактическая подача.",
    "needs_review": "Недостаточно evidence или противоречивые авторские оценки; это не gold метка.",
}
ASPECT_INSTRUCTIONS = (
    "Проверь exact aspect mention spans в полном document_text. accepted: label и spans задают "
    "реально присутствующий coherent аспект, даже если авторская эмоция neutral. rejected: "
    "ошибочный span/label, не coherent аспект или артефакт; не rejected только из-за neutral. "
    "needs_review: evidence недостаточно или аспект противоречив. Не используй внешние predictions."
)
EMOTION_INSTRUCTIONS = (
    "Для accepted аспекта выбери доминирующую эмоцию автора/редакции именно к этому аспекту "
    "по полному document_text и exact aspect_mentions. Эмоция участника, автора цитаты или "
    "события не является авторской; attributed/quoted emotion игнорируй без собственной оценки "
    "автора. Без явной авторской оценки выбирай neutral. При противоречии/нехватке evidence "
    "выбирай needs_review. Не используй внешние predictions."
)


def canonical(value) -> bytes:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def json_line(value) -> bytes:
    return canonical(value) + b"\n"


def write_json(path, value) -> None:
    Path(path).write_bytes(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False).encode() + b"\n")


def preflight(transport, timeout, primary_model=RU_JEV_MODEL):
    tags = json.loads(transport(OLLAMA_ENDPOINT + "/api/tags", None, timeout))
    available = {item.get("name"): item for item in tags.get("models", [])}
    health = json.loads(transport(RU_ENDPOINT + "/health", None, timeout))
    if (health.get("status") != "ok" or Path(health.get("path", "")).name != RU_JEV_REVISION
            or health.get("biases", {}) != {}):
        raise RuntimeError("original pinned RU-JEV v1.3 runtime unavailable or biased")
    ru_metadata = {"model": RU_JEV_MODEL, "revision": RU_JEV_REVISION,
                   "server_revision": RU_SERVER_REVISION, "health": health}
    if primary_model != RU_JEV_MODEL:
        primary = available.get(primary_model)
        if not primary:
            raise RuntimeError(f"requested Ollama primary model unavailable: {primary_model}")
        return {
            "primary": {"model": primary_model, "revision": primary["digest"], "transport": "ollama_chat",
                        "quantization": primary.get("details", {}).get("quantization_level")},
            "audit": ru_metadata,
        }
    q8 = available.get(Q8_MODEL)
    if not q8 or q8.get("digest") != Q8_DIGEST:
        raise RuntimeError("pinned Q8 model/digest unavailable")
    return {
        "primary": ru_metadata,
        "audit": {"model": Q8_MODEL, "revision": Q8_DIGEST,
                  "quantization": q8.get("details", {}).get("quantization_level")},
    }


def make_prompt(row, model, stage):
    state = {key: row[key] for key in (
        "document_id", "document_text", "aspect_id", "aspect_label", "aspect_type", "aspect_mentions",
    )}
    if stage == "aspect_valid":
        criteria = {
            "accepted": "Exact spans и label образуют валидный присутствующий аспект.",
            "rejected": "Аспект ошибочен, span/label неверен или это extraction artefact.",
            "needs_review": "Нельзя уверенно принять или отклонить аспект.",
        }
        instructions = ASPECT_INSTRUCTIONS
    else:
        criteria = EMOTION_CRITERIA
        instructions = EMOTION_INSTRUCTIONS
    return {"model": model, "state": state,
            "questions": {stage: {"type": "choice", "instructions": instructions, "criteria": criteria}}}


def make_chat_prompt(row, model, stage):
    source = make_prompt(row, model, stage)
    choices = ("accepted", "rejected", "needs_review") if stage == "aspect_valid" else (*EMOTIONS, "needs_review")
    return {
        "model": model,
        "messages": [
            {"role": "system", "content": json.dumps(source["questions"][stage], ensure_ascii=False)},
            {"role": "user", "content": json.dumps(source["state"], ensure_ascii=False)},
        ],
        "think": False,
        "stream": False,
        "format": {
            "type": "object",
            "properties": {"choice": {"type": "string", "enum": list(choices)}},
            "required": ["choice"], "additionalProperties": False,
        },
        "options": {"temperature": 0, "seed": 42, "num_predict": 64},
        "keep_alive": "5m",
    }


def parse_chat_response(raw, model, stage):
    payload = json.loads(raw)
    if payload.get("model") != model:
        raise ValueError("chat response model mismatch")
    content = payload["message"]["content"]
    if not isinstance(content, str):
        raise ValueError("chat response content must be a string")
    answer = json.loads(content)
    allowed = {"accepted", "rejected", "needs_review"} if stage == "aspect_valid" else {*EMOTIONS, "needs_review"}
    if not isinstance(answer, dict) or set(answer) != {"choice"} or answer["choice"] not in allowed:
        raise ValueError("chat answer outside stage schema")
    return {"choice": answer["choice"], "probabilities": None}


def parse_response(raw, model, stage):
    payload = json.loads(raw)
    if payload.get("model") != model or set(payload.get("answers", {})) != {stage}:
        raise ValueError("response model/answer contract mismatch")
    answer = payload["answers"][stage]
    if answer.get("type") != "choice":
        raise ValueError("response is not a structured choice")
    if answer.get("abstain") is True:
        return {"choice": "needs_review", "probabilities": answer.get("probabilities")}
    choice = answer.get("choice")
    allowed = {"accepted", "rejected", "needs_review"} if stage == "aspect_valid" else {*EMOTIONS, "needs_review"}
    if choice not in allowed:
        raise ValueError("choice outside judge contract")
    return {"choice": choice, "probabilities": answer.get("probabilities")}


def call_stage(judge, model, endpoint, row, stage, transport, timeout, protocol="systemone"):
    chat = protocol == "ollama_chat"
    prompt = make_chat_prompt(row, model, stage) if chat else make_prompt(row, model, stage)
    body = canonical(prompt)
    attempts, errors = [], []
    answer = None
    for attempt in range(1, 4):
        raw, retryable = None, False
        try:
            raw = transport(endpoint + ("/api/chat" if chat else "/v1/systemone"), body, timeout)
            answer = parse_chat_response(raw, model, stage) if chat else parse_response(raw, model, stage)
        except HTTPError as error:
            raw, retryable = error.read(), error.code >= 500
            errors.append(f"HTTPError: {error}")
        except (OSError, http.client.HTTPException) as error:
            retryable = True
            errors.append(f"{type(error).__name__}: {error}")
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as error:
            errors.append(f"{type(error).__name__}: {error}")
        try:
            raw_value = json.loads(raw) if raw is not None else None
        except (ValueError, TypeError):
            raw_value = raw.decode("utf-8", errors="replace")
        attempts.append({"attempt": attempt, "raw_response": raw_value,
                         "raw_response_sha256": hashlib.sha256(raw).hexdigest() if raw is not None else None,
                         "errors": errors.copy()})
        if answer is not None or not retryable or attempt == 3:
            break
        time.sleep(0.25 * (2 ** (attempt - 1)))
    return {
        "judge": judge, "model": model, "document_id": row["document_id"],
        "aspect_id": row["aspect_id"], "stage": stage, "prompt": prompt,
        "request_sha256": hashlib.sha256(body).hexdigest(), "answer": answer,
        "valid": answer is not None, "errors": errors, "attempts": attempts,
    }


def judge_row(judge, model, endpoint, row, transport, timeout, protocol="systemone"):
    aspect = call_stage(judge, model, endpoint, row, "aspect_valid", transport, timeout, protocol)
    records = [aspect]
    validity = aspect["answer"]["choice"] if aspect["valid"] else "needs_review"
    emotion = None
    if validity == "accepted":
        emotion_record = call_stage(judge, model, endpoint, row, "author_emotion", transport, timeout, protocol)
        records.append(emotion_record)
        if emotion_record["valid"]:
            choice = emotion_record["answer"]["choice"]
            emotion = choice if choice in EMOTIONS else None
            needs_review = choice == "needs_review"
        else:
            needs_review = True
    else:
        needs_review = validity == "needs_review"
    return {
        "aspect_valid": validity, "author_emotion_label": emotion,
        "needs_review": needs_review,
    }, records


def resolved(primary, audit, fallback_source="q8_fallback"):
    if not primary["needs_review"]:
        return {"aspect_valid": primary["aspect_valid"],
                "author_emotion_label": primary["author_emotion_label"],
                "source": "primary", "unresolved": False}
    if not audit["needs_review"]:
        return {"aspect_valid": audit["aspect_valid"],
                "author_emotion_label": audit["author_emotion_label"],
                "source": fallback_source, "unresolved": False}
    return {"aspect_valid": "needs_review", "author_emotion_label": None,
            "source": "unresolved_both", "unresolved": True}


def agreement(primary, audit):
    aspect = None if primary["needs_review"] or audit["needs_review"] else primary["aspect_valid"] == audit["aspect_valid"]
    comparable = (not primary["needs_review"] and not audit["needs_review"]
                  and primary["aspect_valid"] == audit["aspect_valid"] == "accepted")
    emotion = primary["author_emotion_label"] == audit["author_emotion_label"] if comparable else None
    return {"aspect": aspect, "emotion": emotion}


def run_judges(candidates_path, annotation_rows_path, predictions_path, output_dir,
               transport=http_transport, timeout=600.0, primary_model=RU_JEV_MODEL):
    """Finish every primary row before the independent audit; generic primary is opt-in."""
    candidates_path, annotation_rows_path, predictions_path = map(Path, (candidates_path, annotation_rows_path, predictions_path))
    output_dir = Path(output_dir)
    candidates = read_jsonl(candidates_path)
    annotations = read_jsonl(annotation_rows_path)
    documents = {row["document_id"]: row for row in candidates}
    mentioned = {(doc["document_id"], aspect["aspect_id"])
                 for doc in candidates for aspect in doc["aspect_candidates"] if aspect["status"] == "mentioned"}
    keys = [(row["document_id"], row["aspect_id"]) for row in annotations]
    if not annotations or len(keys) != len(set(keys)) or set(keys) != mentioned:
        raise ValueError("annotation rows must exactly partition mentioned candidates")
    if any(row.get("author_emotion_label") or row.get("aspect_valid") or row.get("locked") for row in annotations):
        raise ValueError("judge inputs must be untouched and unlabelled")
    rows = [{
        "document_id": row["document_id"], "document_text": documents[row["document_id"]]["text"],
        "aspect_id": row["aspect_id"], "aspect_label": row["label"],
        "aspect_type": row["aspect_type"], "aspect_mentions": row["mentions"],
    } for row in annotations]
    output_dir.mkdir(parents=True, exist_ok=True)
    if any(output_dir.iterdir()):
        raise ValueError("judge output directory must be new and empty")
    prediction_hash = file_hash(predictions_path)  # Predictions are sealed, never parsed into prompts.
    write_json(output_dir / "sequence-seal.json", {
        "predictions_created_before_judging": True, "predictions_path": str(predictions_path.resolve()),
        "predictions_sha256": prediction_hash, "predictions_parsed_for_judging": False,
    })
    (output_dir / "judge-input.jsonl").write_bytes(b"".join(json_line(row) for row in rows))
    metadata = preflight(transport, timeout, primary_model)
    response_path = output_dir / "responses.jsonl"
    judgment_rows = []
    judge_specs = JUDGES if primary_model == RU_JEV_MODEL else (
        ("primary", primary_model, OLLAMA_ENDPOINT), ("audit", RU_JEV_MODEL, RU_ENDPOINT),
    )
    fallback_source = "q8_fallback" if primary_model == RU_JEV_MODEL else "ru_jev_fallback"
    with response_path.open("wb") as response_stream:
        by_judge = {}
        for judge, model, endpoint in judge_specs:
            protocol = "ollama_chat" if judge == "primary" and primary_model != RU_JEV_MODEL else "systemone"
            for row in rows:
                decision, records = judge_row(judge, model, endpoint, row, transport, timeout, protocol)
                by_judge[judge, row["document_id"], row["aspect_id"]] = decision
                for record in records:
                    response_stream.write(json_line(record))
        for row in rows:
            key = row["document_id"], row["aspect_id"]
            primary = by_judge["primary", *key]
            audit = by_judge["audit", *key]
            judgment_rows.append({
                "document_id": key[0], "aspect_id": key[1], "primary": primary, "audit": audit,
                "agreement": agreement(primary, audit), "resolved": resolved(primary, audit, fallback_source),
            })
    (output_dir / "judgments.jsonl").write_bytes(b"".join(json_line(row) for row in judgment_rows))
    counts = Counter(row["resolved"]["source"] for row in judgment_rows)
    manifest = {
        "schema_version": "llm-reserve-judge-v1", "status": "INCOMPLETE" if counts["unresolved_both"] else "COMPLETE",
        "evaluation_mode": "llm_judged", "human_verification": False,
        "inter_annotator_agreement": "NOT_AVAILABLE",
        "primary_predictions_visible": False, "audit_predictions_visible": False,
        "primary_model_is_not_q4_or_p2": True,
        "q8_and_p2_same_base_family": primary_model == RU_JEV_MODEL,
        "models": metadata,
        "inputs": {path.name: {"path": str(path.resolve()), "sha256": file_hash(path)}
                   for path in (candidates_path, annotation_rows_path, predictions_path)},
        "counts": {"rows": len(rows), "primary": counts["primary"], fallback_source: counts[fallback_source],
                   "unresolved": counts["unresolved_both"], "response_records": sum(
                       1 + (row[judge]["aspect_valid"] == "accepted")
                       for row in judgment_rows for judge in ("primary", "audit"))},
        "artifacts": {name: file_hash(output_dir / name)
                      for name in ("sequence-seal.json", "judge-input.jsonl", "responses.jsonl", "judgments.jsonl")},
        "runner_sha256": file_hash(Path(__file__)),
    }
    write_json(output_dir / "judge-manifest.json", manifest)
    return manifest


def build_gold(candidates_path, judgments_path, output_dir, provenance_paths=()):
    candidates_path, judgments_path, output_dir = Path(candidates_path), Path(judgments_path), Path(output_dir)
    candidates = read_jsonl(candidates_path)
    judgments = read_jsonl(judgments_path)
    documents, mentioned, unchanged = candidate_index(candidates)
    indexed = {(row["document_id"], row["aspect_id"]): row for row in judgments}
    if len(indexed) != len(judgments) or indexed.keys() != mentioned.keys():
        raise ValueError("judgments must exactly cover every mentioned candidate once")
    unresolved = [{"document_id": key[0], "aspect_id": key[1]}
                  for key in sorted(indexed) if indexed[key]["resolved"]["unresolved"]]
    output_dir.mkdir(parents=True, exist_ok=True)
    source_paths = (candidates_path, judgments_path, *map(Path, provenance_paths))
    manifest = {
        "schema_version": "llm-reserve-gold-v1", "status": "INCOMPLETE" if unresolved else "COMPLETE",
        "evaluation_mode": "llm_judged", "human_verification": False,
        "inter_annotator_agreement": "NOT_AVAILABLE", "unresolved": unresolved,
        "primary_provenance": {"model": RU_JEV_MODEL, "revision": RU_JEV_REVISION,
                               "server_revision": RU_SERVER_REVISION, "predictions_visible": False},
        "audit_provenance": {"model": Q8_MODEL, "revision": Q8_DIGEST, "predictions_visible": False,
                             "fallback_only_for_primary_needs_review": True,
                             "q8_and_p2_same_base_family": True},
        "source_sha256": {str(path.resolve()): file_hash(path) for path in source_paths},
    }
    if unresolved:
        write_json(output_dir / "gold-manifest.json", manifest)
        return manifest
    gold_documents = []
    for document_id in sorted(documents):
        document = documents[document_id]
        aspects = []
        for aspect_key in sorted(document["aspects"], key=lambda item: item[1]):
            candidate = document["aspects"][aspect_key]
            if aspect_key not in indexed:
                aspects.append(negative_aspect(candidate))
                continue
            final = indexed[aspect_key]["resolved"]
            if final["aspect_valid"] == "rejected":
                aspects.append(negative_aspect(candidate))
            elif final["aspect_valid"] == "accepted" and final["author_emotion_label"] in EMOTIONS:
                row = {**candidate, "document_id": document_id, "aspect_valid": "accepted",
                       "author_emotion_label": final["author_emotion_label"],
                       "needs_adjudication": False, "locked": False}
                aspects.append(accepted_aspect(candidate, row, document["text"]))
            else:
                raise ValueError(f"invalid resolved judgment: {aspect_key}")
        gold_documents.append({"document_id": document_id, "aspects": aspects})
    payload = b"".join(json_line(document) for document in gold_documents)
    (output_dir / "gold.jsonl").write_bytes(payload)
    accepted = [row["resolved"] for row in judgments if row["resolved"]["aspect_valid"] == "accepted"]
    distribution = Counter(row["author_emotion_label"] for row in accepted)
    aspect_pairs = [row["agreement"]["aspect"] for row in judgments if row["agreement"]["aspect"] is not None]
    emotion_pairs = [row["agreement"]["emotion"] for row in judgments if row["agreement"]["emotion"] is not None]
    manifest.update({
        "counts": {"documents": len(gold_documents), "reviewed_rows": len(judgments),
                   "accepted": len(accepted), "rejected": len(judgments) - len(accepted),
                   "unchanged_not_mentioned": unchanged,
                   "gold_aspects": sum(len(document["aspects"]) for document in gold_documents)},
        "class_distribution": {emotion: distribution[emotion] for emotion in EMOTIONS},
        "llm_audit_agreement": {
            "aspect": {"support": len(aspect_pairs), "agreed": sum(aspect_pairs),
                       "rate": sum(aspect_pairs) / len(aspect_pairs) if aspect_pairs else None},
            "emotion": {"support": len(emotion_pairs), "agreed": sum(emotion_pairs),
                        "rate": sum(emotion_pairs) / len(emotion_pairs) if emotion_pairs else None},
            "not_human_inter_annotator_agreement": True,
        },
        "artifact_sha256": {"gold.jsonl": hashlib.sha256(payload).hexdigest()},
    })
    write_json(output_dir / "gold-manifest.json", manifest)
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    judge = commands.add_parser("judge")
    judge.add_argument("--candidates", type=Path, required=True)
    judge.add_argument("--annotation-rows", type=Path, required=True)
    judge.add_argument("--predictions", type=Path, required=True)
    judge.add_argument("--output-dir", type=Path, required=True)
    judge.add_argument("--timeout", type=float, default=600.0)
    judge.add_argument("--primary-model", default=RU_JEV_MODEL,
                       help="RU-JEV default; any other name opts into generic Ollama /api/chat primary")
    build = commands.add_parser("build-gold")
    build.add_argument("--candidates", type=Path, required=True)
    build.add_argument("--judgments", type=Path, required=True)
    build.add_argument("--output-dir", type=Path, required=True)
    build.add_argument("--provenance", type=Path, action="append", default=[])
    args = parser.parse_args(argv)
    try:
        if args.command == "judge":
            result = run_judges(args.candidates, args.annotation_rows, args.predictions, args.output_dir,
                                timeout=args.timeout, primary_model=args.primary_model)
        else:
            result = build_gold(args.candidates, args.judgments, args.output_dir, args.provenance)
    except (OSError, ValueError, RuntimeError, KeyError, TypeError) as error:
        print(json.dumps({"status": "ERROR", "error": f"{type(error).__name__}: {error}"}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps({"status": result["status"], "counts": result.get("counts")}, ensure_ascii=False, sort_keys=True))
    return 2 if result["status"] == "INCOMPLETE" else 0


if __name__ == "__main__":
    raise SystemExit(main())
