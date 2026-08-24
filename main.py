import argparse
import io
import logging
import os
import sys
from scanner import get_valid_files
from map_repo import map_validated_files

def setup_logging(verbose: bool = False):
    """Configure logging for the application."""
    level = logging.DEBUG if verbose else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s [%(levelname)s] %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )

def main():
    # Ensure Unicode output works on Windows (cp1252)
    if sys.stdout.encoding and sys.stdout.encoding != "utf-8":
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
    
    parser = argparse.ArgumentParser(
        prog="repo-mapper",
        description="AI Repository Mapper - Extract code signatures using AST parsing"
    )
    
    parser.add_argument("target_dir", type=str, nargs="?", default="./", help="Target directory to scan")
    parser.add_argument("--output", type=str, default="codebase_map.md", help="Output file path")
    parser.add_argument("--format", choices=["markdown", "json", "yaml"], default="markdown",
                        help="Output format: markdown (default), json, or yaml")
    
    # Code Dumping Flags
    parser.add_argument("--dump", choices=["none", "logic", "all"], default="none", 
                        help="Dump full source code. 'logic' for programming files, 'all' for nuclear option.")
    parser.add_argument("--dump-files", nargs="+", default=[], 
                        help="Specific files to dump completely (e.g., --dump-files main.py utils.js)")
    parser.add_argument("--dump-smart", nargs="+", default=[], 
                        help="Target file to dump, plus automatically attempt to dump its local imports.")
    
    # Security Flags
    parser.add_argument("--follow-symlinks", action="store_true", default=False,
                        help="Follow symbolic links (disabled by default for security)")
    parser.add_argument("--max-file-size", type=int, default=10,
                        help="Maximum file size in MB (default: 10)")
    parser.add_argument("--no-redact", action="store_true", default=False,
                        help="Disable automatic secret redaction in output")
    
    # Reliability Flags
    parser.add_argument("--verbose", "-v", action="store_true", default=False,
                        help="Enable verbose/debug logging")

    args = parser.parse_args()
    
    # Configure logging
    setup_logging(args.verbose)
    logger = logging.getLogger("ai_repo_mapper")

    # Validate target is a directory, not a file
    if os.path.isfile(args.target_dir):
        logger.error(f"'{args.target_dir}' is a file, not a directory. Please provide a directory path.")
        sys.exit(1)

    logger.info(f"Scanning target directory: {args.target_dir}")
    valid_files = get_valid_files(
        args.target_dir,
        follow_symlinks=args.follow_symlinks,
        max_file_size=args.max_file_size * 1024 * 1024  # Convert MB to bytes
    )

    if not valid_files:
        logger.info("No valid files found. Exiting.")
        sys.exit(0)

    logger.info(f"Found {len(valid_files)} valid files. Starting AST mapping...")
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