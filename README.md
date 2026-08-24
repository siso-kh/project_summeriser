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
- **Performance Benchmarks**: Built-in benchmark suite with regression thresholds to catch slowdowns.
- **Comprehensive Testing**: 103 tests covering unit, integration, and performance scenarios.

---

## Prerequisites

- **Python**: Version 3.8 or higher.
- **C Compiler**: Required by `tree-sitter` for building/loading language grammars on some platforms.

---

## Installation & Deployment

1. **Clone the Repository**
   ```bash
   git clone https://github.com/your-username/ai-repo-mapper.git
   cd ai-repo-mapper
   ```

2. **Set Up a Virtual Environment**
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install Dependencies**
   ```bash
   pip install pathspec tree-sitter tree-sitter-python tree-sitter-javascript
   ```

---

## Usage

```bash
# Basic usage - scan current directory, output to codebase_map.md
python main.py

# Scan specific directory
python main.py /path/to/project

# Custom output file
python main.py --output my_map.md

# Export as JSON
python main.py --format json --output map.json

# Export as YAML
python main.py --format yaml --output map.yaml

# Dump all source files
python main.py --dump all

# Dump only programming files
python main.py --dump logic

# Dump specific files
python main.py --dump-files main.py scanner.py

# Smart dump - follows imports
python main.py --dump-smart main.py
```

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

### Option 1: Bash Alias (Linux/macOS)
```bash
alias repomap='python /absolute/path/to/ai-repo-mapper/main.py'
```

### Option 2: Wrapper Script (Linux/macOS)
```bash
#!/bin/bash
python /absolute/path/to/ai-repo-mapper/main.py "$@"
```

### Option 3: Windows Batch
```cmd
@echo off
python C:\absolute\path\to\ai-repo-mapper\main.py %*
```

---

## Running Tests

```bash
# Run all tests
cd tests
python run_test.py          # Original AST extraction tests
python test_fixes.py        # Unit tests for bug fixes (39 tests)
python test_integration.py  # Integration tests for CLI (39 tests)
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
