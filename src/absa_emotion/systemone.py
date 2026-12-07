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

logger = logging.getLogger(__name__)

_CRITERIA = {
    "joy": "Радость, удовлетворение или одобрение автора.",
    "sadness": "Печаль или сожаление автора.",
    "fear": "Страх, тревога или опасение автора.",
    "anger": "Гнев, раздражение или осуждение автором.",
    "surprise": "Удивление автора.",
    "disgust": "Отвращение или неприятие автором.",
    "neutral": "Нейтральная оценка либо эмоция не выражена.",
}

# Selected on a disjoint 20-document development set; held-out gold was not
# used to choose this profile. It suppresses participant/quote emotions and
# defaults factual news to neutral while retaining explicit editorial cues.
_INSTRUCTIONS = (
    "Выбирай эмоцию только при прямом лексическом выражении позиции автора/редакции "
    "в самом контексте; иначе neutral. Эмоции участников, цитаты и attributed language "
    "не считай авторской оценкой, даже при явных эмоциональных словах. Негативность "
    "события не является авторским сигналом. При любом сомнении выбирай neutral."
)
_INSTRUCTIONS_BY_PROFILE = {
    "p2": _INSTRUCTIONS,
    "p3-document": (
        "Оценивай отношение автора/редакции именно к aspect по всему document context "
        "и всем exact aspect_mentions. Ищи явные авторские оценки (одобрение, осуждение, "
        "тревога, сожаление, удивление, отвращение, радость), учитывай отрицания и "
        "противопоставления. Чужие цитаты, эмоции участников и негативность события не "
        "считай авторскими. Выбирай neutral только при отсутствии авторской оценки к "
        "аспекту, а не просто из-за неуверенности."
    ),
}


class SystemOneClient:
    def __init__(self, endpoint: str, model: str, timeout: float, backoff: float = 0.25):
        self.endpoint = endpoint.rstrip("/")
        self.model = model
        self.timeout = timeout
        self.backoff = backoff

    def _request(self, body: bytes) -> dict:
        request = Request(
            f"{self.endpoint}/v1/systemone",
            data=body,
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST",
        )
        with urlopen(request, timeout=self.timeout) as reply:
            payload = json.loads(reply.read())
        answer = payload["answers"]["emotion"]
        choice = answer["choice"]
        confidence = answer["confidence"] if "confidence" in answer else payload["providerMetadata"]["ru_jev"]["confidence"]["emotion"]
        if choice not in EMOTIONS:
            raise ValueError("Invalid emotion choice")
        if isinstance(confidence, bool) or not isinstance(confidence, (int, float)) \
                or not math.isfinite(confidence) or not 0 <= confidence <= 1:
            raise ValueError("Invalid confidence")
        return {"emotion": choice, "confidence": float(confidence)}

    def classify(self, text: str, aspect: str, aspect_type: str,
                 aspect_mentions: list[dict] | None = None, prompt_profile: str = "p2") -> dict:
        if prompt_profile not in _INSTRUCTIONS_BY_PROFILE:
            raise PipelineError("invalid_config", "prompt_profile must be p2 or p3-document.")
        state = {"text": text, "aspect": aspect, "aspect_type": aspect_type, "author_evaluation": True}
        if aspect_mentions is not None:
            state["aspect_mentions"] = aspect_mentions
        body = json.dumps({
            "model": self.model,
            "state": state,
            "questions": {"emotion": {
                "type": "choice",
                "instructions": _INSTRUCTIONS_BY_PROFILE[prompt_profile],
                "criteria": _CRITERIA,
            }},
            "keep_alive": "5m",
        }, ensure_ascii=False).encode("utf-8")
        if len(body) > 64 * 1024:
            raise PipelineError("request_too_large", "System One request exceeds 64 KiB.")
        reason = "unknown"
        for attempt in range(3):
            try:
                result = self._request(body)
                logger.debug("System One success model=%s attempt=%d emotion=%s", self.model, attempt + 1, result["emotion"])
                return result
            except HTTPError as error:
                reason = f"HTTP {error.code}"
            except (URLError, TimeoutError, http.client.HTTPException, json.JSONDecodeError, KeyError, TypeError, ValueError):
                reason = "transport_or_malformed_response"
            if attempt < 2:
                time.sleep(self.backoff * (2 ** attempt) + random.uniform(0, self.backoff))
        raise PipelineError("systemone_error", f"System One request failed after 3 attempts ({reason}).")
