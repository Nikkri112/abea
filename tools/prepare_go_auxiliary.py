"""Prepare balanced noisy GoEmotions auxiliary data without running training."""

from __future__ import annotations

import argparse
import csv
import io
import json
from collections import Counter
from pathlib import Path

from tools.build_go_emotions_pool import QuotaShortfall
from tools.build_seven_class_pilot import (
    THRESHOLD, cyrillic_ratio, digest, file_hash, grams, jaccard, json_bytes,
    normalized, rank, read_jsonl, write_json, write_jsonl,
)

SEED = "go-auxiliary-r9-v1"
REVISION = "a139ea270e223d4a1d1a00555db41c545a99faef"
DATASET = "SkyWater21/ru_go_emotions_ekman"
LABELS = ("anger", "disgust", "fear", "joy", "sadness", "surprise", "neutral")
QUOTAS = {label: 400 for label in LABELS}
REVIEW_QUOTAS = {"disgust": 12, "surprise": 4, "anger": 4, "neutral": 4}
REVIEW_FIELDS = (
    "source_id", "ru_text", "english_text", "source_label",
    "human_label_correct", "human_translation_ok", "human_notes",
)
HUMAN_REVIEW_FIELDS = REVIEW_FIELDS[4:]
REFERENCE_POOLS = {
    "primary": "seven-class-pilot",
    "v1_dev": "seven-class-blind-dev-pool",
    "v1_test_reserve": "seven-class-test-reserve",
    "dev_v2": "seven-class-blind-dev-v2",
    "test_reserve_v2": "seven-class-test-reserve-v2",
    "human_pilot": "seven-class-human-pilot",
    "human_blind": "seven-class-blind-human",
    "human_clean": "seven-class-human-clean",
    "human_dev_gold": "seven-class-blind-dev-gold",
}
DEFAULT_CACHE = Path(r"C:\Users\nikki\AppData\Local\absea-emotion\cache")
DEFAULT_OUTPUT = Path(r"C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\go-auxiliary")


def _group():
    return {"ids": set(), "texts": set(), "norms": set(), "rows": [], "files": [], "document_rows": 0}


def load_references(cache):
    """Load only the designated news/human references, never prior Go pools."""
    groups = {}
    for name, directory in REFERENCE_POOLS.items():
        root = Path(cache) / directory
        group = _group()
        by_norm = {}
        for path in sorted(root.glob("*.jsonl"), key=lambda item: item.name) if root.exists() else []:
            group["files"].append({"path": str(path.resolve()), "sha256": file_hash(path)})
            for line_number, row in enumerate(read_jsonl(path), 1):
                if not isinstance(row, dict):
                    continue
                for key in ("document_id", "id"):
                    if isinstance(row.get(key), str) and row[key]:
                        group["ids"].add(row[key])
                if not isinstance(row.get("text"), str) or not row["text"].strip():
                    continue
                text = row["text"].strip()
                norm = normalized(text)
                group["document_rows"] += 1
                group["texts"].add(text)
                group["norms"].add(norm)
                by_norm.setdefault(norm, {
                    "norm": norm, "grams": grams(text), "origin": f"{path.resolve()}:{line_number}",
                })
        group["rows"] = list(by_norm.values())
        groups[name] = group
    combined = _group()
    by_norm = {}
    for group in groups.values():
        for key in ("ids", "texts", "norms"):
            combined[key].update(group[key])
        combined["files"].extend(group["files"])
        combined["document_rows"] += group["document_rows"]
        for row in group["rows"]:
            by_norm.setdefault(row["norm"], row)
    combined["rows"] = list(by_norm.values())
    combined["groups"] = groups
    combined["missing_pools"] = [name for name, directory in REFERENCE_POOLS.items()
                                 if not (Path(cache) / directory).is_dir()]
    return combined


def load_pool(rows, references, quotas):
    pool = {}
    source_ids = set()
    rejected = Counter()
    for row_number, row in enumerate(rows, 1):
        rejected["source_rows"] += 1
        labels = row.get("labels_ekman")
        if not isinstance(labels, (list, tuple)) or len(labels) != 1 or labels[0] not in range(len(LABELS)):
            rejected["not_exactly_one_valid_ekman_label"] += 1
            continue
        label = LABELS[labels[0]]
        if label not in quotas:
            rejected["unrequested_label"] += 1
            continue
        source_id = row.get("id")
        if not isinstance(source_id, str) or not source_id.strip():
            rejected["missing_source_id"] += 1
            continue
        source_id = source_id.strip()
        if source_id in source_ids:
            rejected["duplicate_source_id"] += 1
            continue
        text, english = row.get("ru_text"), row.get("text")
        if not isinstance(text, str) or not isinstance(english, str) or not english.strip():
            rejected["missing_parallel_text"] += 1
            continue
        text, english = text.strip(), english.strip()
        if not 30 <= len(text) <= 320:
            rejected["length"] += 1
            continue
        ratio = cyrillic_ratio(text)
        if ratio < 0.60:
            rejected["cyrillic"] += 1
            continue
        norm = normalized(text)
        document_id = "go-aux-" + digest(norm.encode("utf-8"))[:24]
        if document_id in references["ids"] or source_id in references["ids"]:
            rejected["reference_id"] += 1
            continue
        if text in references["texts"] or norm in references["norms"]:
            rejected["reference_text"] += 1
            continue
        if norm in pool:
            rejected["duplicate_normalized_source"] += 1
            continue
        source_ids.add(source_id)
        pool[norm] = {
            "document_id": document_id, "source_id": source_id, "source_row": row_number,
            "text": text, "english_text": english, "normalized": norm, "grams": grams(text),
            "cyrillic_ratio": ratio, "label": label,
        }
    return pool, dict(sorted(rejected.items()))


def select_documents(pool, references, quotas, seed):
    selected = []
    stats = {}
    selected_ids, selected_texts, selected_norms = set(), set(), set()
    max_selected_jaccard = 0.0
    for label, quota in quotas.items():
        if type(quota) is not int or quota < 0:
            raise ValueError(f"invalid quota for {label}: {quota}")
        candidates = [item for item in pool.values() if item["label"] == label]
        stats[label] = Counter(selected=0, eligible_pool=len(candidates))
        for item in sorted(candidates, key=lambda value: (rank(value, label, seed), value["document_id"])):
            if stats[label]["selected"] == quota:
                break
            if item["document_id"] in selected_ids or item["text"] in selected_texts or item["normalized"] in selected_norms:
                stats[label]["duplicate_selected"] += 1
                continue
            max_reference = max((jaccard(item["grams"], ref["grams"]) for ref in references["rows"]), default=0.0)
            if max_reference >= THRESHOLD:
                stats[label]["near_reference_rejected"] += 1
                continue
            max_selected = max((jaccard(item["grams"], other["grams"]) for other in selected), default=0.0)
            if max_selected >= THRESHOLD:
                stats[label]["near_selected_rejected"] += 1
                continue
            max_selected_jaccard = max(max_selected_jaccard, max_selected)
            item["max_reference_jaccard"] = max_reference
            selected.append(item)
            selected_ids.add(item["document_id"])
            selected_texts.add(item["text"])
            selected_norms.add(item["normalized"])
            stats[label]["selected"] += 1
    shortfalls = {label: quota - stats[label]["selected"] for label, quota in quotas.items()
                  if stats[label]["selected"] < quota}
    result = {label: dict(sorted(values.items())) for label, values in stats.items()}
    if shortfalls:
        result["source_rejections"] = references.get("source_rejections", {})
        raise QuotaShortfall(shortfalls, result)
    selected.sort(key=lambda item: (rank(item, "output_order", seed), item["document_id"]))
    return selected, result, {
        "selected_pairs": len(selected) * (len(selected) - 1) // 2,
        "near_duplicate_selected_pairs": 0,
        "max_selected_pair_jaccard": max_selected_jaccard,
    }


def _overlap(selected, reference):
    scores = [jaccard(item["grams"], ref["grams"]) for item in selected for ref in reference["rows"]]
    return {
        "id_overlap": sum(item["document_id"] in reference["ids"] or item["source_id"] in reference["ids"]
                          for item in selected),
        "exact_overlap": sum(item["text"] in reference["texts"] for item in selected),
        "normalized_overlap": sum(item["normalized"] in reference["norms"] for item in selected),
        "near_overlap": sum(score >= THRESHOLD for score in scores),
        "pairs_checked": len(scores),
        "max_jaccard": max(scores, default=0.0),
    }


def _review_rows(selected, quotas, seed):
    review = []
    for label, quota in quotas.items():
        candidates = [item for item in selected if item["label"] == label]
        ranked = sorted(candidates, key=lambda value: (rank(value, "quality-review-" + label, seed),
                                                       value["document_id"]))
        if len(ranked) < quota:
            raise ValueError(f"insufficient selected rows for {label} quality review")
        for item in ranked[:quota]:
            review.append({
                "source_id": item["source_id"], "ru_text": item["text"],
                "english_text": item["english_text"], "source_label": label,
                **{field: "" for field in HUMAN_REVIEW_FIELDS},
            })
    return review


def safe_csv_text(value):
    return "'" + value if value.lstrip().startswith(("=", "+", "-", "@")) else value


def _write_review(path, rows):
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=REVIEW_FIELDS, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        row = dict(row)
        for field in ("ru_text", "english_text", "human_notes"):
            row[field] = safe_csv_text(row[field])
        writer.writerow(row)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(stream.getvalue().encode("utf-8-sig"))


def build_package(rows, cache, output, *, quotas=QUOTAS, review_quotas=REVIEW_QUOTAS,
                  seed=SEED, source_path=None):
    """Public synthetic/real builder seam; no artifacts are written on shortfall."""
    cache, output = Path(cache), Path(output)
    references = load_references(cache)
    pool, rejections = load_pool(rows, references, quotas)
    references["source_rejections"] = rejections
    selected, selection_stats, selected_leakage = select_documents(pool, references, quotas, seed)
    review = _review_rows(selected, review_quotas, seed)
    train = [{
        "id": item["document_id"], "text": item["text"], "label": item["label"],
        "provenance": {
            "kind": "noisy auxiliary", "absa_gold": False, "dataset": DATASET,
            "split": "train", "revision": REVISION,
            "source_id": item["source_id"], "source_row": item["source_row"],
        },
    } for item in selected]
    global_overlap = _overlap(selected, references)
    group_overlaps = {name: _overlap(selected, group) for name, group in references["groups"].items()}
    leakage = {
        "near_duplicate_rule": "character 5-gram Jaccard of normalized text < 0.85",
        "threshold": THRESHOLD,
        "exact_overlap_references": global_overlap["exact_overlap"],
        "normalized_overlap_references": global_overlap["normalized_overlap"],
        "id_overlap_references": global_overlap["id_overlap"],
        "near_duplicate_overlap_references": global_overlap["near_overlap"],
        "max_selected_to_reference_jaccard": global_overlap["max_jaccard"],
        "reference_pairs_checked": global_overlap["pairs_checked"],
        **selected_leakage,
        "by_reference_group": group_overlaps,
    }
    zero_keys = ("id_overlap", "exact_overlap", "normalized_overlap", "near_overlap")
    assert not any(global_overlap[key] for key in zero_keys)
    assert not any(overlap[key] for overlap in group_overlaps.values() for key in zero_keys)
    assert leakage["near_duplicate_selected_pairs"] == 0
    assert len(selected) == sum(quotas.values())
    assert Counter(item["label"] for item in selected) == Counter(quotas)
    assert all(not any(row[field] for field in HUMAN_REVIEW_FIELDS) for row in review)

    write_jsonl(output / "train.jsonl", train)
    _write_review(output / "quality-review.csv", review)
    source_path = Path(source_path) if source_path is not None else None
    manifest = {
        "task": "task-122", "seed": seed,
        "serialization": "UTF-8 JSONL/JSON, ensure_ascii=false, sort_keys=true, LF; review CSV UTF-8 BOM",
        "counts": {
            "documents": len(train), "class_counts": dict(sorted(Counter(row["label"] for row in train).items())),
            "unique_ids": len({row["id"] for row in train}),
            "unique_normalized_texts": len({normalized(row["text"]) for row in train}),
            "quality_review_rows": len(review),
            "review_class_counts": dict(sorted(Counter(row["source_label"] for row in review).items())),
            "review_rows_with_empty_human_fields": len(review),
        },
        "selection": {
            "method": "exactly one labels_ekman; fixed-seed SHA256 rank per label; deterministic output shuffle",
            "quotas": quotas, "review_quotas": review_quotas,
            "codepoints_inclusive": [30, 320], "minimum_cyrillic_letter_ratio": 0.60,
            "normalization": "Unicode NFKC, whitespace collapse, casefold",
            "python_prng": False, "wall_clock": False,
            "strata": selection_stats, "source_rejections": rejections,
        },
        "references": {
            "policy": "all JSONL in designated primary/v1/v2/human pools; prior Go pools excluded",
            "pools": REFERENCE_POOLS, "missing_pools": references["missing_pools"],
            "files": references["files"], "document_rows": references["document_rows"],
            "unique_available_ids": len(references["ids"]),
            "unique_normalized_texts": len(references["norms"]),
            "inventory_sha256": digest(json_bytes(references["files"])),
        },
        "leakage": leakage,
        "source": {
            "dataset": DATASET, "split": "train", "revision": REVISION,
            "path": str(source_path.resolve()) if source_path else None,
            "sha256": file_hash(source_path) if source_path and source_path.exists() else None,
            "source_labels": "noisy comment-level auxiliary labels; not ABSA gold",
            "english_text_written_to_train": False, "news_worklists_modified": False,
            "network": False, "training": False, "inference": False,
        },
        "quality_gate": {
            "dataset_preparation_status": "PASS", "human_review_status": "PENDING",
            "human_review_required_before_training": True, "training_allowed": False,
            "training_run": False, "reviewed_rows": 0,
            "rule": "Complete label and parallel-translation review before any full training decision",
        },
        "builder_sha256": file_hash(Path(__file__).resolve()),
        "artifacts": {
            name: {"bytes": (output / name).stat().st_size, "sha256": file_hash(output / name)}
            for name in ("train.jsonl", "quality-review.csv")
        },
    }
    write_json(output / "manifest.json", manifest, pretty=True)
    return manifest


def read_parquet(path):
    import pyarrow.parquet as pq
    return pq.read_table(Path(path), columns=["ru_text", "text", "labels_ekman", "id"]).to_pylist()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--source", type=Path)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--seed", default=SEED)
    args = parser.parse_args(argv)
    missing = [directory for directory in REFERENCE_POOLS.values() if not (args.cache / directory).is_dir()]
    if missing:
        parser.error(f"missing designated reference pools: {missing}")
    source = args.source or args.cache / "datasets/ru-go-emotions-ekman/train.parquet"
    manifest = build_package(read_parquet(source), args.cache, args.output, seed=args.seed, source_path=source)
    print(json.dumps({
        "status": "PASS", "output": str(args.output.resolve()), "counts": manifest["counts"],
        "leakage": {key: value for key, value in manifest["leakage"].items() if key != "by_reference_group"},
        "manifest_sha256": file_hash(args.output / "manifest.json"),
    }, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
