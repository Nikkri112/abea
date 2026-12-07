import hashlib
import json
from types import SimpleNamespace

import pytest

from tools.train_nimble_qlora import (
    ADAPTER_REVISION,
    BASE_MODEL,
    BASE_REVISION,
    LABELS,
    TARGET_MODULES,
    ContractError,
    make_row,
    main,
    validate_data_manifest,
    validate_model_files,
    validate_release,
)


def _hash(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _release(tmp_path):
    adapter = tmp_path / "adapter"
    adapter.mkdir()
    sources = {}
    for name in ("candidate_schema.py", "parallel_schema.py", "extended_schema.py"):
        path = adapter / name
        path.write_text(f"# {name}\n", encoding="utf-8")
        sources[name] = _hash(path)
    weights = adapter / "adapter_model.safetensors"
    weights.write_bytes(b"small-test-adapter")
    (adapter / "SHA256SUMS").write_text(
        f"{_hash(weights)}  adapter_model.safetensors\n", encoding="utf-8"
    )
    contract = {
        "task": "schema_candidate_classification_v2",
        "model": BASE_MODEL,
        "revision": BASE_REVISION,
        "max_length": 8192,
        "candidate_encoding": "uppercase_single_token_v1",
        "candidate_token_ids": [11, 12, 13, 14, 15],
        "prompt_code_sha256": sources["parallel_schema.py"],
        "prompt_source_sha256": sources,
    }
    config = {
        "base_model_name_or_path": BASE_MODEL,
        "revision": BASE_REVISION,
        "peft_type": "LORA",
        "task_type": "CAUSAL_LM",
        "inference_mode": True,
        "r": 16,
        "lora_alpha": 32,
        "lora_dropout": 0.05,
        "target_modules": list(TARGET_MODULES),
    }
    (adapter / "schema_config.json").write_text(json.dumps(contract), encoding="utf-8")
    (adapter / "adapter_config.json").write_text(json.dumps(config), encoding="utf-8")
    return adapter


def test_validate_release_checks_v2_sources_and_released_adapter(tmp_path):
    adapter = _release(tmp_path)

    result = validate_release(adapter)

    assert result["contract"]["task"] == "schema_candidate_classification_v2"
    assert result["adapter_config"]["inference_mode"] is True
    assert result["adapter_config"]["revision"] == ADAPTER_REVISION or BASE_REVISION
    assert result["adapter_model_sha256"] == _hash(adapter / "adapter_model.safetensors")

    (adapter / "parallel_schema.py").write_text("changed", encoding="utf-8")
    with pytest.raises(ContractError, match="prompt source hash"):
        validate_release(adapter)


def test_validate_model_files_requires_every_index_shard(tmp_path):
    adapter = _release(tmp_path)
    base = tmp_path / "base"
    base.mkdir()
    names = ["model-00001-of-00002.safetensors", "model-00002-of-00002.safetensors"]
    (base / "model.safetensors.index.json").write_text(json.dumps({
        "weight_map": {"a": names[0], "b": names[1]}
    }), encoding="utf-8")
    (base / names[0]).write_bytes(b"first")

    with pytest.raises(ContractError, match="missing or empty base shards"):
        validate_model_files(base, adapter)
    (base / names[1]).write_bytes(b"second")

    result = validate_model_files(base, adapter)
    assert result["base_shards"] == names
    assert len(result["base_sha256"]) == 2


def test_data_manifest_locks_exact_frozen_fit_and_aux_dev():
    manifest = {
        "labels": list(LABELS),
        "counts": {"fit_rows": 429, "aux_dev_rows": 26},
        "test_reserve_used": False,
        "old_locked_used": False,
        "fit_sha256": "a" * 64,
        "aux_dev_sha256": "b" * 64,
    }
    assert validate_data_manifest(manifest)["counts"]["fit_rows"] == 429
    manifest["counts"]["fit_rows"] = 428
    with pytest.raises(ContractError, match="429/26"):
        validate_data_manifest(manifest)
    manifest["counts"]["fit_rows"] = 429
    manifest["test_reserve_used"] = True
    with pytest.raises(ContractError, match="reserve"):
        validate_data_manifest(manifest)


def test_make_row_preserves_candidate_order_and_gold_index():
    example = {
        "document_id": "doc", "aspect_id": "aspect", "marked_text": "context",
        "author_emotion_label": "neutral",
    }
    prepared = SimpleNamespace(
        full_ids=[[1, 2, 3]], candidate_ids=[[11, 12, 13, 14, 15]],
        choices=[list(LABELS)],
    )

    row = make_row(prepared, example, {"candidate_token_ids": [11, 12, 13, 14, 15]})

    assert row["choices"] == list(LABELS)
    assert row["labels"] == 4
    assert row["input_ids"] == [1, 2, 3]
    with pytest.raises(ContractError, match="candidate token IDs"):
        make_row(prepared, example, {"candidate_token_ids": [11, 12, 13, 14, 99]})


def test_cli_fit_gate_and_contract_failure_are_structured(tmp_path, capsys):
    assert main(["--fit", "--output", str(tmp_path / "fit")]) == 2
    blocked = json.loads(capsys.readouterr().out)
    assert blocked["status"] == "BLOCKED"
    assert blocked["blocker"]["category"] == "SMOKE_GATE_FAIL"
    assert blocked["fit_started"] is False

    assert main(["--adapter", str(tmp_path / "missing"), "--output", str(tmp_path / "smoke")]) == 2
    blocked = json.loads(capsys.readouterr().out)
    assert blocked["blocker"]["category"] == "CONTRACT_FAIL"
    assert blocked["blocker"]["stage"] == "release_contract"
    assert blocked["fit_started"] is False
