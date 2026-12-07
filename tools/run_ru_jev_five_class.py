"""Run the stock RU-JEV scorer with exactly five emotion choices."""

from __future__ import annotations

import argparse
import json
import time
from pathlib import Path
from urllib.request import Request, urlopen

from tools.build_seven_class_pilot import read_jsonl, write_json, write_jsonl

LABELS = ("joy", "sadness", "fear", "anger", "neutral")
CRITERIA = {
    "joy": "Радость, удовлетворение или одобрение автора.",
    "sadness": "Печаль или сожаление автора.",
    "fear": "Страх, тревога или опасение автора.",
    "anger": "Гнев, раздражение или осуждение автором.",
    "neutral": "Нейтральная оценка либо эмоция не выражена.",
}
INSTRUCTIONS = (
    "Оценивай отношение автора/редакции именно к aspect по всему document context "
    "и всем exact aspect_mentions. Ищи явные авторские оценки (одобрение, осуждение, "
    "тревога, сожаление, радость), учитывай отрицания и противопоставления. Чужие "
    "цитаты, эмоции участников и негативность события не считай авторскими. Выбирай "
    "neutral только при отсутствии авторской оценки к аспекту, а не из-за неуверенности."
)


def payload(row, aspect, model):
    return {
        "model": model,
        "state": {
            "document_id": row["document_id"], "document_text": row["text"],
            "aspect_id": aspect["aspect_id"], "aspect_label": aspect["label"],
            "aspect_type": aspect["aspect_type"], "aspect_mentions": aspect["mentions"],
        },
        "questions": {"emotion": {"type": "choice", "instructions": INSTRUCTIONS, "criteria": CRITERIA}},
    }


def classify(row, aspect, model, endpoint, timeout):
    body = json.dumps(payload(row, aspect, model), ensure_ascii=False).encode("utf-8")
    last_error = None
    for attempt in range(3):
        try:
            request = Request(
                endpoint.rstrip("/") + "/v1/systemone", data=body,
                headers={"Content-Type": "application/json; charset=utf-8"}, method="POST",
            )
            with urlopen(request, timeout=timeout) as response:
                answer = json.loads(response.read())["answers"]["emotion"]
            if answer.get("type") != "choice" or answer.get("choice") not in LABELS:
                raise ValueError("response outside five-class contract")
            probabilities = answer.get("probabilities") or {}
            confidence = float(probabilities.get(answer["choice"], answer.get("confidence", 0.0)))
            return answer["choice"], confidence
        except Exception as error:  # transport/schema retries are recorded in run metadata only on fatal failure
            last_error = error
            if attempt < 2:
                time.sleep(0.25 * (2 ** attempt))
    raise RuntimeError(f"RU-JEV failed after 3 attempts: {last_error}")


def run(input_path, output_path, model, endpoint, timeout):
    rows = read_jsonl(input_path)
    output = []
    for row in rows:
        started = time.perf_counter()
        aspects = []
        for aspect in row["aspect_candidates"]:
            item = {key: value for key, value in aspect.items() if key not in {"emotion", "confidence", "low_confidence"}}
            if aspect["status"] == "mentioned":
                emotion, confidence = classify(row, aspect, model, endpoint, timeout)
                item.update(emotion=emotion, confidence=confidence, low_confidence=confidence < 0.60)
            else:
                item.update(emotion=None, confidence=None, low_confidence=False)
            aspects.append(item)
        output.append({**row, "aspects": aspects, "model": model,
                       "elapsed_ms": (time.perf_counter() - started) * 1000})
    write_jsonl(output_path, output)
    write_json(Path(output_path).with_name("run-meta.json"), {
        "model": model, "endpoint": endpoint, "labels": list(LABELS),
        "prompt_profile": "p3-document-five-class-zero-shot", "fine_tuning": False,
        "documents": len(output), "mentioned_aspects": sum(a["status"] == "mentioned" for row in output for a in row["aspects"]),
        "predictions_sha256": __import__("hashlib").sha256(Path(output_path).read_bytes()).hexdigest(),
    }, pretty=True)
    return {"documents": len(output), "mentioned_aspects": sum(a["status"] == "mentioned" for row in output for a in row["aspects"])}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--model", default="ru-jev-v1.3")
    parser.add_argument("--endpoint", default="http://127.0.0.1:8765")
    parser.add_argument("--timeout", type=float, default=180.0)
    args = parser.parse_args(argv)
    print(json.dumps(run(args.input, args.output, args.model, args.endpoint, args.timeout), ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
