from absa_emotion.aspects import Aspect
from absa_emotion.pipeline import analyze_document


class FakeClient:
    model = "fake-model"

    def __init__(self):
        self.prompt_profiles = []

    def classify(self, text, aspect, aspect_type, prompt_profile="p2"):
        self.prompt_profiles.append(prompt_profile)
        return {"emotion": "joy" if aspect == "Экономика" else "neutral", "confidence": 0.9}


def test_document_pipeline_always_emits_themes_and_only_detected_entities():
    themes = [
        Aspect("theme.economy", "Экономика", "theme", ("экономика",)),
        Aspect("theme.politics", "Политика", "theme", ("политика",)),
    ]
    entities = [
        Aspect("person.putin", "Владимир Путин", "entity", ("владимир путин",)),
        Aspect("person.other", "Другой человек", "entity", ("другой человек",)),
    ]
    document = {"document_id": "n1", "text": "Экономика радует. Владимир Путин выступил.", "source": "fixture"}

    result = analyze_document(document, themes, entities, FakeClient())

    assert result["schema_version"] == "1.0"
    assert result["document_id"] == "n1"
    assert result["text"] == document["text"]
    assert result["model"] == "fake-model"
    assert result["language"] == "ru"
    assert result["errors"] == []
    assert [aspect["aspect_id"] for aspect in result["aspects"]] == [
        "theme.economy", "theme.politics", "person.putin"
    ]
    economy, politics, person = result["aspects"]
    assert economy["status"] == "mentioned"
    assert economy["emotion"] == economy["dominant_emotion"] == "joy"
    assert economy["confidence"] == economy["dominant_confidence"] == 0.9
    assert economy["mentions"][0]["aspect_span"] == [0, 9]
    assert economy["mentions"][0]["aspect_quote"] == "Экономика"
    assert economy["mentions"][0]["opinion_quote"] == "Экономика радует."
    assert economy["mentions"][0]["opinion_span_method"] == "sentence_context"
    assert economy["mentions"][0]["opinion_span_verified"] is False
    assert politics["status"] == "not_mentioned"
    assert politics["emotion"] is politics["confidence"] is None
    assert politics["mentions"] == []
    assert person["status"] == "mentioned"


def test_pipeline_prompt_profile_defaults_to_p2_and_p3_is_opt_in():
    themes = [Aspect("theme.economy", "Экономика", "theme", ("экономика",))]
    document = {"document_id": "n1", "text": "Экономика радует."}
    default_client = FakeClient()
    p3_client = FakeClient()

    analyze_document(document, themes, [], default_client)
    analyze_document(document, themes, [], p3_client, prompt_profile="p3-document")

    assert default_client.prompt_profiles == ["p2"]
    assert p3_client.prompt_profiles == ["p3-document"]
