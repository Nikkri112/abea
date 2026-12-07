import json

from absa_emotion.aspects import Aspect, find_mentions, load_aspects, sentence_context


def test_whole_phrase_matching_preserves_original_offsets():
    aspect = Aspect("theme.economy", "Экономика", "theme", ("цена", "цены"))
    assert find_mentions("Цена, цены и ЦЕНА. Ценам.", aspect) == [(0, 4), (6, 10), (13, 17)]


def test_nfkc_casefold_matching_and_sentence_opinion_span():
    aspect = Aspect("theme.ecology", "Экология", "theme", ("зелёный",))
    text = "ЗЕЛЁНЫЙ и зеле\u0308ный."
    assert find_mentions(text, aspect) == [(0, 7), (10, 18)]

    sentence = "Первая фраза. Цена выросла резко! Следующая."
    assert sentence_context(sentence, 14, 18) == (14, 33)
    assert sentence[14:33] == "Цена выросла резко!"


def test_theme_config_and_optional_entity_config(tmp_path):
    themes = tmp_path / "aspects.json"
    themes.write_text(json.dumps({"version": "test", "records": [{
        "aspect_id": "theme.economy", "label": "Экономика", "type": "theme", "mentions": ["экономика"]
    }]}, ensure_ascii=False), encoding="utf-8")
    loaded_themes, loaded_entities = load_aspects(themes, tmp_path / "missing.json")
    assert loaded_themes == [Aspect("theme.economy", "Экономика", "theme", ("экономика",))]
    assert loaded_entities == []
