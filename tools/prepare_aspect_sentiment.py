"""Prepare exact-span CABSAR/RuOpinionNE aspect-sentiment data without training."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from absa_emotion.aspects import Aspect, entity_candidates
from tools.build_seven_class_pilot import (
    THRESHOLD, digest, file_hash, grams, jaccard, json_bytes, normalized,
    read_jsonl, write_json, write_jsonl,
)
from tools.prepare_go_auxiliary import DEFAULT_CACHE, REFERENCE_POOLS, load_references

LABELS = ("positive", "negative", "neutral")
CABSAR_LABELS = {0: "neutral", 1: "positive", 2: "negative"}
RUOPINION_LABELS = {"POS": "positive", "NEG": "negative"}
CABSAR_REVISION = "8623f9a906e4b2c18ad8c50512d91d74315f6104"
RUOPINION_REVISION = "d0c70f15b74c63de5934fa5251cda5c8cee3d9db"
SOURCES = {
    "cabsar-fit": {
        "path": "cabsar/lenta-train.jsonl", "dataset": "CABSAR", "split": "fit",
        "dataset_split": "train", "revision": CABSAR_REVISION,
    },
    "cabsar-dev": {
        "path": "cabsar/lenta-test.jsonl", "dataset": "CABSAR", "split": "dev",
        "dataset_split": "test", "revision": CABSAR_REVISION,
    },
    "ruopinionne-fit": {
        "path": "ruopinionne-2024/train.jsonl", "dataset": "RuOpinionNE-2024", "split": "fit",
        "dataset_split": "train", "revision": RUOPINION_REVISION,
    },
    "ruopinionne-dev": {
        "path": "ruopinionne-2024/validation_labeled.jsonl", "dataset": "RuOpinionNE-2024", "split": "dev",
        "dataset_split": "validation_labeled", "revision": RUOPINION_REVISION,
    },
}
DEFAULT_OUTPUT = Path(r"C:\Users\nikki\AppData\Local\absea-emotion\runtime\encoder\aspect-sentiment")


def _aspect_id(prefix, texts, ner=None):
    value = [ner, [normalized(text) for text in texts]]
    return prefix + "-" + digest(json_bytes(value))[:16]


def _document_group(documents):
    return {
        "ids": {item["document_id"] for item in documents},
        "texts": {item["text"].strip() for item in documents},
        "norms": {item["normalized"] for item in documents},
        "rows": [{"norm": item["normalized"], "grams": item["grams"]} for item in documents],
    }


def _overlap(documents, reference):
    scores = [jaccard(item["grams"], ref["grams"]) for item in documents for ref in reference["rows"]]
    return {
        "id_overlap": sum(
            item["document_id"] in reference["ids"]
            or any(str(value) in reference["ids"] for value in item["source_record_ids"])
            for item in documents
        ),
        "exact_overlap": sum(item["text"].strip() in reference["texts"] for item in documents),
        "normalized_overlap": sum(item["normalized"] in reference["norms"] for item in documents),
        "near_overlap": sum(score >= THRESHOLD for score in scores),
        "pairs_checked": len(scores),
        "max_jaccard": max(scores, default=0.0),
    }


def _assert_zero(overlap):
    assert not any(overlap[key] for key in ("id_overlap", "exact_overlap", "normalized_overlap", "near_overlap"))


def build_package(source_rows, cache, output, *, source_paths=None):
    """Public synthetic/real builder seam; inputs are rows keyed by SOURCES."""
    cache, output = Path(cache), Path(output)
    source_paths = source_paths or {}
    references = load_references(cache)
    source_stats = {
        key: {
            "dataset": spec["dataset"], "split": spec["split"], "dataset_split": spec["dataset_split"],
            "revision": spec["revision"], "source_rows": len(source_rows.get(key, [])),
            "path": str(Path(source_paths[key]).resolve()) if key in source_paths else None,
            "sha256": file_hash(Path(source_paths[key])) if key in source_paths else None,
            "rejections": Counter(),
        }
        for key, spec in SOURCES.items()
    }
    raw_documents = {"fit": {}, "dev": {}}
    for key, spec in SOURCES.items():
        rejections = source_stats[key]["rejections"]
        for line_number, row in enumerate(source_rows.get(key, []), 1):
            text = row.get("context", {}).get("text") if spec["dataset"] == "CABSAR" else row.get("text")
            if not isinstance(text, str) or not normalized(text):
                rejections["invalid_text"] += 1
                continue
            norm = normalized(text)
            documents = raw_documents[spec["split"]]
            if norm not in documents:
                documents[norm] = {
                    "document_id": "r9-" + digest(norm.encode("utf-8"))[:24],
                    "text": text, "normalized": norm, "grams": grams(text),
                    "source_record_ids": set(), "entries": [],
                }
            document = documents[norm]
            if document["text"] != text:
                rejections["normalized_text_variant"] += 1
                continue
            if row.get("sent_id") is not None:
                document["source_record_ids"].add(str(row["sent_id"]))
            document["entries"].append((key, line_number, row))

    rejections = {"fit": Counter(), "dev": Counter()}
    kept = {"fit": {}, "dev": {}}
    for split in ("dev", "fit"):
        other_documents = list(kept["dev"].values()) if split == "fit" else []
        other = _document_group(other_documents)
        for norm, document in sorted(raw_documents[split].items()):
            source_id_collision = bool(document["source_record_ids"] & references["ids"])
            if document["document_id"] in references["ids"] or source_id_collision:
                rejections[split]["reference_id_documents"] += 1
                continue
            if document["text"].strip() in references["texts"] or norm in references["norms"]:
                rejections[split]["reference_text_documents"] += 1
                continue
            document["max_reference_jaccard"] = max(
                (jaccard(document["grams"], ref["grams"]) for ref in references["rows"]), default=0.0,
            )
            if document["max_reference_jaccard"] >= THRESHOLD:
                rejections[split]["near_reference_documents"] += 1
                continue
            if split == "fit":
                if document["document_id"] in other["ids"] or document["source_record_ids"] & other["ids"]:
                    rejections[split]["cross_split_id_documents"] += 1
                    continue
                if document["text"].strip() in other["texts"] or norm in other["norms"]:
                    rejections[split]["cross_split_text_documents"] += 1
                    continue
                max_dev = max((jaccard(document["grams"], ref["grams"]) for ref in other["rows"]), default=0.0)
                if max_dev >= THRESHOLD:
                    rejections[split]["cross_split_near_documents"] += 1
                    continue
            kept[split][norm] = document

    removed_entities = 0
    for split in ("fit", "dev"):
        for norm, document in sorted(kept[split].items()):
            groups, conflicts = {}, set()

            def add_candidate(aspect, label, gold_spans, spec, key, line_number, row, opinion_index=None):
                if aspect.aspect_id in conflicts:
                    return
                existing = groups.get(aspect.aspect_id)
                if existing is not None and existing["sentiment_label"] != label:
                    del groups[aspect.aspect_id]
                    conflicts.add(aspect.aspect_id)
                    rejections[split]["conflicting_document_aspect_groups"] += 1
                    return
                if existing is None:
                    existing = groups[aspect.aspect_id] = {
                        "aspect": aspect, "sentiment_label": label, "gold_spans": [], "key": key,
                        "spec": spec, "source_rows": set(), "source_record_ids": set(), "opinion_indices": set(),
                    }
                existing["gold_spans"].extend(gold_spans)
                existing["source_rows"].add(line_number)
                if row.get("sent_id") is not None:
                    existing["source_record_ids"].add(row["sent_id"])
                if opinion_index is not None:
                    existing["opinion_indices"].add(opinion_index)

            for key, line_number, row in document["entries"]:
                spec = SOURCES[key]
                stats = source_stats[key]["rejections"]
                text = document["text"]
                if spec["dataset"] == "CABSAR":
                    stats["source_aspect_candidates"] += 1
                    data = row.get("aspect", {})
                    label = CABSAR_LABELS.get(row.get("label")) if type(row.get("label")) is int else None
                    if label is None:
                        stats["invalid_cabsar_label"] += 1
                        continue
                    try:
                        phrase = data["text"]
                        locations = data["aspect_loc"]
                        if not isinstance(phrase, str) or not phrase or not locations:
                            raise ValueError
                        spans = [(item["pos_start"], item["pos_end"]) for item in locations]
                        if any(type(start) is not int or type(end) is not int or not 0 <= start < end <= len(text)
                               for start, end in spans):
                            raise ValueError
                        if spans != sorted(spans) or any(right[0] < left[1] for left, right in zip(spans, spans[1:])):
                            raise ValueError
                        envelope = (spans[0][0], spans[-1][1])
                        if text[envelope[0]:envelope[1]] != phrase:
                            raise ValueError
                    except (KeyError, TypeError, ValueError, IndexError):
                        stats["invalid_cabsar_offsets"] += 1
                        continue
                    aspect = Aspect(
                        _aspect_id("cabsar", [phrase], data.get("ner")), phrase, "entity", (phrase,),
                    )
                    add_candidate(aspect, label, [envelope], spec, key, line_number, row)
                    continue
                for opinion_index, opinion in enumerate(row.get("opinions", [])):
                    stats["source_aspect_candidates"] += 1
                    label = RUOPINION_LABELS.get(opinion.get("Polarity"))
                    if label is None:
                        stats["invalid_ruopinionne_polarity"] += 1
                        continue
                    try:
                        target = opinion["Target"]
                        phrases, raw_spans = target[0], target[1]
                        if not phrases or len(phrases) != len(raw_spans):
                            raise ValueError
                        if any(not isinstance(phrase, str) or not phrase.strip() for phrase in phrases):
                            raise ValueError
                        spans = []
                        for phrase, raw_span in zip(phrases, raw_spans):
                            match = re.fullmatch(r"(\d+):(\d+)", raw_span)
                            if match is None:
                                raise ValueError
                            start, end = map(int, match.groups())
                            if not 0 <= start < end <= len(text) or text[start:end] != phrase:
                                raise ValueError
                            spans.append((start, end))
                    except (KeyError, TypeError, ValueError, IndexError):
                        stats["invalid_ruopinionne_target"] += 1
                        continue
                    aspect = Aspect(
                        _aspect_id("ruopinionne", phrases), " | ".join(phrases), "entity", tuple(phrases),
                    )
                    add_candidate(aspect, label, spans, spec, key, line_number, row, opinion_index)

            raw_matches = dict(entity_candidates(
                document["text"], [candidate["aspect"] for candidate in groups.values()],
            ))
            valid_aspects = []
            for aspect_id, candidate in groups.items():
                spans = raw_matches.get(candidate["aspect"], [])
                covered = spans and all(
                    any(start <= gold_start and gold_end <= end for start, end in spans)
                    for gold_start, gold_end in candidate["gold_spans"]
                )
                if not covered:
                    source_stats[candidate["key"]]["rejections"]["exact_mention_match"] += 1
                    continue
                valid_aspects.append(candidate["aspect"])
            extracted = entity_candidates(document["text"], valid_aspects, dedup_entities=True)
            removed_entities += len(valid_aspects) - len(extracted)
            by_id = {aspect.aspect_id: spans for aspect, spans in extracted}
            document["rows"] = []
            for aspect_id, candidate in sorted(groups.items()):
                if aspect_id not in by_id:
                    continue
                aspect, spec = candidate["aspect"], candidate["spec"]
                source = source_stats[candidate["key"]]
                document["rows"].append({
                    "document_id": document["document_id"], "aspect_id": aspect_id,
                    "label": aspect.label, "aspect_type": "entity", "text": document["text"],
                    "mentions": [
                        {"aspect_span": [start, end], "aspect_quote": document["text"][start:end]}
                        for start, end in by_id[aspect_id]
                    ],
                    "sentiment_label": candidate["sentiment_label"], "source": spec["dataset"],
                    "split": split, "needs_adjudication": False, "locked": False,
                    "provenance": {
                        "kind": "auxiliary aspect sentiment", "dataset": spec["dataset"],
                        "dataset_split": spec["dataset_split"], "revision": spec["revision"],
                        "source_path": source["path"], "source_sha256": source["sha256"],
                        "source_rows": sorted(candidate["source_rows"]),
                        "source_record_ids": sorted(candidate["source_record_ids"]),
                        "opinion_indices": sorted(candidate["opinion_indices"]),
                    },
                })

    output_rows = {
        split: sorted((row for document in kept[split].values() for row in document["rows"]),
                      key=lambda row: (row["document_id"], row["aspect_id"]))
        for split in ("fit", "dev")
    }
    final_documents = {
        split: [document for document in kept[split].values() if document["rows"]]
        for split in ("fit", "dev")
    }
    all_documents = final_documents["fit"] + final_documents["dev"]
    global_overlap = _overlap(all_documents, references)
    group_overlaps = {name: _overlap(all_documents, group) for name, group in references["groups"].items()}
    cross_split = _overlap(final_documents["fit"], _document_group(final_documents["dev"]))
    _assert_zero(global_overlap)
    _assert_zero(cross_split)
    for overlap in group_overlaps.values():
        _assert_zero(overlap)
    all_rows = output_rows["fit"] + output_rows["dev"]
    all_keys = [(row["document_id"], row["aspect_id"]) for row in all_rows]
    assert len(all_keys) == len(set(all_keys))
    assert all(row["sentiment_label"] in LABELS for row in all_rows)
    assert all("author_emotion_label" not in row for row in all_rows)

    write_jsonl(output / "sentiment-fit.jsonl", output_rows["fit"])
    write_jsonl(output / "sentiment-dev.jsonl", output_rows["dev"])
    counts = {"rows": {}, "documents": {}, "by_split": {}}
    for split, rows in output_rows.items():
        label_counts = Counter(row["sentiment_label"] for row in rows)
        source_counts = Counter(row["source"] for row in rows)
        counts["rows"][split] = len(rows)
        counts["documents"][split] = len(final_documents[split])
        counts["by_split"][split] = {
            "labels": {label: label_counts[label] for label in LABELS},
            "sources": dict(sorted(source_counts.items())),
            "source_labels": {
                source: {label: Counter(row["sentiment_label"] for row in rows if row["source"] == source)[label]
                         for label in LABELS}
                for source in sorted(source_counts)
            },
        }
    counts.update({
        "unique_document_aspect_keys": {
            split: len({(row["document_id"], row["aspect_id"]) for row in rows})
            for split, rows in output_rows.items()
        },
        "unique_normalized_texts": {
            split: len({normalized(row["text"]) for row in rows}) for split, rows in output_rows.items()
        },
        "mentions": {split: sum(len(row["mentions"]) for row in rows) for split, rows in output_rows.items()},
        "blank_sentiment_labels": sum(not row["sentiment_label"] for rows in output_rows.values() for row in rows),
        "emotion_label_fields": sum("author_emotion_label" in row for rows in output_rows.values() for row in rows),
    })
    for stats in source_stats.values():
        stats["rejections"] = dict(sorted(stats["rejections"].items()))
    manifest = {
        "task": "task-133", "labels": list(LABELS), "quality_claim": False,
        "sentiment_to_emotion_mapping": False,
        "label_mapping": {"CABSAR": CABSAR_LABELS, "RuOpinionNE-2024": RUOPINION_LABELS},
        "serialization": "UTF-8 JSONL/JSON, ensure_ascii=false, sort_keys=true, LF; deterministic source/order keys",
        "counts": counts,
        "rejections": {split: dict(sorted(values.items())) for split, values in rejections.items()},
        "references": {
            "policy": "all JSONL in designated primary/v1/v2/human news pools; prior Go pools excluded",
            "pools": REFERENCE_POOLS, "missing_pools": references["missing_pools"],
            "files": references["files"], "document_rows": references["document_rows"],
            "unique_available_ids": len(references["ids"]), "unique_normalized_texts": len(references["norms"]),
            "inventory_sha256": digest(json_bytes(references["files"])),
        },
        "leakage": {
            "near_duplicate_rule": "character 5-gram Jaccard of normalized text < 0.85",
            "threshold": THRESHOLD, "references": global_overlap,
            "by_reference_group": group_overlaps, "fit_vs_dev": cross_split,
            "fit_processing": "dev has priority; fit documents at ID/exact/normalized/near >=0.85 overlap are rejected",
        },
        "aspect_extraction": {
            "implementation": "absa_emotion.aspects.entity_candidates with exact source-offset coverage",
            "dedup_entities": True, "dedup_removed_entity_candidates": removed_entities,
            "aspect_ids": "source-prefixed SHA-256 of normalized exact target text(s), plus CABSAR NER",
            "implementation_sha256": file_hash(Path(__file__).resolve().parents[1] / "src/absa_emotion/aspects.py"),
        },
        "source_integrity": {
            "sources": source_stats, "network": False, "training": False, "inference": False,
            "ruopinionne_unlabeled_test_used": False, "production_or_existing_pools_modified": False,
        },
        "builder_sha256": file_hash(Path(__file__).resolve()),
        "artifacts": [
            {"path": name, "bytes": (output / name).stat().st_size, "sha256": file_hash(output / name)}
            for name in ("sentiment-fit.jsonl", "sentiment-dev.jsonl")
        ],
    }
    write_json(output / "manifest.json", manifest, pretty=True)
    checksum_paths = [output / name for name in ("sentiment-fit.jsonl", "sentiment-dev.jsonl", "manifest.json")]
    (output / "SHA256SUMS").write_text(
        "".join(f"{file_hash(path)}  {path.name}\n" for path in sorted(checksum_paths, key=lambda item: item.name)),
        encoding="utf-8", newline="\n",
    )
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)
    missing = [directory for directory in REFERENCE_POOLS.values() if not (args.cache / directory).is_dir()]
    if missing:
        parser.error(f"missing designated reference pools: {missing}")
    source_paths = {key: args.cache / "datasets" / spec["path"] for key, spec in SOURCES.items()}
    missing_sources = [str(path) for path in source_paths.values() if not path.is_file()]
    if missing_sources:
        parser.error(f"missing pinned source files: {missing_sources}")
    rows = {key: read_jsonl(path) for key, path in source_paths.items()}
    manifest = build_package(rows, args.cache, args.output, source_paths=source_paths)
    print(json.dumps({
        "status": "PASS", "output": str(args.output.resolve()), "counts": manifest["counts"],
        "leakage": manifest["leakage"], "manifest_sha256": file_hash(args.output / "manifest.json"),
    }, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
