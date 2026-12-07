import http.client
import json
import logging
import math
import random
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .aggregation import EMOTIONS
from .errors import PipelineError
from .systemone import _CRITERIA, _INSTRUCTIONS_BY_PROFILE

logger = logging.getLogger(__name__)


class OllamaChatClient:
    def __init__(self, endpoint: str, model: str, timeout: float, backoff: float = 0.25):
        self.endpoint = endpoint.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.backoff = backoff

    def _request(self, body: bytes) -> dict:
        request = Request(
            f"{self.endpoint}/api/chat",
            data=body,
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST",
        )
        with urlopen(request, timeout=self.timeout) as reply:
            payload = json.loads(reply.read())
        content = payload["message"]["content"]
        if not isinstance(content, str):
            raise ValueError("Invalid chat content")
        answer = json.loads(content)
        if not isinstance(answer, dict) or set(answer) != {"emotion", "confidence"}:
            raise ValueError("Invalid chat answer schema")
        choice = answer["emotion"]
        confidence = answer["confidence"]
        if choice not in EMOTIONS:
            raise ValueError("Invalid emotion choice")
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) \
                or not math.isfinite(confidence) or not 0 <= confidence <= 1:
            raise ValueError("Invalid confidence")
        return {
            "emotion": choice,
            "confidence": float(confidence),
            "metadata": {"confidence": "model_reported_uncalibrated"},
        }

    def classify(self, text: str, aspect: str, aspect_type: str,
                 aspect_mentions: list[dict] | None = None, prompt_profile: str = "p2") -> dict:
        if prompt_profile not in _INSTRUCTIONS_BY_PROFILE:
            raise PipelineError("invalid_config", "prompt_profile must be p2 or p3-document.")
        instructions = _INSTRUCTIONS_BY_PROFILE[prompt_profile]
        state = {"text": text, "aspect": aspect, "aspect_type": aspect_type, "author_evaluation": True}
        if aspect_mentions is not None:
            state["aspect_mentions"] = aspect_mentions
        body = json.dumps({
            "model": self.model,
            "messages": [
                {"role": "system", "content": json.dumps({
                    "instructions": instructions, "criteria": _CRITERIA,
                }, ensure_ascii=False)},
                {"role": "user", "content": json.dumps(state, ensure_ascii=False)},
            ],
            "think": False,
            "stream": False,
            "format": {
                "type": "object",
                "properties": {
                    "emotion": {"type": "string", "enum": list(EMOTIONS)},
                    "confidence": {"type": "number", "minimum": 0, "maximum": 1},
                },
                "required": ["emotion", "confidence"],
                "additionalProperties": False,
            },
            "options": {"temperature": 0, "seed": 42, "num_predict": 64},
            "keep_alive": "5m",
        }, ensure_ascii=False).encode("utf-8")
        if len(body) > 64 * 1024:
            raise PipelineError("request_too_large", "Ollama chat request exceeds 64 KiB.")
        reason = "unknown"
        for attempt in range(3):
            try:
                result = self._request(body)
                logger.debug("Ollama chat success model=%s attempt=%d emotion=%s", self.model, attempt + 1, result["emotion"])
                return result
            except HTTPError as error:
                reason = f"HTTP {error.code}"
            except (URLError, TimeoutError, http.client.HTTPException, json.JSONDecodeError, KeyError, TypeError, ValueError):
                reason = "transport_or_malformed_response"
            if attempt < 2:
                time.sleep(self.backoff * (2 ** attempt) + random.uniform(0, self.backoff))
        raise PipelineError("ollama_chat_error", f"Ollama chat request failed after 3 attempts ({reason}).")
