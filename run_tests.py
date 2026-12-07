import subprocess
result = subprocess.run(
    [".venv\\Scripts\\python.exe", "-m", "pytest", "tests/test_annotate_nim.py", "-q", "-p", "no:cacheprovider"],
    cwd="C:\\Users\\nikki\\Downloads\\absea",
    capture_output=True,
    text=True,
    timeout=60000
)
print("STDOUT:", result.stdout)
print("STDERR:", result.stderr)
print("RETURN CODE:", result.returncode)
