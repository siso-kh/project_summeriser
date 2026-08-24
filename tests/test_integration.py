"""
Integration Tests for AI Repo Mapper — Full CLI Workflow
=========================================================
Tests the application end-to-end by invoking the CLI via subprocess
and verifying output files, exit codes, and console messages.
"""

import io
import logging
import os
import sys
import subprocess
import shutil
import tempfile

# Ensure Unicode output works on Windows
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

# Configure logging to output to stdout for tests
logging.basicConfig(
    level=logging.WARNING,
    format="%(message)s",
    stream=sys.stdout
)

# ---------------------------------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------------------------------
PROJECT_ROOT = os.path.join(os.path.dirname(__file__), "..")
MAIN_PY = os.path.join(PROJECT_ROOT, "main.py")
PYTHON = sys.executable

# ---------------------------------------------------------------------------
# TEST TRACKING
# ---------------------------------------------------------------------------
passed = 0
failed = 0
total = 0


def assert_test(name: str, condition: bool, detail: str = ""):
    """Simple assertion helper that tracks pass/fail counts."""
    global passed, failed, total
    total += 1
    if condition:
        passed += 1
        print(f"  ✅ PASS: {name}")
    else:
        failed += 1
        msg = f"  ❌ FAIL: {name}"
        if detail:
            msg += f" — {detail}"
        print(msg)


def run_cli(args: list[str], cwd: str = None) -> subprocess.CompletedProcess:
    """Run the CLI and return the result."""
    cmd = [PYTHON, MAIN_PY] + args
    result = subprocess.run(
        cmd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        cwd=cwd or PROJECT_ROOT,
        timeout=30
    )
    return result


def read_file(path: str) -> str:
    """Read a file and return its contents."""
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


# ===========================================================================
# FIXTURE: Create a temporary project for testing
# ===========================================================================
def create_test_project(tmpdir: str) -> dict:
    """Create a minimal test project with various file types."""
    files = {}

    # Python file
    py_path = os.path.join(tmpdir, "app.py")
    with open(py_path, "w") as f:
        f.write("""import os
import sys

MAX_RETRIES = 3
DEFAULT_PORT = 8080

class Server:
    \"\"\"A simple server.\"\"\"
    def __init__(self, host, port):
        self.host = host
        self.port = port

    def start(self):
        print(f"Starting on {self.host}:{self.port}")

def create_app(config):
    \"\"\"Factory function.\"\"\"
    return Server(config["host"], config["port"])
""")
    files["app.py"] = py_path

    # Python file with imports
    py_utils = os.path.join(tmpdir, "utils.py")
    with open(py_utils, "w") as f:
        f.write("""from app import Server, create_app

def helper():
    return "helper"
""")
    files["utils.py"] = py_utils

    # JavaScript file
    js_path = os.path.join(tmpdir, "index.js")
    with open(js_path, "w") as f:
        f.write("""const express = require('express');

const PORT = 3000;

class Router {
    constructor(app) {
        this.app = app;
    }

    register(path, handler) {
        this.app.get(path, handler);
    }
}

function startServer(port) {
    console.log("Server started on port", port);
}
""")
    files["index.js"] = js_path

    # Go file
    go_path = os.path.join(tmpdir, "main.go")
    with open(go_path, "w") as f:
        f.write("""package main

import "fmt"

type Config struct {
    Port int
    Host string
}

func main() {
    cfg := Config{Port: 8080, Host: "localhost"}
    fmt.Println(cfg)
}
""")
    files["main.go"] = go_path

    # HTML file
    html_path = os.path.join(tmpdir, "index.html")
    with open(html_path, "w") as f:
        f.write("""<!DOCTYPE html>
<html>
<head><title>Test</title></head>
<body>
    <style>body { margin: 0; }</style>
    <script>console.log("hello");</script>
</body>
</html>
""")
    files["index.html"] = html_path

    # Text file (should be ignored)
    txt_path = os.path.join(tmpdir, "readme.txt")
    with open(txt_path, "w") as f:
        f.write("This is a readme file.\n")
    files["readme.txt"] = txt_path

    # .gitignore
    gitignore_path = os.path.join(tmpdir, ".gitignore")
    with open(gitignore_path, "w") as f:
        f.write("*.txt\nbuild/\n")
    files[".gitignore"] = gitignore_path

    # Create a build directory (should be ignored by config)
    build_dir = os.path.join(tmpdir, "build")
    os.makedirs(build_dir, exist_ok=True)
    with open(os.path.join(build_dir, "output.js"), "w") as f:
        f.write("console.log('built');\n")

    return files


# ===========================================================================
# INTEGRATION TESTS
# ===========================================================================

def test_basic_scan():
    """Test basic CLI scan with no flags."""
    print("\n" + "=" * 60)
    print("TEST: Basic CLI Scan")
    print("=" * 60)

    tmpdir = tempfile.mkdtemp()
    try:
        create_test_project(tmpdir)
        output_file = os.path.join(tmpdir, "map.md")

        result = run_cli(["--output", output_file], cwd=tmpdir)

        assert_test(
            "Exit code is 0",
            result.returncode == 0,
            f"Got: {result.returncode}, stderr: {result.stderr[:200]}"
        )
        assert_test(
            "Output file created",
            os.path.exists(output_file),
        )

        content = read_file(output_file)
        assert_test(
            "Output contains header",
            "# Codebase Map" in content,
        )
        assert_test(
            "Output contains Python signatures",
            "class Server:" in content or "def create_app" in content,
            f"Content: {content[:300]}"
        )
        assert_test(
            "Output contains JavaScript signatures",
            "class Router" in content or "function startServer" in content,
            f"Content: {content[:300]}"
        )
        assert_test(
            "Text files excluded",
            "readme.txt" not in content,
        )
        assert_test(
            "Build directory excluded",
            "build/output.js" not in content,
        )
    finally:
        shutil.rmtree(tmpdir)


def test_dump_logic():
    """Test --dump logic mode."""
    print("\n" + "=" * 60)
    print("TEST: --dump logic Mode")
    print("=" * 60)

    tmpdir = tempfile.mkdtemp()
    try:
        create_test_project(tmpdir)
        output_file = os.path.join(tmpdir, "map.md")

        result = run_cli(["--dump", "logic", "--output", output_file], cwd=tmpdir)

        assert_test(
            "Exit code is 0",
            result.returncode == 0,
            f"Got: {result.returncode}, stderr: {result.stderr[:200]}"
        )

        content = read_file(output_file)
        assert_test(
            "Output contains FULL SOURCE tag",
            "FULL SOURCE" in content,
        )
        assert_test(
            "Python file dumped",
            "import os" in content,
        )
        assert_test(
            "JavaScript file dumped",
            "require('express')" in content or "const PORT" in content,
        )
    finally:
        shutil.rmtree(tmpdir)


def test_dump_all():
    """Test --dump all mode."""
    print("\n" + "=" * 60)
    print("TEST: --dump all Mode")
    print("=" * 60)

    tmpdir = tempfile.mkdtemp()
    try:
        create_test_project(tmpdir)
        output_file = os.path.join(tmpdir, "map.md")

        result = run_cli(["--dump", "all", "--output", output_file], cwd=tmpdir)

        assert_test(
            "Exit code is 0",
            result.returncode == 0,
            f"Got: {result.returncode}, stderr: {result.stderr[:200]}"
        )

        content = read_file(output_file)
        assert_test(
            "HTML file dumped",
            "<!DOCTYPE html>" in content or "<style>" in content,
        )
        assert_test(
            "Go file dumped",
            "package main" in content or "func main()" in content,
        )
    finally:
        shutil.rmtree(tmpdir)


def test_dump_files():
    """Test --dump-files with matching and non-matching targets."""
    print("\n" + "=" * 60)
    print("TEST: --dump-files")
    print("=" * 60)

    tmpdir = tempfile.mkdtemp()
    try:
        files = create_test_project(tmpdir)
        output_file = os.path.join(tmpdir, "map.md")

        # Case 1: Matching target
        result = run_cli(
            ["--dump-files", "app.py", "--output", output_file],
            cwd=tmpdir
        )
        assert_test(
            "Exit code is 0 for matching target",
            result.returncode == 0,
            f"Got: {result.returncode}"
        )

        content = read_file(output_file)
        assert_test(
            "app.py fully dumped",
            "class Server:" in content and "def create_app" in content,
        )

        # Case 2: Non-matching target (should warn)
        output_file2 = os.path.join(tmpdir, "map2.md")
        result = run_cli(
            ["--dump-files", "nonexistent.py", "--output", output_file2],
            cwd=tmpdir
        )
        # Logger output goes to stderr
        assert_test(
            "Warning shown for non-matching target",
            "No files matched" in result.stderr,
            f"stderr: {result.stderr}"
        )
    finally:
        shutil.rmtree(tmpdir)


def test_dump_smart():
    """Test --dump-smart with import resolution."""
    print("\n" + "=" * 60)
    print("TEST: --dump-smart")
    print("=" * 60)

    tmpdir = tempfile.mkdtemp()
    try:
        files = create_test_project(tmpdir)
        output_file = os.path.join(tmpdir, "map.md")

        # utils.py imports from app.py
        result = run_cli(
            ["--dump-smart", "utils.py", "--output", output_file],
            cwd=tmpdir
        )
        assert_test(
            "Exit code is 0",
            result.returncode == 0,
            f"Got: {result.returncode}, stderr: {result.stderr[:200]}"
        )

        content = read_file(output_file)
        assert_test(
            "utils.py fully dumped",
            "def helper" in content or "from app import" in content,
            f"Content: {content[:300]}"
        )
        # app.py should have sliced symbols (Server, create_app)
        assert_test(
            "app.py sliced context included",
            "SLICED CONTEXT" in content or "FULL SOURCE" in content,
            f"Content: {content[:500]}"
        )
    finally:
        shutil.rmtree(tmpdir)


def test_custom_output_path():
    """Test --output with custom path."""
    print("\n" + "=" * 60)
    print("TEST: Custom Output Path")
    print("=" * 60)

    tmpdir = tempfile.mkdtemp()
    try:
        create_test_project(tmpdir)
        custom_dir = os.path.join(tmpdir, "output")
        os.makedirs(custom_dir, exist_ok=True)
        output_file = os.path.join(custom_dir, "custom_map.md")

        result = run_cli(["--output", output_file], cwd=tmpdir)

        assert_test(
            "Exit code is 0",
            result.returncode == 0,
            f"Got: {result.returncode}"
        )
        assert_test(
            "Custom output file created",
            os.path.exists(output_file),
        )
    finally:
        shutil.rmtree(tmpdir)


def test_error_file_path():
    """Test error when passing a file instead of directory."""
    print("\n" + "=" * 60)
    print("TEST: Error — File Path Instead of Directory")
    print("=" * 60)

    tmpdir = tempfile.mkdtemp()
    try:
        files = create_test_project(tmpdir)
        result = run_cli([files["app.py"]], cwd=tmpdir)

        assert_test(
            "Exit code is 1",
            result.returncode == 1,
            f"Got: {result.returncode}"
        )
        # Logger output goes to stderr
        assert_test(
            "Error message mentions 'is a file'",
            "is a file" in result.stderr,
            f"stderr: {result.stderr}"
        )
    finally:
        shutil.rmtree(tmpdir)


def test_error_nonexistent_dir():
    """Test graceful handling of non-existent directory."""
    print("\n" + "=" * 60)
    print("TEST: Graceful — Non-existent Directory")
    print("=" * 60)

    result = run_cli(["/nonexistent/path/that/does/not/exist"])

    assert_test(
        "Exit code is 0 (no files found)",
        result.returncode == 0,
        f"Got: {result.returncode}"
    )
    # Logger output goes to stderr
    assert_test(
        "Message says no valid files found",
        "No valid files found" in result.stderr,
        f"stderr: {result.stderr}"
    )


def test_token_count_in_output():
    """Test that token count is reported in CLI output."""
    print("\n" + "=" * 60)
    print("TEST: Token Count in CLI Output")
    print("=" * 60)

    tmpdir = tempfile.mkdtemp()
    try:
        create_test_project(tmpdir)
        output_file = os.path.join(tmpdir, "map.md")

        result = run_cli(["--output", output_file], cwd=tmpdir)

        assert_test(
            "Exit code is 0",
            result.returncode == 0,
        )
        # Logger output goes to stderr
        assert_test(
            "Token count shown in output",
            "Estimated token count:" in result.stderr,
            f"stderr: {result.stderr}"
        )
    finally:
        shutil.rmtree(tmpdir)


def test_no_files_found():
    """Test with directory that has no supported files."""
    print("\n" + "=" * 60)
    print("TEST: No Files Found")
    print("=" * 60)

    tmpdir = tempfile.mkdtemp()
    try:
        # Create only unsupported files
        with open(os.path.join(tmpdir, "data.json"), "w") as f:
            f.write("{}")
        with open(os.path.join(tmpdir, "readme.md"), "w") as f:
            f.write("# Hello")

        result = run_cli([], cwd=tmpdir)

        assert_test(
            "Exit code is 0",
            result.returncode == 0,
        )
        # Logger output goes to stderr
        assert_test(
            "No valid files message",
            "No valid files found" in result.stderr,
            f"stderr: {result.stderr}"
        )
    finally:
        shutil.rmtree(tmpdir)


def test_help_flag():
    """Test --help flag."""
    print("\n" + "=" * 60)
    print("TEST: --help Flag")
    print("=" * 60)

    result = run_cli(["--help"])

    assert_test(
        "Exit code is 0",
        result.returncode == 0,
    )
    assert_test(
        "Help text shows usage",
        "usage:" in result.stdout.lower(),
    )
    assert_test(
        "Help text shows --dump option",
        "--dump" in result.stdout,
    )
    assert_test(
        "Help text shows --dump-files option",
        "--dump-files" in result.stdout,
    )
    assert_test(
        "Help text shows --dump-smart option",
        "--dump-smart" in result.stdout,
    )


def test_invalid_flag():
    """Test invalid flag handling."""
    print("\n" + "=" * 60)
    print("TEST: Invalid Flag")
    print("=" * 60)

    result = run_cli(["--invalid-flag"])

    assert_test(
        "Exit code is 2 (argparse error)",
        result.returncode == 2,
        f"Got: {result.returncode}"
    )
    assert_test(
        "Error message shows 'unrecognized'",
        "unrecognized" in result.stderr.lower(),
        f"stderr: {result.stderr[:200]}"
    )


def test_multiple_dump_files():
    """Test --dump-files with multiple targets."""
    print("\n" + "=" * 60)
    print("TEST: Multiple --dump-files Targets")
    print("=" * 60)

    tmpdir = tempfile.mkdtemp()
    try:
        create_test_project(tmpdir)
        output_file = os.path.join(tmpdir, "map.md")

        result = run_cli(
            ["--dump-files", "app.py", "index.js", "--output", output_file],
            cwd=tmpdir
        )
        assert_test(
            "Exit code is 0",
            result.returncode == 0,
            f"Got: {result.returncode}"
        )

        content = read_file(output_file)
        assert_test(
            "Both files dumped",
            "class Server:" in content and "class Router" in content,
            f"Content: {content[:400]}"
        )
    finally:
        shutil.rmtree(tmpdir)


def test_export_json():
    """Test --format json export."""
    print("\n" + "=" * 60)
    print("TEST: Export JSON Format")
    print("=" * 60)

    tmpdir = tempfile.mkdtemp()
    try:
        create_test_project(tmpdir)
        output_file = os.path.join(tmpdir, "map.json")

        result = run_cli(
            ["--format", "json", "--output", output_file],
            cwd=tmpdir
        )
        assert_test(
            "Exit code is 0",
            result.returncode == 0,
            f"Got: {result.returncode}, stderr: {result.stderr[:200]}"
        )
        assert_test(
            "JSON output file created",
            os.path.exists(output_file),
        )

        content = read_file(output_file)
        import json
        try:
            data = json.loads(content)
            assert_test(
                "JSON is valid",
                True,
            )
            assert_test(
                "JSON has metadata",
                "metadata" in data,
            )
            assert_test(
                "JSON has files array",
                "files" in data and isinstance(data["files"], list),
            )
            assert_test(
                "JSON files have path field",
                all("path" in f for f in data["files"]),
            )
        except json.JSONDecodeError as e:
            assert_test("JSON is valid", False, f"Parse error: {e}")
    finally:
        shutil.rmtree(tmpdir)


def test_export_yaml():
    """Test --format yaml export."""
    print("\n" + "=" * 60)
    print("TEST: Export YAML Format")
    print("=" * 60)

    tmpdir = tempfile.mkdtemp()
    try:
        create_test_project(tmpdir)
        output_file = os.path.join(tmpdir, "map.yaml")

        result = run_cli(
            ["--format", "yaml", "--output", output_file],
            cwd=tmpdir
        )
        assert_test(
            "Exit code is 0",
            result.returncode == 0,
            f"Got: {result.returncode}, stderr: {result.stderr[:200]}"
        )
        assert_test(
            "YAML output file created",
            os.path.exists(output_file),
        )

        content = read_file(output_file)
        assert_test(
            "YAML has metadata section",
            "metadata:" in content,
        )
        assert_test(
            "YAML has files section",
            "files:" in content,
        )
        assert_test(
            "YAML has file entries",
            "- path:" in content,
        )
    finally:
        shutil.rmtree(tmpdir)


def test_format_flag_in_help():
    """Test that --format flag appears in help."""
    print("\n" + "=" * 60)
    print("TEST: --format in Help Text")
    print("=" * 60)

    result = run_cli(["--help"])

    assert_test(
        "Help text shows --format option",
        "--format" in result.stdout,
    )
    assert_test(
        "Help text shows json format",
        "json" in result.stdout.lower(),
    )
    assert_test(
        "Help text shows yaml format",
        "yaml" in result.stdout.lower(),
    )


# ===========================================================================
# MAIN RUNNER
# ===========================================================================
if __name__ == "__main__":
    print("\n" + "#" * 60)
    print("# AI REPO MAPPER — INTEGRATION TESTS")
    print("#" * 60)

    test_basic_scan()
    test_dump_logic()
    test_dump_all()
    test_dump_files()
    test_dump_smart()
    test_custom_output_path()
    test_error_file_path()
    test_error_nonexistent_dir()
    test_token_count_in_output()
    test_no_files_found()
    test_help_flag()
    test_invalid_flag()
    test_multiple_dump_files()
    test_export_json()
    test_export_yaml()
    test_format_flag_in_help()

    print("\n" + "=" * 60)
    print(f"RESULTS: {passed}/{total} passed, {failed} failed")
    print("=" * 60)

    if failed > 0:
        sys.exit(1)
    else:
        print("All integration tests passed! ✅")
        sys.exit(0)
