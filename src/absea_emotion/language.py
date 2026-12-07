from .errors import PipelineError

_RUSSIAN_LETTERS = frozenset("абвгдеёжзийклмнопрстуфхцчшщъыьэюя")
_LATIN_LETTERS = frozenset("abcdefghijklmnopqrstuvwxyz")


def ensure_russian(text: str, document_id: str | None = None) -> None:
    """Accept predominantly Russian text, including Latin named entities."""
    letters = [char.casefold() for char in text if char.isalpha()]
    cyrillic_count = sum(char in _RUSSIAN_LETTERS for char in letters)
    if (
        not letters
        or cyrillic_count < 2
        or cyrillic_count / len(letters) < 0.50
        or any(char not in _RUSSIAN_LETTERS and char not in _LATIN_LETTERS for char in letters)
    ):
        raise PipelineError(
            "unsupported_language",
            "Only predominantly Russian text is supported.",
            document_id,
        )
