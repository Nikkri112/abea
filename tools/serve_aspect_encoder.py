"""Local-only SystemOne HTTP adapter for the research aspect encoder."""

from __future__ import annotations

import argparse
import json
import re
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.aspect_encoder import mark_mentions

MAX_BODY_BYTES = 64 * 1024


class RequestError(ValueError):
    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def _exact_mentions(text: str, aspect: str) -> list[dict]:
    pattern = rf"(?<!\w){re.escape(aspect)}(?!\w)"
    return [
        {"aspect_span": [match.start(), match.end()], "aspect_quote": match.group()}
        for match in re.finditer(pattern, text)
    ]


def process_request(core, payload: dict) -> dict:
    """Translate the production SystemOne request into one all-mention prediction."""
    state = payload.get("state") if isinstance(payload, dict) else None
    questions = payload.get("questions") if isinstance(payload, dict) else None
    question = questions.get("emotion") if isinstance(questions, dict) else None
    if not isinstance(state, dict) or not isinstance(question, dict) or question.get("type") != "choice":
        raise RequestError("invalid_request", "A SystemOne emotion choice request is required.")
    text, aspect, aspect_type = state.get("text"), state.get("aspect"), state.get("aspect_type")
    if not all(isinstance(value, str) and value for value in (text, aspect, aspect_type)):
        raise RequestError("invalid_request", "Non-empty text, aspect, and aspect_type are required.")
    if "aspect_mentions" in state:
        mentions = state["aspect_mentions"]
        try:
            mark_mentions(text, mentions)
        except (TypeError, ValueError):
            raise RequestError(
                "invalid_aspect_mentions", "Exact non-overlapping aspect_mentions are required.",
            ) from None
    else:
        mentions = _exact_mentions(text, aspect)
        if not mentions:
            raise RequestError("aspect_not_found", "No exact aspect mention was found.", 422)
    result = core.predict(text, mentions)
    return {
        "model": payload.get("model", "aspect-encoder-last2-v1"),
        "answers": {"emotion": {
            "type": "choice",
            "choice": result["emotion"],
            "confidence": result["confidence"],
            "probabilities": result["probabilities"],
        }},
    }


class SystemOneHandler(BaseHTTPRequestHandler):
    server_version = "AspectEncoder/1"

    def _reply(self, status: int, payload: dict) -> None:
        body = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)
        self.close_connection = True

    def _error(self, error: RequestError) -> None:
        self._reply(error.status, {"error": {"code": error.code, "message": error.message}})

    def do_POST(self) -> None:
        try:
            if self.path != "/v1/systemone":
                raise RequestError("not_found", "Endpoint not found.", 404)
            if self.headers.get("Transfer-Encoding"):
                raise RequestError("invalid_request", "Content-Length is required.")
            try:
                length = int(self.headers["Content-Length"])
            except (KeyError, TypeError, ValueError):
                raise RequestError("invalid_request", "A valid Content-Length is required.") from None
            if length < 0:
                raise RequestError("invalid_request", "A valid Content-Length is required.")
            if length > MAX_BODY_BYTES:
                remaining = length
                while remaining:
                    chunk = self.rfile.read(min(remaining, 8192))
                    if not chunk:
                        break
                    remaining -= len(chunk)
                raise RequestError("request_too_large", "JSON body exceeds 64 KiB.", 413)
            body = self.rfile.read(length)
            if len(body) != length:
                raise RequestError("invalid_request", "Incomplete JSON body.")
            try:
                payload = json.loads(body.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError):
                raise RequestError("invalid_json", "Body must be a UTF-8 JSON object.") from None
            response = process_request(self.server.core, payload)
        except RequestError as error:
            self._error(error)
        except Exception:
            self._error(RequestError("internal_error", "Inference request failed.", 500))
        else:
            self._reply(200, response)

    def do_GET(self) -> None:
        self._error(RequestError("not_found", "Endpoint not found.", 404))

    def log_message(self, format, *args) -> None:
        """Suppress access logs so request text is never logged."""


def make_server(host: str, port: int, core) -> HTTPServer:
    if host not in {"127.0.0.1", "localhost"}:
        raise ValueError("aspect encoder server must bind to 127.0.0.1 or localhost")
    server = HTTPServer((host, port), SystemOneHandler)
    server.core = core
    return server


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--checkpoint-dir", type=Path, required=True)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=11435)
    parser.add_argument("--device", default="cuda")
    args = parser.parse_args(argv)
    from tools.aspect_encoder_inference import AspectEncoderInference

    try:
        core = AspectEncoderInference.load(args.model_dir, args.checkpoint_dir, args.device)
        server = make_server(args.host, args.port, core)
    except (OSError, ValueError, RuntimeError) as error:
        print(json.dumps({"error": {"code": "startup_error", "message": str(error)}}), file=sys.stderr)
        return 1
    print(json.dumps({"status": "serving", "host": args.host, "port": server.server_port}), flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
