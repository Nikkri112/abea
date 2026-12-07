import http.client
import json
import threading

import pytest

from absa_emotion.systemone import SystemOneClient
from tools.aspect_encoder import LABELS
from tools.serve_aspect_encoder import RequestError, make_server, process_request


TEXT = "Автор хвалит тихий фонарь, потому что фонарь дарит радость."


class FakeCore:
    def __init__(self):
        self.calls = []

    def predict(self, text, mentions):
        self.calls.append((text, mentions))
        probabilities = {label: 1 / 7 for label in LABELS}
        return {"emotion": "joy", "confidence": 1 / 7, "probabilities": probabilities}


def request_payload(text=TEXT):
    return {
        "model": "aspect-encoder-smoke",
        "state": {"text": text, "aspect": "фонарь", "aspect_type": "theme", "author_evaluation": True},
        "questions": {"emotion": {"type": "choice", "criteria": {label: label for label in LABELS}}},
    }


def running_server(core):
    server = make_server("127.0.0.1", 0, core)
    thread = threading.Thread(target=server.serve_forever)
    thread.start()
    return server, thread


def stop_server(server, thread):
    server.shutdown()
    server.server_close()
    thread.join(timeout=5)


def test_process_request_marks_every_exact_mention_and_returns_contract():
    core = FakeCore()

    first = process_request(core, request_payload())
    second = process_request(core, request_payload())

    assert first == second
    assert first["answers"]["emotion"]["choice"] == "joy"
    assert first["answers"]["emotion"]["confidence"] == pytest.approx(1 / 7)
    assert set(first["answers"]["emotion"]["probabilities"]) == set(LABELS)
    text, mentions = core.calls[0]
    assert text == TEXT
    assert [mention["aspect_quote"] for mention in mentions] == ["фонарь", "фонарь"]
    assert [text[slice(*mention["aspect_span"])] for mention in mentions] == ["фонарь", "фонарь"]


def test_existing_systemone_client_has_repeat_parity_over_http():
    core = FakeCore()
    server, thread = running_server(core)
    try:
        client = SystemOneClient(f"http://127.0.0.1:{server.server_port}", "aspect-encoder-smoke", 5, backoff=0)
        first = client.classify(TEXT, "фонарь", "theme")
        second = client.classify(TEXT, "фонарь", "theme")
    finally:
        stop_server(server, thread)

    assert first == second == {"emotion": "joy", "confidence": pytest.approx(1 / 7)}
    assert len(core.calls) == 2


@pytest.mark.parametrize("questions", [None, [], {}, {"emotion": {"type": "text"}}])
def test_process_request_rejects_malformed_question_contract(questions):
    payload = request_payload()
    payload["questions"] = questions

    with pytest.raises(RequestError) as error:
        process_request(FakeCore(), payload)

    assert error.value.code == "invalid_request"


def test_process_request_missing_exact_mention_does_not_echo_text():
    with pytest.raises(RequestError) as error:
        process_request(FakeCore(), request_payload("Секретный текст без цели."))

    assert error.value.code == "aspect_not_found"
    assert error.value.status == 422
    assert "Секретный" not in str(error.value)


def post(server, body):
    connection = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)
    connection.request("POST", "/v1/systemone", body=body, headers={"Content-Type": "application/json"})
    response = connection.getresponse()
    payload = json.loads(response.read())
    connection.close()
    return response.status, payload


def test_http_errors_are_bounded_structured_and_do_not_echo_raw_text():
    server, thread = running_server(FakeCore())
    try:
        malformed_status, malformed = post(server, b'{"text":"RAW SECRET"')
        missing_status, missing = post(server, json.dumps(request_payload("RAW SECRET без цели")).encode())
        large_status, large = post(server, b" " * (64 * 1024 + 1))
    finally:
        stop_server(server, thread)

    assert malformed_status == 400 and malformed["error"]["code"] == "invalid_json"
    assert missing_status == 422 and missing["error"]["code"] == "aspect_not_found"
    assert large_status == 413 and large["error"]["code"] == "request_too_large"
    assert "RAW SECRET" not in json.dumps([malformed, missing, large])


def test_remote_bind_is_rejected():
    with pytest.raises(ValueError, match="local|127.0.0.1"):
        make_server("0.0.0.0", 0, FakeCore())


def document_request_payload():
    payload = request_payload()
    payload["state"]["aspect"] = "освещение"
    payload["state"]["aspect_mentions"] = [
        {"aspect_span": [match, match + 6], "aspect_quote": "фонарь"}
        for match in (TEXT.index("фонарь"), TEXT.rindex("фонарь"))
    ]
    return payload


def test_document_metadata_uses_exact_spans_instead_of_alias_label_recovery():
    core = FakeCore()

    response = process_request(core, document_request_payload())

    assert response["answers"]["emotion"]["choice"] == "joy"
    text, mentions = core.calls[0]
    assert text == TEXT
    assert mentions == document_request_payload()["state"]["aspect_mentions"]
    assert "освещение" not in text


@pytest.mark.parametrize("mutation", ["empty", "none", "wrong_quote", "wrong_span", "overlap"])
def test_document_metadata_rejects_invalid_exact_spans_without_raw_text(mutation):
    payload = document_request_payload()
    if mutation == "empty":
        payload["state"]["aspect_mentions"] = []
    elif mutation == "none":
        payload["state"]["aspect_mentions"] = None
    elif mutation == "wrong_quote":
        payload["state"]["aspect_mentions"][0]["aspect_quote"] = "RAW SECRET"
    elif mutation == "wrong_span":
        payload["state"]["aspect_mentions"][0]["aspect_span"] = [0, 2]
    else:
        payload["state"]["aspect_mentions"][1]["aspect_span"] = payload["state"]["aspect_mentions"][0]["aspect_span"]

    with pytest.raises(RequestError) as error:
        process_request(FakeCore(), payload)

    assert error.value.code == "invalid_aspect_mentions"
    assert "RAW SECRET" not in str(error.value)


def test_alias_without_document_metadata_keeps_task97_fallback_behavior():
    payload = document_request_payload()
    del payload["state"]["aspect_mentions"]

    with pytest.raises(RequestError) as error:
        process_request(FakeCore(), payload)

    assert error.value.code == "aspect_not_found"
