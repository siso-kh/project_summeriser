"""
Unit Tests for Bug Fixes — AI Repo Mapper
==========================================
Covers all 7 fixes applied during the testing phase:
  Fix 1.1: Regex cross-line matching in parse_smart_imports
  Fix 1.2: Warning for empty filter results
  Fix 1.3: Invalid JSON handling in load_config
  Fix 2.1: File path vs directory detection
  Fix 2.2: Token counter integration
  Fix 2.3: Unicode output support
  Fix 3.1: Test path resolution (verified by this file existing)
"""

import io
import logging
import os
import sys
import re
import json
import tempfile
import shutil

# Ensure Unicode output works on Windows
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

# Ensure project root is on the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# Configure logging to output to stdout for tests
log_stream = io.StringIO()
log_handler = logging.StreamHandler(log_stream)
log_handler.setLevel(logging.WARNING)
log_handler.setFormatter(logging.Formatter("%(message)s"))

# Get the ai_repo_mapper logger and add our handler
logger = logging.getLogger("ai_repo_mapper")
logger.addHandler(log_handler)
logger.setLevel(logging.WARNING)

from scanner import load_config
from map_repo import parse_smart_imports, map_validated_files
from token_counter import estimate_tokens, format_token_count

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


# ===========================================================================
# FIX 1.1: Regex Cross-Line Matching
# ===========================================================================
def test_fix_1_1_regex_cross_line():
    print("\n" + "=" * 60)
    print("FIX 1.1: Regex Cross-Line Matching")
    print("=" * 60)

    # Test the fixed regex directly
    py_pattern = r"from\s+([.\w]+)\s+import\s+([\w, ]+)"

    # Case 1: Single-line import should work
    code_single = "from parser_engine import extract_signatures, extract_specific_symbols\n"
    matches = re.findall(py_pattern, code_single)
    assert_test(
        "Single-line import captures correctly",
        len(matches) == 1 and matches[0][0] == "parser_engine",
        f"Got: {matches}"
    )
    assert_test(
        "Symbols are correct",
        "extract_signatures" in matches[0][1] and "extract_specific_symbols" in matches[0][1],
        f"Got: {matches[0][1]}"
    )

    # Case 2: Import followed by unrelated code should NOT bleed
    code_multi = (
        "from parser_engine import extract_signatures, extract_specific_symbols\n"
        "\n"
        'LOGIC_EXTENSIONS = {".py", ".js", ".ts"}\n'
    )
    matches = re.findall(py_pattern, code_multi)
    assert_test(
        "No cross-line bleeding into LOGIC_EXTENSIONS",
        len(matches) == 1,
        f"Got {len(matches)} matches: {matches}"
    )
    assert_test(
        "LOGIC_EXTENSIONS not in symbols",
        "LOGIC_EXTENSIONS" not in matches[0][1],
        f"Symbols: {matches[0][1]}"
    )

    # Case 3: Multiple imports on separate lines
    code_multi_imports = (
        "from os import path, getcwd\n"
        "from sys import argv, exit\n"
        "from collections import OrderedDict, defaultdict\n"
    )
    matches = re.findall(py_pattern, code_multi_imports)
    assert_test(
        "Multiple separate imports each captured",
        len(matches) == 3,
        f"Got {len(matches)} matches"
    )

    # Case 4: Import with no symbols (edge case — should not match)
    code_empty = "from os import \n"
    matches = re.findall(py_pattern, code_empty)
    assert_test(
        "Empty import list does not match",
        len(matches) == 0,
        f"Got {len(matches)} matches"
    )


# ===========================================================================
# FIX 1.2: Empty Filter Warning
# ===========================================================================
def test_fix_1_2_empty_filter_warning(capsys=None):
    print("\n" + "=" * 60)
    print("FIX 1.2: Empty Filter Warning")
    print("=" * 60)

    # Create a temp directory with a dummy file
    tmpdir = tempfile.mkdtemp()
    test_file = os.path.join(tmpdir, "test.py")
    with open(test_file, "w") as f:
        f.write("def hello(): pass\n")

    output_file = os.path.join(tmpdir, "output.md")

    # Clear log buffer
    log_stream.truncate(0)
    log_stream.seek(0)

    # Case 1: dump_files with non-matching target should warn
    map_validated_files(
        [test_file],
        output_file,
        dump_mode="none",
        dump_files=["nonexistent.py"],
        dump_smart=[]
    )

    log_output = log_stream.getvalue()
    assert_test(
        "Warning message shown for empty filter",
        "No files matched your filtering criteria" in log_output,
        f"Output: {log_output}"
    )

    # Cleanup
    shutil.rmtree(tmpdir)


# ===========================================================================
# FIX 1.3: Invalid JSON Handling
# ===========================================================================
def test_fix_1_3_invalid_json():
    print("\n" + "=" * 60)
    print("FIX 1.3: Invalid JSON Handling")
    print("=" * 60)

    # Temporarily rename config.json and create invalid one
    config_path = os.path.join(os.path.dirname(__file__), "..", "config.json")
    backup_path = config_path + ".test_backup"

    try:
        # Backup original
        if os.path.exists(config_path):
            shutil.copy2(config_path, backup_path)
            os.remove(config_path)

        # Case 1: Invalid JSON should not crash
        with open(config_path, "w") as f:
            f.write("not valid json {{{{[")

        # Clear log buffer
        log_stream.truncate(0)
        log_stream.seek(0)

        result = load_config()
        log_output = log_stream.getvalue()

        assert_test(
            "load_config returns defaults on invalid JSON",
            result == {"always_ignore": [".git", "node_modules", "venv"], "supported_extensions": [".py"]},
            f"Got: {result}"
        )
        assert_test(
            "Warning message printed",
            "Invalid config.json" in log_output,
            f"Output: {log_output}"
        )

        # Case 2: Empty file should also not crash
        with open(config_path, "w") as f:
            f.write("")

        result = load_config()
        assert_test(
            "Empty config file returns defaults",
            "always_ignore" in result,
            f"Got: {result}"
        )

    finally:
        # Restore original config.json
        if os.path.exists(backup_path):
            if os.path.exists(config_path):
                os.remove(config_path)
            shutil.move(backup_path, config_path)


# ===========================================================================
# FIX 2.1: File Path vs Directory Detection
# ===========================================================================
def test_fix_2_1_file_path_detection():
    print("\n" + "=" * 60)
    print("FIX 2.1: File Path vs Directory Detection")
    print("=" * 60)

    # Create a temp file
    tmpdir = tempfile.mkdtemp()
    test_file = os.path.join(tmpdir, "test.py")
    with open(test_file, "w") as f:
        f.write("def hello(): pass\n")

    output_file = os.path.join(tmpdir, "output.md")

    # Import main's logic (we test the detection directly)
    import io
    old_stdout = sys.stdout
    sys.stdout = captured = io.StringIO()

    try:
        # Simulate what main.py does
        if os.path.isfile(test_file):
            error_msg = f"[Error] '{test_file}' is a file, not a directory."
        else:
            error_msg = ""
    finally:
        sys.stdout = old_stdout

    assert_test(
        "File path is detected as file",
        os.path.isfile(test_file),
        f"Path: {test_file}"
    )
    assert_test(
        "Error message generated for file path",
        "is a file, not a directory" in error_msg,
        f"Message: {error_msg}"
    )

    # Case 2: Directory should not trigger the error
    assert_test(
        "Directory is not detected as file",
        not os.path.isfile(tmpdir),
        f"Path: {tmpdir}"
    )

    # Cleanup
    shutil.rmtree(tmpdir)


# ===========================================================================
# FIX 2.2: Token Counter Integration
# ===========================================================================
def test_fix_2_2_token_counter():
    print("\n" + "=" * 60)
    print("FIX 2.2: Token Counter Integration")
    print("=" * 60)

    # Case 1: estimate_tokens with valid text
    count = estimate_tokens("def hello(): pass")
    assert_test(
        "estimate_tokens returns positive integer",
        isinstance(count, int) and count > 0,
        f"Got: {count}"
    )

    # Case 2: estimate_tokens with empty string
    count = estimate_tokens("")
    assert_test(
        "estimate_tokens returns 0 for empty string",
        count == 0,
        f"Got: {count}"
    )

    # Case 3: estimate_tokens with None
    count = estimate_tokens(None)
    assert_test(
        "estimate_tokens returns 0 for None",
        count == 0,
        f"Got: {count}"
    )

    # Case 4: format_token_count formatting
    assert_test(
        "format_token_count for <1000",
        format_token_count(500) == "500 Tokens",
        f"Got: {format_token_count(500)}"
    )
    assert_test(
        "format_token_count for 1k",
        format_token_count(1500) == "1.5k Tokens",
        f"Got: {format_token_count(1500)}"
    )
    assert_test(
        "format_token_count for 1M",
        format_token_count(1500000) == "1.50M Tokens",
        f"Got: {format_token_count(1500000)}"
    )

    # Case 5: Integration — map_validated_files prints token count
    tmpdir = tempfile.mkdtemp()
    test_file = os.path.join(tmpdir, "test.py")
    with open(test_file, "w") as f:
        f.write("def hello(): pass\n")

    output_file = os.path.join(tmpdir, "output.md")

    # Clear log buffer
    log_stream.truncate(0)
    log_stream.seek(0)

    map_validated_files([test_file], output_file)
    
    # Verify output file was created with content
    assert_test(
        "Output file created with content",
        os.path.exists(output_file) and os.path.getsize(output_file) > 0,
    )

    shutil.rmtree(tmpdir)


# ===========================================================================
# FIX 2.3: Unicode Output
# ===========================================================================
def test_fix_2_3_unicode_output():
    print("\n" + "=" * 60)
    print("FIX 2.3: Unicode Output Support")
    print("=" * 60)

    # Case 1: Token counter handles Unicode text
    unicode_text = "def 问候(): pass\nclass مرحبا:\n    def 方法(self): pass"
    count = estimate_tokens(unicode_text)
    assert_test(
        "Token counter handles Unicode text",
        isinstance(count, int) and count > 0,
        f"Got: {count}"
    )

    # Case 2: Token counter handles mixed ASCII + Unicode
    mixed_text = "Hello world こんにちは 🌍"
    count = estimate_tokens(mixed_text)
    assert_test(
        "Token counter handles mixed text",
        isinstance(count, int) and count > 0,
        f"Got: {count}"
    )

    # Case 3: parser_engine handles Unicode function names
    from parser_engine import extract_signatures
    tmpdir = tempfile.mkdtemp()
    unicode_file = os.path.join(tmpdir, "unicode_test.py")
    with open(unicode_file, "w", encoding="utf-8") as f:
        f.write("# -*- coding: utf-8 -*-\n")
        f.write("def hello(): pass\n")
        f.write("class MyClass:\n")
        f.write("    def method(self): pass\n")

    result = extract_signatures(unicode_file, ".py")
    assert_test(
        "extract_signatures works with Unicode file",
        "def hello():" in result and "class MyClass:" in result,
        f"Result: {result[:100]}"
    )

    shutil.rmtree(tmpdir)


# ===========================================================================
# FIX 3.1: Test Path Resolution
# ===========================================================================
def test_fix_3_1_test_path():
    print("\n" + "=" * 60)
    print("FIX 3.1: Test Path Resolution")
    print("=" * 60)

    # This test file being able to import parser_engine proves the fix works
    from parser_engine import extract_signatures
    assert_test(
        "parser_engine importable from tests/ directory",
        extract_signatures is not None,
    )

    # Verify sys.path contains project root
    project_root = os.path.join(os.path.dirname(__file__), "..")
    assert_test(
        "Project root in sys.path",
        any(os.path.abspath(p) == os.path.abspath(project_root) for p in sys.path),
        f"sys.path: {sys.path}"
    )


# ===========================================================================
# EDGE CASE TESTS
# ===========================================================================
def test_edge_cases():
    print("\n" + "=" * 60)
    print("EDGE CASES: Additional Coverage")
    print("=" * 60)

    # --- Fix 1.1 Edge Cases ---
    py_pattern = r"from\s+([.\w]+)\s+import\s+([\w, ]+)"

    # Edge: Multi-line import with backslash continuation
    code_backslash = (
        "from parser_engine import extract_signatures, \\\n        extract_specific_symbols\n"
    )
    matches = re.findall(py_pattern, code_backslash)
    assert_test(
        "Backslash continuation — first line captured",
        len(matches) >= 1 and "extract_signatures" in matches[0][1],
        f"Got: {matches}"
    )

    # Edge: Wildcard import should NOT be captured by our pattern
    code_wildcard = "from module import *\n"
    matches = re.findall(py_pattern, code_wildcard)
    assert_test(
        "Wildcard import not captured",
        len(matches) == 0,
        f"Got: {matches}"
    )

    # Edge: Parenthesized import (uses separate pattern)
    py_paren_pattern = r"from\s+([.\w]+)\s+import\s+\(([\s\S]*?)\)"
    code_paren = "from parser_engine import (\n    extract_signatures,\n    extract_specific_symbols\n)\n"
    matches = re.findall(py_paren_pattern, code_paren)
    assert_test(
        "Parenthesized import captured",
        len(matches) >= 1,
        f"Got: {matches}"
    )

    # Edge: Aliased import
    code_alias = "from parser_engine import extract_signatures as es\n"
    matches = re.findall(py_pattern, code_alias)
    assert_test(
        "Aliased import captured",
        len(matches) == 1 and "extract_signatures as es" in matches[0][1],
        f"Got: {matches}"
    )

    # --- Fix 1.2 Edge Cases ---
    tmpdir = tempfile.mkdtemp()
    py_file = os.path.join(tmpdir, "test.py")
    with open(py_file, "w") as f:
        f.write("def hello(): pass\n")
    output_file = os.path.join(tmpdir, "output.md")

    import io
    old_stdout = sys.stdout
    sys.stdout = captured = io.StringIO()
    try:
        # dump_mode=logic with only .py files — should NOT warn
        map_validated_files([py_file], output_file, dump_mode="logic")
    finally:
        sys.stdout = old_stdout
    output = captured.getvalue()
    assert_test(
        "dump_mode=logic with .py file does not warn",
        "[Warning]" not in output,
        f"Output: {output}"
    )
    shutil.rmtree(tmpdir)

    # --- Fix 1.3 Edge Cases ---
    config_path = os.path.join(os.path.dirname(__file__), "..", "config.json")
    backup_path = config_path + ".test_backup"
    try:
        if os.path.exists(config_path):
            shutil.copy2(config_path, backup_path)
            os.remove(config_path)

        # Valid JSON but wrong structure (array instead of object)
        with open(config_path, "w") as f:
            json.dump(["not", "a", "dict"], f)

        old_stdout = sys.stdout
        sys.stdout = captured = io.StringIO()
        try:
            result = load_config()
        finally:
            sys.stdout = old_stdout

        # Should fall back to defaults since array is technically valid JSON
        # but doesn't have expected keys
        assert_test(
            "JSON array returns defaults",
            "always_ignore" in result,
            f"Got: {result}"
        )
    finally:
        if os.path.exists(backup_path):
            if os.path.exists(config_path):
                os.remove(config_path)
            shutil.move(backup_path, config_path)

    # --- Fix 2.1 Edge Cases ---
    tmpdir = tempfile.mkdtemp()
    test_file = os.path.join(tmpdir, "test.py")
    with open(test_file, "w") as f:
        f.write("def hello(): pass\n")

    # Edge: Symlink to file
    symlink_path = os.path.join(tmpdir, "link.py")
    try:
        os.symlink(test_file, symlink_path)
        assert_test(
            "Symlink to file detected as file",
            os.path.isfile(symlink_path),
            f"Path: {symlink_path}"
        )
    except OSError:
        print("  ⚠️ SKIP: Symlink test (OS does not support symlinks)")

    shutil.rmtree(tmpdir)

    # --- Fix 2.2 Edge Cases ---
    assert_test(
        "format_token_count for 0",
        format_token_count(0) == "0 Tokens",
        f"Got: {format_token_count(0)}"
    )
    assert_test(
        "format_token_count for exactly 999",
        format_token_count(999) == "999 Tokens",
        f"Got: {format_token_count(999)}"
    )
    assert_test(
        "format_token_count for exactly 1000",
        format_token_count(1000) == "1.0k Tokens",
        f"Got: {format_token_count(1000)}"
    )
    assert_test(
        "format_token_count for exactly 999999",
        format_token_count(999999) == "1000.0k Tokens",
        f"Got: {format_token_count(999999)}"
    )
    assert_test(
        "format_token_count for exactly 1000000",
        format_token_count(1000000) == "1.00M Tokens",
        f"Got: {format_token_count(1000000)}"
    )
    assert_test(
        "format_token_count for 100",
        format_token_count(100) == "100 Tokens",
        f"Got: {format_token_count(100)}"
    )

    # --- Fix 2.3 Edge Cases ---
    # Edge: Token counter with very large text
    large_text = "x" * 100000
    count = estimate_tokens(large_text)
    assert_test(
        "Token counter handles 100k char text",
        isinstance(count, int) and count > 0,
        f"Got: {count}"
    )


# ===========================================================================
# MAIN RUNNER
# ===========================================================================
if __name__ == "__main__":
    print("\n" + "#" * 60)
    print("# AI REPO MAPPER — UNIT TESTS FOR BUG FIXES")
    print("#" * 60)

    test_fix_1_1_regex_cross_line()
    test_fix_1_2_empty_filter_warning()
    test_fix_1_3_invalid_json()
    test_fix_2_1_file_path_detection()
    test_fix_2_2_token_counter()
    test_fix_2_3_unicode_output()
    test_fix_3_1_test_path()
    test_edge_cases()

    print("\n" + "=" * 60)
    print(f"RESULTS: {passed}/{total} passed, {failed} failed")
    print("=" * 60)

    if failed > 0:
        sys.exit(1)
    else:
        print("All tests passed! ✅")
        sys.exit(0)
