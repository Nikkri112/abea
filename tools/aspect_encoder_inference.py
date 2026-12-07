"""Offline inference for the research-only last-2 aspect encoder delta."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.aspect_encoder import LABELS, mark_mentions, mean_pool
from tools.train_aspect_encoder import BASE_MODEL_SHA256, MAX_LENGTH, file_sha256

_LAYER_SUFFIXES = (
    "attn.Wo.weight", "attn.Wqkv.weight", "attn_norm.weight",
    "mlp.Wi.weight", "mlp.Wo.weight", "mlp_norm.weight",
)
DELTA_TENSOR_NAMES = tuple(
    [f"backbone.layers.{layer}.{suffix}" for layer in (20, 21) for suffix in _LAYER_SUFFIXES]
    + ["head.weight", "head.bias"]
)


def restore_backbone_delta(backbone, weights: dict) -> None:
    """Restore only backbone tensors from a complete pretrain delta; never its head."""
    expected = set(DELTA_TENSOR_NAMES)
    actual = set(weights)
    if actual != expected:
        missing = sorted(expected - actual)
        unexpected = sorted(actual - expected)
        raise ValueError(f"pretrain delta tensor allowlist mismatch; missing={missing}, unexpected={unexpected}")
    backbone_state = backbone.state_dict()
    backbone_weights = {
        name.removeprefix("backbone."): weights[name]
        for name in DELTA_TENSOR_NAMES if name.startswith("backbone.")
    }
    for name, value in backbone_weights.items():
        if tuple(value.shape) != tuple(backbone_state[name].shape):
            raise ValueError(f"delta tensor shape mismatch: backbone.{name}")
    backbone.load_state_dict(backbone_weights, strict=False)


def restore_delta(backbone, head, weights: dict) -> None:
    """Restore exactly the twelve last-two-layer tensors and two head tensors."""
    expected = set(DELTA_TENSOR_NAMES)
    actual = set(weights)
    if actual != expected:
        missing = sorted(expected - actual)
        unexpected = sorted(actual - expected)
        raise ValueError(f"delta tensor allowlist mismatch; missing={missing}, unexpected={unexpected}")

    backbone_state = backbone.state_dict()
    head_state = head.state_dict()
    for name in DELTA_TENSOR_NAMES:
        if name.startswith("backbone."):
            expected_shape = backbone_state[name.removeprefix("backbone.")].shape
        else:
            expected_shape = head_state[name.removeprefix("head.")].shape
        if tuple(weights[name].shape) != tuple(expected_shape):
            raise ValueError(f"delta tensor shape mismatch: {name}")

    backbone.load_state_dict({
        name.removeprefix("backbone."): weights[name]
        for name in DELTA_TENSOR_NAMES if name.startswith("backbone.")
    }, strict=False)
    head.load_state_dict({
        name.removeprefix("head."): weights[name]
        for name in DELTA_TENSOR_NAMES if name.startswith("head.")
    }, strict=True)
    backbone.eval()
    head.eval()


def _checkpoint_config(checkpoint_dir: Path, *, labels=LABELS) -> dict:
    config = json.loads((checkpoint_dir / "config.json").read_text(encoding="utf-8"))
    expected = {
        "format": "aspect-encoder-last2-v1",
        "base_model_sha256": BASE_MODEL_SHA256,
        "weights_file": "changed-weights.safetensors",
        "trainable_layer_indices": [20, 21],
        "labels": list(labels),
        "classifier_pooling": "mean",
        "max_length": MAX_LENGTH,
    }
    if not isinstance(config, dict) or any(config.get(key) != value for key, value in expected.items()):
        raise ValueError("checkpoint config does not match base hash, labels, pooling, or delta format")
    if type(config.get("hidden_size")) is not int or config["hidden_size"] <= 0:
        raise ValueError("checkpoint hidden_size must be a positive integer")
    return config


class AspectEncoderInference:
    """One restored encoder; torch and transformers load only in this runtime seam."""

    def __init__(self, backbone, head, tokenizer, *, device: str, max_length: int, torch_module):
        self.backbone = backbone
        self.head = head
        self.tokenizer = tokenizer
        self.device = device
        self.max_length = max_length
        self._torch = torch_module

    @classmethod
    def load(cls, model_dir, checkpoint_dir, device: str = "cuda"):
        model_dir = Path(model_dir).resolve()
        checkpoint_dir = Path(checkpoint_dir).resolve()
        config = _checkpoint_config(checkpoint_dir)
        if file_sha256(model_dir / "model.safetensors") != BASE_MODEL_SHA256:
            raise ValueError("cached base model SHA256 does not match the accepted contract")
        base_config = json.loads((model_dir / "config.json").read_text(encoding="utf-8"))
        if base_config.get("hidden_size") != config["hidden_size"] or base_config.get("num_hidden_layers") != 22:
            raise ValueError("base config does not match the checkpoint architecture")

        os.environ.update(
            HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
            HF_HUB_DISABLE_TELEMETRY="1", TOKENIZERS_PARALLELISM="false",
        )
        import torch
        from safetensors.torch import load_file
        from torch import nn
        from transformers import AutoModel, AutoTokenizer

        if device.startswith("cuda") and not torch.cuda.is_available():
            raise RuntimeError("CUDA is required for the aspect encoder inference runtime")
        tokenizer = AutoTokenizer.from_pretrained(model_dir, local_files_only=True)
        backbone = AutoModel.from_pretrained(model_dir, local_files_only=True)
        backbone.config.classifier_pooling = "mean"
        head = nn.Linear(config["hidden_size"], len(LABELS))
        weights = load_file(str(checkpoint_dir / config["weights_file"]), device="cpu")
        restore_delta(backbone, head, weights)
        backbone.to(device)
        head.to(device)
        backbone.eval()
        head.eval()
        return cls(
            backbone, head, tokenizer, device=device,
            max_length=config["max_length"], torch_module=torch,
        )

    def predict(self, text: str, mentions: list[dict]) -> dict:
        """Classify the full short text with every exact target mention marked."""
        marked = mark_mentions(text, mentions)
        tokens = self.tokenizer(
            marked, return_tensors="pt", padding="max_length",
            truncation=True, max_length=self.max_length,
        )
        if tuple(tokens["input_ids"].shape) != (1, self.max_length):
            raise RuntimeError("inference requires batch 1 and padded sequence length 256")
        tokens = {name: value.to(self.device) for name, value in tokens.items()}
        with self._torch.inference_mode():
            hidden = self.backbone(**tokens).last_hidden_state
            logits = self.head(mean_pool(hidden, tokens["attention_mask"]))
            probabilities = self._torch.softmax(logits, dim=-1)[0].detach().cpu().tolist()
        best = max(range(len(LABELS)), key=probabilities.__getitem__)
        return {
            "emotion": LABELS[best],
            "confidence": float(probabilities[best]),
            "probabilities": dict(zip(LABELS, map(float, probabilities))),
        }
