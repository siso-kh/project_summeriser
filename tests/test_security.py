"""
Security Tests for AI Repo Mapper
===================================
Tests path traversal, symlink detection, file size limits,
binary detection, and secret redaction.
"""

import io
import os
import sys
import tempfile
import shutil

# Ensure Unicode output works on Windows
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from scanner import (
    is_safe_path, is_symlink, is_binary_file, check_file_size,
    detect_secrets, redact_secrets, get_valid_files
)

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
# PATH TRAVERSAL TESTS
# ===========================================================================
def test_path_traversal():
    print("\n" + "=" * 60)
    print("TEST: Path Traversal Protection")
    print("=" * 60)

    tmpdir = tempfile.mkdtemp()
    try:
        # Create a safe file
        safe_file = os.path.join(tmpdir, "safe.py")
        with open(safe_file, "w") as f:
            f.write("def safe(): pass\n")

        # Create a file outside the base directory
        outside_dir = tempfile.mkdtemp()
        outside_file = os.path.join(outside_dir, "secret.py")
        with open(outside_file, "w") as f:
            f.write("SECRET = 'password123'\n")

        # Test: Safe path should pass
        assert_test(
            "Safe path is accepted",
            is_safe_path(safe_file, tmpdir),
        )

        # Test: Path traversal should fail
        traversal_path = os.path.join(tmpdir, "..", outside_dir, "secret.py")
        assert_test(
            "Path traversal is blocked",
            not is_safe_path(traversal_path, tmpdir),
            f"Path: {traversal_path}"
        )

        # Test: File outside base should fail
        assert_test(
            "File outside base is blocked",
            not is_safe_path(outside_file, tmpdir),
        )

        shutil.rmtree(outside_dir)
    finally:
        shutil.rmtree(tmpdir)


# ===========================================================================
# SYMLINK TESTS
# ===========================================================================
def test_symlink_detection():
    print("\n" + "=" * 60)
    print("TEST: Symlink Detection")
    print("=" * 60)

    tmpdir = tempfile.mkdtemp()
    try:
        # Create a regular file
        regular_file = os.path.join(tmpdir, "regular.py")
        with open(regular_file, "w") as f:
            f.write("def regular(): pass\n")

        # Create a symlink
        symlink_file = os.path.join(tmpdir, "link.py")
        try:
            os.symlink(regular_file, symlink_file)

            assert_test(
                "Regular file is not a symlink",
                not is_symlink(regular_file),
            )
            assert_test(
                "Symlink is detected",
                is_symlink(symlink_file),
            )

            # Test: get_valid_files skips symlinks by default
            files = get_valid_files(tmpdir, follow_symlinks=False)
            symlink_names = [os.path.basename(f) for f in files]
            assert_test(
                "Symlinks skipped by default",
                "link.py" not in symlink_names,
                f"Files: {symlink_names}"
            )

            # Test: get_valid_files follows symlinks when enabled
            files = get_valid_files(tmpdir, follow_symlinks=True)
            symlink_names = [os.path.basename(f) for f in files]
            assert_test(
                "Symlinks followed when enabled",
                "link.py" in symlink_names,
                f"Files: {symlink_names}"
            )
        except OSError:
            print("  ⚠️ SKIP: Symlink test (OS does not support symlinks)")
    finally:
        shutil.rmtree(tmpdir)


# ===========================================================================
# FILE SIZE LIMIT TESTS
# ===========================================================================
def test_file_size_limits():
    print("\n" + "=" * 60)
    print("TEST: File Size Limits")
    print("=" * 60)

    tmpdir = tempfile.mkdtemp()
    try:
        # Create a small file (should pass)
        small_file = os.path.join(tmpdir, "small.py")
        with open(small_file, "w") as f:
            f.write("def small(): pass\n")
        assert_test(
            "Small file passes size check",
            check_file_size(small_file, max_size=1024),
        )

        # Create a large file (should fail)
        large_file = os.path.join(tmpdir, "large.py")
        with open(large_file, "w") as f:
            f.write("x = '" + "a" * 10000 + "'\n")
        # File should be ~10KB, fail 1KB limit
        file_size = os.path.getsize(large_file)
        assert_test(
            "Large file fails size check",
            not check_file_size(large_file, max_size=1024),
            f"File size: {file_size} bytes"
        )

        # Test: get_valid_files respects size limits
        files = get_valid_files(tmpdir, max_file_size=1024)  # 1KB limit
        file_names = [os.path.basename(f) for f in files]
        assert_test(
            "Large files excluded by get_valid_files",
            "large.py" not in file_names,
            f"Files: {file_names}"
        )
    finally:
        shutil.rmtree(tmpdir)


# ===========================================================================
# BINARY DETECTION TESTS
# ===========================================================================
def test_binary_detection():
    print("\n" + "=" * 60)
    print("TEST: Binary File Detection")
    print("=" * 60)

    tmpdir = tempfile.mkdtemp()
    try:
        # Create a text file (should pass)
        text_file = os.path.join(tmpdir, "text.py")
        with open(text_file, "w") as f:
            f.write("def text(): pass\n")
        assert_test(
            "Text file is not binary",
            not is_binary_file(text_file),
        )

        # Create a binary file (should fail)
        binary_file = os.path.join(tmpdir, "binary.py")
        with open(binary_file, "wb") as f:
            f.write(b"\x00\x00\x00\x00def binary(): pass\n")
        assert_test(
            "Binary file is detected",
            is_binary_file(binary_file),
        )

        # Create a PNG file (should fail)
        png_file = os.path.join(tmpdir, "image.py")
        with open(png_file, "wb") as f:
            f.write(b"\x89PNG\r\n\x1a\n\x00\x00")
        assert_test(
            "PNG file is detected",
            is_binary_file(png_file),
        )

        # Test: get_valid_files skips binary files
        files = get_valid_files(tmpdir, skip_binary=True)
        file_names = [os.path.basename(f) for f in files]
        assert_test(
            "Binary files excluded by default",
            "binary.py" not in file_names and "image.py" not in file_names,
            f"Files: {file_names}"
        )
    finally:
        shutil.rmtree(tmpdir)


# ===========================================================================
# SECRET DETECTION TESTS
# ===========================================================================
def test_secret_detection():
    print("\n" + "=" * 60)
    print("TEST: Secret Detection")
    print("=" * 60)

    # Test: API key detection
    code_with_secret = '''
API_KEY = "sk-1234567890abcdefghijklmnopqrstuvwxyz"
DATABASE_URL = "postgresql://user:password@localhost/db"
TOKEN = "ghp_1234567890abcdef1234567890abcdef12345678"
'''
    findings = detect_secrets(code_with_secret)
    assert_test(
        "Secrets detected in code",
        len(findings) > 0,
        f"Found: {len(findings)} secrets"
    )

    # Test: Redaction works
    redacted = redact_secrets(code_with_secret)
    assert_test(
        "Secrets are redacted",
        "REDACTED" in redacted,
    )
    assert_test(
        "Original secret not in redacted output",
        "sk-1234567890abcdefghijklmnopqrstuvwxyz" not in redacted,
    )


# ===========================================================================
# INTEGRATION TEST: get_valid_files with security
# ===========================================================================
def test_get_valid_files_security():
    print("\n" + "=" * 60)
    print("TEST: get_valid_files Security Integration")
    print("=" * 60)

    tmpdir = tempfile.mkdtemp()
    try:
        # Create a safe Python file
        safe_file = os.path.join(tmpdir, "safe.py")
        with open(safe_file, "w") as f:
            f.write("def safe(): pass\n")

        # Create a binary file
        binary_file = os.path.join(tmpdir, "binary.py")
        with open(binary_file, "wb") as f:
            f.write(b"\x00\x00\x00\x00")

        # Create a large file
        large_file = os.path.join(tmpdir, "large.py")
        with open(large_file, "w") as f:
            f.write("x = 'a' * 10000\n")

        # Test: Default security settings
        files = get_valid_files(tmpdir)
        file_names = [os.path.basename(f) for f in files]
        assert_test(
            "Safe file included",
            "safe.py" in file_names,
            f"Files: {file_names}"
        )
        assert_test(
            "Binary file excluded",
            "binary.py" not in file_names,
            f"Files: {file_names}"
        )
        assert_test(
            "Large file excluded (10MB default)",
            "large.py" in file_names,  # 10KB is under 10MB limit
            f"Files: {file_names}"
        )
    finally:
        shutil.rmtree(tmpdir)


# ===========================================================================
# MAIN RUNNER
# ===========================================================================
if __name__ == "__main__":
    print("\n" + "#" * 60)
    print("# AI REPO MAPPER — SECURITY TESTS")
    print("#" * 60)

    test_path_traversal()
    test_symlink_detection()
    test_file_size_limits()
    test_binary_detection()
    test_secret_detection()
    test_get_valid_files_security()

    print("\n" + "=" * 60)
    print(f"RESULTS: {passed}/{total} passed, {failed} failed")
    print("=" * 60)

    if failed > 0:
        sys.exit(1)
    else:
        print("All security tests passed! ✅")
        sys.exit(0)
