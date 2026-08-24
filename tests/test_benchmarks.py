"""
Performance Benchmarks for AI Repo Mapper
===========================================
Measures performance of scanner, parser, and full pipeline
with varying file counts and sizes. Reports timing and throughput.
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
# BENCHMARK TRACKING
# ---------------------------------------------------------------------------
results = []


def record(name: str, duration: float, unit: str = "s", meta: str = ""):
    """Record a benchmark result."""
    results.append({"name": name, "duration": duration, "unit": unit, "meta": meta})


def format_duration(seconds: float) -> str:
    """Format duration to human-readable string."""
    if seconds < 0.001:
        return f"{seconds * 1_000_000:.0f}µs"
    elif seconds < 1:
        return f"{seconds * 1_000:.1f}ms"
    else:
        return f"{seconds:.3f}s"


def print_results():
    """Print all benchmark results in a formatted table."""
    print("\n" + "=" * 70)
    print("BENCHMARK RESULTS")
    print("=" * 70)
    print(f"{'Test':<45} {'Duration':>10} {'Meta':<15}")
    print("-" * 70)
    for r in results:
        dur = format_duration(r["duration"])
        print(f"{r['name']:<45} {dur:>10} {r['meta']:<15}")
    print("=" * 70)


# ---------------------------------------------------------------------------
# FIXTURE GENERATORS
# ---------------------------------------------------------------------------
def generate_python_file(path: str, num_functions: int = 10, num_classes: int = 3):
    """Generate a Python file with specified complexity."""
    lines = ['import os\nimport sys\nfrom typing import List, Dict, Optional\n\n']
    
    # Global constants
    for i in range(5):
        lines.append(f"CONFIG_{i} = {i * 100}\n")
    lines.append("\n")
    
    # Functions
    for i in range(num_functions):
        lines.append(f"def function_{i}(arg1: str, arg2: int = {i}) -> bool:\n")
        lines.append(f'    """Function {i} documentation."""\n')
        lines.append(f"    result = arg1 * arg2\n")
        lines.append(f"    if result > 0:\n")
        lines.append(f"        return True\n")
        lines.append(f"    return False\n\n")
    
    # Classes with methods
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
    
    # Global constants
    for i in range(5):
        lines.append(f"const CONFIG_{i} = {i * 100};\n")
    lines.append("\n")
    
    # Arrow functions
    for i in range(num_functions):
        lines.append(f"const function_{i} = (arg1, arg2 = {i}) => {{\n")
        lines.append(f"    const result = arg1 * arg2;\n")
        lines.append(f"    return result > 0;\n")
        lines.append(f"}};\n\n")
    
    # Classes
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
    
    # Global constants
    for i in range(5):
        lines.append(f"const Config{i} = {i * 100}\n")
    lines.append("\n")
    
    # Functions
    for i in range(num_functions):
        lines.append(f"func Function{i}(arg1 string, arg2 int) bool {{\n")
        lines.append(f'    result := len(arg1) * arg2\n')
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
    
    # Split files between Python, JavaScript, and Go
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
    print("\n" + "=" * 70)
    print("BENCHMARK: Scanner (File Discovery)")
    print("=" * 70)
    
    for num_files in [50, 200, 500]:
        tmpdir = tempfile.mkdtemp()
        try:
            create_benchmark_project(tmpdir, num_files, "low")
            
            start = time.perf_counter()
            files = get_valid_files(tmpdir)
            duration = time.perf_counter() - start
            
            record(
                f"Scanner: {num_files} files",
                duration,
                meta=f"Found {len(files)} files"
            )
        finally:
            shutil.rmtree(tmpdir)


def benchmark_parser():
    """Benchmark parser with varying file sizes."""
    print("\n" + "=" * 70)
    print("BENCHMARK: Parser (AST Extraction)")
    print("=" * 70)
    
    for num_functions in [10, 50, 200]:
        tmpdir = tempfile.mkdtemp()
        try:
            path = os.path.join(tmpdir, "large_file.py")
            generate_python_file(path, num_functions, num_functions // 5)
            
            start = time.perf_counter()
            result = extract_signatures(path, ".py")
            duration = time.perf_counter() - start
            
            record(
                f"Parser: {num_functions} functions",
                duration,
                meta=f"{len(result)} chars output"
            )
        finally:
            shutil.rmtree(tmpdir)


def benchmark_parser_languages():
    """Benchmark parser across different languages."""
    print("\n" + "=" * 70)
    print("BENCHMARK: Parser by Language")
    print("=" * 70)
    
    tmpdir = tempfile.mkdtemp()
    try:
        # Python
        py_path = os.path.join(tmpdir, "test.py")
        generate_python_file(py_path, 50, 10)
        start = time.perf_counter()
        extract_signatures(py_path, ".py")
        record("Parser: Python (50 funcs)", time.perf_counter() - start)
        
        # JavaScript
        js_path = os.path.join(tmpdir, "test.js")
        generate_javascript_file(js_path, 50, 10)
        start = time.perf_counter()
        extract_signatures(js_path, ".js")
        record("Parser: JavaScript (50 funcs)", time.perf_counter() - start)
        
        # Go
        go_path = os.path.join(tmpdir, "test.go")
        generate_go_file(go_path, 50)
        start = time.perf_counter()
        extract_signatures(go_path, ".go")
        record("Parser: Go (50 funcs)", time.perf_counter() - start)
    finally:
        shutil.rmtree(tmpdir)


def benchmark_smart_imports():
    """Benchmark smart import parsing."""
    print("\n" + "=" * 70)
    print("BENCHMARK: Smart Import Parsing")
    print("=" * 70)
    
    for num_imports in [10, 50, 100]:
        tmpdir = tempfile.mkdtemp()
        try:
            # Create target file with many imports
            target_path = os.path.join(tmpdir, "target.py")
            with open(target_path, "w") as f:
                f.write("import os\n")
                for i in range(num_imports):
                    f.write(f"from module_{i} import func_{i}\n")
            
            # Create referenced files
            all_files = [target_path]
            for i in range(num_imports):
                ref_path = os.path.join(tmpdir, f"module_{i}.py")
                with open(ref_path, "w") as f:
                    f.write(f"def func_{i}(): pass\n")
                all_files.append(ref_path)
            
            start = time.perf_counter()
            result = parse_smart_imports(target_path, all_files)
            duration = time.perf_counter() - start
            
            record(
                f"Smart Imports: {num_imports} imports",
                duration,
                meta=f"{len(result)} deps found"
            )
        finally:
            shutil.rmtree(tmpdir)


def benchmark_full_pipeline():
    """Benchmark full pipeline (scan + parse + output)."""
    print("\n" + "=" * 70)
    print("BENCHMARK: Full Pipeline")
    print("=" * 70)
    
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
            record(
                f"Full Pipeline: {num_files} files",
                duration,
                meta=f"{file_size / 1024:.1f}KB output"
            )
        finally:
            shutil.rmtree(tmpdir)


def benchmark_token_counter():
    """Benchmark token counter with varying text sizes."""
    print("\n" + "=" * 70)
    print("BENCHMARK: Token Counter")
    print("=" * 70)
    
    for size_kb in [10, 100, 1000]:
        text = "x " * (size_kb * 512)  # ~1KB per iteration
        
        start = time.perf_counter()
        count = estimate_tokens(text)
        duration = time.perf_counter() - start
        
        record(
            f"Token Counter: {size_kb}KB text",
            duration,
            meta=f"{count} tokens"
        )


def benchmark_throughput():
    """Calculate throughput metrics."""
    print("\n" + "=" * 70)
    print("BENCHMARK: Throughput Metrics")
    print("=" * 70)
    
    # Scanner throughput
    tmpdir = tempfile.mkdtemp()
    try:
        create_benchmark_project(tmpdir, 100, "medium")
        
        start = time.perf_counter()
        files = get_valid_files(tmpdir)
        scan_duration = time.perf_counter() - start
        
        files_per_sec = len(files) / scan_duration if scan_duration > 0 else 0
        record(
            "Scanner Throughput",
            scan_duration,
            meta=f"{files_per_sec:.0f} files/sec"
        )
        
        # Parser throughput
        start = time.perf_counter()
        for f in files:
            ext = os.path.splitext(f)[1]
            extract_signatures(f, ext)
        parse_duration = time.perf_counter() - start
        
        funcs_per_sec = len(files) / parse_duration if parse_duration > 0 else 0
        record(
            "Parser Throughput",
            parse_duration,
            meta=f"{funcs_per_sec:.0f} files/sec"
        )
    finally:
        shutil.rmtree(tmpdir)


# ===========================================================================
# MAIN RUNNER
# ===========================================================================
if __name__ == "__main__":
    print("\n" + "#" * 70)
    print("# AI REPO MAPPER — PERFORMANCE BENCHMARKS")
    print("#" * 70)
    
    benchmark_scanner()
    benchmark_parser()
    benchmark_parser_languages()
    benchmark_smart_imports()
    benchmark_full_pipeline()
    benchmark_token_counter()
    benchmark_throughput()
    
    print_results()
    
    print("\n✅ Benchmarks complete!")
