import io
import json
from urllib.error import URLError

import pytest

from absa_emotion.errors import PipelineError
from absa_emotion.ollama_chat import OllamaChatClient
from absa_emotion.systemone import _CRITERIA, _INSTRUCTIONS_BY_PROFILE


def response(answer):
    return io.BytesIO(json.dumps({"message": {"content": answer}}).encode())


def test_ollama_chat_valid_json_and_request_contract(monkeypatch):
    calls = []

    def fake_urlopen(request, timeout):
        calls.append((request, timeout))
        return response('{"emotion":"joy","confidence":0.91}')

    monkeypatch.setattr("absa_emotion.ollama_chat.urlopen", fake_urlopen)
    mentions = [{"aspect_span": [0, 9], "aspect_quote": "Экономика"}]
    result = OllamaChatClient("http://127.0.0.1:11434/", "qwen3.5:9b", 42).classify(
        "Экономика радует.", "Экономика", "theme", aspect_mentions=mentions,
    )

    assert result == {
        "emotion": "joy",
        "confidence": 0.91,
        "metadata": {"confidence": "model_reported_uncalibrated"},
    }
    request, timeout = calls[0]
    body = json.loads(request.data)
    assert request.full_url == "http://127.0.0.1:11434/api/chat"
    assert timeout == 42
    assert body["model"] == "qwen3.5:9b"
    assert body["think"] is False
    assert body["stream"] is False
    assert body["keep_alive"] == "5m"
    assert body["options"] == {"temperature": 0, "seed": 42, "num_predict": 64}
    assert body["format"] == {
        "type": "object",
        "properties": {
            "emotion": {"type": "string", "enum": [
                "joy", "sadness", "fear", "anger", "surprise", "disgust", "neutral",
            ]},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
        },
        "required": ["emotion", "confidence"],
        "additionalProperties": False,
    }
    system, user = body["messages"]
    assert system["role"] == "system"
    assert json.loads(system["content"]) == {
        "instructions": _INSTRUCTIONS_BY_PROFILE["p2"], "criteria": _CRITERIA,
    }
    assert user == {
        "role": "user",
        "content": json.dumps({
            "text": "Экономика радует.", "aspect": "Экономика", "aspect_type": "theme",
            "author_evaluation": True, "aspect_mentions": mentions,
        }, ensure_ascii=False),
    }


def test_ollama_chat_reuses_p3_instructions_without_changing_default(monkeypatch):
    requests = []

    def fake_urlopen(request, timeout):
        requests.append(json.loads(request.data))
        return response('{"emotion":"neutral","confidence":0.8}')

    monkeypatch.setattr("absa_emotion.ollama_chat.urlopen", fake_urlopen)
    client = OllamaChatClient("http://localhost:11434", "model", 5)
    client.classify("Автор осуждает решение.", "решение", "theme")
    client.classify("Автор осуждает решение.", "решение", "theme", prompt_profile="p3-document")

    default, p3 = requests
    assert json.loads(default["messages"][0]["content"])["instructions"] == _INSTRUCTIONS_BY_PROFILE["p2"]
    assert json.loads(p3["messages"][0]["content"])["instructions"] == _INSTRUCTIONS_BY_PROFILE["p3-document"]
    assert json.loads(p3["messages"][0]["content"])["criteria"] == _CRITERIA


@pytest.mark.parametrize("content", [
    '```json\n{"emotion":"joy","confidence":0.9}\n```',
    '{"emotion":"happiness","confidence":0.9}',
    '{"emotion":"joy","confidence":-0.1}',
    '{"emotion":"joy","confidence":1.1}',
    '{"emotion":"joy","confidence":"0.9"}',
    '{"emotion":"joy","confidence":true}',
    '{"emotion":"joy","confidence":NaN}',
    '{"emotion":"joy","confidence":0.9,"extra":null}',
    '{"emotion":"joy"}',
])
def test_ollama_chat_rejects_invalid_content_after_three_attempts(monkeypatch, content):
    calls = []
    monkeypatch.setattr(
        "absa_emotion.ollama_chat.urlopen",
        lambda *args, **kwargs: calls.append(args) or response(content),
    )
    monkeypatch.setattr("absa_emotion.ollama_chat.time.sleep", lambda seconds: None)

    with pytest.raises(PipelineError) as error:
        OllamaChatClient("http://localhost:11434", "model", 5, backoff=0).classify(
            "Секретный текст", "Аспект", "theme",
        )

    assert error.value.code == "ollama_chat_error"
    assert "3 attempts" in error.value.message
    assert "Секретный текст" not in error.value.message
    assert len(calls) == 3


def test_ollama_chat_retries_transient_errors_with_existing_backoff(monkeypatch):
    attempts = iter([
        URLError("raw secret"),
        io.BytesIO(b"{"),
        response('{"emotion":"joy","confidence":0.91}'),
    ])
    sleeps = []
    monkeypatch.setattr("absa_emotion.ollama_chat.urlopen", lambda *args, **kwargs: next(attempts))
    monkeypatch.setattr("absa_emotion.ollama_chat.time.sleep", sleeps.append)
    monkeypatch.setattr("absa_emotion.ollama_chat.random.uniform", lambda low, high: 0.25)

    result = OllamaChatClient("http://localhost:11434", "model", 5, backoff=0.5).classify(
        "Текст", "Аспект", "theme",
    )

    assert result["emotion"] == "joy"
    assert sleeps == [0.75, 1.25]


def test_ollama_chat_rejects_unknown_prompt_profile_without_http(monkeypatch):
    monkeypatch.setattr(
        "absa_emotion.ollama_chat.urlopen",
        lambda *args, **kwargs: pytest.fail("HTTP must not be called"),
    )
    with pytest.raises(PipelineError) as error:
        OllamaChatClient("http://localhost:11434", "model", 5).classify(
            "Текст", "Аспект", "theme", prompt_profile="unknown",
        )
    assert error.value.code == "invalid_config"
