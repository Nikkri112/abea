"""Build 400 disjoint RuOpinionNE exact-target rows for later NIM annotation."""

from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from itertools import combinations
from pathlib import Path

from absa_emotion.aspects import Aspect, entity_candidates
from tools.build_annotation_pool import export_blind
from tools.build_seven_class_pilot import (
    THRESHOLD, aspect_candidate, digest, file_hash, grams, jaccard, json_bytes,
    load_references, normalized, rank, read_jsonl, write_json, write_jsonl,
)
from tools.prepare_aspect_sentiment import (
    RUOPINION_REVISION, _aspect_id, _assert_zero, _overlap,
)
from tools.prepare_go_auxiliary import DEFAULT_CACHE

SEED = "nim-ruopinionne-400-r12-v1"
QUOTAS = {"POS": 200, "NEG": 200}
SOURCE_FILES = {
    "train": "ruopinionne-2024/train.jsonl",
    "validation_labeled": "ruopinionne-2024/validation_labeled.jsonl",
}
JSONL_NAMES = ("candidates.jsonl", "worklist.jsonl", "annotation-rows.jsonl", "provenance.jsonl")
ARTIFACT_NAMES = (*JSONL_NAMES, "annotation-blind.csv", "README.md")
PACKAGE_FILES = (*JSONL_NAMES, "manifest.json", "annotation-blind.csv", "SHA256SUMS", "README.md")


def _parse_opinion(text, opinion):
    """Validate one source Target[0] and return exact helper-backed mentions."""
    if opinion.get("Polarity") not in QUOTAS:
        raise ValueError("polarity")
    try:
        target = opinion["Target"]
        phrases, raw_spans = target[0], target[1]
        if not isinstance(phrases, list) or not isinstance(raw_spans, list) \
                or not phrases or len(phrases) != len(raw_spans):
            raise ValueError
        spans = []
        for phrase, raw_span in zip(phrases, raw_spans):
            if not isinstance(phrase, str) or not phrase.strip() or not isinstance(raw_span, str):
                raise ValueError
            match = re.fullmatch(r"(\d+):(\d+)", raw_span)
            if match is None:
                raise ValueError
            start, end = map(int, match.groups())
            if not 0 <= start < end <= len(text) or text[start:end] != phrase:
                raise ValueError
            spans.append((start, end))
        if spans != sorted(spans) or any(right[0] < left[1] for left, right in zip(spans, spans[1:])):
            raise ValueError
    except (KeyError, IndexError, TypeError) as error:
        raise ValueError("target") from error
    aspect = Aspect(_aspect_id("ruopinionne", phrases), " | ".join(phrases), "entity", tuple(phrases))
    extracted = entity_candidates(text, [aspect], dedup_entities=True)
    if len(extracted) != 1:
        raise LookupError("exact_mention_match")
    mentions = extracted[0][1]
    if any(span not in mentions for span in spans):
        raise LookupError("exact_mention_match")
    return aspect, spans, mentions


def _load_pool(source_rows, references, source_paths):
    pool = {}
    rejections = Counter()
    source_stats = {}
    for split, relative in SOURCE_FILES.items():
        path = source_paths.get(split)
        stats = source_stats[split] = {
            "dataset": "RuOpinionNE-2024", "dataset_split": split, "revision": RUOPINION_REVISION,
            "path": str(Path(path).resolve()) if path else None,
            "sha256": file_hash(Path(path)) if path else None,
            "source_rows": len(source_rows.get(split, [])), "rejections": Counter(),
        }
        for line_number, row in enumerate(source_rows.get(split, []), 1):
            text = row.get("text")
            if not isinstance(text, str) or not normalized(text):
                stats["rejections"]["invalid_text"] += 1
                continue
            norm = normalized(text)
            document_id = "r9-" + digest(norm.encode("utf-8"))[:24]
            document = pool.get(norm)
            if document is None:
                document = pool[norm] = {
                    "document_id": document_id, "text": text, "normalized": norm, "grams": grams(text),
                    "source_record_ids": set(), "opinions": [], "max_reference_jaccard": None,
                }
            elif document["text"] != text:
                stats["rejections"]["normalized_text_variant"] += 1
                continue
            source_record_id = row.get("sent_id")
            if source_record_id is not None:
                document["source_record_ids"].add(str(source_record_id))
            for opinion_index, opinion in enumerate(row.get("opinions", [])):
                try:
                    aspect, gold_spans, spans = _parse_opinion(text, opinion)
                except ValueError as error:
                    key = "invalid_polarity" if str(error) == "polarity" else "invalid_target"
                    stats["rejections"][key] += 1
                    continue
                except LookupError:
                    stats["rejections"]["exact_mention_match"] += 1
                    continue
                document["opinions"].append({
                    "polarity": opinion["Polarity"], "aspect": aspect, "gold_spans": gold_spans, "spans": spans,
                    "split": split, "source_line": line_number, "source_record_id": source_record_id,
                    "opinion_index": opinion_index,
                })
    kept = {}
    for norm, document in sorted(pool.items()):
        if document["document_id"] in references["ids"] or document["source_record_ids"] & references["ids"]:
            rejections["reference_id_documents"] += 1
        elif document["text"].strip() in references["texts"]:
            rejections["reference_exact_documents"] += 1
        elif norm in references["norms"]:
            rejections["reference_normalized_documents"] += 1
        elif document["opinions"]:
            kept[norm] = document
    return kept, rejections, source_stats


def _select(pool, references, quotas, seed, rejections):
    if set(quotas) != set(QUOTAS) or any(type(value) is not int or value < 0 for value in quotas.values()):
        raise ValueError("quotas must contain non-negative POS and NEG counts")
    selected = []
    selected_ids, selected_norms, selected_source_ids = set(), set(), set()
    strata = {}
    for polarity in ("POS", "NEG"):
        candidates = [item for item in pool.values() if any(op["polarity"] == polarity for op in item["opinions"])]
        stats = strata[polarity] = Counter(selected=0, eligible_documents=len(candidates))
        for document in sorted(candidates, key=lambda item: (rank(item, polarity, seed), item["document_id"])):
            if stats["selected"] == quotas[polarity]:
                break
            if document["document_id"] in selected_ids or document["normalized"] in selected_norms:
                stats["duplicate_selected"] += 1
                continue
            if document["source_record_ids"] & selected_source_ids:
                stats["duplicate_source_id"] += 1
                continue
            if document["max_reference_jaccard"] is None:
                document["max_reference_jaccard"] = max(
                    (jaccard(document["grams"], ref["grams"]) for ref in references["rows"]), default=0.0,
                )
            if document["max_reference_jaccard"] >= THRESHOLD:
                stats["near_reference_rejected"] += 1
                rejections["near_reference_documents"] += 1
                continue
            max_selected = max(
                (jaccard(document["grams"], other["document"]["grams"]) for other in selected), default=0.0,
            )
            if max_selected >= THRESHOLD:
                stats["near_selected_rejected"] += 1
                continue
            opinion = next(op for op in document["opinions"] if op["polarity"] == polarity)
            selected.append({
                "document": document, "opinion": opinion, "polarity": polarity,
                "max_selected_jaccard": max_selected,
            })
            selected_ids.add(document["document_id"])
            selected_norms.add(document["normalized"])
            selected_source_ids.update(document["source_record_ids"])
            stats["selected"] += 1
    shortfalls = {key: quotas[key] - strata[key]["selected"] for key in QUOTAS if strata[key]["selected"] < quotas[key]}
    if shortfalls:
        raise ValueError(f"insufficient exact-target documents: {shortfalls}")
    selected.sort(key=lambda item: (rank(item["document"], "output_order", seed), item["document"]["document_id"]))
    return selected, {key: dict(sorted(value.items())) for key, value in strata.items()}


def _readme(output):
    input_path = (output / "annotation-blind.csv").resolve().as_posix()
    annotations = output.resolve().with_name(output.resolve().name + "-annotations").as_posix()
    return f"""# RuOpinionNE 400 — NIM input

400 unique documents, one exact `Target[0]` aspect per document. POS/NEG 200/200 is selection diversity only; no source polarity is an emotion label. This package is unannotated and is not training/evaluation gold.

Run from the repository root after setting your own key in the current process:

```powershell
$env:NVIDIA_API_KEY = Read-Host 'NVIDIA API key'
.\\.venv\\Scripts\\python.exe .\\annotate_nim.py --input \"{input_path}\" --output-dir \"{annotations}\" --timeout 300 --retries 5 --qps 1
```

The command is documentation only: no NIM request was made while building this package. Resume uses the same input/output/model. Review `needs_adjudication` and aspect validity before any training use.
"""


def build_package(source_rows, cache, output, *, quotas=QUOTAS, seed=SEED, source_paths=None):
    """Public synthetic/real builder seam; no network, NIM, training, or production writes."""
    cache, output = Path(cache), Path(output)
    source_paths = source_paths or {}
    references = load_references(cache, output)
    pool, rejections, source_stats = _load_pool(source_rows, references, source_paths)
    selected, strata = _select(pool, references, quotas, seed, rejections)

    candidates, worklist, annotation_rows, provenance = [], [], [], []
    for order, item in enumerate(selected, 1):
        document, opinion = item["document"], item["opinion"]
        aspect = aspect_candidate(document["text"], opinion["aspect"], opinion["spans"])
        if aspect["status"] != "mentioned":
            raise AssertionError("selected exact target has no mention")
        candidates.append({
            "document_id": document["document_id"], "text": document["text"], "aspect_candidates": [aspect],
        })
        worklist.append({
            "document_id": document["document_id"], "text": document["text"],
            "aspect_candidates": [aspect], "human_labels": [], "human_notes": "",
        })
        annotation_rows.append({
            "document_id": document["document_id"], "aspect_id": aspect["aspect_id"],
            "label": aspect["label"], "aspect_type": aspect["aspect_type"], "mentions": aspect["mentions"],
            "author_emotion_label": "", "needs_adjudication": False, "annotator_id": "", "verified_at": "",
            "second_annotator_id": "", "agreed": "", "locked": False, "human_notes": "",
        })
        provenance.append({
            "document_id": document["document_id"], "selection_order": order,
            "text_sha256": digest(document["text"].encode("utf-8")),
            "normalized_text_sha256": digest(document["normalized"].encode("utf-8")),
            "max_reference_jaccard": document["max_reference_jaccard"],
            "max_selected_jaccard": item["max_selected_jaccard"],
            "selection": {
                "polarity": item["polarity"], "method": "fixed-seed SHA256 rank within source polarity",
                "selection_diversity_only": True, "emotion_label": False,
            },
            "source": {
                "dataset": "RuOpinionNE-2024", "dataset_split": opinion["split"], "revision": RUOPINION_REVISION,
                "cache_path": source_stats[opinion["split"]]["path"], "cache_sha256": source_stats[opinion["split"]]["sha256"],
                "source_line": opinion["source_line"], "source_record_id": opinion["source_record_id"],
                "opinion_index": opinion["opinion_index"], "target_phrases": list(opinion["aspect"].mentions),
                "target_spans": [list(span) for span in opinion["gold_spans"]],
            },
        })

    documents = [item["document"] for item in selected]
    global_overlap = _overlap(documents, references)
    _assert_zero(global_overlap)
    pair_scores = [jaccard(left["grams"], right["grams"]) for left, right in combinations(documents, 2)]
    near_selected = sum(score >= THRESHOLD for score in pair_scores)
    assert near_selected == 0
    assert len(documents) == sum(quotas.values())
    assert Counter(item["polarity"] for item in selected) == Counter(quotas)
    assert len({item["document_id"] for item in documents}) == len(documents)
    assert len({item["normalized"] for item in documents}) == len(documents)
    assert len({(row["document_id"], row["aspect_id"]) for row in annotation_rows}) == len(annotation_rows)

    for name, rows in zip(JSONL_NAMES, (candidates, worklist, annotation_rows, provenance)):
        write_jsonl(output / name, rows)
    (output / "SHA256SUMS").write_text("", encoding="utf-8")
    export_blind(output)
    (output / "README.md").write_text(_readme(output), encoding="utf-8", newline="\n")

    for stats in source_stats.values():
        stats["rejections"] = dict(sorted(stats["rejections"].items()))
    roots = sorted({
        Path(item["path"]).resolve().relative_to(cache.resolve()).parts[0] for item in references["files"]
    })
    manifest = {
        "task": "task-167", "seed": seed,
        "serialization": "UTF-8 JSONL/JSON, ensure_ascii=false, sort_keys=true, LF; blind CSV UTF-8 BOM",
        "counts": {
            "documents": len(documents), "unique_document_ids": len({item["document_id"] for item in documents}),
            "unique_normalized_texts": len({item["normalized"] for item in documents}),
            "aspects_per_document": 1, "annotation_rows": len(annotation_rows),
            "by_selection_polarity": dict(sorted(Counter(item["polarity"] for item in selected).items())),
            "by_source_split": dict(sorted(Counter(item["opinion"]["split"] for item in selected).items())),
            "exact_source_target_spans": sum(len(item["opinion"]["gold_spans"]) for item in selected),
            "output_aspect_mentions": sum(len(row["mentions"]) for row in annotation_rows),
            "blank_author_emotion_labels": sum(row["author_emotion_label"] == "" for row in annotation_rows),
        },
        "selection": {
            "method": "one first valid Target[0] per document/polarity; fixed-seed SHA256 ranks; deterministic output shuffle",
            "quotas": quotas, "polarity_is_not_emotion": True, "strata": strata,
            "rejections": dict(sorted(rejections.items())), "python_prng": False, "wall_clock": False,
        },
        "references": {
            "policy": "all cached non-dataset JSONL outside this output: primary/v1/v2/dev/reserve/v3/human/eval and other designated pools",
            "cache_root": str(cache.resolve()), "top_level_roots": roots,
            "files": references["files"], "document_rows": references["document_rows"],
            "unique_available_ids": len(references["ids"]), "unique_normalized_texts": len(references["norms"]),
            "inventory_sha256": digest(json_bytes(references["files"])),
        },
        "leakage": {
            "near_duplicate_rule": "character 5-gram Jaccard of normalized text < 0.85", "threshold": THRESHOLD,
            "references": global_overlap, "selected_pairs": len(pair_scores),
            "near_duplicate_selected_pairs": near_selected, "max_selected_pair_jaccard": max(pair_scores, default=0.0),
        },
        "aspect_extraction": {
            "implementation": "RuOpinionNE Target[0] source offsets + absa_emotion.aspects.entity_candidates/aspect_candidate",
            "dedup_entities": True, "dedup_removed_entity_candidates": 0,
            "implementation_sha256": file_hash(Path(__file__).resolve().parents[1] / "src/absa_emotion/aspects.py"),
        },
        "source_integrity": {
            "sources": source_stats, "source_text_modified": False, "source_polarity_mapped_to_emotion": False,
            "ruopinionne_unlabeled_test_used": False, "unlabeled_validation_used": False,
            "network": False, "nim_inference": False, "training": False, "production_or_existing_pools_modified": False,
        },
        "annotate_nim_sha256": file_hash(Path(__file__).resolve().parents[1] / "annotate_nim.py"),
        "builder_sha256": file_hash(Path(__file__).resolve()),
        "artifacts": [
            {"path": name, "bytes": (output / name).stat().st_size, "sha256": file_hash(output / name)}
            for name in ARTIFACT_NAMES
        ],
    }
    write_json(output / "manifest.json", manifest, pretty=True)
    (output / "SHA256SUMS").write_text(
        "".join(f"{file_hash(output / name)}  {name}\n" for name in sorted(PACKAGE_FILES) if name != "SHA256SUMS"),
        encoding="utf-8", newline="\n",
    )
    return manifest


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    output = args.output or args.cache / "nim-ruopinionne-400"
    source_paths = {split: args.cache / "datasets" / relative for split, relative in SOURCE_FILES.items()}
    missing = [str(path) for path in source_paths.values() if not path.is_file()]
    if missing:
        parser.error(f"missing pinned source files: {missing}")
    rows = {split: read_jsonl(path) for split, path in source_paths.items()}
    manifest = build_package(rows, args.cache, output, source_paths=source_paths)
    print(json.dumps({
        "status": "PASS", "output": str(output.resolve()), "counts": manifest["counts"],
        "leakage": manifest["leakage"], "manifest_sha256": file_hash(output / "manifest.json"),
    }, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
