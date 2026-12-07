import csv
import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from absa_emotion.validation import validate_result


@pytest.mark.skipif(os.environ.get("ABSA_REAL_SMOKE") != "1", reason="set ABSA_REAL_SMOKE=1 for local q4_K_M inference")
def test_real_q4_k_m_cli_smoke(tmp_path):
    input_path = tmp_path / "headline.jsonl"
    jsonl = tmp_path / "aggregate.jsonl"
    csv_path = tmp_path / "mentions.csv"
    input_path.write_text('{"document_id":"smoke-ru-1","text":"Экономика радует читателей."}\n', encoding="utf-8")
    executable = Path(sys.executable).with_name("absa-emotion.exe")
    assert executable.exists(), "Editable install must provide absa-emotion.exe"

    completed = subprocess.run(
        [str(executable), "analyze", "--input", str(input_path), "--output-jsonl", str(jsonl),
         "--output-csv", str(csv_path), "--model", "nimble:9b-q4_K_M", "--timeout", "180"],
        cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True, encoding="utf-8", timeout=300,
    )
    assert completed.returncode == 0, completed.stderr
    document = json.loads(jsonl.read_text(encoding="utf-8"))
    validate_result(document)
    assert document["model"] == "nimble:9b-q4_K_M"
    assert len([aspect for aspect in document["aspects"] if aspect["aspect_type"] == "theme"]) == 12
    assert any(aspect["status"] == "mentioned" for aspect in document["aspects"])
    with csv_path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == sum(len(aspect["mentions"]) for aspect in document["aspects"])
    assert rows and all(row["doc_id"] == "smoke-ru-1" for row in rows)
