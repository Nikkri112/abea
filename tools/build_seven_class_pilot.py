"""Build an offline, unannotated seven-class pilot candidate package."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

from absa_emotion.aspects import entity_candidates, find_mentions, load_aspects, sentence_context

SEED = "seven-class-pilot-r9-v1"
EMOTIONS = ("joy", "sadness", "fear", "anger", "surprise")
THRESHOLD = 0.85
SOURCE_SPECS = (
    ("cedr/lenta-train.jsonl", "CEDR", "train", ("text",)),
    ("cedr/lenta-test.jsonl", "CEDR", "test", ("text",)),
    ("cabsar/lenta-train.jsonl", "CABSAR", "train", ("context", "text")),
    ("cabsar/lenta-test.jsonl", "CABSAR", "test", ("context", "text")),
    ("ruopinionne-2024/train.jsonl", "RuOpinionNE-2024", "train", ("text",)),
    ("ruopinionne-2024/validation.jsonl", "RuOpinionNE-2024", "validation", ("text",)),
    ("ruopinionne-2024/test.jsonl", "RuOpinionNE-2024", "test", ("text",)),
)
DISGUST_CUES = (
    r"отвращени\w*", r"отвратительн\w*", r"омерзени\w*", r"омерзительн\w*",
    r"мерзк\w*", r"гадк\w*", r"гнусн\w*", r"брезглив\w*", r"брезгу\w*", r"противн\w*",
    r"тошнот\w*", r"тошнит", r"рвот\w*", r"блевот\w*", r"вонь", r"вонюч\w*",
    r"фекал\w*", r"экскремент\w*",
)


def keyword_pattern(cues):
    return re.compile(r"(?<!\w)(?:" + "|".join(cues) + r")(?!\w)", re.IGNORECASE)


DISGUST_PATTERN = keyword_pattern(DISGUST_CUES)
BROAD_KEYWORD_PATTERNS = {
    "joy": keyword_pattern((
        r"радост\w*", r"порадовал\w*", r"успешн\w*", r"побед\w*", r"рекорд\w*",
        r"впервые", r"удалось", r"наград\w*", r"праздник\w*", r"восхищени\w*",
    )),
    "surprise": keyword_pattern((
        r"неожиданн\w*", r"внезапн\w*", r"вдруг", r"удивлени\w*",
        r"поразительн\w*", r"шок\w*", r"сенсаци\w*",
    )),
    "disgust": keyword_pattern((
        *DISGUST_CUES, r"безобрази\w*", r"позор\w*", r"вопиющ\w*", r"скандальн\w*",
    )),
}


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def file_hash(path: Path) -> str:
    return digest(path.read_bytes())


def normalized(text: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", text).split()).casefold()


def grams(text: str) -> set[str]:
    value = normalized(text)
    return {value[index:index + 5] for index in range(len(value) - 4)}


def jaccard(left: set[str], right: set[str]) -> float:
    union = left | right
    return len(left & right) / len(union) if union else 1.0


def json_bytes(value, pretty=False) -> bytes:
    options = {"ensure_ascii": False, "sort_keys": True, "allow_nan": False}
    if pretty:
        options["indent"] = 2
    else:
        options["separators"] = (",", ":")
    return (json.dumps(value, **options) + "\n").encode("utf-8")


def write_json(path: Path, value, pretty=False):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(json_bytes(value, pretty))


def write_jsonl(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"".join(json_bytes(row) for row in rows))


def read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines() if line.strip()]


def nested(record, path):
    value = record
    for key in path:
        value = value[key]
    return value


def cyrillic_ratio(text: str) -> float:
    letters = [char for char in text if unicodedata.category(char).startswith("L")]
    cyrillic = [char for char in letters if "CYRILLIC" in unicodedata.name(char, "")]
    return len(cyrillic) / len(letters) if letters else 0.0


def load_references(cache: Path, output: Path):
    ids, texts, norms, references, files = set(), set(), set(), [], []
    output = output.resolve()
    for path in sorted(cache.rglob("*.jsonl"), key=lambda item: str(item).casefold()):
        relative = path.relative_to(cache)
        if relative.parts[0] == "datasets" or path.resolve().is_relative_to(output):
            continue
        files.append({"path": str(path.resolve()), "sha256": file_hash(path)})
        for line_number, row in enumerate(read_jsonl(path), 1):
            if not isinstance(row, dict) or not isinstance(row.get("text"), str) or not row["text"].strip():
                continue
            text = row["text"].strip()
            norm = normalized(text)
            texts.add(text)
            norms.add(norm)
            if isinstance(row.get("document_id"), str):
                ids.add(row["document_id"])
            references.append({
                "norm": norm,
                "grams": grams(text),
                "origin": f"{path.resolve()}:{line_number}",
            })
    unique = {item["norm"]: item for item in references}
    return {
        "ids": ids,
        "texts": texts,
        "norms": norms,
        "rows": list(unique.values()),
        "files": files,
        "document_rows": len(references),
    }


def load_pool(cache: Path, references):
    pool, source_stats = {}, []
    for relative, dataset, split, text_path in SOURCE_SPECS:
        path = cache / "datasets" / relative
        rows = read_jsonl(path)
        source_sha256 = file_hash(path)
        rejected = Counter()
        for line_number, row in enumerate(rows, 1):
            text = nested(row, text_path).strip()
            if not 30 <= len(text) <= 320:
                rejected["length"] += 1
                continue
            ratio = cyrillic_ratio(text)
            if ratio < 0.60:
                rejected["cyrillic"] += 1
                continue
            norm = normalized(text)
            document_id = "r9-" + digest(norm.encode("utf-8"))[:24]
            if norm in pool:
                rejected["duplicate_normalized_pool"] += 1
                continue
            if document_id in references["ids"]:
                rejected["reference_id"] += 1
                continue
            if text in references["texts"] or norm in references["norms"]:
                rejected["reference_text"] += 1
                continue
            pool[norm] = {
                "document_id": document_id,
                "text": text,
                "normalized": norm,
                "grams": grams(text),
                "cyrillic_ratio": ratio,
                "dataset": dataset,
                "split": split,
                "source_path": str(path.resolve()),
                "source_sha256": source_sha256,
                "source_line": line_number,
                "source_record_id": row.get("sent_id"),
                "cedr_labels": row.get("labels", []) if dataset == "CEDR" else [],
            }
        source_stats.append({
            "path": str(path.resolve()), "dataset": dataset, "split": split,
            "sha256": source_sha256, "source_rows": len(rows),
            "rejections_before_near_dedup": dict(sorted(rejected.items())),
        })
    return pool, source_stats


def rank(item, bucket: str, seed=SEED) -> str:
    return digest(f"{seed}\0{bucket}\0{item['document_id']}".encode("utf-8"))


def select_documents(pool, references, per_cue: int, natural_count: int, seed=SEED, broad_keyword_cues=False):
    selected, stats = [], {}

    def accept(item, bucket, method):
        item_stats = stats[bucket]
        max_reference = max((jaccard(item["grams"], ref["grams"]) for ref in references["rows"]), default=0.0)
        if max_reference >= THRESHOLD:
            item_stats["near_reference_rejected"] += 1
            return False
        max_selected = max((jaccard(item["grams"], other["grams"]) for other in selected), default=0.0)
        if max_selected >= THRESHOLD:
            item_stats["near_selected_rejected"] += 1
            return False
        item["selection"] = {"bucket": bucket, "method": method, "selection_only_not_gold": True}
        item["max_reference_jaccard"] = max_reference
        selected.append(item)
        item_stats["selected"] += 1
        return True

    for emotion in (*EMOTIONS, "disgust"):
        bucket = emotion
        stats[bucket] = Counter(selected=0)
        if broad_keyword_cues and emotion in BROAD_KEYWORD_PATTERNS:
            pattern = BROAD_KEYWORD_PATTERNS[emotion]
            candidates = [item for item in pool.values() if pattern.search(normalized(item["text"]))]
            method = f"keyword_{emotion}_cues"
        elif emotion == "disgust":
            candidates = [item for item in pool.values() if DISGUST_PATTERN.search(normalized(item["text"]))]
            method = "keyword_disgust_cues"
        else:
            candidates = [
                item for item in pool.values()
                if item["dataset"] == "CEDR" and item["cedr_labels"] == [emotion]
            ]
            method = "cedr_single_label_retrieval"
        stats[bucket]["eligible_pool"] = len(candidates)
        for item in sorted(candidates, key=lambda value: (rank(value, bucket, seed), value["document_id"])):
            if stats[bucket]["selected"] == per_cue:
                break
            if item not in selected:
                accept(item, bucket, method)
        if stats[bucket]["selected"] != per_cue:
            raise ValueError(f"insufficient candidates for {emotion}: {stats[bucket]['selected']} < {per_cue}")

    bucket = "natural_random"
    stats[bucket] = Counter(selected=0, eligible_pool=len(pool))
    for item in sorted(pool.values(), key=lambda value: (rank(value, bucket, seed), value["document_id"])):
        if stats[bucket]["selected"] == natural_count:
            break
        if item not in selected:
            accept(item, bucket, "unfiltered_deterministic_sha256_slice")
    if stats[bucket]["selected"] != natural_count:
        raise ValueError(f"insufficient candidates for natural random slice: {stats[bucket]['selected']} < {natural_count}")

    selected.sort(key=lambda item: (rank(item, "output_order", seed), item["document_id"]))
    return selected, {key: dict(sorted(value.items())) for key, value in sorted(stats.items())}


def aspect_candidate(text: str, aspect, spans=None):
    mentions = []
    for start, end in find_mentions(text, aspect) if spans is None else spans:
        sentence_start, sentence_end = sentence_context(text, start, end)
        mentions.append({
            "aspect_span": [start, end], "aspect_quote": text[start:end],
            "sentence_span": [sentence_start, sentence_end],
            "sentence_quote": text[sentence_start:sentence_end],
        })
    return {
        "aspect_id": aspect.aspect_id, "label": aspect.label,
        "aspect_type": aspect.aspect_type,
        "status": "mentioned" if mentions else "not_mentioned", "mentions": mentions,
    }


def build_package(cache: Path, output: Path, workspace: Path, *, per_cue=10, natural_count=20, seed=SEED,
                  dedup_entities=False, broad_keyword_cues=False, aspect_review_fields=False):
    """Public builder seam; synthetic tests pass temporary cache/config roots."""
    cache, output, workspace = Path(cache), Path(output), Path(workspace)
    total = 6 * per_cue + natural_count
    if min(per_cue, natural_count) < 0 or not 0 < total <= 80:
        raise ValueError("package size must be in 1..80 documents")
    references = load_references(cache, output)
    pool, source_stats = load_pool(cache, references)
    selected, selection_stats = select_documents(
        pool, references, per_cue, natural_count, seed, broad_keyword_cues,
    )
    themes, entities = load_aspects(workspace / "config/aspects.json", workspace / "config/entity_aspects.json")

    candidates, worklist, annotation_rows, provenance = [], [], [], []
    dedup_removed_entity_candidates = 0
    for order, item in enumerate(selected, 1):
        aspects = [aspect_candidate(item["text"], aspect) for aspect in themes]
        extracted_entities = entity_candidates(item["text"], entities, dedup_entities)
        if dedup_entities:
            dedup_removed_entity_candidates += len(entity_candidates(item["text"], entities)) - len(extracted_entities)
        aspects.extend(
            aspect_candidate(item["text"], aspect, spans) for aspect, spans in extracted_entities
        )
        candidates.append({"document_id": item["document_id"], "text": item["text"], "aspect_candidates": aspects})
        worklist.append({
            "document_id": item["document_id"], "text": item["text"],
            "aspect_candidates": aspects, "human_labels": [], "human_notes": "",
        })
        for aspect in aspects:
            if aspect["status"] == "mentioned":
                annotation_rows.append({
                    "document_id": item["document_id"], "aspect_id": aspect["aspect_id"],
                    "label": aspect["label"], "aspect_type": aspect["aspect_type"],
                    "mentions": aspect["mentions"], "author_emotion_label": "",
                    "needs_adjudication": False, "annotator_id": "", "verified_at": "",
                    "second_annotator_id": "", "agreed": "", "locked": False, "human_notes": "",
                })
                if aspect_review_fields:
                    annotation_rows[-1].update(aspect_valid="", aspect_review_note="")
        provenance.append({
            "document_id": item["document_id"], "selection_order": order,
            "text_sha256": digest(item["text"].encode("utf-8")),
            "normalized_text_sha256": digest(item["normalized"].encode("utf-8")),
            "codepoints": len(item["text"]), "cyrillic_ratio": item["cyrillic_ratio"],
            "max_reference_jaccard": item["max_reference_jaccard"],
            "selection": item["selection"],
            "source": {
                "dataset": item["dataset"], "split": item["split"],
                "cache_path": item["source_path"], "cache_sha256": item["source_sha256"],
                "source_line": item["source_line"], "source_record_id": item["source_record_id"],
            },
        })

    max_new = 0.0
    for index, left in enumerate(selected):
        for right in selected[index + 1:]:
            max_new = max(max_new, jaccard(left["grams"], right["grams"]))
    leakage = {
        "near_duplicate_rule": "character 5-gram Jaccard of normalized text < 0.85",
        "threshold": THRESHOLD,
        "exact_overlap_references": sum(item["text"] in references["texts"] for item in selected),
        "normalized_overlap_references": sum(item["normalized"] in references["norms"] for item in selected),
        "id_overlap_references": sum(item["document_id"] in references["ids"] for item in selected),
        "near_duplicate_overlap_references": sum(item["max_reference_jaccard"] >= THRESHOLD for item in selected),
        "selected_pairs": len(selected) * (len(selected) - 1) // 2,
        "max_selected_pair_jaccard": max_new,
        "max_selected_to_reference_jaccard": max((item["max_reference_jaccard"] for item in selected), default=0.0),
    }
    assert not any(leakage[key] for key in (
        "exact_overlap_references", "normalized_overlap_references", "id_overlap_references",
        "near_duplicate_overlap_references",
    )) and max_new < THRESHOLD

    write_jsonl(output / "candidates.jsonl", candidates)
    write_jsonl(output / "worklist.jsonl", worklist)
    write_jsonl(output / "annotation-rows.jsonl", annotation_rows)
    write_jsonl(output / "provenance.jsonl", provenance)
    artifact_names = ["candidates.jsonl", "worklist.jsonl", "annotation-rows.jsonl", "provenance.jsonl"]
    flat_aspects = [aspect for row in candidates for aspect in row["aspect_candidates"]]
    manifest = {
        "version": seed, "task": "task-83", "seed": seed,
        "serialization": "UTF-8 JSONL/JSON, ensure_ascii=false, sort_keys=true, LF terminator",
        "counts": {
            "documents": len(selected), "unique_document_ids": len({item["document_id"] for item in selected}),
            "unique_normalized_texts": len({item["normalized"] for item in selected}),
            "by_selection_bucket": dict(Counter(
                "natural_random" if item["selection"]["bucket"] == "natural_random" else "enriched"
                for item in selected
            )),
            "by_selection_cue": dict(sorted(Counter(item["selection"]["bucket"] for item in selected).items())),
            "by_source": dict(sorted(Counter(item["dataset"] for item in selected).items())),
            "aspect_candidates": len(flat_aspects),
            "mentioned_aspect_candidates": sum(aspect["status"] == "mentioned" for aspect in flat_aspects),
            "aspect_mentions": sum(len(aspect["mentions"]) for aspect in flat_aspects),
            "annotation_rows": len(annotation_rows),
            "theme_candidates_per_document": len(themes),
        },
        "selection": {
            "method": "fixed-seed SHA256 ranks; enriched quotas before natural random slice; deterministic output shuffle",
            "codepoints_inclusive": [30, 320], "minimum_cyrillic_letter_ratio": 0.60,
            "normalization": "Unicode NFKC, whitespace collapse, casefold",
            "per_emotion_cue_quota": per_cue, "natural_random_quota": natural_count,
            "disgust_cue_regex": DISGUST_PATTERN.pattern,
            "strata": selection_stats,
            "python_prng": False, "wall_clock": False,
        },
        "references": {
            "policy": "all cached non-dataset JSONL document_id+text rows outside this output; conservative gold/dev/locked/training/eval exclusion",
            "files": references["files"], "document_rows": references["document_rows"],
            "unique_document_ids": len(references["ids"]), "unique_normalized_texts": len(references["norms"]),
        },
        "leakage": leakage,
        "annotation": {
            "human_labels_empty_documents": len(worklist), "human_notes_empty_documents": len(worklist),
            "annotation_rows_with_empty_author_emotion_label": sum(
                row["author_emotion_label"] == "" for row in annotation_rows
            ),
            "emotional_gold_documents": 0, "retrieval_hints_are_gold": False,
            "worklist_fields": ["document_id", "text", "aspect_candidates", "human_labels", "human_notes"],
            "annotation_row_fields": [
                "document_id", "aspect_id", "label", "aspect_type", "mentions",
                "author_emotion_label", "needs_adjudication", "annotator_id", "verified_at",
                "second_annotator_id", "agreed", "locked", "human_notes",
            ],
            "source_or_retrieval_hints_in_worklist": False,
        },
        "aspect_extraction": {
            "implementation": "absa_emotion.aspects.entity_candidates + sentence_context",
            "dedup_entities": dedup_entities,
            "implementation_sha256": file_hash(workspace / "src/absa_emotion/aspects.py")
                if (workspace / "src/absa_emotion/aspects.py").exists() else None,
            "themes_sha256": file_hash(workspace / "config/aspects.json"),
            "entities_sha256": file_hash(workspace / "config/entity_aspects.json"),
            "theme_count": len(themes), "entity_dictionary_count": len(entities), "llm": False,
        },
        "source_integrity": {
            "sources": source_stats, "eligible_unique_pool_after_id_and_exact_text_exclusions": len(pool),
            "network": False, "mass_llm_inference": False, "training": False,
            "train_dev_test_split_created": False, "locked_evaluation_run": False,
            "cedr_labels_used_for": "enriched retrieval only",
            "source_sentiment_or_emotion_labels_copied_to_human_labels": False,
        },
        "builder_sha256": file_hash(Path(__file__).resolve()),
        "artifacts": [
            {"path": name, "bytes": (output / name).stat().st_size, "sha256": file_hash(output / name)}
            for name in artifact_names
        ],
    }
    if broad_keyword_cues:
        manifest["selection"]["broad_keyword_cues"] = True
        manifest["selection"]["keyword_cue_regex"] = {
            emotion: pattern.pattern for emotion, pattern in BROAD_KEYWORD_PATTERNS.items()
        }
        manifest["selection"]["exhausted_broad_cues"] = [
            emotion for emotion in BROAD_KEYWORD_PATTERNS
            if selection_stats[emotion]["selected"] == selection_stats[emotion]["eligible_pool"]
        ]
        if per_cue != 10:
            manifest["selection"]["quota_deviation_from_default"] = {
                "default_per_emotion_cue_quota": 10, "actual_per_emotion_cue_quota": per_cue,
            }
    if aspect_review_fields:
        manifest["annotation"]["annotation_row_fields"].extend(["aspect_valid", "aspect_review_note"])
        manifest["annotation"]["annotation_rows_with_empty_aspect_review_fields"] = sum(
            row["aspect_valid"] == row["aspect_review_note"] == "" for row in annotation_rows
        )
    if dedup_entities:
        manifest["aspect_extraction"]["dedup_removed_entity_candidates"] = dedup_removed_entity_candidates
    write_json(output / "manifest.json", manifest, pretty=True)
    checksum_paths = [output / name for name in (*artifact_names, "manifest.json")]
    (output / "SHA256SUMS").write_text(
        "".join(f"{file_hash(path)}  {path.name}\n" for path in sorted(checksum_paths, key=lambda item: item.name)),
        encoding="utf-8", newline="\n",
    )
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=Path(r"C:\Users\nikki\AppData\Local\absea-emotion\cache"))
    parser.add_argument("--workspace", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path)
    parser.add_argument("--per-cue", type=int, default=10)
    parser.add_argument("--natural", type=int, default=20)
    parser.add_argument("--seed", default=SEED)
    parser.add_argument("--dedup-entities", action="store_true")
    parser.add_argument("--broad-keyword-cues", action="store_true")
    parser.add_argument("--aspect-review-fields", action="store_true")
    args = parser.parse_args()
    output = args.output or args.cache / "seven-class-pilot"
    manifest = build_package(
        args.cache, output, args.workspace, per_cue=args.per_cue, natural_count=args.natural, seed=args.seed,
        dedup_entities=args.dedup_entities, broad_keyword_cues=args.broad_keyword_cues,
        aspect_review_fields=args.aspect_review_fields,
    )
    print(json.dumps({
        "status": "PASS", "output": str(output.resolve()), "counts": manifest["counts"],
        "leakage": manifest["leakage"], "manifest_sha256": file_hash(output / "manifest.json"),
        "sha256sums_sha256": file_hash(output / "SHA256SUMS"),
    }, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
