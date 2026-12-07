"""Read-only independent audit of NIM-v2 400 labels vs source polarity."""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

CACHE = Path(r"C:\Users\nikki\AppData\Local\absea-emotion\cache")
ANN = CACHE / "nim-ruopinionne-400-annotations-v2" / "annotations.jsonl"
PROV = CACHE / "nim-ruopinionne-400" / "provenance.jsonl"
MANIFEST = CACHE / "nim-ruopinionne-400-annotations-v2" / "manifest.json"

EMOTIONS = ("joy", "sadness", "fear", "anger", "surprise", "disgust", "neutral")


def load_jsonl(path):
    rows = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def main():
    annotations = load_jsonl(ANN)
    provenances = load_jsonl(PROV)
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))

    print("== COUNTS (manifest) ==")
    print(json.dumps(manifest["counts"], ensure_ascii=False, sort_keys=True))
    print("class_distribution:", json.dumps(manifest["class_distribution"], ensure_ascii=False, sort_keys=True))
    print("model:", manifest["model"], "| input_rows:", manifest["counts"]["input_rows"],
          "| failed:", manifest["counts"]["failed_rows"], "| human_verification:", manifest["human_verification"])

    # Index provenance by document_id
    prov_by_id = {}
    dupes = 0
    for p in provenances:
        did = p["document_id"]
        if did in prov_by_id:
            dupes += 1
        prov_by_id[did] = p
    print(f"\nprovenance rows={len(provenances)} unique_ids={len(prov_by_id)} dupes={dupes}")

    # Join
    matched = 0
    unmatched_ann = []
    unmatched_prov = set(prov_by_id.keys())
    joined = []
    for a in annotations:
        did = a["document_id"]
        if did in prov_by_id:
            matched += 1
            unmatched_prov.discard(did)
            joined.append((a, prov_by_id[did]))
        else:
            unmatched_ann.append(did)
    print(f"\njoin: annotation_rows={len(annotations)} matched={matched} unmatched_ann={len(unmatched_ann)} unmatched_prov={len(unmatched_prov)}")

    # Overall distribution
    dist = Counter(a["author_emotion_label"] for a, _ in joined)
    print(f"\n== OVERALL EMOTION DISTRIBUTION (n={len(joined)}) ==")
    for e in EMOTIONS:
        print(f"  {e:10s}: {dist.get(e, 0):4d}  {100*dist.get(e,0)/len(joined):5.1f}%")
    blank = sum(1 for a, _ in joined if a["author_emotion_label"] == "")
    print(f"  blank/empty: {blank}  ({100*blank/len(joined):.1f}%)")
    print(f"  neutral share: {100*dist.get('neutral',0)/len(joined):.1f}%")
    print(f"  non-neutral share: {100*(len(joined)-dist.get('neutral',0)-blank)/len(joined):.1f}%")

    # By source polarity
    print(f"\n== EMOTION x SOURCE POLARITY (source polarity is selection diversity only, NOT emotion) ==")
    crosstab = defaultdict(Counter)
    n_by_pol = Counter()
    for a, p in joined:
        pol = p["selection"]["polarity"]
        n_by_pol[pol] += 1
        crosstab[pol][a["author_emotion_label"]] += 1
    header = f"{'emotion':10s}" + "".join(f"{pol:>8s}" for pol in ("POS", "NEG")) + f"{'total':>7s}"
    print(header)
    for e in EMOTIONS:
        row = f"{e:10s}"
        for pol in ("POS", "NEG"):
            row += f"{crosstab[pol].get(e, 0):>8d}"
        row += f"{dist.get(e, 0):>7d}"
        print(row)
    print(f"{'n_docs':10s}" + "".join(f"{n_by_pol[pol]:>8d}" for pol in ("POS", "NEG")) + f"{len(joined):>7d}")

    # Polarity->naive-emotion expectation mapping (description-level flag, NOT a hard error)
    pos_expected = {"joy"}
    neg_expected = {"anger", "disgust", "fear", "sadness"}
    print(f"\n== DESCRIPTION-LEVEL DIVERGENCE (naive polarity->emotion expectation; NOT hard class errors) ==")
    divergences = []
    for a, p in joined:
        pol = p["selection"]["polarity"]
        label = a["author_emotion_label"]
        if pol == "POS" and label in neg_expected:
            divergences.append(("POS-source got negative emotion", a, p))
        elif pol == "NEG" and label in pos_expected:
            divergences.append(("NEG-source got joy", a, p))
    print(f"total divergence rows: {len(divergences)}")
    for kind, a, p in divergences[:40]:
        print(f"  [{kind}] doc={a['document_id']} polarity={p['selection']['polarity']} split={p['source']['dataset_split']} "
              f"label={a['author_emotion_label']!r} aspect={a['label']!r} valid={a['aspect_valid']}")
        print(f"    text: {a['text'][:160]}")
        print(f"    note: {a['aspect_review_note'][:220]}")

    # aspect validity
    print(f"\n== ASPECT VALIDITY ==")
    valid_states = Counter(a["aspect_valid"] for a, _ in joined)
    print(valid_states)
    rejected = [(a, p) for a, p in joined if a["aspect_valid"] == "rejected"]
    needs_adj = [(a, p) for a, p in joined if a["needs_adjudication"]]
    print(f"rejected={len(rejected)} needs_adjudication={len(needs_adj)}")
    bad_rejected = [(a, p) for a, p in rejected if a["author_emotion_label"] != ""]
    print(f"rejected with NON-EMPTY emotion label (should be ''): {len(bad_rejected)}")
    for a, p in bad_rejected:
        print(f"  REJECTED but label={a['author_emotion_label']!r} doc={a['document_id']} aspect={a['label']!r}")
    empty_rejected = [(a, p) for a, p in rejected if a["author_emotion_label"] == ""]
    print(f"rejected with empty label (correct per contract): {len(empty_rejected)}")
    adj_states = Counter((a["aspect_valid"], a["needs_adjudication"], bool(a["author_emotion_label"])) for a, _ in joined)
    print("combo (aspect_valid, needs_adjudication, has_label):")
    for k, v in sorted(adj_states.items()):
        print(f"  {k}: {v}")

    # fear/surprise deep dive
    print(f"\n== FEAR=0 / SURPRISE=0 ==")
    print(f"fear={dist.get('fear',0)} surprise={dist.get('surprise',0)} sadness={dist.get('sadness',0)} joy={dist.get('joy',0)} anger={dist.get('anger',0)} disgust={dist.get('disgust',0)}")
    # rows whose text might suggest fear/surprise but labeled neutral
    fear_surprise_hits = []
    for a, p in joined:
        t = (a["text"] + " " + a["aspect_review_note"]).lower()
        if any(w in t for w in ("угроз", "страх", "испуг", "взрыв", "террор", "угрожа", "бой", "смерт", "убий", "взрыв", "паник")):
            if a["author_emotion_label"] == "neutral":
                fear_surprise_hits.append((a, p))
    print(f"neutral rows with fear/surprise-suggestive lexicon: {len(fear_surprise_hits)}")
    for a, p in fear_surprise_hits[:20]:
        print(f"  doc={a['document_id']} polarity={p['selection']['polarity']} label={a['author_emotion_label']!r} aspect={a['label']!r}")
        print(f"    text: {a['text'][:180]}")
        print(f"    note: {a['aspect_review_note'][:200]}")

    # distribution of non-neutral by polarity
    print(f"\n== NON-NEUTRAL BY POLARITY (share of polarity stratum) ==")
    for pol in ("POS", "NEG"):
        n = n_by_pol[pol]
        nonneu = sum(crosstab[pol][e] for e in EMOTIONS if e != "neutral")
        print(f"  {pol}: n={n} non-neutral={nonneu} ({100*nonneu/n:.1f}%) neutral={crosstab[pol]['neutral']} ({100*crosstab[pol]['neutral']/n:.1f}%)")
        for e in ("joy", "anger", "disgust", "fear", "sadness", "surprise"):
            if crosstab[pol][e]:
                print(f"    {e}: {crosstab[pol][e]} ({100*crosstab[pol][e]/n:.1f}%)")


if __name__ == "__main__":
    main()
