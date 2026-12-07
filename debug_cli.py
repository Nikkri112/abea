"""Debug CLI output."""
import json
import os
import subprocess
import tempfile
import shutil

tmp_dir = tempfile.mkdtemp()
input_path = os.path.join(tmp_dir, "input.jsonl")
with open(input_path, "w", encoding="utf-8") as f:
    f.write('{"document_id":"n2","text":"Экономика радует."}\n')

result = subprocess.run(
    [r"C:\Users\nikki\Downloads\absea\.venv\Scripts\python.exe", "-m", "absa_emotion.cli", "analyze",
     "--input", input_path, "--output-jsonl", os.path.join(tmp_dir, "result.jsonl"), "--output-csv", os.path.join(tmp_dir, "mentions.csv")],
    cwd=r"C:\Users\nikki\Downloads\absea", capture_output=True, text=True, encoding="utf-8"
)

print("returncode:", result.returncode)
print("stderr:", result.stderr)
if result.returncode == 0:
    output = json.loads(open(os.path.join(tmp_dir, "result.jsonl")).read())
    print("output aspects:", json.dumps(output["aspects"], ensure_ascii=False, indent=2))
    rows = list(__import__("csv").DictReader(open(os.path.join(tmp_dir, "mentions.csv", encoding="utf-8", newline=""), encoding="utf-8")))
    print("csv rows count:", len(rows))
    for i, r in enumerate(rows):
        print(f"  row {i}:", json.dumps(r, ensure_ascii=False))
else:
    print("CLI failed with return code:", result.returncode)

shutil.rmtree(tmp_dir)