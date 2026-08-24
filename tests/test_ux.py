"""
UX Tests for AI Repo Mapper
=============================
Tests progress bars, color output, exit codes, and CLI formatting.
"""

import io
import os
import sys
import subprocess
import tempfile
import shutil

# Ensure Unicode output works on Windows
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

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


def create_test_project(tmpdir: str) -> dict:
    """Create a minimal test project."""
    files = {}
    for i in range(5):
        path = os.path.join(tmpdir, f"file_{i}.py")
        with open(path, "w") as f:
            f.write(f"def func_{i}(): pass\n")
        files[f"file_{i}.py"] = path
    return files


# ===========================================================================
# EXIT CODE TESTS
# ===========================================================================
def test_exit_codes():
    print("\n" + "=" * 60)
    print("TEST: Exit Codes")
    print("=" * 60)

    tmpdir = tempfile.mkdtemp()
    try:
        create_test_project(tmpdir)

        # Test: Success exit code
        result = run_cli(["--output", os.path.join(tmpdir, "out.md")], cwd=tmpdir)
        assert_test(
            "Success returns exit code 0",
            result.returncode == 0,
            f"Got: {result.returncode}"
        )

        # Test: No files found exit code
        empty_dir = tempfile.mkdtemp()
        result = run_cli([], cwd=empty_dir)
        assert_test(
            "No files found returns exit code 0",
            result.returncode == 0,
            f"Got: {result.returncode}"
        )
        shutil.rmtree(empty_dir)

        # Test: Invalid arguments exit code
        result = run_cli(["--invalid-flag"])
        assert_test(
            "Invalid args returns exit code 2",
            result.returncode == 2,
            f"Got: {result.returncode}"
        )

        # Test: File instead of directory exit code
        test_file = os.path.join(tmpdir, "test.py")
        with open(test_file, "w") as f:
            f.write("pass\n")
        result = run_cli([test_file])
        assert_test(
            "File path returns exit code 1",
            result.returncode == 1,
            f"Got: {result.returncode}"
        )
    finally:
        shutil.rmtree(tmpdir)


# ===========================================================================
# COLOR OUTPUT TESTS
# ===========================================================================
def test_color_output():
    print("\n" + "=" * 60)
    print("TEST: Color Output")
    print("=" * 60)

    # Test: Colors class exists
    from main import Colors
    assert_test(
        "Colors class exists",
        Colors is not None,
    )

    # Test: Color codes are strings
    assert_test(
        "RESET is a string",
        isinstance(Colors.RESET, str),
    )
    assert_test(
        "GREEN is a string",
        isinstance(Colors.GREEN, str),
    )

    # Test: Colors can be disabled
    Colors.disable()
    assert_test(
        "Colors.disable() clears codes",
        Colors.RESET == "" and Colors.GREEN == "",
    )

    # Restore colors for other tests
    Colors.RESET = "\\033[0m"
    Colors.GREEN = "\\033[92m"
    Colors.BLUE = "\\033[94m"
    Colors.BOLD = "\\033[1m"
    Colors.CYAN = "\\033[96m"
    Colors.RED = "\\033[91m"
    Colors.YELLOW = "\\033[93m"


# ===========================================================================
# PROGRESS BAR TESTS
# ===========================================================================
def test_progress_bar():
    print("\n" + "=" * 60)
    print("TEST: Progress Bar")
    print("=" * 60)

    from main import print_progress

    # Test: Progress at 0%
    output = io.StringIO()
    old_stderr = sys.stderr
    sys.stderr = output
    try:
        print_progress(0, 100, prefix="Test")
    finally:
        sys.stderr = old_stderr

    # Test: Progress at 100%
    output = io.StringIO()
    sys.stderr = output
    try:
        print_progress(100, 100, prefix="Test")
    finally:
        sys.stderr = old_stderr
        stderr_output = output.getvalue()
        assert_test(
            "Progress bar completes at 100%",
            "100%" in stderr_output or "█" in stderr_output,
            f"Output: {stderr_output[:100]}"
        )


# ===========================================================================
# CLI FORMATTING TESTS
# ===========================================================================
def test_cli_formatting():
    print("\n" + "=" * 60)
    print("TEST: CLI Formatting")
    print("=" * 60)

    tmpdir = tempfile.mkdtemp()
    try:
        create_test_project(tmpdir)
        output_file = os.path.join(tmpdir, "out.md")

        result = run_cli(["--output", output_file], cwd=tmpdir)

        # Test: Stderr contains timing info
        assert_test(
            "Stderr contains timing info",
            "Done!" in result.stderr or "Total time:" in result.stderr,
            f"stderr: {result.stderr[:200]}"
        )

        # Test: Stderr contains file count
        assert_test(
            "Stderr contains file count",
            "Found" in result.stderr and "valid files" in result.stderr,
            f"stderr: {result.stderr[:200]}"
        )
    finally:
        shutil.rmtree(tmpdir)


# ===========================================================================
# HELP TEXT TESTS
# ===========================================================================
def test_help_text():
    print("\n" + "=" * 60)
    print("TEST: Help Text")
    print("=" * 60)

    result = run_cli(["--help"])

    # Test: Help text is formatted
    assert_test(
        "Help text contains 'usage:'",
        "usage:" in result.stdout.lower(),
    )

    # Test: All options are documented
    options = ["--output", "--format", "--dump", "--dump-files", "--dump-smart",
               "--follow-symlinks", "--max-file-size", "--no-redact", "--verbose"]
    for option in options:
        assert_test(
            f"Help text contains {option}",
            option in result.stdout,
        )


# ===========================================================================
# MAIN RUNNER
# ===========================================================================
if __name__ == "__main__":
    print("\n" + "#" * 60)
    print("# AI REPO MAPPER — UX TESTS")
    print("#" * 60)

    test_exit_codes()
    test_color_output()
    test_progress_bar()
    test_cli_formatting()
    test_help_text()

    print("\n" + "=" * 60)
    print(f"RESULTS: {passed}/{total} passed, {failed} failed")
    print("=" * 60)

    if failed > 0:
        sys.exit(1)
    else:
        print("All UX tests passed! ✅")
        sys.exit(0)
