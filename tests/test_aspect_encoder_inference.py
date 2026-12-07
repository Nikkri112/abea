import json

import pytest

import tools.aspect_encoder_inference as inference
from tools.aspect_encoder import LABELS
from tools.aspect_encoder_inference import AspectEncoderInference, DELTA_TENSOR_NAMES, restore_delta


LAYER_SUFFIXES = (
    "attn.Wo.weight",
    "attn.Wqkv.weight",
    "attn_norm.weight",
    "mlp.Wi.weight",
    "mlp.Wo.weight",
    "mlp_norm.weight",
)
EXPECTED_KEYS = {
    *(f"backbone.layers.{layer}.{suffix}" for layer in (20, 21) for suffix in LAYER_SUFFIXES),
    "head.weight",
    "head.bias",
}


class FakeTensor:
    def __init__(self, shape=(1,)):
        self.shape = shape


class FakeModule:
    def __init__(self, states):
        self.states = {name: FakeTensor(shape) for name, shape in states.items()}
        self.loaded = None
        self.strict = None
        self.eval_called = False

    def state_dict(self):
        return self.states

    def load_state_dict(self, weights, strict):
        self.loaded = weights
        self.strict = strict

    def eval(self):
        self.eval_called = True
        return self


def fake_models():
    backbone = FakeModule({
        "embeddings.weight": (10, 3),
        **{name.removeprefix("backbone."): (1,) for name in EXPECTED_KEYS if name.startswith("backbone.")},
    })
    head = FakeModule({"weight": (7, 3), "bias": (7,)})
    weights = {name: FakeTensor((7, 3) if name == "head.weight" else (7,) if name == "head.bias" else (1,))
               for name in EXPECTED_KEYS}
    return backbone, head, weights


def test_restore_delta_loads_exact_allowlist_and_switches_to_eval():
    backbone, head, weights = fake_models()

    restore_delta(backbone, head, weights)

    assert set(DELTA_TENSOR_NAMES) == EXPECTED_KEYS
    assert len(DELTA_TENSOR_NAMES) == 14
    assert set(backbone.loaded) == {name.removeprefix("backbone.") for name in EXPECTED_KEYS if name.startswith("backbone.")}
    assert backbone.strict is False
    assert set(head.loaded) == {"weight", "bias"}
    assert head.strict is True
    assert backbone.eval_called and head.eval_called


@pytest.mark.parametrize("mutation", ["missing", "unexpected", "shape"])
def test_restore_delta_rejects_missing_unexpected_and_wrong_shape(mutation):
    backbone, head, weights = fake_models()
    if mutation == "missing":
        del weights["backbone.layers.20.attn.Wo.weight"]
    elif mutation == "unexpected":
        weights["backbone.embeddings.weight"] = FakeTensor((10, 3))
    else:
        weights["head.weight"] = FakeTensor((7, 99))

    with pytest.raises(ValueError, match="missing=|unexpected=|shape mismatch"):
        restore_delta(backbone, head, weights)

    assert backbone.loaded is None
    assert head.loaded is None


def write_checkpoint(path, **changes):
    path.mkdir()
    config = {
        "format": "aspect-encoder-last2-v1",
        "base_model_sha256": "7e07664cf8bb677a9285a034c73920cc96853c0aebdc885e10e3b98812e3596d",
        "weights_file": "changed-weights.safetensors",
        "trainable_layer_indices": [20, 21],
        "hidden_size": 3,
        "labels": list(LABELS),
        "classifier_pooling": "mean",
        "max_length": 256,
    }
    config.update(changes)
    (path / "config.json").write_text(json.dumps(config), encoding="utf-8")
    return config


def test_load_rejects_wrong_label_contract_before_importing_torch(tmp_path):
    checkpoint = tmp_path / "checkpoint"
    write_checkpoint(checkpoint, labels=["joy"])

    with pytest.raises(ValueError, match="labels"):
        AspectEncoderInference.load(tmp_path / "base", checkpoint)


def test_load_rejects_wrong_base_hash_before_importing_torch(tmp_path):
    checkpoint = tmp_path / "checkpoint"
    write_checkpoint(checkpoint)
    base = tmp_path / "base"
    base.mkdir()
    (base / "model.safetensors").write_bytes(b"not the accepted base")

    with pytest.raises(ValueError, match="SHA256"):
        AspectEncoderInference.load(base, checkpoint)


def test_sentiment_checkpoint_restores_backbone_only_for_new_emotion_head():
    backbone, new_emotion_head, weights = fake_models()
    weights["head.weight"] = FakeTensor((3, 3))
    weights["head.bias"] = FakeTensor((3,))
    original_head_states = new_emotion_head.states.copy()

    inference.restore_backbone_delta(backbone, weights)

    assert set(backbone.loaded) == {
        name.removeprefix("backbone.") for name in EXPECTED_KEYS if name.startswith("backbone.")
    }
    assert len(backbone.loaded) == 12
    assert backbone.strict is False
    assert new_emotion_head.loaded is None
    assert new_emotion_head.states == original_head_states


def test_backbone_init_config_accepts_sentiment_but_emotion_inference_still_rejects_it(tmp_path):
    checkpoint = tmp_path / "checkpoint"
    sentiment_labels = ["positive", "negative", "neutral"]
    write_checkpoint(checkpoint, labels=sentiment_labels)

    config = inference._checkpoint_config(checkpoint, labels=sentiment_labels)

    assert config["labels"] == sentiment_labels
    with pytest.raises(ValueError, match="labels"):
        AspectEncoderInference.load(tmp_path / "unused-base", checkpoint)
