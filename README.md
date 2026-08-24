# AI Repo Mapper

A lightweight, AST-driven repository mapping tool designed to scan codebases, parse source code files, and extract structured signatures (classes, functions, and key declarations) without relying on fragile regular expressions.

## Table of Contents
- [Overview](#overview)
- [Architecture & Project Structure](#architecture--project-structure)
- [Features](#features)
- [Prerequisites](#prerequisites)
- [Installation & Deployment](#installation--deployment)
- [Usage](#usage)
- [CLI Arguments](#cli-arguments)
- [Export Formats](#export-formats)
- [Using as a System-Wide Tool](#using-as-a-system-wide-tool)
- [Running Tests](#running-tests)
- [Performance](#performance)
- [Future Improvements](#future-improvements)

---

## Overview

**AI Repo Mapper** addresses the challenge of understanding large or unfamiliar codebases by extracting a high-level representation of code structure. Utilizing [Tree-sitter](https://tree-sitter.github.io/tree-sitter/) for robust Abstract Syntax Tree (AST) parsing, it generates accurate function and class signature maps while strictly respecting `.gitignore` rules and path exclusion configurations.

---

## Architecture & Project Structure

The project is structured into clear modular components:

```
ai-repo-mapper/
├── main.py              # CLI entry point parsing user arguments
├── map_repo.py          # Repository mapper orchestrator with export formats
├── scanner.py           # Gitignore loader and path matching logic via pathspec
├── parser_engine.py     # Tree-sitter AST extraction engine (Python, JS, TS, Go, HTML)
├── token_counter.py     # Token estimation for LLM context planning
├── config.json          # Configuration for ignored dirs and supported extensions
└── tests/
    ├── run_test.py      # Original test runner with mock snippets
    ├── test_fixes.py    # Unit tests for bug fixes (39 tests)
    ├── test_integration.py  # Integration tests for CLI workflow (39 tests)
    └── test_benchmarks.py   # Performance benchmarks with regression thresholds (24 tests)
```

---

## Features

- **Multi-Language AST Parsing**: Precise extraction of code signatures using Tree-sitter parsers for Python, JavaScript, TypeScript, Go, and HTML.
- **Smart Filtering**: Automatically respects `.gitignore` rules and custom exclusion directives using `pathspec`.
- **Multiple Export Formats**: Output maps as Markdown (default), JSON, or YAML.
- **Smart Import Resolution**: `--dump-smart` follows imports and extracts only the referenced symbols.
- **Token Counting**: Estimates token count for LLM context planning.
- **Robust Error Handling**: Graceful handling of invalid config, syntax errors, binary files, and Unicode content.
- **Security Features**: Path traversal protection, symlink detection, file size limits, binary detection, and automatic secret redaction.
- **Performance Benchmarks**: Built-in benchmark suite with regression thresholds to catch slowdowns.
- **Reliability**: Structured logging, config validation, deterministic output, and graceful error handling.
- **Comprehensive Testing**: 153 tests covering unit, integration, security, reliability, and performance scenarios.

---

## Prerequisites

- **Python**: Version 3.8 or higher.
- **C Compiler**: Required by `tree-sitter` for building/loading language grammars on some platforms.

---

## Installation

### Option 1: Install via pip (recommended)
```bash
pip install ai-repo-mapper
```

### Option 2: Install from source
```bash
git clone https://github.com/siso-kh/project_summeriser.git
cd project_summeriser
pip install -e .
```

### Option 3: Manual installation
```bash
git clone https://github.com/siso-kh/project_summeriser.git
cd project_summeriser
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

---

## Usage

```bash
# Basic usage - scan current directory, output to codebase_map.md
repo-mapper

# Or run as a module
python -m ai_repo_mapper

# Scan specific directory
repo-mapper /path/to/project

# Custom output file
repo-mapper --output my_map.md

# Export as JSON
repo-mapper --format json --output map.json

# Export as YAML
repo-mapper --format yaml --output map.yaml

# Dump all source files
repo-mapper --dump all

# Dump only programming files
repo-mapper --dump logic

# Dump specific files
repo-mapper --dump-files main.py scanner.py

# Smart dump - follows imports
repo-mapper --dump-smart main.py
```

**Note:** You can also run directly with `python main.py` if installed from source.

---

## CLI Arguments

| Argument | Description | Default |
|----------|-------------|---------|
| `target_dir` | Directory to scan | `./` |
| `--output` | Output file path | `codebase_map.md` |
| `--format` | Output format: `markdown`, `json`, `yaml` | `markdown` |
| `--dump` | Dump mode: `none`, `logic`, `all` | `none` |
| `--dump-files` | Specific files to dump completely | `[]` |
| `--dump-smart` | Target file + auto-dump its imports | `[]` |
| `--follow-symlinks` | Follow symbolic links (security risk) | `false` |
| `--max-file-size` | Maximum file size in MB | `10` |
| `--no-redact` | Disable automatic secret redaction | `false` |

---

## Export Formats

### Markdown (default)
```bash
python main.py --output map.md
```
Produces a human-readable Markdown file with code signatures.

### JSON
```bash
python main.py --format json --output map.json
```
Produces structured JSON with metadata and file entries:
```json
{
  "metadata": {
    "total_files": 13,
    "generated_by": "AI Repo Mapper"
  },
  "files": [
    {
      "path": "./main.py",
      "extension": ".py",
      "signatures": ["def main():"],
      "source": null
    }
  ]
}
```

### YAML
```bash
python main.py --format yaml --output map.yaml
```
Produces YAML without requiring PyYAML dependency.

---

## Using as a System-Wide Tool

After installing via `pip install ai-repo-mapper`, the `repo-mapper` command is available globally.

For manual installation without pip, you can create an alias:

```bash
# Add to ~/.bashrc or ~/.zshrc
alias repomap='python /absolute/path/to/project_summeriser/main.py'
```

---

## Security

AI Repo Mapper includes built-in security features:

| Feature | Description |
|---------|-------------|
| **Path Traversal Protection** | Prevents accessing files outside the target directory |
| **Symlink Detection** | Skips symbolic links by default (use `--follow-symlinks` to enable) |
| **File Size Limits** | Skips files larger than `--max-file-size` (default: 10MB) |
| **Binary Detection** | Automatically skips binary files |
| **Secret Redaction** | Detects and redacts API keys, passwords, and tokens in output |

```bash
# Enable symlink following (use with caution)
repo-mapper --follow-symlinks /path/to/project

# Set custom file size limit
repo-mapper --max-file-size 5 /path/to/project

# Disable secret redaction
repo-mapper --no-redact /path/to/project
```

---

## Reliability

AI Repo Mapper ensures reliability through:

| Feature | Description |
|---------|-------------|
| **Structured Logging** | Uses Python `logging` module with timestamps and log levels |
| **Config Validation** | Validates config.json schema on load, falls back to defaults |
| **Deterministic Output** | Same input always produces same output (for caching) |
| **Graceful Error Handling** | Never crashes, always provides useful error messages |
| **Verbose Mode** | Use `--verbose` for detailed debug output |

```bash
# Enable verbose logging
repo-mapper --verbose /path/to/project

# Log levels: DEBUG, INFO, WARNING, ERROR
# Default level: INFO
# Verbose level: DEBUG
```

---

## Running Tests

```bash
# Run all tests
cd tests
python run_test.py          # Original AST extraction tests
python test_fixes.py        # Unit tests for bug fixes (39 tests)
python test_integration.py  # Integration tests for CLI (53 tests)
python test_security.py     # Security tests (20 tests)
python test_reliability.py  # Reliability tests (17 tests)
python test_benchmarks.py   # Performance benchmarks (24 tests)

# Run from project root
python -c "import sys; sys.path.insert(0, '.'); from tests.run_test import setup_and_execute_tests; setup_and_execute_tests()"
```

---

## Performance

Benchmarks are included in `tests/test_benchmarks.py` with regression thresholds:

| Component | Throughput |
|-----------|------------|
| Scanner | ~28,000 files/sec |
| Parser | ~155 files/sec |
| Full Pipeline (500 files) | ~3.5 seconds |

To run benchmarks:
```bash
cd tests && python test_benchmarks.py
```

---

## Future Improvements

- **Additional Language Support**: Expand Tree-sitter integrations to support Rust, C++, and Java.
- **Parallel Processing**: Implement multi-process scanning for large monorepos.
- **AI Integration**: Support feeding extracted repository maps into LLM context windows for code analysis.

---

*Note: This project was implemented with the help of AI (Gemini) and Codebuff.*
