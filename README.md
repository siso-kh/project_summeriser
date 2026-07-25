# AI Repo Mapper

A lightweight, AST-driven repository mapping tool designed to scan codebases, parse source code files, and extract structured signatures (classes, functions, and key declarations) without relying on fragile regular expressions.

## Table of Contents
- [Overview](#overview)
- [Architecture & Project Structure](#architecture--project-structure)
- [Features](#features)
- [Prerequisites](#prerequisites)
- [Installation & Deployment](#installation--deployment)
- [Usage](#usage)
- [Running Tests](#running-tests)
- [Future Improvements](#future-improvements)

---

## Overview

**AI Repo Mapper** addresses the challenge of understanding large or unfamiliar codebases by extracting a high-level representation of code structure. Utilizing [Tree-sitter](https://tree-sitter.github.io/tree-sitter/) for robust Abstract Syntax Tree (AST) parsing, it generates accurate function and class signature maps while strictly respecting `.gitignore` rules and path exclusion configurations.

---

## Architecture & Project Structure

The project is structured into clear modular components:

```
ai-repo-mapper/
├── main.py            # CLI entry point parsing user arguments
├── man_repo.py        # Repository scanner and mapper orchestrator
├── scanner.py         # Gitignore loader and path matching logic via pathspec
├── parser_engine.py   # Tree-sitter AST extraction engine for Python and JavaScript
└── run_test.py        # Test runner using embedded mock snippets
```

---

## Features

- **AST-Based Parsing**: Precise extraction of code signatures using Tree-sitter parsers for Python and JavaScript.
- **Smart Filtering**: Automatically respects `.gitignore` rules and custom exclusion directives using `pathspec`.
- **Extensible Design**: Clean separation between file scanning (`scanner.py`), file orchestration (`man_repo.py`), and syntax parsing (`parser_engine.py`).
- **Zero-Dependency Testing**: Includes an isolated test harness (`run_test.py`) with mock Python and JavaScript samples.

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
   source venv/bin/activate  # On Windows: venv\\Scripts\\activate
   ```

3. **Install Dependencies**
   ```bash
   pip install pathspec tree-sitter tree-sitter-python tree-sitter-javascript
   ```

---

## Usage

Run the tool from the command line by passing the target repository path:

```bash
# Basic usage
python main.py --path /path/to/your/project

# Example mapping current directory
python main.py --path .
```

---

## Running Tests

To verify that the Tree-sitter extraction engine is functioning correctly on your environment, run the included test suite:

```bash
python run_test.py
```

This will execute AST signature extraction against mock Python (`PYTHON_TEST_CODE`) and JavaScript (`JAVASCRIPT_TEST_CODE`) snippets.

---

## Future Improvements

- **Additional Language Support**: Expand Tree-sitter integrations to support TypeScript, Go, Rust, C++, and Java.
- **Output Formats**: Add support for exporting repository maps to Markdown, JSON, YAML, or interactive HTML files.
- **Performance**: Implement parallel multi-process scanning for large monorepos.
- **AI Integration**: Support feeding extracted repository maps into LLM context windows for code analysis and architecture Q&A.

---

*Note: This project was implemented with the help of AI (Gemini).*
