"""Build an unannotated train candidate pool from pinned single-label RU GoEmotions rows."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

from absa_emotion.aspects import entity_candidates, load_aspects
from tools.build_seven_class_pilot import (
    THRESHOLD, aspect_candidate, cyrillic_ratio, digest, file_hash, grams, jaccard, json_bytes,
    load_references, normalized, rank, read_jsonl, write_json, write_jsonl,
)

SEED = "seven-class-train-expansion-r9-v3"
REVISION = "a139ea270e223d4a1d1a00555db41c545a99faef"
LABELS = ("anger", "disgust", "fear", "joy", "sadness", "surprise", "neutral")
QUOTAS = {"disgust": 20, "surprise": 10, "joy": 10, "sadness": 10, "fear": 10, "anger": 10, "neutral": 10}


class QuotaShortfall(ValueError):
    def __init__(self, shortfalls, stats):
        self.shortfalls = shortfalls
        self.stats = stats
        super().__init__(f"insufficient single-label candidates: {shortfalls}")


def load_pool(rows, references, quotas):
    pool = {bucket: {} for bucket in quotas}
    rejected = Counter()
    for row_number, row in enumerate(rows, 1):
        rejected["source_rows"] += 1
        labels = row.get("labels_ekman")
        if not isinstance(labels, (list, tuple)) or len(labels) != 1 or labels[0] not in range(len(LABELS)):
            rejected["not_exactly_one_valid_ekman_label"] += 1
            continue
        bucket = LABELS[labels[0]]
        if bucket not in quotas:
            rejected["unrequested_bucket"] += 1
            continue
        text = row.get("ru_text")
        if not isinstance(text, str):
            rejected["missing_ru_text"] += 1
            continue
        text = text.strip()
        if not 30 <= len(text) <= 320:
            rejected["length"] += 1
            continue
        ratio = cyrillic_ratio(text)
        if ratio < 0.60:
            rejected["cyrillic"] += 1
            continue
        norm = normalized(text)
        document_id = "r9-go-" + digest(norm.encode("utf-8"))[:24]
        if document_id in references["ids"]:
            rejected["reference_id"] += 1
            continue
        if text in references["texts"] or norm in references["norms"]:
            rejected["reference_text"] += 1
            continue
        if norm in pool[bucket]:
            rejected["duplicate_normalized_pool"] += 1
            continue
        pool[bucket][norm] = {
            "document_id": document_id, "text": text, "normalized": norm, "grams": grams(text),
            "cyrillic_ratio": ratio, "bucket": bucket, "source_record_id": row.get("id"),
            "source_row": row_number,
        }
    return pool, dict(sorted(rejected.items()))


def select_documents(pool, references, quotas, seed=SEED):
    selected, stats = [], {}
    selected_ids, selected_texts, selected_norms = set(), set(), set()

    def accept(item, bucket):
        if item["document_id"] in selected_ids or item["text"] in selected_texts or item["normalized"] in selected_norms:
            stats[bucket]["duplicate_selected"] += 1
            return
        max_reference = max((jaccard(item["grams"], ref["grams"]) for ref in references["rows"]), default=0.0)
        if max_reference >= THRESHOLD:
            stats[bucket]["near_reference_rejected"] += 1
            return
        if any(jaccard(item["grams"], other["grams"]) >= THRESHOLD for other in selected):
            stats[bucket]["near_selected_rejected"] += 1
            return
        item["max_reference_jaccard"] = max_reference
        selected.append(item)
        selected_ids.add(item["document_id"])
        selected_texts.add(item["text"])
        selected_norms.add(item["normalized"])
        stats[bucket]["selected"] += 1

    for bucket, quota in quotas.items():
        if not isinstance(quota, int) or quota < 0:
            raise ValueError(f"invalid quota for {bucket}: {quota}")
        stats[bucket] = Counter(selected=0, eligible_pool=len(pool[bucket]))
        for item in sorted(pool[bucket].values(), key=lambda value: (rank(value, bucket, seed), value["document_id"])):
            if stats[bucket]["selected"] == quota:
                break
            accept(item, bucket)
    shortfalls = {bucket: quota - stats[bucket]["selected"] for bucket, quota in quotas.items()
                  if stats[bucket]["selected"] < quota}
    stats = {bucket: dict(sorted(values.items())) for bucket, values in stats.items()}
    if shortfalls:
        raise QuotaShortfall(shortfalls, stats)
    selected.sort(key=lambda item: (rank(item, "output_order", seed), item["document_id"]))
    return selected, stats


def build_package(rows, cache, output, workspace, *, quotas=QUOTAS, seed=SEED, source_path=None):
    """Public synthetic/real builder seam; no artifacts are written on quota shortfall."""
    cache, output, workspace = Path(cache), Path(output), Path(workspace)
    references = load_references(cache, output)
    pool, rejections = load_pool(rows, references, quotas)
    selected, selection_stats = select_documents(pool, references, quotas, seed)
    assert len(selected) == sum(quotas.values())
    assert Counter(item["bucket"] for item in selected) == Counter(quotas)
    themes, entities = load_aspects(workspace / "config/aspects.json", workspace / "config/entity_aspects.json")

    candidates, worklist, annotation_rows, provenance = [], [], [], []
    removed = 0
    for order, item in enumerate(selected, 1):
        raw_entities = entity_candidates(item["text"], entities)
        extracted = entity_candidates(item["text"], entities, dedup_entities=True)
        removed += len(raw_entities) - len(extracted)
        aspects = [aspect_candidate(item["text"], aspect) for aspect in themes]
        aspects.extend(aspect_candidate(item["text"], aspect, spans) for aspect, spans in extracted)
        candidates.append({"document_id": item["document_id"], "text": item["text"], "aspect_candidates": aspects})
        worklist.append({"document_id": item["document_id"], "text": item["text"], "aspect_candidates": aspects,
                         "human_labels": [], "human_notes": ""})
        for aspect in aspects:
            if aspect["status"] == "mentioned":
                annotation_rows.append({
                    "document_id": item["document_id"], "aspect_id": aspect["aspect_id"],
                    "label": aspect["label"], "aspect_type": aspect["aspect_type"], "mentions": aspect["mentions"],
                    "author_emotion_label": "", "needs_adjudication": False, "annotator_id": "", "verified_at": "",
                    "second_annotator_id": "", "agreed": "", "locked": False, "human_notes": "",
                    "aspect_valid": "", "aspect_review_note": "",
                })
        provenance.append({
            "document_id": item["document_id"], "selection_order": order,
            "text_sha256": digest(item["text"].encode("utf-8")),
            "normalized_text_sha256": digest(item["normalized"].encode("utf-8")),
            "codepoints": len(item["text"]), "cyrillic_ratio": item["cyrillic_ratio"],
            "max_reference_jaccard": item["max_reference_jaccard"],
            "selection": {"bucket": item["bucket"], "method": "go_emotions_single_label_ekman_retrieval",
                          "selection_only_not_gold": True},
            "source": {"dataset": "SkyWater21/ru_go_emotions_ekman", "split": "train", "revision": REVISION,
                       "source_row": item["source_row"], "source_record_id": item["source_record_id"]},
        })

    selected_pairs = [jaccard(left["grams"], right["grams"])
                      for index, left in enumerate(selected) for right in selected[index + 1:]]
    leakage = {
        "near_duplicate_rule": "character 5-gram Jaccard of normalized text < 0.85", "threshold": THRESHOLD,
        "exact_overlap_references": sum(item["text"] in references["texts"] for item in selected),
        "normalized_overlap_references": sum(item["normalized"] in references["norms"] for item in selected),
        "id_overlap_references": sum(item["document_id"] in references["ids"] for item in selected),
        "near_duplicate_overlap_references": sum(item["max_reference_jaccard"] >= THRESHOLD for item in selected),
        "selected_pairs": len(selected_pairs), "near_duplicate_selected_pairs": sum(x >= THRESHOLD for x in selected_pairs),
        "max_selected_pair_jaccard": max(selected_pairs, default=0.0),
        "max_selected_to_reference_jaccard": max((item["max_reference_jaccard"] for item in selected), default=0.0),
    }
    assert not any(leakage[key] for key in ("exact_overlap_references", "normalized_overlap_references",
                   "id_overlap_references", "near_duplicate_overlap_references", "near_duplicate_selected_pairs"))

    artifact_names = ["candidates.jsonl", "worklist.jsonl", "annotation-rows.jsonl", "provenance.jsonl"]
    for name, rows in zip(artifact_names, (candidates, worklist, annotation_rows, provenance)):
        write_jsonl(output / name, rows)
    flat_aspects = [aspect for row in candidates for aspect in row["aspect_candidates"]]
    source_path = Path(source_path) if source_path is not None else None
    manifest = {
        "version": seed, "task": "task-119", "seed": seed,
        "serialization": "UTF-8 JSONL/JSON, ensure_ascii=false, sort_keys=true, LF terminator",
        "counts": {
            "documents": len(selected), "unique_document_ids": len({item["document_id"] for item in selected}),
            "unique_normalized_texts": len({item["normalized"] for item in selected}),
            "by_selection_cue": dict(sorted(Counter(item["bucket"] for item in selected).items())),
            "aspect_candidates": len(flat_aspects),
            "mentioned_aspect_candidates": sum(aspect["status"] == "mentioned" for aspect in flat_aspects),
            "aspect_mentions": sum(len(aspect["mentions"]) for aspect in flat_aspects),
            "annotation_rows": len(annotation_rows), "theme_candidates_per_document": len(themes),
            "emotional_gold_documents": 0,
        },
        "selection": {
            "method": "exactly one labels_ekman; fixed-seed SHA256 rank per exact bucket; deterministic output shuffle",
            "quotas": quotas, "codepoints_inclusive": [30, 320], "minimum_cyrillic_letter_ratio": 0.60,
            "normalization": "Unicode NFKC, whitespace collapse, casefold", "document_id_prefix": "r9-go-",
            "strata": selection_stats, "python_prng": False, "wall_clock": False,
        },
        "references": {
            "policy": "all cached non-dataset JSONL document_id+text rows outside this output",
            "files": references["files"], "document_rows": references["document_rows"],
            "unique_document_ids": len(references["ids"]), "unique_normalized_texts": len(references["norms"]),
            "inventory_sha256": digest(json_bytes(references["files"])),
        },
        "leakage": leakage,
        "annotation": {
            "human_labels_empty_documents": len(worklist), "human_notes_empty_documents": len(worklist),
            "annotation_rows_with_empty_human_fields": len(annotation_rows),
            "annotation_rows_with_empty_aspect_review_fields": len(annotation_rows),
            "retrieval_hints_are_gold": False, "source_or_retrieval_hints_in_candidates_worklist_blind_csv": False,
            "needs_adjudication": False, "locked": False,
        },
        "aspect_extraction": {
            "implementation": "absa_emotion.aspects.entity_candidates + sentence_context", "dedup_entities": True,
            "dedup_removed_entity_candidates": removed,
            "implementation_sha256": file_hash(workspace / "src/absa_emotion/aspects.py")
                if (workspace / "src/absa_emotion/aspects.py").exists() else None,
            "themes_sha256": file_hash(workspace / "config/aspects.json"),
            "entities_sha256": file_hash(workspace / "config/entity_aspects.json"),
            "theme_count": len(themes), "entity_dictionary_count": len(entities), "llm": False,
        },
        "source_integrity": {
            "dataset": "SkyWater21/ru_go_emotions_ekman", "split": "train", "revision": REVISION,
            "path": str(source_path.resolve()) if source_path else None,
            "sha256": file_hash(source_path) if source_path and source_path.exists() else None,
            "rejections": rejections, "network": False, "downloads": False, "inference": False, "training": False,
            "train_dev_test_split_created": False, "locked_evaluation_run": False,
            "source_labels_used_for": "single-label retrieval only", "source_labels_copied_to_human_labels": False,
            "english_source_text_read_by_cli": False,
        },
        "builder_sha256": file_hash(Path(__file__).resolve()),
        "helper_sha256": {
            name: file_hash(workspace / "tools" / name) if (workspace / "tools" / name).exists() else None
            for name in ("build_seven_class_pilot.py", "build_annotation_pool.py")
        },
        "artifacts": [{"path": name, "bytes": (output / name).stat().st_size, "sha256": file_hash(output / name)}
                      for name in artifact_names],
    }
    write_json(output / "manifest.json", manifest, pretty=True)
    checksum_paths = [output / name for name in (*artifact_names, "manifest.json")]
    (output / "SHA256SUMS").write_text(
        "".join(f"{file_hash(path)}  {path.name}\n" for path in sorted(checksum_paths, key=lambda item: item.name)),
        encoding="utf-8", newline="\n",
    )
    return manifest


def read_parquet(path):
    import pyarrow.parquet as pq
    return pq.read_table(Path(path), columns=["ru_text", "labels_ekman", "id"]).to_pylist()


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=Path(r"C:\Users\nikki\AppData\Local\absea-emotion\cache"))
    parser.add_argument("--workspace", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--source", type=Path)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--seed", default=SEED)
    args = parser.parse_args(argv)
    source = args.source or args.cache / "datasets/ru-go-emotions-ekman/train.parquet"
    output = args.output or args.cache / "seven-class-train-expansion-v3"
    manifest = build_package(read_parquet(source), args.cache, output, args.workspace,
                             seed=args.seed, source_path=source)
    print(json.dumps({"status": "PASS", "output": str(output.resolve()), "counts": manifest["counts"],
                      "leakage": manifest["leakage"], "manifest_sha256": file_hash(output / "manifest.json"),
                      "sha256sums_sha256": file_hash(output / "SHA256SUMS")}, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
