"""
Performance Benchmarks with Regression Thresholds — AI Repo Mapper
===================================================================
Measures performance of scanner, parser, and full pipeline.
Fails if any benchmark exceeds its threshold (catches regressions).
"""

import io
import os
import sys
import time
import shutil
import tempfile

# Ensure Unicode output works on Windows
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

# Ensure project root is on the path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from scanner import get_valid_files
from parser_engine import extract_signatures, extract_specific_symbols
from map_repo import map_validated_files, parse_smart_imports
from token_counter import estimate_tokens, format_token_count

# ---------------------------------------------------------------------------
# PERFORMANCE THRESHOLDS (seconds)
# Adjust these if legitimate performance changes occur
# ---------------------------------------------------------------------------
THRESHOLDS = {
    # Scanner thresholds (includes security checks: symlink, size, binary)
    "Scanner: 50 files":          1.0,     # 1s
    "Scanner: 200 files":         2.0,     # 2s
    "Scanner: 500 files":         5.0,     # 5s

    # Parser thresholds
    "Parser: 10 functions":       0.2,     # 200ms
    "Parser: 50 functions":       0.5,     # 500ms
    "Parser: 200 functions":      2.0,     # 2s

    # Parser language thresholds
    "Parser: Python (50 funcs)":  0.5,     # 500ms
    "Parser: JavaScript (50 funcs)": 1.5,  # 1.5s (JS parser is slower)
    "Parser: Go (50 funcs)":      0.5,     # 500ms

    # Smart import thresholds
    "Smart Imports: 10 imports":  0.1,     # 100ms
    "Smart Imports: 50 imports":  0.3,     # 300ms
    "Smart Imports: 100 imports": 0.5,     # 500ms

    # Full pipeline thresholds
    "Full Pipeline: 50 files":    2.0,     # 2s
    "Full Pipeline: 200 files":   5.0,     # 5s
    "Full Pipeline: 500 files":  10.0,     # 10s

    # Token counter thresholds
    "Token Counter: 10KB text":   0.05,    # 50ms
    "Token Counter: 100KB text":  0.2,     # 200ms
    "Token Counter: 1000KB text": 2.0,     # 2s

    # Throughput thresholds (inverse: max duration)
    "Scanner Throughput":         2.0,     # 2s for 100 files (security checks add overhead)
    "Parser Throughput":          5.0,     # 5s for 100 files
}

# Minimum expected throughput (files/sec)
MIN_THROUGHPUT = {
    "Scanner Throughput": 50,     # At least 50 files/sec (security overhead)
    "Parser Throughput":  10,     # At least 10 files/sec
}

# ---------------------------------------------------------------------------
# BENCHMARK TRACKING
# ---------------------------------------------------------------------------
results = []
failures = []


def record(name: str, duration: float, unit: str = "s", meta: str = ""):
    """Record a benchmark result."""
    results.append({"name": name, "duration": duration, "unit": unit, "meta": meta})


def check_threshold(name: str, duration: float, threshold: float):
    """Check if duration exceeds threshold."""
    if duration > threshold:
        failures.append({
            "name": name,
            "duration": duration,
            "threshold": threshold,
            "ratio": duration / threshold,
        })


def format_duration(seconds: float) -> str:
    """Format duration to human-readable string."""
    if seconds < 0.001:
        return f"{seconds * 1_000_000:.0f}us"
    elif seconds < 1:
        return f"{seconds * 1_000:.1f}ms"
    else:
        return f"{seconds:.3f}s"


def print_results():
    """Print all benchmark results in a formatted table."""
    print("\n" + "=" * 75)
    print("BENCHMARK RESULTS")
    print("=" * 75)
    print(f"{'Test':<40} {'Duration':>10} {'Threshold':>10} {'Status':>8} {'Meta':<12}")
    print("-" * 75)
    for r in results:
        dur = format_duration(r["duration"])
        thresh = THRESHOLDS.get(r["name"])
        if thresh:
            status = "PASS" if r["duration"] <= thresh else "FAIL"
            thresh_str = format_duration(thresh)
        else:
            status = "—"
            thresh_str = "—"
        print(f"{r['name']:<40} {dur:>10} {thresh_str:>10} {status:>8} {r['meta']:<12}")
    print("=" * 75)


def print_failures():
    """Print threshold failures."""
    if not failures:
        return
    print("\n" + "!" * 75)
    print("REGRESSION DETECTED — THRESHOLD EXCEEDED")
    print("!" * 75)
    for f in failures:
        print(f"  {f['name']}")
        print(f"    Duration:   {format_duration(f['duration'])}")
        print(f"    Threshold:  {format_duration(f['threshold'])}")
        print(f"    Over by:    {f['ratio']:.1f}x")
    print("!" * 75)


# ---------------------------------------------------------------------------
# FIXTURE GENERATORS
# ---------------------------------------------------------------------------
def generate_python_file(path: str, num_functions: int = 10, num_classes: int = 3):
    """Generate a Python file with specified complexity."""
    lines = ['import os\nimport sys\nfrom typing import List, Dict, Optional\n\n']

    for i in range(5):
        lines.append(f"CONFIG_{i} = {i * 100}\n")
    lines.append("\n")

    for i in range(num_functions):
        lines.append(f"def function_{i}(arg1: str, arg2: int = {i}) -> bool:\n")
        lines.append(f'    """Function {i} documentation."""\n')
        lines.append(f"    result = arg1 * arg2\n")
        lines.append(f"    if result > 0:\n")
        lines.append(f"        return True\n")
        lines.append(f"    return False\n\n")

    for i in range(num_classes):
        lines.append(f"class Class_{i}:\n")
        lines.append(f'    """Class {i} documentation."""\n\n')
        lines.append(f"    def __init__(self, name: str):\n")
        lines.append(f"        self.name = name\n")
        lines.append(f"        self.value = 0\n\n")
        for j in range(5):
            lines.append(f"    def method_{j}(self, x: int) -> int:\n")
            lines.append(f"        return self.value + x + {j}\n\n")

    with open(path, "w", encoding="utf-8") as f:
        f.writelines(lines)


def generate_javascript_file(path: str, num_functions: int = 10, num_classes: int = 3):
    """Generate a JavaScript file with specified complexity."""
    lines = ["const express = require('express');\n", "const path = require('path');\n\n"]

    for i in range(5):
        lines.append(f"const CONFIG_{i} = {i * 100};\n")
    lines.append("\n")

    for i in range(num_functions):
        lines.append(f"const function_{i} = (arg1, arg2 = {i}) => {{\n")
        lines.append(f"    const result = arg1 * arg2;\n")
        lines.append(f"    return result > 0;\n")
        lines.append(f"}};\n\n")

    for i in range(num_classes):
        lines.append(f"class Class_{i} {{\n")
        lines.append(f"    constructor(name) {{\n")
        lines.append(f"        this.name = name;\n")
        lines.append(f"        this.value = 0;\n")
        lines.append(f"    }}\n\n")
        for j in range(5):
            lines.append(f"    method_{j}(x) {{\n")
            lines.append(f"        return this.value + x + {j};\n")
            lines.append(f"    }}\n\n")
        lines.append(f"}}\n\n")

    with open(path, "w", encoding="utf-8") as f:
        f.writelines(lines)


def generate_go_file(path: str, num_functions: int = 10):
    """Generate a Go file with specified complexity."""
    lines = ['package main\n\nimport "fmt"\n\n']

    for i in range(5):
        lines.append(f"const Config{i} = {i * 100}\n")
    lines.append("\n")

    for i in range(num_functions):
        lines.append(f"func Function{i}(arg1 string, arg2 int) bool {{\n")
        lines.append(f"    result := len(arg1) * arg2\n")
        lines.append(f"    return result > 0\n")
        lines.append(f"}}\n\n")

    with open(path, "w", encoding="utf-8") as f:
        f.writelines(lines)


def create_benchmark_project(tmpdir: str, num_files: int, complexity: str = "medium"):
    """Create a benchmark project with specified number of files."""
    configs = {
        "low": {"functions": 5, "classes": 1},
        "medium": {"functions": 15, "classes": 3},
        "high": {"functions": 50, "classes": 10},
    }
    cfg = configs.get(complexity, configs["medium"])

    files = []
    py_count = num_files // 3
    js_count = num_files // 3
    go_count = num_files - py_count - js_count

    for i in range(py_count):
        path = os.path.join(tmpdir, f"module_{i}.py")
        generate_python_file(path, cfg["functions"], cfg["classes"])
        files.append(path)

    for i in range(js_count):
        path = os.path.join(tmpdir, f"module_{i}.js")
        generate_javascript_file(path, cfg["functions"], cfg["classes"])
        files.append(path)

    for i in range(go_count):
        path = os.path.join(tmpdir, f"module_{i}.go")
        generate_go_file(path, cfg["functions"])
        files.append(path)

    return files


# ===========================================================================
# BENCHMARK TESTS
# ===========================================================================

def benchmark_scanner():
    """Benchmark scanner with varying file counts."""
    print("\n" + "=" * 75)
    print("BENCHMARK: Scanner (File Discovery)")
    print("=" * 75)

    for num_files in [50, 200, 500]:
        tmpdir = tempfile.mkdtemp()
        try:
            create_benchmark_project(tmpdir, num_files, "low")

            start = time.perf_counter()
            files = get_valid_files(tmpdir)
            duration = time.perf_counter() - start

            name = f"Scanner: {num_files} files"
            record(name, duration, meta=f"Found {len(files)} files")
            if name in THRESHOLDS:
                check_threshold(name, duration, THRESHOLDS[name])
        finally:
            shutil.rmtree(tmpdir)


def benchmark_parser():
    """Benchmark parser with varying file sizes."""
    print("\n" + "=" * 75)
    print("BENCHMARK: Parser (AST Extraction)")
    print("=" * 75)

    for num_functions in [10, 50, 200]:
        tmpdir = tempfile.mkdtemp()
        try:
            path = os.path.join(tmpdir, "large_file.py")
            generate_python_file(path, num_functions, num_functions // 5)

            start = time.perf_counter()
            result = extract_signatures(path, ".py")
            duration = time.perf_counter() - start

            name = f"Parser: {num_functions} functions"
            record(name, duration, meta=f"{len(result)} chars output")
            if name in THRESHOLDS:
                check_threshold(name, duration, THRESHOLDS[name])
        finally:
            shutil.rmtree(tmpdir)


def benchmark_parser_languages():
    """Benchmark parser across different languages."""
    print("\n" + "=" * 75)
    print("BENCHMARK: Parser by Language")
    print("=" * 75)

    tmpdir = tempfile.mkdtemp()
    try:
        py_path = os.path.join(tmpdir, "test.py")
        generate_python_file(py_path, 50, 10)
        start = time.perf_counter()
        extract_signatures(py_path, ".py")
        name = "Parser: Python (50 funcs)"
        dur = time.perf_counter() - start
        record(name, dur)
        if name in THRESHOLDS:
            check_threshold(name, dur, THRESHOLDS[name])

        js_path = os.path.join(tmpdir, "test.js")
        generate_javascript_file(js_path, 50, 10)
        start = time.perf_counter()
        extract_signatures(js_path, ".js")
        name = "Parser: JavaScript (50 funcs)"
        dur = time.perf_counter() - start
        record(name, dur)
        if name in THRESHOLDS:
            check_threshold(name, dur, THRESHOLDS[name])

        go_path = os.path.join(tmpdir, "test.go")
        generate_go_file(go_path, 50)
        start = time.perf_counter()
        extract_signatures(go_path, ".go")
        name = "Parser: Go (50 funcs)"
        dur = time.perf_counter() - start
        record(name, dur)
        if name in THRESHOLDS:
            check_threshold(name, dur, THRESHOLDS[name])
    finally:
        shutil.rmtree(tmpdir)


def benchmark_smart_imports():
    """Benchmark smart import parsing."""
    print("\n" + "=" * 75)
    print("BENCHMARK: Smart Import Parsing")
    print("=" * 75)

    for num_imports in [10, 50, 100]:
        tmpdir = tempfile.mkdtemp()
        try:
            target_path = os.path.join(tmpdir, "target.py")
            with open(target_path, "w") as f:
                f.write("import os\n")
                for i in range(num_imports):
                    f.write(f"from module_{i} import func_{i}\n")

            all_files = [target_path]
            for i in range(num_imports):
                ref_path = os.path.join(tmpdir, f"module_{i}.py")
                with open(ref_path, "w") as f:
                    f.write(f"def func_{i}(): pass\n")
                all_files.append(ref_path)

            start = time.perf_counter()
            result = parse_smart_imports(target_path, all_files)
            duration = time.perf_counter() - start

            name = f"Smart Imports: {num_imports} imports"
            record(name, duration, meta=f"{len(result)} deps found")
            if name in THRESHOLDS:
                check_threshold(name, duration, THRESHOLDS[name])
        finally:
            shutil.rmtree(tmpdir)


def benchmark_full_pipeline():
    """Benchmark full pipeline (scan + parse + output)."""
    print("\n" + "=" * 75)
    print("BENCHMARK: Full Pipeline")
    print("=" * 75)

    for num_files in [50, 200, 500]:
        tmpdir = tempfile.mkdtemp()
        try:
            create_benchmark_project(tmpdir, num_files, "medium")
            output_file = os.path.join(tmpdir, "output.md")

            start = time.perf_counter()
            files = get_valid_files(tmpdir)
            map_validated_files(files, output_file)
            duration = time.perf_counter() - start

            file_size = os.path.getsize(output_file) if os.path.exists(output_file) else 0
            name = f"Full Pipeline: {num_files} files"
            record(name, duration, meta=f"{file_size / 1024:.1f}KB output")
            if name in THRESHOLDS:
                check_threshold(name, duration, THRESHOLDS[name])
        finally:
            shutil.rmtree(tmpdir)


def benchmark_token_counter():
    """Benchmark token counter with varying text sizes."""
    print("\n" + "=" * 75)
    print("BENCHMARK: Token Counter")
    print("=" * 75)

    for size_kb in [10, 100, 1000]:
        text = "x " * (size_kb * 512)

        start = time.perf_counter()
        count = estimate_tokens(text)
        duration = time.perf_counter() - start

        name = f"Token Counter: {size_kb}KB text"
        record(name, duration, meta=f"{count} tokens")
        if name in THRESHOLDS:
            check_threshold(name, duration, THRESHOLDS[name])


def benchmark_throughput():
    """Calculate throughput metrics."""
    print("\n" + "=" * 75)
    print("BENCHMARK: Throughput Metrics")
    print("=" * 75)

    tmpdir = tempfile.mkdtemp()
    try:
        create_benchmark_project(tmpdir, 100, "medium")

        start = time.perf_counter()
        files = get_valid_files(tmpdir)
        scan_duration = time.perf_counter() - start

        files_per_sec = len(files) / scan_duration if scan_duration > 0 else 0
        name = "Scanner Throughput"
        record(name, scan_duration, meta=f"{files_per_sec:.0f} files/sec")
        if name in THRESHOLDS:
            check_threshold(name, scan_duration, THRESHOLDS[name])

        start = time.perf_counter()
        for f in files:
            ext = os.path.splitext(f)[1]
            extract_signatures(f, ext)
        parse_duration = time.perf_counter() - start

        funcs_per_sec = len(files) / parse_duration if parse_duration > 0 else 0
        name = "Parser Throughput"
        record(name, parse_duration, meta=f"{funcs_per_sec:.0f} files/sec")
        if name in THRESHOLDS:
            check_threshold(name, parse_duration, THRESHOLDS[name])
    finally:
        shutil.rmtree(tmpdir)


# ===========================================================================
# REAL-WORLD BENCHMARK
# ===========================================================================
def benchmark_real_world():
    """Benchmark on the actual ai-repo-mapper project."""
    print("\n" + "=" * 75)
    print("BENCHMARK: Real-World (ai-repo-mapper project)")
    print("=" * 75)

    project_root = os.path.join(os.path.dirname(__file__), "..")

    # Scanner
    start = time.perf_counter()
    files = get_valid_files(project_root)
    scan_time = time.perf_counter() - start
    record("Real-World: Scan", scan_time, meta=f"{len(files)} files")

    # Parser (all files)
    total_parse = 0
    for f in files:
        ext = os.path.splitext(f)[1]
        start = time.perf_counter()
        extract_signatures(f, ext)
        total_parse += time.perf_counter() - start
    record("Real-World: Parse All", total_parse, meta=f"{len(files)} files")

    # Full pipeline
    output_file = os.path.join(tempfile.mkdtemp(), "output.md")
    start = time.perf_counter()
    map_validated_files(files, output_file)
    pipeline_time = time.perf_counter() - start
    file_size = os.path.getsize(output_file) if os.path.exists(output_file) else 0
    record("Real-World: Pipeline", pipeline_time, meta=f"{file_size / 1024:.1f}KB")
    os.remove(output_file)

    # Smart imports
    for f in files:
        if "map_repo" in f:
            start = time.perf_counter()
            deps = parse_smart_imports(f, files)
            smart_time = time.perf_counter() - start
            record("Real-World: Smart Imports", smart_time, meta=f"{len(deps)} deps")
            break

    # Summary
    print(f"  Files: {len(files)}")
    print(f"  Scan: {scan_time * 1000:.1f}ms")
    print(f"  Parse: {total_parse * 1000:.1f}ms")
    print(f"  Pipeline: {pipeline_time:.3f}s")
    print(f"  Output: {file_size / 1024:.1f}KB")


# ===========================================================================
# MAIN RUNNER
# ===========================================================================
if __name__ == "__main__":
    print("\n" + "#" * 75)
    print("# AI REPO MAPPER — PERFORMANCE BENCHMARKS WITH REGRESSION THRESHOLDS")
    print("#" * 75)

    benchmark_scanner()
    benchmark_parser()
    benchmark_parser_languages()
    benchmark_smart_imports()
    benchmark_full_pipeline()
    benchmark_token_counter()
    benchmark_throughput()
    benchmark_real_world()

    print_results()
    print_failures()

    if failures:
        print(f"\n❌ REGRESSION DETECTED: {len(failures)} benchmark(s) exceeded threshold")
        sys.exit(1)
    else:
        print(f"\n✅ All {len(results)} benchmarks passed within thresholds!")
        sys.exit(0)
