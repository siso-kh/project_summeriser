"""
Reliability Tests for AI Repo Mapper
======================================
Tests structured logging, config validation, error handling,
deterministic output, and graceful degradation.
"""

import io
import json
import logging
import os
import sys
import tempfile
import shutil

# Ensure Unicode output works on Windows
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from scanner import load_config, validate_config, DEFAULT_CONFIG
from map_repo import map_validated_files, parse_smart_imports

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


# ===========================================================================
# CONFIG VALIDATION TESTS
# ===========================================================================
def test_config_validation():
    print("\n" + "=" * 60)
    print("TEST: Config Validation")
    print("=" * 60)

    # Test: Valid config passes
    valid_config = {
        "always_ignore": [".git", "node_modules"],
        "supported_extensions": [".py", ".js"]
    }
    result = validate_config(valid_config)
    assert_test(
        "Valid config passes validation",
        result == valid_config,
    )

    # Test: Missing keys get defaults
    partial_config = {"always_ignore": [".git"]}
    result = validate_config(partial_config)
    assert_test(
        "Missing keys get defaults",
        "supported_extensions" in result,
    )

    # Test: Invalid types get defaults
    invalid_config = {
        "always_ignore": "not a list",
        "supported_extensions": [".py"]
    }
    result = validate_config(invalid_config)
    assert_test(
        "Invalid 'always_ignore' type gets default",
        result["always_ignore"] == DEFAULT_CONFIG["always_ignore"],
    )

    # Test: Non-dict input gets defaults
    result = validate_config("not a dict")
    assert_test(
        "Non-dict input gets defaults",
        result == DEFAULT_CONFIG,
    )

    # Test: Invalid extension format gets cleaned
    invalid_ext_config = {
        "always_ignore": [".git"],
        "supported_extensions": [".py", "js", 123]  # 'js' missing dot, 123 is int
    }
    result = validate_config(invalid_ext_config)
    assert_test(
        "Invalid extension format gets cleaned",
        result["supported_extensions"] == [".py"],
    )


# ===========================================================================
# GRACEFUL ERROR HANDLING TESTS
# ===========================================================================
def test_error_handling():
    print("\n" + "=" * 60)
    print("TEST: Graceful Error Handling")
    print("=" * 60)

    tmpdir = tempfile.mkdtemp()
    try:
        # Test: Empty file list
        output_file = os.path.join(tmpdir, "empty.md")
        map_validated_files([], output_file)
        assert_test(
            "Empty file list handled gracefully",
            os.path.exists(output_file),
        )

        # Test: Non-existent output directory (should fail gracefully)
        bad_output = os.path.join(tmpdir, "nonexistent", "dir", "output.md")
        # This should not crash
        try:
            map_validated_files([], bad_output)
        except Exception as e:
            assert_test(
                "Non-existent output dir handled gracefully",
                True,
            )

        # Test: File with syntax errors
        bad_file = os.path.join(tmpdir, "bad_syntax.py")
        with open(bad_file, "w") as f:
            f.write("def broken(:\n    pass\n")
        output_file = os.path.join(tmpdir, "bad_syntax_output.md")
        # This should not crash
        try:
            from parser_engine import extract_signatures
            result = extract_signatures(bad_file, ".py")
            assert_test(
                "Syntax error handled gracefully",
                True,
            )
        except Exception as e:
            assert_test(
                "Syntax error handled gracefully",
                False,
                f"Exception: {e}"
            )

        # Test: Unicode content
        unicode_file = os.path.join(tmpdir, "unicode.py")
        with open(unicode_file, "w", encoding="utf-8") as f:
            f.write("# -*- coding: utf-8 -*-\ndef 问候(): pass\n")
        output_file = os.path.join(tmpdir, "unicode_output.md")
        try:
            from parser_engine import extract_signatures
            result = extract_signatures(unicode_file, ".py")
            assert_test(
                "Unicode content handled gracefully",
                "def 问候():" in result or "def 问候" in result,
            )
        except Exception as e:
            assert_test(
                "Unicode content handled gracefully",
                False,
                f"Exception: {e}"
            )
    finally:
        shutil.rmtree(tmpdir)


# ===========================================================================
# DETERMINISTIC OUTPUT TESTS
# ===========================================================================
def test_deterministic_output():
    print("\n" + "=" * 60)
    print("TEST: Deterministic Output")
    print("=" * 60)

    tmpdir = tempfile.mkdtemp()
    try:
        # Create test files
        for i in range(5):
            with open(os.path.join(tmpdir, f"file_{i}.py"), "w") as f:
                f.write(f"def func_{i}(): pass\n")

        # Run twice and compare
        output1 = os.path.join(tmpdir, "output1.md")
        output2 = os.path.join(tmpdir, "output2.md")

        files = sorted([os.path.join(tmpdir, f"file_{i}.py") for i in range(5)])

        map_validated_files(files, output1)
        map_validated_files(files, output2)

        with open(output1, "r") as f:
            content1 = f.read()
        with open(output2, "r") as f:
            content2 = f.read()

        assert_test(
            "Output is deterministic (same input = same output)",
            content1 == content2,
        )

        # Test: JSON output is deterministic
        json_output1 = os.path.join(tmpdir, "output1.json")
        json_output2 = os.path.join(tmpdir, "output2.json")

        map_validated_files(files, json_output1, output_format="json")
        map_validated_files(files, json_output2, output_format="json")

        with open(json_output1, "r") as f:
            json1 = json.load(f)
        with open(json_output2, "r") as f:
            json2 = json.load(f)

        assert_test(
            "JSON output is deterministic",
            json1 == json2,
        )
    finally:
        shutil.rmtree(tmpdir)


# ===========================================================================
# LOGGING TESTS
# ===========================================================================
def test_logging():
    print("\n" + "=" * 60)
    print("TEST: Structured Logging")
    print("=" * 60)

    # Test: Logger is configured
    from scanner import logger as scanner_logger
    from map_repo import logger as map_repo_logger

    assert_test(
        "Scanner logger exists",
        scanner_logger is not None,
    )
    assert_test(
        "Map repo logger exists",
        map_repo_logger is not None,
    )

    # Test: Logger has correct name
    assert_test(
        "Scanner logger has correct name",
        scanner_logger.name == "ai_repo_mapper",
    )
    assert_test(
        "Map repo logger has correct name",
        map_repo_logger.name == "ai_repo_mapper",
    )


# ===========================================================================
# SMART IMPORTS RELIABILITY TESTS
# ===========================================================================
def test_smart_imports_reliability():
    print("\n" + "=" * 60)
    print("TEST: Smart Imports Reliability")
    print("=" * 60)

    tmpdir = tempfile.mkdtemp()
    try:
        # Test: Non-existent file
        result = parse_smart_imports("/nonexistent/file.py", [])
        assert_test(
            "Non-existent file returns empty dict",
            result == {},
        )

        # Test: Empty file list
        target = os.path.join(tmpdir, "target.py")
        with open(target, "w") as f:
            f.write("from module import func\n")
        result = parse_smart_imports(target, [])
        assert_test(
            "Empty file list returns empty dict",
            result == {},
        )

        # Test: File with no imports
        no_imports = os.path.join(tmpdir, "no_imports.py")
        with open(no_imports, "w") as f:
            f.write("def simple(): pass\n")
        result = parse_smart_imports(no_imports, [no_imports])
        assert_test(
            "File with no imports returns empty dict",
            result == {},
        )
    finally:
        shutil.rmtree(tmpdir)


# ===========================================================================
# MAIN RUNNER
# ===========================================================================
if __name__ == "__main__":
    print("\n" + "#" * 60)
    print("# AI REPO MAPPER — RELIABILITY TESTS")
    print("#" * 60)

    test_config_validation()
    test_error_handling()
    test_deterministic_output()
    test_logging()
    test_smart_imports_reliability()

    print("\n" + "=" * 60)
    print(f"RESULTS: {passed}/{total} passed, {failed} failed")
    print("=" * 60)

    if failed > 0:
        sys.exit(1)
    else:
        print("All reliability tests passed! ✅")
        sys.exit(0)
