"""Bounded research-only last-2 aspect encoder trainer; torch loads at run time."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import sys
from collections import Counter
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.aspect_encoder import (
    LABELS,
    class_weights,
    load_examples,
    mark_mentions,
    mean_pool,
    validate_examples,
)
from tools.encoder_memory_smoke import configure_trainable_parameters

MAX_LENGTH = 256
LEARNING_RATE = 1e-4
BASE_MODEL_SHA256 = "7e07664cf8bb677a9285a034c73920cc96853c0aebdc885e10e3b98812e3596d"
SENTIMENT_LABELS = ("positive", "negative", "neutral")


def _label_set(labels) -> tuple[str, ...]:
    labels = tuple(labels)
    if not labels or len(set(labels)) != len(labels) or any(not isinstance(label, str) or not label for label in labels):
        raise ValueError("labels must be a non-empty sequence of unique non-empty strings")
    return labels


def build_classifier_head(nn, hidden_size: int, labels=LABELS):
    return nn.Linear(hidden_size, len(_label_set(labels)))


def label_class_weights(train_labels: list[str], labels=LABELS) -> dict[str, float]:
    labels = _label_set(labels)
    if labels == LABELS:
        return class_weights(train_labels)
    if not train_labels or any(label not in labels for label in train_labels):
        raise ValueError("class weights require non-empty labels from the configured label set")
    support = Counter(train_labels)
    total = len(train_labels)
    return {
        label: total / (len(labels) * support[label]) if support[label] else 0.0
        for label in labels
    }


def configure_last_two(backbone, head) -> int:
    return configure_trainable_parameters(backbone, head, "last-2")


def classification_metrics(gold: list[str], predicted: list[str], *, labels=LABELS) -> dict:
    labels = tuple(labels)
    if not gold or len(gold) != len(predicted):
        raise ValueError("metrics require equally sized non-empty gold and predictions")
    if not labels or len(set(labels)) != len(labels) or any(not isinstance(label, str) or not label for label in labels):
        raise ValueError("metrics require a non-empty unique label set")
    if any(label not in labels for label in (*gold, *predicted)):
        raise ValueError("metrics require labels from the configured label set")
    per_class = {}
    for label in labels:
        tp = sum(g == label and p == label for g, p in zip(gold, predicted))
        predicted_count = predicted.count(label)
        support = gold.count(label)
        if support:
            precision = tp / predicted_count if predicted_count else 0.0
            recall = tp / support
            f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        else:
            precision = recall = f1 = None
        per_class[label] = {
            "precision": precision, "recall": recall, "f1": f1, "support": support,
        }
    supported_classes = [label for label in labels if per_class[label]["support"]]
    supported_recalls = [per_class[label]["recall"] for label in supported_classes]
    confusion = Counter(
        f"{g}->{p}" for g, p in zip(gold, predicted) if g != p
    )
    non_neutral = sum(label != "neutral" for label in gold)
    neutral_default = sum(g != "neutral" and p == "neutral" for g, p in zip(gold, predicted))
    return {
        "per_class": per_class,
        "supported_classes": supported_classes,
        "all_classes_supported": len(supported_classes) == len(labels),
        "macro_f1": sum(per_class[label]["f1"] for label in supported_classes) / len(supported_classes),
        "min_recall": min(supported_recalls),
        "neutral_fpr": (
            neutral_default / non_neutral
            if "neutral" in gold and non_neutral else None
        ),
        "error_buckets": {
            "span_miss": 0,
            "neutral_default": neutral_default,
            "confusion_pairs": dict(sorted(confusion.items())),
            "needs_adjudication": 0,
        },
    }


def checkpoint_claims(metrics: dict, *, labels=LABELS, allow_partial_classes=False) -> dict:
    all_classes = bool(metrics["all_classes_supported"]) and not allow_partial_classes
    all_seven = labels == LABELS and all_classes
    return {
        "candidate_gate_eligible": all_seven,
        "all_classes_supported": all_classes,
        "all_7_claim": all_seven,
    }


def update_best_checkpoint(best, *, epoch: int, metrics: dict, weights: dict):
    """Select macro-F1, then minimum supported-class recall; keep earlier exact ties."""
    score = metrics["macro_f1"], metrics["min_recall"]
    if best is not None:
        best_score = best["metrics"]["macro_f1"], best["metrics"]["min_recall"]
        if score <= best_score:
            return best
    return {"epoch": epoch, "metrics": metrics, "weights": weights}


def file_sha256(path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _invented_smoke_examples() -> tuple[list[dict], list[dict]]:
    definitions = [
        ("train", "task94-invented-train-1", "theme.embankment", "joy",
         "В выдуманном посёлке Янтарный Плёс автор радуется новой набережной. Набережная снова вызывает у него восторг.",
         ("набережной", "Набережная")),
        ("train", "task94-invented-train-2", "theme.bridge", "fear",
         "Писатель несуществующего города Тихая Мгла боится, что старый мост рухнет. Мост тревожит его каждую ночь.",
         ("мост", "Мост")),
        ("train", "task94-invented-train-3", "theme.repair", "anger",
         "Автор рассказа о выдуманном музее Зеркальный Зал злится на шумный ремонт. Ремонт мешает ему работать.",
         ("ремонт", "Ремонт")),
        ("dev", "task94-invented-dev-1", "theme.fountain", "joy",
         "В придуманном городе Ровный Сад автор с теплой радостью замечает тихий фонтан. Фонтан дарит ему спокойное счастье.",
         ("фонтан", "Фонтан")),
    ]
    rows = []
    for split, document_id, aspect_id, label, text, quotes in definitions:
        mentions, offset = [], 0
        for quote in quotes:
            start = text.index(quote, offset)
            mentions.append({"aspect_span": [start, start + len(quote)], "aspect_quote": quote})
            offset = start + len(quote)
        rows.append({
            "document_id": document_id, "aspect_id": aspect_id, "text": text,
            "mentions": mentions, "author_emotion_label": label,
            "needs_adjudication": False, "locked": False,
            "provenance": "newly invented in code for task-94; not corpus or human gold",
            "split": split,
        })
    train = validate_examples([row for row in rows if row["split"] == "train"], require_human=False)
    dev = validate_examples(
        [row for row in rows if row["split"] == "dev"], require_human=False,
        forbidden_keys={(row["document_id"], row["aspect_id"]) for row in train},
    )
    return train, dev


def load_sentiment_examples(path, *, forbidden_keys=frozenset()) -> list[dict]:
    """Load auxiliary sentiment rows without treating polarity as emotion gold."""
    rows = [
        json.loads(line)
        for line in Path(path).read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    ]
    if not rows:
        raise ValueError("example split must not be empty")
    loaded, seen = [], set()
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("each example must be a JSON object")
        key = row.get("document_id"), row.get("aspect_id")
        if not all(isinstance(value, str) and value for value in key):
            raise ValueError("document_id and aspect_id are required")
        if key in seen:
            raise ValueError(f"duplicate document×aspect key: {key}")
        if key in forbidden_keys:
            raise ValueError(f"cross-split document×aspect key: {key}")
        seen.add(key)
        if row.get("locked") is not False or row.get("needs_adjudication") is not False:
            raise ValueError(f"locked or adjudication row is forbidden: {key}")
        if row.get("sentiment_label") not in SENTIMENT_LABELS:
            raise ValueError(f"missing or non-canonical sentiment label: {key}")
        loaded.append({**row, "marked_text": mark_mentions(row.get("text"), row.get("mentions"))})
    return loaded


def _tokens(tokenizer, example, device):
    tokens = tokenizer(
        example["marked_text"], return_tensors="pt", padding="max_length",
        truncation=True, max_length=MAX_LENGTH,
    )
    if tokens["input_ids"].shape != (1, MAX_LENGTH):
        raise RuntimeError("trainer requires batch 1 and padded sequence length 256")
    return {name: value.to(device) for name, value in tokens.items()}


def _checkpoint_weights(backbone, head, layer_indices: tuple[int, int]) -> dict:
    prefixes = tuple(f"layers.{index}." for index in layer_indices)
    weights = {
        f"backbone.{name}": value.detach().cpu().clone().contiguous()
        for name, value in backbone.state_dict().items() if name.startswith(prefixes)
    }
    weights.update({
        f"head.{name}": value.detach().cpu().clone().contiguous()
        for name, value in head.state_dict().items()
    })
    return weights


def train(
    train_examples, dev_examples, *, model_dir, output_dir, seed=94, epochs=3,
    gradient_accumulation=4, max_steps=100, smoke=False, source_paths=None,
    labels=LABELS, label_field=None, allow_partial_classes=False, init_checkpoint=None,
):
    """Run bounded batch-1 FP32 training/eval and persist only the best delta."""
    labels = _label_set(labels)
    is_emotion = labels == LABELS
    aux_only = not is_emotion
    if smoke and aux_only:
        raise ValueError("invented smoke supports only the default seven-class emotion contract")
    if label_field is None:
        label_field = "author_emotion_label" if is_emotion else "sentiment_label"
    if type(allow_partial_classes) is not bool:
        raise ValueError("allow_partial_classes requires an explicit boolean")
    if allow_partial_classes and not is_emotion:
        raise ValueError("allow_partial_classes is only for seven-class emotion experiments")
    if init_checkpoint is not None and not is_emotion:
        raise ValueError("init_checkpoint requires seven-class emotion fine-tuning")
    if not 1 <= epochs <= 20 or not 1 <= max_steps <= 100:
        raise ValueError("epochs must be in [1,20] and max_steps in [1,100]")
    if not 1 <= gradient_accumulation <= 64:
        raise ValueError("gradient_accumulation must be in [1,64]")
    if smoke and (epochs != 1 or max_steps != 1):
        raise ValueError("invented smoke is bounded to one epoch and one optimizer step")
    if not train_examples or not dev_examples or any(
        row.get(label_field) not in labels for row in (*train_examples, *dev_examples)
    ):
        raise ValueError("train/dev rows require labels from the configured label set")
    dev_labels = {row[label_field] for row in dev_examples}
    if not smoke and not allow_partial_classes and dev_labels != set(labels):
        if is_emotion:
            raise ValueError("candidate gate requires all seven canonical classes in dev gold")
        raise ValueError("aux_dev gate requires all three configured sentiment classes in aux_dev gold")
    output_dir = Path(output_dir)
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ValueError("output directory must be new or empty")

    os.environ.update(
        HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1",
        HF_HUB_DISABLE_TELEMETRY="1", TOKENIZERS_PARALLELISM="false",
    )
    import torch
    import transformers
    from safetensors.torch import load_file, save_file
    from torch import nn
    from transformers import AutoModel, AutoTokenizer

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is required for the bounded encoder trainer")
    model_dir = Path(model_dir).resolve()
    base_hash = file_sha256(model_dir / "model.safetensors")
    if base_hash != BASE_MODEL_SHA256:
        raise ValueError("cached base model SHA256 does not match the accepted contract")
    random.seed(seed)
    torch.manual_seed(seed)
    torch.cuda.manual_seed_all(seed)
    torch.cuda.reset_peak_memory_stats()
    tokenizer = AutoTokenizer.from_pretrained(model_dir, local_files_only=True)
    backbone = AutoModel.from_pretrained(model_dir, local_files_only=True)
    backbone.config.classifier_pooling = "mean"
    if init_checkpoint is not None:
        from tools.aspect_encoder_inference import _checkpoint_config, restore_backbone_delta

        init_checkpoint = Path(init_checkpoint).resolve()
        pretrain_config = _checkpoint_config(init_checkpoint, labels=SENTIMENT_LABELS)
        if pretrain_config["hidden_size"] != backbone.config.hidden_size:
            raise ValueError("sentiment pretrain hidden_size does not match the emotion backbone")
        pretrain_weights = load_file(str(init_checkpoint / pretrain_config["weights_file"]), device="cpu")
        restore_backbone_delta(backbone, pretrain_weights)
    head = build_classifier_head(nn, backbone.config.hidden_size, labels)
    if any(parameter.dtype != torch.float32 for parameter in backbone.parameters()):
        raise RuntimeError("trainer requires an FP32 backbone without autocast")
    backbone.to("cuda")
    head.to("cuda")
    trainable_count = configure_last_two(backbone, head)
    layer_indices = (len(backbone.layers) - 2, len(backbone.layers) - 1)
    if min(layer_indices) < 0:
        raise RuntimeError("backbone must expose at least two layers")
    trainable = [parameter for parameter in (*backbone.parameters(), *head.parameters())
                 if parameter.requires_grad]
    optimizer = torch.optim.AdamW(trainable, lr=LEARNING_RATE, foreach=False)
    train_class_weights = label_class_weights([row[label_field] for row in train_examples], labels)
    weights = torch.tensor(
        [train_class_weights[label] for label in labels],
        dtype=torch.float32, device="cuda",
    )
    best, history = None, []
    optimizer_steps = 0
    stop = False
    for epoch in range(1, epochs + 1):
        backbone.train()
        head.train()
        order = list(range(len(train_examples)))
        random.Random(seed + epoch).shuffle(order)
        optimizer.zero_grad(set_to_none=True)
        for position, index in enumerate(order):
            example = train_examples[index]
            tokens = _tokens(tokenizer, example, "cuda")
            hidden = backbone(**tokens).last_hidden_state
            logits = head(mean_pool(hidden, tokens["attention_mask"]))
            target = torch.tensor([labels.index(example[label_field])], device="cuda")
            loss = nn.functional.cross_entropy(logits, target, weight=weights)
            if not torch.isfinite(loss.detach()).item():
                raise RuntimeError("non-finite training loss; stopping without checkpoint")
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

        backbone.eval()
        head.eval()
        gold, predicted = [], []
        with torch.inference_mode():
            for example in dev_examples:
                tokens = _tokens(tokenizer, example, "cuda")
                logits = head(mean_pool(backbone(**tokens).last_hidden_state, tokens["attention_mask"]))
                gold.append(example[label_field])
                predicted.append(labels[int(logits.argmax(dim=1).item())])
        metrics = classification_metrics(gold, predicted, labels=labels)
        history.append({
            "epoch": epoch, "optimizer_steps": optimizer_steps,
            "aux_dev" if aux_only else "dev": metrics,
        })
        snapshot = _checkpoint_weights(backbone, head, layer_indices)
        best = update_best_checkpoint(best, epoch=epoch, metrics=metrics, weights=snapshot)
        if stop:
            break

    config = {
        "format": "aspect-encoder-last2-v1",
        "base_model_dir": str(model_dir),
        "base_model_revision": model_dir.name,
        "base_model_sha256": base_hash,
        "weights_file": "changed-weights.safetensors",
        "trainable_layer_indices": list(layer_indices),
        "hidden_size": backbone.config.hidden_size,
        "labels": list(labels),
        "classifier_pooling": "mean",
        "max_length": MAX_LENGTH,
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    weights_path = output_dir / "changed-weights.safetensors"
    config_path = output_dir / "config.json"
    save_file(best["weights"], str(weights_path))
    config_path.write_text(
        json.dumps(config, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    manifest = {
        "status": (
            "INVENTED_SMOKE_PASS_NOT_QUALITY" if smoke
            else "AUX_ONLY_PRETRAIN_NOT_EMOTION" if aux_only
            else "PARTIAL_EXPERIMENT_NOT_ALL_7" if allow_partial_classes
            else "PASS"
        ),
        "task": "task-94",
        "quality_claim": False,
        "corpus_training": not smoke,
        "locked_used": False,
        "seed": seed,
        "training": {
            "mode": "last-2+head", "batch_size": 1, "max_length": MAX_LENGTH,
            "padding": "max_length", "truncation": True, "dtype": "float32",
            "autocast": False, "optimizer": "AdamW", "learning_rate": LEARNING_RATE,
            "optimizer_foreach": False, "gradient_accumulation": gradient_accumulation,
            "epochs_completed": len(history), "optimizer_steps": optimizer_steps,
            "trainable_parameters": trainable_count,
            "objective": "auxiliary_sentiment" if aux_only else "emotion",
            "label_field": label_field,
            "early_selection_data": "aux_dev only; no news dev/reserve" if aux_only else "dev",
            **({
                "backbone_init_checkpoint": str(init_checkpoint),
                "pretrain_head_copied": False,
                "head_initialization": "new seven-class emotion head",
            } if init_checkpoint is not None else {}),
        },
        "data": {
            "train_rows": len(train_examples), "dev_rows": len(dev_examples),
            "class_weights_train_only": train_class_weights,
            "sources": {
                split: {"path": str(Path(path).resolve()), "sha256": file_sha256(path)}
                for split, path in (source_paths or {}).items()
            },
            "invented_examples": [
                {key: row[key] for key in (
                    "document_id", "aspect_id", "text", "marked_text", "author_emotion_label", "provenance", "split",
                )} for row in (*train_examples, *dev_examples)
            ] if smoke else [],
        },
        "checkpoint": {
            **checkpoint_claims(
                best["metrics"], labels=labels, allow_partial_classes=allow_partial_classes,
            ),
            "selection": (
                "aux_dev supported-class macro_f1, then min_recall; no news dev/reserve; earlier exact ties"
                if aux_only else "highest supported-class macro_f1, then min_recall; earlier exact ties"
            ),
            "candidate_gate_requirement": (
                "aux-only checkpoint is not an emotion candidate"
                if aux_only
                else "partial experiment: no all-7 claim and not candidate eligible"
                if allow_partial_classes
                else "all seven canonical classes must have gold support; invented smoke is exempt and not a candidate"
            ),
            "aux_only": aux_only,
            "partial_classes": allow_partial_classes,
            "best_epoch": best["epoch"],
            "aux_dev_metrics" if aux_only else "dev_metrics": best["metrics"],
            "history": history,
            "weights_sha256": file_sha256(weights_path), "config_sha256": file_sha256(config_path),
            "files": [weights_path.name, config_path.name, "manifest.json"],
        },
        "runtime": {
            "torch": torch.__version__, "transformers": transformers.__version__,
            "device": torch.cuda.get_device_name(0),
            "device_total_memory_bytes": torch.cuda.get_device_properties(0).total_memory,
            "peak_reserved_bytes": torch.cuda.max_memory_reserved(),
        },
    }
    (output_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return manifest


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--train", type=Path)
    parser.add_argument("--dev", type=Path)
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--gradient-accumulation", type=int, default=4)
    parser.add_argument("--max-steps", type=int, default=100)
    parser.add_argument("--seed", type=int, default=94)
    parser.add_argument("--labels", default=",".join(LABELS), help="comma-separated emotion or sentiment labels")
    parser.add_argument("--init-checkpoint", type=Path)
    parser.add_argument("--allow-partial-classes", action="store_true")
    args = parser.parse_args(argv)
    if args.smoke and (args.train or args.dev):
        parser.error("--smoke is self-contained and forbids --train/--dev")
    if not args.smoke and (not args.train or not args.dev):
        parser.error("real-data mode requires --train and --dev")
    try:
        labels = _label_set(args.labels.split(","))
        if labels not in (LABELS, SENTIMENT_LABELS):
            raise ValueError("CLI supports the seven emotion labels or positive,negative,neutral")
        if args.smoke and (labels != LABELS or args.init_checkpoint or args.allow_partial_classes):
            parser.error("--smoke forbids custom labels, init checkpoints, and partial classes")
        if args.smoke:
            train_examples, dev_examples = _invented_smoke_examples()
            source_paths = None
        elif labels == SENTIMENT_LABELS:
            train_examples = load_sentiment_examples(args.train)
            train_keys = {(row["document_id"], row["aspect_id"]) for row in train_examples}
            dev_examples = load_sentiment_examples(args.dev, forbidden_keys=train_keys)
            source_paths = {"fit_train": args.train, "aux_dev": args.dev}
        else:
            train_examples = load_examples(args.train)
            train_keys = {(row["document_id"], row["aspect_id"]) for row in train_examples}
            dev_examples = load_examples(args.dev, forbidden_keys=train_keys)
            source_paths = {"train": args.train, "dev": args.dev}
        manifest = train(
            train_examples, dev_examples, model_dir=args.model_dir, output_dir=args.output_dir,
            seed=args.seed, epochs=args.epochs, gradient_accumulation=args.gradient_accumulation,
            max_steps=args.max_steps, smoke=args.smoke, source_paths=source_paths,
            labels=labels,
            label_field="sentiment_label" if labels == SENTIMENT_LABELS else "author_emotion_label",
            init_checkpoint=args.init_checkpoint, allow_partial_classes=args.allow_partial_classes,
        )
    except (OSError, ValueError, RuntimeError) as error:
        print(json.dumps({"status": "ERROR", "message": str(error)}, ensure_ascii=False), file=sys.stderr)
        return 1
    print(json.dumps(manifest, ensure_ascii=False, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
