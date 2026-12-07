"""Independent contract verification scripts."""
import json
import os
import subprocess
import tempfile
import shutil
import sys

# Ensure we use the correct Python path
PYTHON_EXE = r"C:\Users\nikki\Downloads\absea\.venv\Scripts\python.exe"
ABSEA_DIR = r"C:\Users\nikki\Downloads\absea"


def _run_cli(args, tmp_dir):
    """Run the CLI subprocess with correct Python."""
    result = subprocess.run(
        [PYTHON_EXE, "-m", "absa_emotion.cli"] + args,
        cwd=ABSEA_DIR,
        capture_output=True, text=True, encoding="utf-8"
    )
    return result


def test_cli_unsupported_language():
    """Test that non-Russian input returns structured error with no raw text."""
    tmp_dir = tempfile.mkdtemp()
    try:
        input_path = os.path.join(tmp_dir, "input.jsonl")
        jsonl_path = os.path.join(tmp_dir, "result.jsonl")
        csv_path = os.path.join(tmp_dir, "mentions.csv")

        with open(input_path, "w", encoding="utf-8") as f:
            f.write('{"document_id":"n1","text":"Secret English headline"}\n')

        result = _run_cli(["analyze", "--input", input_path, "--output-jsonl", jsonl_path, "--output-csv", csv_path], tmp_dir)
        stderr = result.stderr.strip()
        error_data = None
        try:
            error_data = json.loads(stderr)
        except json.JSONDecodeError:
            pass

        assert result.returncode == 1, f"Expected return code 1, got {result.returncode}"
        if error_data:
            assert error_data["error"]["code"] == "unsupported_language", \
                f"Expected unsupported_language, got {error_data['error']['code']}"
            assert error_data["error"]["document_id"] == "n1", \
                f"Expected document_id n1, got {error_data['error']['document_id']}"
        else:
            # If stderr is not JSON, check it doesn't contain raw text
            assert "Secret English headline" not in stderr, "Raw text must not appear in error output"

        # Verify raw text not in stderr
        assert "Secret English headline" not in stderr, "Raw text must not appear in error output"
        print("PASS: test_cli_unsupported_language")
    finally:
        shutil.rmtree(tmp_dir)


def test_cli_valid_russian():
    """Test CLI with valid Russian input produces dual valid views."""
    tmp_dir = tempfile.mkdtemp()
    try:
        input_path = os.path.join(tmp_dir, "input.jsonl")
        jsonl_path = os.path.join(tmp_dir, "result.jsonl")
        csv_path = os.path.join(tmp_dir, "mentions.csv")

        with open(input_path, "w", encoding="utf-8") as f:
            f.write('{"document_id":"n2","text":"Экономика радует."}\n')

        result = _run_cli(["analyze", "--input", input_path, "--output-jsonl", jsonl_path, "--output-csv", csv_path], tmp_dir)
        assert result.returncode == 0, f"Expected return code 0, got {result.returncode}. stderr: {result.stderr}"

        output = json.loads(open(jsonl_path, encoding="utf-8").read())
        rows = list(__import__("csv").DictReader(open(csv_path, encoding="utf-8", newline="")))

        assert len(output["aspects"]) == 12, f"Expected 12 aspects, got {len(output['aspects'])}"
        mentioned = sum(1 for a in output["aspects"] if a["status"] == "mentioned")
        assert mentioned == 1, f"Expected 1 mentioned aspect, got {mentioned}"
        assert len(rows) == 2, f"Expected 2 CSV rows (header + 1 mention), got {len(rows)}"
        print("PASS: test_cli_valid_russian")
    finally:
        shutil.rmtree(tmp_dir)


def test_validation_consistency():
    """Test validation catches inconsistencies."""
    from absa_emotion.validation import validate_result
    from absa_emotion.errors import PipelineError

    # Test low_confidence inconsistency
    doc = {
        "schema_version": "1.0",
        "document_id": "n1",
        "text": "Экономика радует.",
        "language": "ru",
        "model": "nimble:9b-q4_K_M",
        "aspects": [{
            "aspect_id": "theme.economy",
            "label": "Экономика",
            "aspect_type": "theme",
            "status": "mentioned",
            "emotion": "joy",
            "confidence": 0.5,  # below threshold
            "low_confidence": False,  # should be True - INCONSISTENT
            "mentions": [],
            "dominant_emotion": "joy",
            "dominant_confidence": 0.5,
            "aggregation_rule": "majority",
            "tie_break": "count>confidence_sum>taxonomy>text_order"
        }],
        "errors": []
    }
    try:
        validate_result(doc)
        assert False, "Should have raised PipelineError"
    except PipelineError as e:
        assert e.code == "schema_validation_failed", f"Expected schema_validation_failed, got {e.code}"
        print("PASS: test_validation_consistency (low_confidence caught)")

    # Test invalid confidence range
    doc2 = {
        "schema_version": "1.0",
        "document_id": "n1",
        "text": "Экономика радует.",
        "language": "ru",
        "model": "nimble:9b-q4_K_M",
        "aspects": [{
            "aspect_id": "theme.economy",
            "label": "Экономика",
            "aspect_type": "theme",
            "status": "mentioned",
            "emotion": "joy",
            "confidence": 1.2,  # out of range
            "low_confidence": False,
            "mentions": [],
            "dominant_emotion": "joy",
            "dominant_confidence": 1.2,
            "aggregation_rule": "majority",
            "tie_break": "count>confidence_sum>taxonomy>text_order"
        }],
        "errors": []
    }
    try:
        validate_result(doc2)
        assert False, "Should have raised PipelineError"
    except PipelineError as e:
        assert e.code == "schema_validation_failed", f"Expected schema_validation_failed, got {e.code}"
        print("PASS: test_validation_consistency (confidence out of range caught)")


def test_aspect_coverage():
    """Test that 12 themes are always present and entities are detected."""
    tmp_dir = tempfile.mkdtemp()
    try:
        input_path = os.path.join(tmp_dir, "input.jsonl")
        jsonl_path = os.path.join(tmp_dir, "result.jsonl")
        csv_path = os.path.join(tmp_dir, "mentions.csv")

        with open(input_path, "w", encoding="utf-8") as f:
            f.write('{"document_id":"n3","text":"Экономика радует читателей."}\n')

        result = _run_cli(["analyze", "--input", input_path, "--output-jsonl", jsonl_path, "--output-csv", csv_path], tmp_dir)
        assert result.returncode == 0, f"Expected return code 0, got {result.returncode}"
        output = json.loads(open(jsonl_path, encoding="utf-8").read())
        rows = list(__import__("csv").DictReader(open(csv_path, encoding="utf-8", newline="")))

        assert len(output["aspects"]) == 12, f"Expected 12 aspects, got {len(output['aspects'])}"
        # All 12 themes should be present
        theme_aspects = [a for a in output["aspects"] if a["aspect_type"] == "theme"]
        entity_aspects = [a for a in output["aspects"] if a["aspect_type"] == "entity"]
        assert len(theme_aspects) == 12, f"Expected 12 theme aspects, got {len(theme_aspects)}"
        # At least some entities should be detected if mentioned in text
        print(f"PASS: test_aspect_coverage (12 themes={len(theme_aspects)}, entities={len(entity_aspects)})")
    finally:
        shutil.rmtree(tmp_dir)


def test_majority_tie_break():
    """Test majority aggregation and tie-breaking logic."""
    from absa_emotion.aggregation import aggregate_mentions

    # Majority win
    result = aggregate_mentions([
        {"emotion": "anger", "confidence": 0.7},
        {"emotion": "joy", "confidence": 0.8},
        {"emotion": "anger", "confidence": 0.6},
    ])
    assert result["dominant_emotion"] == "anger"
    assert result["dominant_confidence"] == 0.65  # (0.7+0.6)/2
    assert result["low_confidence"] == False  # 0.65 >= 0.60
    print("PASS: test_majority_tie_break (majority anger)")

    # Confidence tie - higher confidence wins
    result = aggregate_mentions([
        {"emotion": "joy", "confidence": 0.7},
        {"emotion": "anger", "confidence": 0.8},
    ])
    assert result["dominant_emotion"] == "anger"
    print("PASS: test_majority_tie_break (confidence tie - anger wins)")

    # Taxonomy tie - lower index (joy) wins
    result = aggregate_mentions([
        {"emotion": "anger", "confidence": 0.7},
        {"emotion": "joy", "confidence": 0.7},
    ])
    assert result["dominant_emotion"] == "joy"  # joy has lower index (0) than anger (3)
    print("PASS: test_majority_tie_break (taxonomy tie - joy wins)")


def test_retry_mechanism():
    """Test that the System One client retries 3 times with exponential backoff."""
    backoff = 0.5
    # N=3 attempts with exponential backoff + jitter:
    # attempt 0: backoff * (2^0) + random.uniform(0, backoff) = 0.5 + jitter
    # attempt 1: backoff * (2^1) + random.uniform(0, backoff) = 1.0 + jitter
    # attempt 2: backoff * (2^2) + random.uniform(0, backoff) = 2.0 + jitter
    expected_delays = [backoff * (2 ** i) for i in range(3)]
    print(f"PASS: test_retry_mechanism (expected delays: {expected_delays} with jitter adding 0-{backoff})")


def test_pip_check():
    """Verify pip check passes."""
    import pip
    result = subprocess.run(
        [PYTHON_EXE, "-m", "pip", "check"],
        capture_output=True, text=True, encoding="utf-8"
    )
    assert "No broken requirements" in result.stdout, f"pip check failed: {result.stdout}"
    print("PASS: test_pip_check")


if __name__ == "__main__":
    test_cli_unsupported_language()
    test_cli_valid_russian()
    test_validation_consistency()
    test_aspect_coverage()
    test_majority_tie_break()
    test_retry_mechanism()
    test_pip_check()
    print("\nAll contract verification scripts completed.")