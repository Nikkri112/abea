import io
import json
from urllib.error import URLError

import pytest

from absa_emotion.errors import PipelineError
from absa_emotion.systemone import SystemOneClient


def response(payload):
    return io.BytesIO(json.dumps(payload).encode())


VALID = {"answers": {"emotion": {"choice": "joy", "confidence": 0.91}}}


@pytest.mark.parametrize(("payload", "confidence"), [
    (VALID, 0.91),
    ({
        "model": "ru-jev-v1.3",
        "answers": {"emotion": {
            "type": "choice",
            "choice": "joy",
            "probabilities": {
                "joy": 0.5499185639507845,
                "sadness": 0.04619289033480371,
                "fear": 0.018325286466215684,
                "anger": 0.0513674414623949,
                "surprise": 0.23729444776277678,
                "disgust": 0.01909889278741943,
                "neutral": 0.07780247723560502,
            },
        }},
        "usage": {"input_tokens": 22, "output_tokens": 0},
        "providerMetadata": {"ru_jev": {"confidence": {"emotion": 0.5499185639507845}, "review": []}},
    }, 0.5499185639507845),
])
def test_systemone_accepts_ollama_and_ru_jev_confidence_shapes(monkeypatch, payload, confidence):
    monkeypatch.setattr("absa_emotion.systemone.urlopen", lambda *args, **kwargs: response(payload))
    assert SystemOneClient("http://localhost:11434", "model", 10)._request(b"") == {
        "emotion": "joy", "confidence": confidence
    }


def test_systemone_raw_http_choice_and_timeout(monkeypatch):
    calls = []

    def fake_urlopen(request, timeout):
        calls.append((request, timeout))
        return response(VALID)

    monkeypatch.setattr("absa_emotion.systemone.urlopen", fake_urlopen)
    result = SystemOneClient("http://127.0.0.1:11434", "nimble:9b-q4_K_M", 42).classify(
        "Экономика радует.", "Экономика", "theme"
    )

    assert result == {"emotion": "joy", "confidence": 0.91}
    request, timeout = calls[0]
    body = json.loads(request.data)
    assert request.full_url == "http://127.0.0.1:11434/v1/systemone"
    assert timeout == 42
    assert body["model"] == "nimble:9b-q4_K_M"
    assert body["state"] == {
        "text": "Экономика радует.", "aspect": "Экономика", "aspect_type": "theme", "author_evaluation": True
    }
    assert set(body["questions"]["emotion"]["criteria"]) == {
        "joy", "sadness", "fear", "anger", "surprise", "disgust", "neutral"
    }
    assert body["questions"]["emotion"]["instructions"] == (
        "Выбирай эмоцию только при прямом лексическом выражении позиции автора/редакции "
        "в самом контексте; иначе neutral. Эмоции участников, цитаты и attributed language "
        "не считай авторской оценкой, даже при явных эмоциональных словах. Негативность "
        "события не является авторским сигналом. При любом сомнении выбирай neutral."
    )


def test_systemone_p3_document_prompt_is_opt_in(monkeypatch):
    requests = []

    def fake_urlopen(request, timeout):
        requests.append(json.loads(request.data))
        return response(VALID)

    monkeypatch.setattr("absa_emotion.systemone.urlopen", fake_urlopen)
    client = SystemOneClient("http://127.0.0.1:11434", "model", 5)
    client.classify("Автор осуждает решение.", "решение", "theme")
    client.classify("Автор осуждает решение.", "решение", "theme", prompt_profile="p3-document")

    default, p3 = requests
    assert p3["questions"]["emotion"]["instructions"] == (
        "Оценивай отношение автора/редакции именно к aspect по всему document context "
        "и всем exact aspect_mentions. Ищи явные авторские оценки (одобрение, осуждение, "
        "тревога, сожаление, удивление, отвращение, радость), учитывай отрицания и "
        "противопоставления. Чужие цитаты, эмоции участников и негативность события не "
        "считай авторскими. Выбирай neutral только при отсутствии авторской оценки к "
        "аспекту, а не просто из-за неуверенности."
    )
    assert p3["questions"]["emotion"]["instructions"] != default["questions"]["emotion"]["instructions"]
    assert p3["questions"]["emotion"]["criteria"] == default["questions"]["emotion"]["criteria"]
    assert p3["state"] == default["state"]
    assert p3["model"] == default["model"] and p3["keep_alive"] == default["keep_alive"]


def test_systemone_retries_malformed_response_with_backoff(monkeypatch):
    attempts = iter([io.BytesIO(b"{"), response(VALID)])
    sleeps = []
    monkeypatch.setattr("absa_emotion.systemone.urlopen", lambda *args, **kwargs: next(attempts))
    monkeypatch.setattr("absa_emotion.systemone.time.sleep", sleeps.append)
    monkeypatch.setattr("absa_emotion.systemone.random.uniform", lambda low, high: 0.25)

    result = SystemOneClient("http://localhost:11434", "model", 10, backoff=0.5).classify("Текст", "Аспект", "theme")
    assert result["emotion"] == "joy"
    assert sleeps == [0.75]


def test_systemone_fail_fast_after_three_safe_errors(monkeypatch):
    calls = []
    sleeps = []

    def fail(*args, **kwargs):
        calls.append(args)
        raise URLError("raw secret")

    monkeypatch.setattr("absa_emotion.systemone.urlopen", fail)
    monkeypatch.setattr("absa_emotion.systemone.time.sleep", sleeps.append)
    monkeypatch.setattr("absa_emotion.systemone.random.uniform", lambda low, high: 0.25)
    with pytest.raises(PipelineError) as error:
        SystemOneClient("http://localhost:11434", "model", 10, backoff=0.5).classify("Секретный текст", "Аспект", "theme")
    assert error.value.code == "systemone_error"
    assert "3 attempts" in error.value.message
    assert len(calls) == 3
    assert sleeps == [0.75, 1.25]
    assert "Секретный текст" not in error.value.message
    assert "raw secret" not in error.value.message
