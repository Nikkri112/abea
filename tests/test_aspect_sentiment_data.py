import hashlib
import json
import unicodedata
from collections import Counter
from pathlib import Path

from tools.prepare_aspect_sentiment import build_package


def cabsar(text, aspect, label, *, bad_offset=False):
    mentions = []
    cursor = text.index(aspect)
    for word in aspect.split():
        start = text.index(word, cursor)
        mentions.append({"pos_start": start, "pos_end": start + len(word)})
        cursor = start + len(word)
    if bad_offset:
        mentions[-1]["pos_end"] -= 1
    return {"context": {"text": text}, "aspect": {
        "text": aspect, "aspect_loc": mentions, "ner": "PER",
    }, "label": label, "source": "lenta"}


def ruopinion(sent_id, text, opinions):
    return {"sent_id": sent_id, "text": text, "opinions": [
        {"Target": [list(targets), list(spans)], "Polarity": polarity}
        for targets, spans, polarity in opinions
    ]}


def target(text, phrase, polarity):
    start = text.index(phrase)
    return [phrase], [f"{start}:{start + len(phrase)}"], polarity


def write_jsonl(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8")


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def normalized(text):
    return " ".join(unicodedata.normalize("NFKC", text).split()).casefold()


def empty_sources(**sources):
    return {**{key: [] for key in ("cabsar-fit", "cabsar-dev", "ruopinionne-fit", "ruopinionne-dev")},
            **sources}


def test_exact_offsets_mapping_entity_dedup_and_deterministic_rebuild(tmp_path):
    shared = "Гордон радует читателей."
    multiword = "Тихий Берег встречает гостей."
    sources = empty_sources(
        **{
            "cabsar-fit": [
                cabsar(shared, "Гордон", 1),
                cabsar(multiword, "Тихий Берег", 0),
            ],
            "ruopinionne-fit": [
                ruopinion(10, shared, [target(shared, "Гордон", "NEG")]),
                ruopinion(11, "Комитет одобрил проект.", [target("Комитет одобрил проект.", "Комитет", "POS")]),
            ],
            "cabsar-dev": [cabsar("Музей закрыл двери.", "Музей", 2)],
            "ruopinionne-dev": [
                ruopinion(20, "Рада поддержала решение.", [target("Рада поддержала решение.", "Рада", "POS")]),
            ],
        }
    )
    output = tmp_path / "out"
    manifest = build_package(sources, tmp_path / "cache", output)

    fit = read_jsonl(output / "sentiment-fit.jsonl")
    dev = read_jsonl(output / "sentiment-dev.jsonl")
    assert len(fit) == 3 and len(dev) == 2
    assert Counter(row["sentiment_label"] for row in fit) == Counter(neutral=1, positive=2)
    assert Counter(row["sentiment_label"] for row in dev) == Counter(negative=1, positive=1)
    assert all(row["sentiment_label"] in {"positive", "negative", "neutral"} for row in fit + dev)
    assert all("author_emotion_label" not in row for row in fit + dev)
    assert all(row["locked"] is False and row["needs_adjudication"] is False for row in fit + dev)
    assert len({(row["document_id"], row["aspect_id"]) for row in fit + dev}) == len(fit + dev)
    assert all(row["text"][slice(*mention["aspect_span"])] == mention["aspect_quote"]
               for row in fit + dev for mention in row["mentions"])
    phrase = next(row for row in fit if row["label"] == "Тихий Берег")
    assert phrase["mentions"] == [{"aspect_span": [0, 11], "aspect_quote": "Тихий Берег"}]
    deduped = [row for row in fit if row["text"] == shared]
    assert len(deduped) == 1
    assert deduped[0]["source"] == "CABSAR" and deduped[0]["sentiment_label"] == "positive"
    assert manifest["aspect_extraction"]["dedup_entities"] is True
    assert manifest["aspect_extraction"]["dedup_removed_entity_candidates"] == 1
    assert manifest["counts"]["blank_sentiment_labels"] == 0
    assert manifest["counts"]["emotion_label_fields"] == 0
    assert manifest["leakage"]["fit_vs_dev"]["near_overlap"] == 0

    names = ("sentiment-fit.jsonl", "sentiment-dev.jsonl", "manifest.json", "SHA256SUMS")
    first = {name: (output / name).read_bytes() for name in names}
    build_package(sources, tmp_path / "cache", output)
    assert {name: (output / name).read_bytes() for name in names} == first
    for name in names[:2]:
        assert hashlib.sha256(first[name]).hexdigest() == next(
            item["sha256"] for item in manifest["artifacts"] if item["path"] == name
        )


def test_invalid_offsets_and_conflicting_polarities_are_not_fabricated(tmp_path):
    conflict_text = "Путин подписал указ."
    sources = empty_sources(
        **{
            "cabsar-fit": [cabsar("Роналду желал удачи.", "Роналду", 1, bad_offset=True)],
            "ruopinionne-fit": [
                ruopinion(1, conflict_text, [
                    target(conflict_text, "Путин", "POS"),
                    target(conflict_text, "Путин", "NEG"),
                    target(conflict_text, "указ", "NEG"),
                ]),
                ruopinion(2, "Ошибка offsets здесь.", [(["offsets"], ["0:3"], "POS")]),
                ruopinion(3, "Неизвестная метка.", [target("Неизвестная метка.", "метка", "NEU")]),
            ],
        }
    )
    manifest = build_package(sources, tmp_path / "cache", tmp_path / "out")
    fit = read_jsonl(tmp_path / "out/sentiment-fit.jsonl")
    assert len(fit) == 1
    assert fit[0]["label"] == "указ" and fit[0]["sentiment_label"] == "negative"
    rejections = manifest["rejections"]["fit"]
    assert rejections["conflicting_document_aspect_groups"] == 1
    assert manifest["source_integrity"]["sources"]["cabsar-fit"]["rejections"]["invalid_cabsar_offsets"] == 1
    ru_rejections = manifest["source_integrity"]["sources"]["ruopinionne-fit"]["rejections"]
    assert ru_rejections["invalid_ruopinionne_target"] == 1
    assert ru_rejections["invalid_ruopinionne_polarity"] == 1


def test_all_reference_overlap_types_and_cross_split_near_dedup(tmp_path):
    near = "Спасатели условного района предупреждают жителей о приближении сильного снежного циклона."
    exact = "Точный synthetic reference текст должен быть исключён до формирования auxiliary split."
    normalized_text = "Нормализация  проверяется   отдельно."
    id_text = "Совершенно отдельный synthetic текст проверяет исключение по reference id."
    id_collision = "r9-" + hashlib.sha256(normalized(id_text).encode()).hexdigest()[:24]
    write_jsonl(tmp_path / "cache/seven-class-pilot/candidates.jsonl", [
        {"document_id": "near-reference", "text": near},
        {"document_id": "exact-reference", "text": exact},
        {"document_id": "normalized-reference", "text": normalized_text},
        {"document_id": id_collision, "text": "Другой reference текст с защищённым generated id."},
    ])
    dev_text = "Архивисты условного музея неожиданно обнаружили старую рукопись за книжной полкой."
    fit_texts = [
        near.replace("сильного ", ""), exact, "нормализация проверяется отдельно.", id_text,
        dev_text.replace("рукопись", "рукописи"),
        "Чистый synthetic документ остаётся единственным fit примером после всех проверок.",
    ]
    sources = empty_sources(
        **{
            "cabsar-fit": [cabsar(text, text.split()[0], 1) for text in fit_texts],
            "cabsar-dev": [cabsar(dev_text, "Архивисты", 0)],
        }
    )
    manifest = build_package(sources, tmp_path / "cache", tmp_path / "out")
    fit = read_jsonl(tmp_path / "out/sentiment-fit.jsonl")
    dev = read_jsonl(tmp_path / "out/sentiment-dev.jsonl")
    assert len(fit) == 1 and fit[0]["text"] == fit_texts[-1]
    assert len(dev) == 1
    rejections = manifest["rejections"]["fit"]
    assert rejections["reference_text_documents"] == 2
    assert rejections["reference_id_documents"] == 1
    assert rejections["near_reference_documents"] == 1
    assert rejections["cross_split_near_documents"] == 1
    for group in ("references", "fit_vs_dev"):
        overlap = manifest["leakage"][group]
        assert overlap["id_overlap"] == overlap["exact_overlap"] == 0
        assert overlap["normalized_overlap"] == overlap["near_overlap"] == 0
