"""Run a one-example CUDA memory smoke against a cached encoder."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

TEXT = (
    "В придуманном посёлке Ясный Бор библиотекарь подарил детям карту "
    "звёздного неба, и это вызвало у них восторг."
)
ASPECT = "библиотекарь"


def mark_aspect(text: str, aspect: str) -> str:
    """Mark exactly one aspect occurrence without changing tokenizer files."""
    if not aspect or text.count(aspect) != 1:
        raise ValueError("aspect must occur exactly once")
    return text.replace(aspect, f"<aspect>{aspect}</aspect>")


def configure_trainable_parameters(backbone, head, mode: str) -> int:
    """Freeze the backbone, then unfreeze the requested layers and head."""
    if mode not in {"frozen", "last-2", "full"}:
        raise ValueError(f"unknown mode: {mode}")
    for parameter in backbone.parameters():
        parameter.requires_grad_(mode == "full")
    layers = backbone.layers[-2:] if mode == "last-2" else ()
    for layer in layers:
        for parameter in layer.parameters():
            parameter.requires_grad_(True)
    for parameter in head.parameters():
        parameter.requires_grad_(True)
    return sum(
        parameter.numel()
        for parameter in (*backbone.parameters(), *head.parameters())
        if parameter.requires_grad
    )


def cuda_peaks(torch) -> dict[str, int]:
    return {
        "allocated_bytes": torch.cuda.max_memory_allocated(),
        "reserved_bytes": torch.cuda.max_memory_reserved(),
    }


def run(args) -> dict:
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["TRANSFORMERS_OFFLINE"] = "1"
    import torch
    import transformers
    from torch import nn
    from transformers import AutoModel, AutoTokenizer

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is unavailable in the isolated encoder runtime")
    torch.manual_seed(args.seed)
    torch.cuda.manual_seed_all(args.seed)
    torch.cuda.reset_peak_memory_stats()
    marked_text = mark_aspect(TEXT, ASPECT)
    tokenizer = AutoTokenizer.from_pretrained(args.model_dir, local_files_only=True)
    backbone = AutoModel.from_pretrained(args.model_dir, local_files_only=True)
    head = nn.Linear(backbone.config.hidden_size, 7)
    if args.gradient_checkpointing:
        backbone.gradient_checkpointing_enable(
            gradient_checkpointing_kwargs={"use_reentrant": False}
        )
    backbone.to("cuda").train()
    head.to("cuda").train()
    trainable_count = configure_trainable_parameters(backbone, head, args.mode)
    trainable = [
        parameter
        for parameter in (*backbone.parameters(), *head.parameters())
        if parameter.requires_grad
    ]
    padding = "max_length" if args.pad_to_max_length else True
    tokens = tokenizer(
        marked_text,
        return_tensors="pt",
        padding=padding,
        truncation=True,
        max_length=args.max_length,
    )
    tokens = {name: value.to("cuda") for name, value in tokens.items()}
    if tokens["input_ids"].shape[0] != 1 or tokens["input_ids"].shape[1] > 256:
        raise AssertionError("smoke requires batch 1 and sequence length <= 256")

    optimizer = torch.optim.AdamW(trainable, lr=args.learning_rate, foreach=False)
    optimizer.zero_grad(set_to_none=True)
    hidden = backbone(**tokens).last_hidden_state
    loss = nn.functional.cross_entropy(
        head(hidden[:, 0]), torch.tensor([0], device="cuda")
    )
    loss.backward()
    torch.cuda.synchronize()
    before_optimizer = cuda_peaks(torch)
    optimizer.step()
    torch.cuda.synchronize()
    after_optimizer = cuda_peaks(torch)

    return {
        "status": "success",
        "config": {
            "mode": args.mode,
            "batch_size": 1,
            "sequence_length": tokens["input_ids"].shape[1],
            "max_length": args.max_length,
            "padding": padding,
            "dtype": str(next(backbone.parameters()).dtype),
            "gradient_checkpointing": args.gradient_checkpointing,
            "optimizer": "AdamW",
            "learning_rate": args.learning_rate,
            "optimizer_foreach": False,
            "seed": args.seed,
            "model_dir": str(Path(args.model_dir).resolve()),
        },
        "input": {
            "text": TEXT,
            "aspect": ASPECT,
            "marked_text": marked_text,
            "provenance": "invented for task-89; not from a corpus",
        },
        "runtime": {
            "torch": torch.__version__,
            "torch_cuda": torch.version.cuda,
            "transformers": transformers.__version__,
            "device": torch.cuda.get_device_name(0),
            "device_capability": list(torch.cuda.get_device_capability(0)),
            "device_total_memory_bytes": torch.cuda.get_device_properties(0).total_memory,
        },
        "total_parameters": sum(
            parameter.numel()
            for parameter in (*backbone.parameters(), *head.parameters())
        ),
        "trainable_parameters": trainable_count,
        "forward_backward": True,
        "optimizer_step": True,
        "loss_finite_not_a_quality_metric": bool(torch.isfinite(loss.detach()).item()),
        "head_gradient_exists": head.weight.grad is not None,
        "peak_before_optimizer": before_optimizer,
        "peak_after_optimizer": after_optimizer,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", required=True)
    parser.add_argument("--mode", choices=("frozen", "last-2", "full"), required=True)
    parser.add_argument("--max-length", type=int, default=256)
    parser.add_argument("--learning-rate", type=float, default=1e-4)
    parser.add_argument("--seed", type=int, default=89)
    parser.add_argument("--gradient-checkpointing", action="store_true")
    parser.add_argument("--pad-to-max-length", action="store_true")
    parser.add_argument("--output")
    args = parser.parse_args()
    if not 1 <= args.max_length <= 256 or args.learning_rate <= 0:
        parser.error("max-length must be in [1, 256] and learning-rate must be positive")
    try:
        result = run(args)
        exit_code = 0
    except Exception as error:
        if "CUDA out of memory" not in str(error) and error.__class__.__name__ != "OutOfMemoryError":
            raise
        import torch

        result = {
            "status": "oom",
            "config": {
                **vars(args),
                "batch_size": 1,
                "padding": "max_length" if args.pad_to_max_length else True,
                "dtype": "float32",
                "optimizer": "AdamW",
                "optimizer_foreach": False,
            },
            "error": str(error),
            "peak_at_oom": cuda_peaks(torch) if torch.cuda.is_available() else None,
        }
        exit_code = 2
    rendered = json.dumps(result, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    if args.output:
        output = Path(args.output)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
