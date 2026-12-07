"""Resumable Range-based downloader for the pinned Qwen3.5-9B safetensors shards."""

from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path

import requests

REPO = "Qwen/Qwen3.5-9B"
REVISION = "c202236235762e1c871ad0ccb60c8ee5ba337b9a"
ROOT = Path(r"C:\Users\nikki\AppData\Local\absea-emotion\cache\models\qwen3.5-9b")
API = f"https://huggingface.co/api/models/{REPO}/revision/{REVISION}"


FALLBACK_SHARDS = (
    "model.safetensors-00001-of-00004.safetensors",
    "model.safetensors-00002-of-00004.safetensors",
    "model.safetensors-00003-of-00004.safetensors",
    "model.safetensors-00004-of-00004.safetensors",
)


def shard_entries() -> list[tuple[str, str, int]]:
    """Resolve shard names from the HF API, falling back to the local safetensors index."""
    for attempt in range(1, 11):
        try:
            response = requests.get(API, timeout=60)
            response.raise_for_status()
            payload = response.json()
            entries = []
            for sibling in payload.get("siblings", []):
                name = sibling.get("rfilename", "")
                if name.endswith(".safetensors"):
                    entries.append((name, sibling.get("lfs", {}).get("sha256") or sibling.get("oid", ""), 0))
            if entries:
                return entries
        except (requests.RequestException, ValueError) as error:
            print(json.dumps({"attempt": attempt, "error": str(error)[:200]}), flush=True)
            time.sleep(min(5, attempt))
    index = json.loads((ROOT / "model.safetensors.index.json").read_text(encoding="utf-8"))
    names = sorted(set(index.get("weight_map", {}).values()))
    if not names:
        raise RuntimeError("cannot resolve Qwen shard names")
    return [(name, "", 0) for name in names]


MIRROR = "https://hf-mirror.com"
BASES = (f"https://huggingface.co/{REPO}/resolve/{REVISION}", f"{MIRROR}/{REPO}/resolve/{REVISION}")


def download(name: str, expected_sha: str, *, attempts: int = 400, chunk: int = 64 * 1024 * 1024) -> dict:
    target = ROOT / name
    partial = target.with_suffix(target.suffix + ".part")
    expected_size = None
    for attempt in range(1, attempts + 1):
        have = partial.stat().st_size if partial.exists() else 0
        headers = {"Range": f"bytes={have}-{have + chunk - 1}"}
        base = BASES[(attempt - 1) % len(BASES)]
        try:
            with requests.get(f"{base}/{name}", headers=headers, stream=True, timeout=(30, 90)) as response:
                if response.status_code not in (200, 206):
                    response.raise_for_status()
                if "content-range" in response.headers:
                    expected_size = int(response.headers["content-range"].split("/")[-1])
                with partial.open("ab") as stream:
                    for piece in response.iter_content(chunk_size=1024 * 1024):
                        if piece:
                            stream.write(piece)
        except (requests.RequestException, OSError) as error:
            print(json.dumps({"name": name, "attempt": attempt, "bytes": have,
                              "error": str(error)[:200]}), flush=True)
            time.sleep(min(5, 1 + attempt // 20))
            continue
        size = partial.stat().st_size if partial.exists() else 0
        if expected_size and size >= expected_size:
            partial.replace(target)
            digest = hashlib.sha256(target.read_bytes()).hexdigest()
            status = "COMPLETE" if not expected_sha or digest == expected_sha else "SHA_MISMATCH"
            print(json.dumps({"name": name, "status": status, "bytes": size, "sha256": digest}), flush=True)
            return {"name": name, "status": status, "bytes": size, "sha256": digest}
        print(json.dumps({"name": name, "attempt": attempt, "bytes": size,
                          "expected": expected_size}), flush=True)
    return {"name": name, "status": "INCOMPLETE"}


def main() -> int:
    entries = shard_entries()
    print(json.dumps({"shards": [name for name, _, _ in entries]}), flush=True)
    pending = []
    results = []
    for name, sha, _ in entries:
        target = ROOT / name
        if target.is_file() and target.stat().st_size > 0:
            results.append({"name": name, "status": "PRESENT", "bytes": target.stat().st_size})
            print(json.dumps(results[-1]), flush=True)
            continue
        pending.append((name, sha))
    if pending:
        results.extend(download_parallel(pending))
    print(json.dumps({"status": "DONE", "results": results}), flush=True)
    return 0 if all(item["status"] in {"COMPLETE", "PRESENT"} for item in results) else 1


def download_parallel(entries, workers: int = 4) -> list[dict]:
    """Fetch all shards with a small thread pool; each shard keeps its own .part file."""
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=workers) as pool:
        return list(pool.map(lambda item: download(item[0], item[1]), entries))


if __name__ == "__main__":
    sys.exit(main())
