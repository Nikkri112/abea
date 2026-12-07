"""Bounded five-class LoRA experiment on the local RU-JEV ModernBERT HF backbone."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import sys
import time
from collections import Counter
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.aspect_encoder import mark_mentions, mean_pool, validate_examples
from tools.build_seven_class_pilot import file_hash, normalized, read_jsonl, write_json, write_jsonl
from tools.train_aspect_encoder import classification_metrics, label_class_weights

LABELS = ("joy", "sadness", "fear", "anger", "neutral")
DROPPED = ("surprise", "disgust")
MAX_LENGTH = 256
ROOT = Path(r"C:\Users\nikki\AppData\Local\absea-emotion")
MODEL_DIR = ROOT / "cache/models/ru-jev/526577b4d3643b6c4796f753d76b8a197d7868b7"
NIM_DIR = ROOT / "cache/nim-ruopinionne-400"
NIM_ANNOTATIONS = ROOT / "cache/nim-ruopinionne-400-annotations-v2/annotations.jsonl"
CLEAN77_DIR = ROOT / "runtime/encoder/sentiment-emotion-max100-experiment/clean77-split"
DEFAULT_OUTPUT = ROOT / "runtime/encoder/lora-five-class-experiment"


def prepare_data(output, *, nim_dir=NIM_DIR, nim_annotations=NIM_ANNOTATIONS, clean77_dir=CLEAN77_DIR):
    """Merge exact source spans with NIM labels; dropped classes never enter either split."""
    output = Path(output)
    original = read_jsonl(Path(nim_dir) / "annotation-rows.jsonl")
    judged = {
        (row["document_id"], row["aspect_id"]): row
        for row in read_jsonl(nim_annotations)
    }
    nim_rows = []
    for row in original:
        key = row["document_id"], row["aspect_id"]
        annotation = judged[key]
        label = annotation["author_emotion_label"]
        if annotation["aspect_valid"] != "accepted" or label not in LABELS:
            continue
        if annotation["needs_adjudication"] is not False:
            raise ValueError(f"adjudication row cannot enter training: {key}")
        nim_rows.append({
            **row, "text": annotation["text"], "author_emotion_label": label,
            "annotator_id": annotation["annotator_id"], "verified_at": annotation["verified_at"],
            "human_notes": annotation.get("aspect_review_note", ""), "evaluation_mode": "llm_judged",
            "human_verification": False,
        })
    clean_fit = [
        {**row, "evaluation_mode": "human_verified", "human_verification": True}
        for row in read_jsonl(Path(clean77_dir) / "fit.jsonl") if row["author_emotion_label"] in LABELS
    ]
    aux_dev = [
        row for row in read_jsonl(Path(clean77_dir) / "aux-dev.jsonl")
        if row["author_emotion_label"] in LABELS
    ]
    fit = [*nim_rows, *clean_fit]
    fit_documents = {row["document_id"] for row in fit}
    dev_documents = {row["document_id"] for row in aux_dev}
    if fit_documents & dev_documents:
        raise ValueError("document overlap between fit and aux-dev")
    fit_norms = {normalized(row["text"]) for row in fit}
    if fit_norms & {normalized(row["text"]) for row in aux_dev}:
        raise ValueError("normalized text overlap between fit and aux-dev")
    train = validate_examples(fit, require_human=False)
    dev = validate_examples(aux_dev, require_human=False)
    counts = {
        "fit_rows": len(train), "aux_dev_rows": len(dev),
        "fit_documents": len(fit_documents), "aux_dev_documents": len(dev_documents),
        "fit_by_label": dict(sorted(Counter(row["author_emotion_label"] for row in train).items())),
        "aux_dev_by_label": dict(sorted(Counter(row["author_emotion_label"] for row in dev).items())),
        "fit_by_source": {"nim_v2_llm_judged": len(nim_rows), "clean77_human": len(clean_fit)},
        "dropped_labels": list(DROPPED), "document_overlap": 0, "normalized_text_overlap": 0,
    }
    if set(counts["fit_by_label"]) != set(LABELS):
        raise ValueError(f"fit must cover all five classes: {counts['fit_by_label']}")
    data_dir = output / "data"
    write_jsonl(data_dir / "fit.jsonl", fit)
    write_jsonl(data_dir / "aux-dev.jsonl", aux_dev)
    manifest = {
        "labels": list(LABELS), "counts": counts,
        "sources": {
            "nim_candidates": {"path": str((Path(nim_dir) / "annotation-rows.jsonl").resolve()),
                               "sha256": file_hash(Path(nim_dir) / "annotation-rows.jsonl")},
            "nim_annotations": {"path": str(Path(nim_annotations).resolve()), "sha256": file_hash(nim_annotations)},
            "clean77_fit": {"path": str((Path(clean77_dir) / "fit.jsonl").resolve()),
                            "sha256": file_hash(Path(clean77_dir) / "fit.jsonl")},
            "clean77_aux_dev": {"path": str((Path(clean77_dir) / "aux-dev.jsonl").resolve()),
                                "sha256": file_hash(Path(clean77_dir) / "aux-dev.jsonl")},
        },
        "fit_sha256": file_hash(data_dir / "fit.jsonl"), "aux_dev_sha256": file_hash(data_dir / "aux-dev.jsonl"),
        "llm_judged_not_human_gold": True, "test_reserve_used": False, "old_locked_used": False,
    }
    write_json(data_dir / "manifest.json", manifest, pretty=True)
    return train, dev, manifest


def _tokens(tokenizer, example):
    tokens = tokenizer(
        example["marked_text"], return_tensors="pt", padding="max_length",
        truncation=True, max_length=MAX_LENGTH,
    )
    return {name: value.to("cuda") for name, value in tokens.items()}


def train(train_examples, dev_examples, *, model_dir=MODEL_DIR, output_dir=DEFAULT_OUTPUT,
          seed=94, epochs=4, gradient_accumulation=8, max_steps=100):
    if not 1 <= epochs <= 10 or not 1 <= max_steps <= 500:
        raise ValueError("epochs must be in [1,10] and max_steps in [1,500]")
    if not 1 <= gradient_accumulation <= 64:
        raise ValueError("gradient_accumulation must be in [1,64]")
    output_dir = Path(output_dir)
    checkpoint_dir = output_dir / "checkpoint"
    if checkpoint_dir.exists() and any(checkpoint_dir.iterdir()):
        raise ValueError("checkpoint directory must be new or empty")
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false")
    import torch
    from peft import LoraConfig, get_peft_model, get_peft_model_state_dict
    from safetensors.torch import save_file
    from torch import nn
    from transformers import AutoModel, AutoTokenizer

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is required for this LoRA experiment")
    random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    model_dir = Path(model_dir).resolve()
    tokenizer = AutoTokenizer.from_pretrained(model_dir, local_files_only=True)
    backbone = AutoModel.from_pretrained(model_dir, local_files_only=True)
    lora_config = LoraConfig(
        r=8, lora_alpha=16, lora_dropout=0.05, target_modules=["Wqkv", "Wo"],
        bias="none", task_type="FEATURE_EXTRACTION",
    )
    model = get_peft_model(backbone, lora_config).cuda()
    head = nn.Linear(model.config.hidden_size, len(LABELS)).cuda()
    trainable = [parameter for parameter in (*model.parameters(), *head.parameters()) if parameter.requires_grad]
    optimizer = torch.optim.AdamW(trainable, lr=1e-4, foreach=False)
    class_weights = label_class_weights([row["author_emotion_label"] for row in train_examples], LABELS)
    weights = torch.tensor([class_weights[label] for label in LABELS], dtype=torch.float32, device="cuda")
    torch.cuda.reset_peak_memory_stats()
    started = time.perf_counter()
    best, history, optimizer_steps, stop = None, [], 0, False

    for epoch in range(1, epochs + 1):
        model.train()
        head.train()
        order = list(range(len(train_examples)))
        random.Random(seed + epoch).shuffle(order)
        optimizer.zero_grad(set_to_none=True)
        for position, index in enumerate(order):
            example = train_examples[index]
            tokens = _tokens(tokenizer, example)
            hidden = model(**tokens).last_hidden_state
            logits = head(mean_pool(hidden, tokens["attention_mask"]))
            target = torch.tensor([LABELS.index(example["author_emotion_label"])], device="cuda")
            loss = nn.functional.cross_entropy(logits, target, weight=weights)
            if not torch.isfinite(loss.detach()).item():
                raise RuntimeError("non-finite training loss")
            group_start = position // gradient_accumulation * gradient_accumulation
            group_size = min(gradient_accumulation, len(order) - group_start)
            (loss / group_size).backward()
            if (position + 1) % gradient_accumulation == 0 or position + 1 == len(order):
                optimizer.step()
                optimizer.zero_grad(set_to_none=True)
                optimizer_steps += 1
                if optimizer_steps >= max_steps:
                    stop = True
                    break

        model.eval()
        head.eval()
        gold, predicted, prediction_rows = [], [], []
        with torch.inference_mode():
            for example in dev_examples:
                tokens = _tokens(tokenizer, example)
                logits = head(mean_pool(model(**tokens).last_hidden_state, tokens["attention_mask"]))
                label = LABELS[int(logits.argmax(dim=1).item())]
                gold.append(example["author_emotion_label"])
                predicted.append(label)
                prediction_rows.append({
                    "document_id": example["document_id"], "aspect_id": example["aspect_id"],
                    "gold": example["author_emotion_label"], "predicted": label,
                })
        metrics = classification_metrics(gold, predicted, labels=LABELS)
        history.append({"epoch": epoch, "optimizer_steps": optimizer_steps, "aux_dev": metrics})
        score = metrics["macro_f1"], metrics["min_recall"]
        if best is None or score > best["score"]:
            best = {
                "score": score, "epoch": epoch, "metrics": metrics,
                "adapter": {name: value.detach().cpu().clone() for name, value in get_peft_model_state_dict(model).items()},
                "head": {name: value.detach().cpu().clone() for name, value in head.state_dict().items()},
                "predictions": prediction_rows,
            }
        if stop:
            break

    checkpoint_dir.mkdir(parents=True, exist_ok=True)
    model.peft_config["default"].save_pretrained(str(checkpoint_dir))
    save_file(best["adapter"], str(checkpoint_dir / "adapter_model.safetensors"))
    save_file(best["head"], str(checkpoint_dir / "head.safetensors"))
    write_json(checkpoint_dir / "config.json", {
        "format": "ru-jev-modernbert-lora-five-class-v1", "base_model_dir": str(model_dir),
        "base_model_sha256": file_hash(model_dir / "model.safetensors"),
        "labels": list(LABELS), "hidden_size": model.config.hidden_size, "max_length": MAX_LENGTH,
        "lora": {"r": 8, "alpha": 16, "dropout": 0.05, "target_modules": ["Wqkv", "Wo"]},
        "best_epoch": best["epoch"],
    }, pretty=True)
    write_jsonl(output_dir / "best-aux-dev-predictions.jsonl", best["predictions"])
    write_json(output_dir / "history.json", history, pretty=True)
    result = {
        "status": "PARTIAL_EXPERIMENT", "mode": "LoRA", "base_model": "RU-JEV ModernBERT HF, not Nimble",
        "labels": list(LABELS), "dropped_labels": list(DROPPED), "seed": seed,
        "train_rows": len(train_examples), "aux_dev_rows": len(dev_examples),
        "epochs_completed": len(history), "optimizer_steps": optimizer_steps,
        "trainable_parameters": sum(parameter.numel() for parameter in trainable),
        "class_weights_train_only": class_weights, "best_epoch": best["epoch"], "best_aux_dev": best["metrics"],
        "peak_reserved_bytes": torch.cuda.max_memory_reserved(),
        "peak_allocated_bytes": torch.cuda.max_memory_allocated(),
        "elapsed_ms": (time.perf_counter() - started) * 1000,
        "production_promoted": False, "quality_acceptance_claim": False,
        "checkpoint_sha256": {
            name: file_hash(checkpoint_dir / name)
            for name in ("adapter_config.json", "adapter_model.safetensors", "head.safetensors", "config.json")
        },
    }
    write_json(output_dir / "training-result.json", result, pretty=True)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--prepare-only", action="store_true")
    parser.add_argument("--epochs", type=int, default=4)
    parser.add_argument("--max-steps", type=int, default=100)
    parser.add_argument("--gradient-accumulation", type=int, default=8)
    args = parser.parse_args(argv)
    train_examples, dev_examples, data_manifest = prepare_data(args.output)
    print(json.dumps({"status": "DATA_PASS", "counts": data_manifest["counts"]}, ensure_ascii=False))
    if args.prepare_only:
        return 0
    result = train(train_examples, dev_examples, output_dir=args.output, epochs=args.epochs,
                   max_steps=args.max_steps, gradient_accumulation=args.gradient_accumulation)
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
