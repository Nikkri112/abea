import pytest

from absa_emotion.errors import PipelineError
from absa_emotion.language import ensure_russian


def test_russian_only_text_passes():
    ensure_russian("Экономика радует: прибыль выросла.")


def test_russian_with_latin_proper_names_passes():
    ensure_russian("Yahoo и Microsoft отчитались о росте рынка.")


@pytest.mark.parametrize(
    "text",
    [
        pytest.param("This is English news.", id="english-only"),
        pytest.param("This is mostly English text with one Cyrillic letter: я", id="mostly-english"),
        pytest.param("Экономика grew quickly.", id="mostly-latin-mixed"),
        pytest.param("Україна оголосила новини.", id="non-russian-cyrillic"),
        pytest.param("", id="empty"),
        pytest.param("123 !!!", id="non-alpha"),
        pytest.param("Я A", id="one-cyrillic-letter"),
    ],
)
def test_non_predominantly_russian_text_fails(text):
    with pytest.raises(PipelineError) as error:
        ensure_russian(text)
    assert error.value.code == "unsupported_language"
    assert "predominantly Russian" in error.value.message
