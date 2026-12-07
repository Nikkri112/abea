"""Bounded QLoRA continuation of the released Bespoke-Nimble-9B adapter for five-class aspect emotion."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from collections import Counter
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools.build_seven_class_pilot import file_hash, read_jsonl, write_json
from tools.train_aspect_encoder import classification_metrics

BASE_MODEL = "Qwen/Qwen3.5-9B"
BASE_REVISION = "c202236235762e1c871ad0ccb60c8ee5ba337b9a"
ADAPTER_REPO = "bespokelabs/Bespoke-Nimble-9B"
ADAPTER_REVISION = "bd792f44ec8e265be861bfcdf4e05967ffe0e858"
LABELS = ("joy", "sadness", "fear", "anger", "neutral")
TARGET_MODULES = (
    "up_proj", "o_proj", "in_proj_qkv", "q_proj", "v_proj", "out_proj",
    "in_proj_z", "k_proj", "down_proj", "in_proj_b", "in_proj_a", "gate_proj",
)
CONTRACT_TASK = "schema_candidate_classification_v2"
ROOT = Path(r"C:\Users\nikki\AppData\Local\absea-emotion")
DEFAULT_ADAPTER = ROOT / "cache/models/bespoke-nimble-9b"
DEFAULT_BASE = ROOT / "cache/models/qwen3.5-9b"
DEFAULT_DATA = ROOT / "runtime/encoder/lora-five-class-experiment/data"
DEFAULT_OUTPUT = ROOT / "runtime/encoder/nimble-qlora-five-class"
EXPECTED_FIT_ROWS = 429
EXPECTED_AUX_DEV_ROWS = 26
SCHEMA = {
    "emotion": {
        "type": "enum",
        "description": (
            "The author's/editor's emotion toward the marked aspect in the news document, "
            "not the emotion of any participant or quoted person."
        ),
        "choices": list(LABELS),
        "choice_descriptions": {
            "joy": "The author expresses joy toward the aspect.",
            "sadness": "The author expresses sadness toward the aspect.",
            "fear": "The author expresses fear toward the aspect.",
            "anger": "The author expresses anger toward the aspect.",
            "neutral": "The author expresses no explicit emotion toward the aspect.",
        },
    },
}


class ContractError(RuntimeError):
    """Raised when a released artifact or data contract is violated."""


def _sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def validate_release(adapter_dir) -> dict:
    """Verify the pinned released v2 contract and its prompt sources."""
    adapter_dir = Path(adapter_dir)
    if not adapter_dir.is_dir():
        raise ContractError(f"adapter directory missing: {adapter_dir}")
    contract_path = adapter_dir / "schema_config.json"
    config_path = adapter_dir / "adapter_config.json"
    weights_path = adapter_dir / "adapter_model.safetensors"
    for path in (contract_path, config_path, weights_path):
        if not path.is_file() or path.stat().st_size == 0:
            raise ContractError(f"missing or empty released file: {path.name}")
    contract = json.loads(contract_path.read_text(encoding="utf-8"))
    config = json.loads(config_path.read_text(encoding="utf-8"))
    if contract.get("task") != CONTRACT_TASK:
        raise ContractError(f"unsupported training contract: {contract.get('task')}")
    if contract.get("model") != BASE_MODEL or contract.get("revision") != BASE_REVISION:
        raise ContractError("released contract base model or revision differs")
    if config.get("base_model_name_or_path") != BASE_MODEL or config.get("revision") != BASE_REVISION:
        raise ContractError("released adapter base model or revision differs")
    if config.get("peft_type") != "LORA" or config.get("task_type") != "CAUSAL_LM":
        raise ContractError("released adapter is not a LoRA causal LM adapter")
    if config.get("inference_mode") is not True:
        raise ContractError("released adapter must be an inference-mode artifact")
    if tuple(config.get("target_modules", ())) != TARGET_MODULES:
        raise ContractError("released adapter target modules differ")
    for name, expected in contract.get("prompt_source_sha256", {}).items():
        path = adapter_dir / name
        if not path.is_file() or _sha256(path) != expected:
            raise ContractError(f"prompt source hash mismatch: {name}")
    code_hash = contract.get("prompt_code_sha256")
    code_path = adapter_dir / "parallel_schema.py"
    if code_hash and (not code_path.is_file() or _sha256(code_path) != code_hash):
        raise ContractError("prompt code hash mismatch: parallel_schema.py")
    return {
        "contract": contract,
        "adapter_config": config,
        "adapter_model_sha256": _sha256(weights_path),
        "adapter_dir": str(adapter_dir.resolve()),
    }


def validate_model_files(base_dir, adapter_dir) -> dict:
    """Require every base shard named by the safetensors index."""
    base_dir, adapter_dir = Path(base_dir), Path(adapter_dir)
    index_path = base_dir / "model.safetensors.index.json"
    if not index_path.is_file():
        raise ContractError("base model index missing: model.safetensors.index.json")
    index = json.loads(index_path.read_text(encoding="utf-8"))
    names = sorted(set(index.get("weight_map", {}).values()))
    if not names:
        raise ContractError("base model index has no weight map")
    missing = [name for name in names if not (base_dir / name).is_file() or (base_dir / name).stat().st_size == 0]
    if missing:
        raise ContractError(f"missing or empty base shards: {missing}")
    if not (adapter_dir / "adapter_model.safetensors").is_file():
        raise ContractError("missing or empty base shards: adapter_model.safetensors")
    return {
        "base_dir": str(base_dir.resolve()),
        "base_shards": names,
        "base_sha256": {name: _sha256(base_dir / name) for name in names},
    }


def validate_data_manifest(manifest) -> dict:
    """Lock the frozen five-class fit/aux-dev contract."""
    if list(manifest.get("labels", ())) != list(LABELS):
        raise ContractError("data manifest labels differ from the five-class contract")
    counts = manifest.get("counts", {})
    if counts.get("fit_rows") != EXPECTED_FIT_ROWS or counts.get("aux_dev_rows") != EXPECTED_AUX_DEV_ROWS:
        raise ContractError("data manifest must contain exactly 429/26 fit/aux-dev rows")
    if manifest.get("test_reserve_used") is not False:
        raise ContractError("test reserve must not be used for training")
    if manifest.get("old_locked_used") is not False:
        raise ContractError("old locked split must not be used for training")
    return manifest


def make_row(prepared, example, contract) -> dict:
    """Build one candidate-classification training row with a stable gold index."""
    choices = list(prepared.choices[0])
    if choices != list(LABELS):
        raise ContractError("prepared choices differ from the five-class order")
    candidate_ids = list(prepared.candidate_ids[0])
    expected_ids = list(contract.get("candidate_token_ids", candidate_ids))
    if candidate_ids != expected_ids:
        raise ContractError("prepared candidate token IDs differ from the released codebook")
    label = example["author_emotion_label"]
    if label not in choices:
        raise ContractError(f"unknown label: {label}")
    return {
        "input_ids": list(prepared.full_ids[0]),
        "candidate_ids": candidate_ids,
        "choices": choices,
        "labels": choices.index(label),
    }


def _blocked(category, stage, message, **extra):
    payload = {
        "status": "BLOCKED",
        "blocker": {"category": category, "stage": stage, "message": message, **extra},
        "fit_started": False,
    }
    print(json.dumps(payload, ensure_ascii=False, sort_keys=True))
    return 2


def _load_schema_module(adapter_dir):
    import importlib.util

    path = Path(adapter_dir) / "parallel_schema.py"
    spec = importlib.util.spec_from_file_location("nimble_parallel_schema", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def run_smoke(args) -> dict:
    """One forward/backward/optimizer step on a single row, then save the adapter."""
    release = validate_release(args.adapter)
    validate_model_files(args.base, args.adapter)
    manifest = validate_data_manifest(json.loads((args.data / "manifest.json").read_text(encoding="utf-8")))
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false")
    import torch
    from peft import PeftModel
    from transformers import AutoTokenizer, BitsAndBytesConfig, Qwen3_5ForConditionalGeneration

    if not torch.cuda.is_available():
        raise ContractError("CUDA is required for the Nimble QLoRA smoke")
    schema_module = _load_schema_module(args.adapter)

    tokenizer = AutoTokenizer.from_pretrained(str(args.adapter), local_files_only=True)
    quantization = BitsAndBytesConfig(
        load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=torch.bfloat16,
    )
    base = Qwen3_5ForConditionalGeneration.from_pretrained(
        str(args.base), revision=BASE_REVISION, quantization_config=quantization,
        dtype=torch.bfloat16, attn_implementation="sdpa", device_map={"": 0},
        local_files_only=True,
    )
    base.config.use_cache = False
    model = PeftModel.from_pretrained(base, str(args.adapter), is_trainable=True)
    model.train()

    fit_rows = read_jsonl(args.data / "fit.jsonl")
    example = next(row for row in fit_rows if row["author_emotion_label"] == "anger")
    prepared = schema_module.prepare_prompts(
        tokenizer, example["marked_text"], SCHEMA, release["contract"]["max_length"],
    )
    row = make_row(prepared, example, release["contract"])
    input_ids = torch.tensor([row["input_ids"]], device="cuda")
    attention_mask = torch.ones_like(input_ids)
    candidate_ids = torch.tensor([row["candidate_ids"]], device="cuda")

    trainable = [parameter for parameter in model.parameters() if parameter.requires_grad]
    optimizer = torch.optim.AdamW(trainable, lr=5e-5, foreach=False)
    torch.cuda.reset_peak_memory_stats()
    started = time.perf_counter()
    with torch.autocast("cuda", dtype=torch.bfloat16):
        logits = model(input_ids=input_ids, attention_mask=attention_mask, use_cache=False,
                       logits_to_keep=1).logits[:, -1, :].float()
    selected = logits.gather(1, candidate_ids)
    loss = torch.nn.functional.cross_entropy(selected, torch.tensor([row["labels"]], device="cuda"))
    loss.backward()
    optimizer.step()
    torch.cuda.synchronize()

    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    adapter_out = output / "adapter"
    model.save_pretrained(str(adapter_out))
    report = {
        "status": "SMOKE_PASS",
        "mode": "QLoRA NF4 + CPU/GPU placement",
        "base_model": BASE_MODEL, "base_revision": BASE_REVISION,
        "adapter_repo": ADAPTER_REPO, "adapter_revision": ADAPTER_REVISION,
        "labels": list(LABELS), "contract": CONTRACT_TASK,
        "release": release, "data": {"fit_rows": manifest["counts"]["fit_rows"],
                                     "aux_dev_rows": manifest["counts"]["aux_dev_rows"]},
        "step": {"label": example["author_emotion_label"], "gold_index": row["labels"],
                 "loss": float(loss.detach().cpu()), "prompt_tokens": len(row["input_ids"]),
                 "candidate_ids": row["candidate_ids"]},
        "trainable_parameters": sum(parameter.numel() for parameter in trainable),
        "peak_reserved_bytes": torch.cuda.max_memory_reserved(),
        "peak_allocated_bytes": torch.cuda.max_memory_allocated(),
        "elapsed_ms": (time.perf_counter() - started) * 1000,
        "adapter_sha256": _sha256(adapter_out / "adapter_model.safetensors"),
        "production_promoted": False, "quality_acceptance_claim": False,
    }
    write_json(output / "smoke.json", report, pretty=True)
    return report


def run_fit(args, smoke) -> dict:
    """Bounded five-class fit on the frozen 429/26 split after a saved SMOKE_PASS."""
    os.environ.update(HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", TOKENIZERS_PARALLELISM="false")
    import random

    import torch
    from peft import PeftModel
    from transformers import AutoTokenizer, BitsAndBytesConfig, Qwen3_5ForConditionalGeneration

    release = validate_release(args.adapter)
    validate_model_files(args.base, args.adapter)
    manifest = validate_data_manifest(json.loads((args.data / "manifest.json").read_text(encoding="utf-8")))
    schema_module = _load_schema_module(args.adapter)
    tokenizer = AutoTokenizer.from_pretrained(str(args.adapter), local_files_only=True)
    quantization = BitsAndBytesConfig(
        load_in_4bit=True, bnb_4bit_quant_type="nf4", bnb_4bit_use_double_quant=True,
        bnb_4bit_compute_dtype=torch.bfloat16,
    )
    base = Qwen3_5ForConditionalGeneration.from_pretrained(
        str(args.base), revision=BASE_REVISION, quantization_config=quantization,
        dtype=torch.bfloat16, attn_implementation="sdpa", device_map={"": 0},
        local_files_only=True,
    )
    base.config.use_cache = False
    model = PeftModel.from_pretrained(base, str(args.adapter), is_trainable=True)
    model.train()

    fit_rows = read_jsonl(args.data / "fit.jsonl")
    aux_rows = read_jsonl(args.data / "aux-dev.jsonl")
    support = Counter(row["author_emotion_label"] for row in fit_rows)
    total = len(fit_rows)
    weights = torch.tensor(
        [total / (len(LABELS) * support[label]) if support[label] else 0.0 for label in LABELS],
        dtype=torch.float32, device="cuda",
    )
    trainable = [parameter for parameter in model.parameters() if parameter.requires_grad]
    optimizer = torch.optim.AdamW(trainable, lr=5e-5, foreach=False)
    torch.cuda.reset_peak_memory_stats()
    started = time.perf_counter()
    best, history, steps, stop = None, [], 0, False
    for epoch in range(1, args.epochs + 1):
        model.train()
        order = list(range(len(fit_rows)))
        random.Random(17 + epoch).shuffle(order)
        optimizer.zero_grad(set_to_none=True)
        for position, index in enumerate(order):
            example = fit_rows[index]
            prepared = schema_module.prepare_prompts(
                tokenizer, example["marked_text"], SCHEMA, release["contract"]["max_length"],
            )
            row = make_row(prepared, example, release["contract"])
            input_ids = torch.tensor([row["input_ids"]], device="cuda")
            attention_mask = torch.ones_like(input_ids)
            candidate_ids = torch.tensor([row["candidate_ids"]], device="cuda")
            with torch.autocast("cuda", dtype=torch.bfloat16):
                logits = model(input_ids=input_ids, attention_mask=attention_mask, use_cache=False,
                               logits_to_keep=1).logits[:, -1, :].float()
            selected = logits.gather(1, candidate_ids)
            loss = torch.nn.functional.cross_entropy(
                selected, torch.tensor([row["labels"]], device="cuda"), weight=weights,
            )
            if not torch.isfinite(loss.detach()).item():
                raise ContractError("non-finite training loss")
            (loss / args.gradient_accumulation).backward()
            if (position + 1) % args.gradient_accumulation == 0 or position + 1 == len(order):
                optimizer.step()
                optimizer.zero_grad(set_to_none=True)
                steps += 1
                if steps >= args.max_steps:
                    stop = True
                    break
        model.eval()
        gold, predicted = [], []
        with torch.inference_mode(), torch.autocast("cuda", dtype=torch.bfloat16):
            for example in aux_rows:
                prepared = schema_module.prepare_prompts(
                    tokenizer, example["marked_text"], SCHEMA, release["contract"]["max_length"],
                )
                row = make_row(prepared, example, release["contract"])
                input_ids = torch.tensor([row["input_ids"]], device="cuda")
                attention_mask = torch.ones_like(input_ids)
                candidate_ids = torch.tensor([row["candidate_ids"]], device="cuda")
                logits = model(input_ids=input_ids, attention_mask=attention_mask, use_cache=False,
                               logits_to_keep=1).logits[:, -1, :].float()
                gold.append(example["author_emotion_label"])
                predicted.append(LABELS[int(logits.gather(1, candidate_ids).argmax(dim=1).item())])
        metrics = classification_metrics(gold, predicted, labels=LABELS)
        history.append({"epoch": epoch, "optimizer_steps": steps, "aux_dev": metrics})
        score = metrics["macro_f1"], metrics["min_recall"]
        if best is None or score > best["score"]:
            best = {"score": score, "epoch": epoch, "metrics": metrics}
        if stop:
            break

    output = Path(args.output)
    output.mkdir(parents=True, exist_ok=True)
    adapter_out = output / "adapter-fit"
    model.save_pretrained(str(adapter_out))
    report = {
        "status": "FIT_COMPLETE", "mode": "QLoRA NF4", "labels": list(LABELS),
        "base_model": BASE_MODEL, "base_revision": BASE_REVISION,
        "adapter_repo": ADAPTER_REPO, "adapter_revision": ADAPTER_REVISION,
        "train_rows": manifest["counts"]["fit_rows"], "aux_dev_rows": manifest["counts"]["aux_dev_rows"],
        "class_weights_train_only": {label: (total / (len(LABELS) * support[label]) if support[label] else 0.0)
                                     for label in LABELS},
        "epochs_completed": len(history), "optimizer_steps": steps, "best_epoch": best["epoch"],
        "best_aux_dev": best["metrics"], "history": history,
        "trainable_parameters": sum(parameter.numel() for parameter in trainable),
        "peak_reserved_bytes": torch.cuda.max_memory_reserved(),
        "peak_allocated_bytes": torch.cuda.max_memory_allocated(),
        "elapsed_ms": (time.perf_counter() - started) * 1000,
        "adapter_sha256": _sha256(adapter_out / "adapter_model.safetensors"),
        "production_promoted": False, "quality_acceptance_claim": False,
        "smoke_peak_reserved_bytes": smoke.get("peak_reserved_bytes"),
    }
    write_json(output / "fit.json", report, pretty=True)
    return report


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adapter", type=Path, default=DEFAULT_ADAPTER)
    parser.add_argument("--base", type=Path, default=DEFAULT_BASE)
    parser.add_argument("--data", type=Path, default=DEFAULT_DATA)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--fit", action="store_true", help="run the bounded fit after a saved SMOKE_PASS")
    parser.add_argument("--epochs", type=int, default=2)
    parser.add_argument("--max-steps", type=int, default=60)
    parser.add_argument("--gradient-accumulation", type=int, default=8)
    args = parser.parse_args(argv)
    try:
        if args.fit:
            smoke_path = Path(args.output) / "smoke.json"
            if not smoke_path.is_file():
                return _blocked("SMOKE_GATE_FAIL", "fit_gate", "no saved SMOKE_PASS; run the smoke first")
            smoke = json.loads(smoke_path.read_text(encoding="utf-8"))
            if smoke.get("status") != "SMOKE_PASS":
                return _blocked("SMOKE_GATE_FAIL", "fit_gate", "saved smoke is not SMOKE_PASS")
            report = run_fit(args, smoke)
            print(json.dumps({key: report[key] for key in (
                "status", "mode", "labels", "epochs_completed", "optimizer_steps", "best_epoch",
                "best_aux_dev", "peak_reserved_bytes", "elapsed_ms", "adapter_sha256",
            )}, ensure_ascii=False, sort_keys=True))
            return 0
        report = run_smoke(args)
        print(json.dumps({key: report[key] for key in (
            "status", "mode", "labels", "step", "trainable_parameters",
            "peak_reserved_bytes", "peak_allocated_bytes", "elapsed_ms", "adapter_sha256",
        )}, ensure_ascii=False, sort_keys=True))
        return 0
    except ContractError as error:
        return _blocked("CONTRACT_FAIL", "release_contract", str(error))
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
        return _blocked("RUNTIME_FAIL", "smoke", f"{type(error).__name__}: {error}")


if __name__ == "__main__":
    raise SystemExit(main())
