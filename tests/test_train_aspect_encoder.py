import json

import pytest

import tools.train_aspect_encoder as trainer
from tools.train_aspect_encoder import (
    classification_metrics,
    configure_last_two,
    train,
    update_best_checkpoint,
)


class FakeParameter:
    def __init__(self, size):
        self.size = size
        self.requires_grad = True

    def requires_grad_(self, value=True):
        self.requires_grad = value
        return self

    def numel(self):
        return self.size


class FakeModule:
    def __init__(self, *sizes):
        self.params = [FakeParameter(size) for size in sizes]

    def parameters(self):
        return iter(self.params)


class FakeBackbone:
    def __init__(self):
        self.embeddings = FakeModule(16)
        self.layers = [FakeModule(size) for size in (1, 2, 3, 4)]

    def parameters(self):
        return (
            parameter
            for module in (self.embeddings, *self.layers)
            for parameter in module.parameters()
        )


def test_trainer_freezes_everything_except_last_two_layers_and_head():
    backbone = FakeBackbone()
    head = FakeModule(5, 7)

    count = configure_last_two(backbone, head)

    assert count == 19
    assert not backbone.embeddings.params[0].requires_grad
    assert [[p.requires_grad for p in layer.parameters()] for layer in backbone.layers] == [
        [False], [False], [True], [True],
    ]
    assert all(parameter.requires_grad for parameter in head.parameters())


def test_per_class_macro_metrics_and_error_buckets_use_canonical_labels():
    metrics = classification_metrics(
        ["joy", "joy", "sadness", "neutral", "fear"],
        ["joy", "anger", "sadness", "neutral", "neutral"],
    )

    assert metrics["per_class"]["joy"] == pytest.approx({
        "precision": 1.0, "recall": 0.5, "f1": 2 / 3, "support": 2,
    })
    assert metrics["per_class"]["sadness"]["f1"] == 1.0
    assert metrics["per_class"]["surprise"] == {
        "precision": None, "recall": None, "f1": None, "support": 0,
    }
    assert metrics["per_class"]["neutral"]["f1"] == pytest.approx(2 / 3)
    assert metrics["macro_f1"] == pytest.approx(7 / 12)
    assert metrics["min_recall"] == 0.0
    assert metrics["supported_classes"] == ["joy", "sadness", "fear", "neutral"]
    assert metrics["all_classes_supported"] is False
    assert metrics["neutral_fpr"] == 0.25
    assert metrics["error_buckets"] == {
        "span_miss": 0,
        "neutral_default": 1,
        "confusion_pairs": {"fear->neutral": 1, "joy->anger": 1},
        "needs_adjudication": 0,
    }


def test_best_checkpoint_retains_best_weights_and_breaks_macro_ties_by_recall():
    best = update_best_checkpoint(
        None, epoch=1, metrics={"macro_f1": 0.5, "min_recall": 0.25}, weights={"fake": "epoch-1"},
    )
    best = update_best_checkpoint(
        best, epoch=2, metrics={"macro_f1": 0.4, "min_recall": 1.0}, weights={"fake": "epoch-2"},
    )

    assert best["epoch"] == 1 and best["weights"] == {"fake": "epoch-1"}

    best = update_best_checkpoint(
        best, epoch=3, metrics={"macro_f1": 0.5, "min_recall": 0.5}, weights={"fake": "epoch-3"},
    )
    unchanged = update_best_checkpoint(
        best, epoch=4, metrics={"macro_f1": 0.5, "min_recall": 0.5}, weights={"fake": "epoch-4"},
    )

    assert unchanged["epoch"] == 3 and unchanged["weights"] == {"fake": "epoch-3"}


def test_single_class_eval_is_explicitly_not_candidate_eligible():
    metrics = classification_metrics(["joy"], ["joy"])

    assert metrics["macro_f1"] == 1.0
    assert metrics["min_recall"] == 1.0
    assert metrics["supported_classes"] == ["joy"]
    assert metrics["all_classes_supported"] is False
    assert metrics["neutral_fpr"] is None
    assert metrics["per_class"]["fear"] == {
        "precision": None, "recall": None, "f1": None, "support": 0,
    }


def test_real_candidate_gate_requires_all_seven_classes_before_torch(tmp_path):
    incomplete = [{"author_emotion_label": "joy"}]

    with pytest.raises(ValueError, match="candidate gate requires all seven"):
        train(incomplete, incomplete, model_dir="unused", output_dir=tmp_path)


def test_sentiment_metrics_use_three_labels_without_emotion_mapping():
    labels = ("positive", "negative", "neutral")

    metrics = classification_metrics(
        ["positive", "positive", "negative", "neutral"],
        ["positive", "negative", "negative", "neutral"],
        labels=labels,
    )

    assert metrics["supported_classes"] == list(labels)
    assert metrics["all_classes_supported"] is True
    assert metrics["macro_f1"] == pytest.approx(7 / 9)
    assert metrics["per_class"]["positive"]["f1"] == pytest.approx(2 / 3)
    assert metrics["per_class"]["negative"]["f1"] == pytest.approx(2 / 3)
    assert set(metrics["per_class"]) == set(labels)


def test_sentiment_head_and_train_weights_follow_configured_label_order():
    class FakeLinear:
        def __init__(self, hidden_size, output_size):
            self.hidden_size = hidden_size
            self.output_size = output_size

    class FakeNN:
        Linear = FakeLinear

    head = trainer.build_classifier_head(FakeNN, 768, trainer.SENTIMENT_LABELS)
    weights = trainer.label_class_weights(
        ["positive", "positive", "negative"], trainer.SENTIMENT_LABELS,
    )

    assert (head.hidden_size, head.output_size) == (768, 3)
    assert trainer.SENTIMENT_LABELS == ("positive", "negative", "neutral")
    assert weights == {"positive": 0.5, "negative": 1.0, "neutral": 0.0}


def test_partial_emotion_dev_requires_explicit_opt_in(tmp_path):
    incomplete = [{"author_emotion_label": "joy"}]
    (tmp_path / "occupied").write_text("stop before torch", encoding="utf-8")

    with pytest.raises(ValueError, match="candidate gate requires all seven"):
        train(incomplete, incomplete, model_dir="unused", output_dir=tmp_path)
    with pytest.raises(ValueError, match="output directory must be new or empty"):
        train(
            incomplete, incomplete, model_dir="unused", output_dir=tmp_path,
            allow_partial_classes=True,
        )
    with pytest.raises(ValueError, match="explicit boolean"):
        train(
            incomplete, incomplete, model_dir="unused", output_dir=tmp_path,
            allow_partial_classes=1,
        )


def test_sentiment_gate_uses_all_three_aux_labels_and_rejects_partial_flag(tmp_path):
    rows = [
        {"sentiment_label": "positive"},
        {"sentiment_label": "negative"},
    ]
    (tmp_path / "occupied").write_text("stop before torch", encoding="utf-8")

    with pytest.raises(ValueError, match="aux_dev gate requires all three"):
        train(
            rows, rows, model_dir="unused", output_dir=tmp_path,
            labels=trainer.SENTIMENT_LABELS,
        )
    with pytest.raises(ValueError, match="only for seven-class emotion"):
        train(
            rows, rows, model_dir="unused", output_dir=tmp_path,
            labels=trainer.SENTIMENT_LABELS, allow_partial_classes=True,
        )

    rows.append({"sentiment_label": "neutral"})
    with pytest.raises(ValueError, match="output directory must be new or empty"):
        train(
            rows, rows, model_dir="unused", output_dir=tmp_path,
            labels=trainer.SENTIMENT_LABELS,
        )


def test_partial_and_aux_metadata_never_claim_all_seven():
    partial = trainer.checkpoint_claims(
        {"all_classes_supported": False}, allow_partial_classes=True,
    )
    aux = trainer.checkpoint_claims(
        {"all_classes_supported": True}, labels=trainer.SENTIMENT_LABELS,
    )
    default = trainer.checkpoint_claims({"all_classes_supported": True})

    assert partial == {
        "candidate_gate_eligible": False,
        "all_classes_supported": False,
        "all_7_claim": False,
    }
    assert aux["candidate_gate_eligible"] is False
    assert aux["all_7_claim"] is False
    assert default == {
        "candidate_gate_eligible": True,
        "all_classes_supported": True,
        "all_7_claim": True,
    }


def test_backbone_init_is_accepted_for_emotion_and_rejected_for_aux(tmp_path):
    emotion_rows = [{"author_emotion_label": label} for label in trainer.LABELS]
    sentiment_rows = [{"sentiment_label": label} for label in trainer.SENTIMENT_LABELS]
    (tmp_path / "occupied").write_text("stop before torch", encoding="utf-8")

    with pytest.raises(ValueError, match="output directory must be new or empty"):
        train(
            emotion_rows, emotion_rows, model_dir="unused", output_dir=tmp_path,
            init_checkpoint="unused-sentiment-checkpoint",
        )
    with pytest.raises(ValueError, match="init_checkpoint requires seven-class emotion"):
        train(
            sentiment_rows, sentiment_rows, model_dir="unused", output_dir=tmp_path,
            labels=trainer.SENTIMENT_LABELS,
            init_checkpoint="unused-sentiment-checkpoint",
        )


def sentiment_row(document_id, label):
    text = f"Несуществующий архив {document_id} описывает спокойный день у моста."
    start = text.index("моста")
    return {
        "document_id": document_id,
        "aspect_id": "theme.bridge",
        "text": text,
        "mentions": [{"aspect_span": [start, start + 5], "aspect_quote": "моста"}],
        "sentiment_label": label,
        "locked": False,
        "needs_adjudication": False,
        "provenance": "new synthetic test row",
    }


def test_sentiment_loader_and_cli_keep_aux_labels_and_aux_dev_explicit(tmp_path, monkeypatch, capsys):
    fit_path = tmp_path / "sentiment-fit.jsonl"
    dev_path = tmp_path / "sentiment-dev.jsonl"
    fit_path.write_text(
        "".join(json.dumps(sentiment_row(f"fit-{label}", label)) + "\n" for label in trainer.SENTIMENT_LABELS),
        encoding="utf-8",
    )
    dev_path.write_text(
        "".join(json.dumps(sentiment_row(f"dev-{label}", label)) + "\n" for label in trainer.SENTIMENT_LABELS),
        encoding="utf-8",
    )
    loaded = trainer.load_sentiment_examples(fit_path)
    captured = {}

    def fake_train(fit_rows, aux_rows, **kwargs):
        captured.update(fit_rows=fit_rows, aux_rows=aux_rows, **kwargs)
        return {"status": "SYNTHETIC_CLI_PASS_NOT_TRAINING"}

    monkeypatch.setattr(trainer, "train", fake_train)

    assert trainer.main([
        "--train", str(fit_path), "--dev", str(dev_path),
        "--labels", "positive,negative,neutral",
        "--model-dir", "unused-model", "--output-dir", str(tmp_path / "out"),
    ]) == 0
    result = json.loads(capsys.readouterr().out)

    assert loaded[0]["sentiment_label"] == "positive"
    assert "author_emotion_label" not in loaded[0]
    assert "<aspect>моста</aspect>" in loaded[0]["marked_text"]
    assert captured["labels"] == trainer.SENTIMENT_LABELS
    assert captured["label_field"] == "sentiment_label"
    assert captured["source_paths"] == {"fit_train": fit_path, "aux_dev": dev_path}
    assert result["status"] == "SYNTHETIC_CLI_PASS_NOT_TRAINING"
