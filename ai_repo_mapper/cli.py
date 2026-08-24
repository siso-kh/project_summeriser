"""Command-line interface for AI Repo Mapper."""

import argparse
import io
import os
import sys

from .scanner import get_valid_files
from .map_repo import map_validated_files


def main():
    """Main entry point for the CLI."""
    # Ensure Unicode output works on Windows (cp1252)
    if sys.stdout.encoding and sys.stdout.encoding != "utf-8":
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

    parser = argparse.ArgumentParser(
        prog="repo-mapper",
        description="AI Repository Mapper - Extract code signatures using AST parsing"
    )

    parser.add_argument("target_dir", type=str, nargs="?", default="./",
                        help="Target directory to scan")
    parser.add_argument("--output", type=str, default="codebase_map.md",
                        help="Output file path (default: codebase_map.md)")
    parser.add_argument("--format", choices=["markdown", "json", "yaml"], default="markdown",
                        help="Output format: markdown (default), json, or yaml")

    # Code Dumping Flags
    parser.add_argument("--dump", choices=["none", "logic", "all"], default="none",
                        help="Dump full source code. 'logic' for programming files, 'all' for all files.")
    parser.add_argument("--dump-files", nargs="+", default=[],
                        help="Specific files to dump completely (e.g., --dump-files main.py utils.js)")
    parser.add_argument("--dump-smart", nargs="+", default=[],
                        help="Target file to dump, plus automatically dump its local imports.")
    
    # Security Flags
    parser.add_argument("--follow-symlinks", action="store_true", default=False,
                        help="Follow symbolic links (disabled by default for security)")
    parser.add_argument("--max-file-size", type=int, default=10,
                        help="Maximum file size in MB (default: 10)")
    parser.add_argument("--no-redact", action="store_true", default=False,
                        help="Disable automatic secret redaction in output")

    args = parser.parse_args()

    # Validate target is a directory, not a file
    if os.path.isfile(args.target_dir):
        print(f"[Error] '{args.target_dir}' is a file, not a directory. Please provide a directory path.")
        sys.exit(1)

    print(f"Scanning target directory: {args.target_dir}")
    valid_files = get_valid_files(
        args.target_dir,
        follow_symlinks=args.follow_symlinks,
        max_file_size=args.max_file_size * 1024 * 1024  # Convert MB to bytes
    )

    if not valid_files:
        print("No valid files found. Exiting.")
        sys.exit(0)

    print(f"Found {len(valid_files)} valid files. Starting AST mapping...")
    map_validated_files(
        valid_files,
        args.output,
        dump_mode=args.dump,
        dump_files=args.dump_files,
        dump_smart=args.dump_smart,
        output_format=args.format,
        redact_secrets_flag=not args.no_redact
    )


if __name__ == "__main__":
    main()
