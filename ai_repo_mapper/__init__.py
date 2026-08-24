"""
AI Repo Mapper - A lightweight AST-driven repository mapping tool.

Scans codebases, parses source files, and extracts structured signatures
(classes, functions, key declarations) using Tree-sitter AST parsing.
"""

__version__ = "1.0.0"
__author__ = "AI Repo Mapper Contributors"

from .scanner import get_valid_files
from .map_repo import map_validated_files, parse_smart_imports
from .parser_engine import extract_signatures, extract_specific_symbols
from .token_counter import estimate_tokens, format_token_count
