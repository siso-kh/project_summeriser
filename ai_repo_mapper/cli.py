import argparse
import io
import logging
import os
import sys
import time
from .scanner import get_valid_files
from .map_repo import map_validated_files

__version__ = "1.1.2"

# ---------------------------------------------------------------------------
# COLOR OUTPUT
# ---------------------------------------------------------------------------
class Colors:
    "ANSI color codes for terminal output."
    RESET = "\033[0m"
    BOLD = "\033[1m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    CYAN = "\033[96m"
    
    @staticmethod
    def disable():
        """Disable colors (e.g., when piped)."""
        Colors.RESET = ""
        Colors.BOLD = ""
        Colors.RED = ""
        Colors.GREEN = ""
        Colors.YELLOW = ""
        Colors.BLUE = ""
        Colors.CYAN = ""

# Disable colors if not a TTY
if not sys.stdout.isatty():
    Colors.disable()

# ---------------------------------------------------------------------------
# EXIT CODES
# ---------------------------------------------------------------------------
class ExitCode:
    "Consistent exit codes for scripting."
    SUCCESS = 0
    NO_FILES_FOUND = 0
    ERROR = 1
    INVALID_ARGS = 2
    SECURITY_VIOLATION = 3

# ---------------------------------------------------------------------------
# PROGRESS BAR
# ---------------------------------------------------------------------------
def print_progress(current: int, total: int, prefix: str = "", suffix: str = ""):
    """Print a progress bar to stderr."""
    if total == 0:
        return
    percent = int(100 * current / total)
    bar_length = 30
    filled = int(bar_length * current // total)
    bar = "█" * filled + "░" * (bar_length - filled)
    sys.stderr.write(f"\r{Colors.CYAN}{prefix}{Colors.RESET} [{bar}] {percent}% {suffix}")
    sys.stderr.flush()
    if current == total:
        sys.stderr.write("\n")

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
    
    parser.add_argument("--version", action="version", version=f"repo-mapper {__version__}")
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

    # Scanning
    print(f"{Colors.BLUE}{Colors.BOLD}Scanning{Colors.RESET} target directory: {args.target_dir}", file=sys.stderr)
    start_time = time.time()
    
    valid_files = get_valid_files(
        args.target_dir,
        follow_symlinks=args.follow_symlinks,
        max_file_size=args.max_file_size * 1024 * 1024  # Convert MB to bytes
    )
    
    scan_time = time.time() - start_time

    if not valid_files:
        print(f"{Colors.YELLOW}No valid files found. Exiting.{Colors.RESET}", file=sys.stderr)
        sys.exit(ExitCode.NO_FILES_FOUND)

    print(f"{Colors.GREEN}{Colors.BOLD}Found{Colors.RESET} {len(valid_files)} valid files in {scan_time:.2f}s", file=sys.stderr)
    print(f"{Colors.BLUE}{Colors.BOLD}Mapping{Colors.RESET} files...", file=sys.stderr)
    
    start_time = time.time()
    
    def progress_callback(current, total, filename):
        basename = os.path.basename(filename)
        print_progress(current, total, prefix="Progress", suffix=basename)
    
    map_validated_files(
        valid_files,
        args.output,
        dump_mode=args.dump,
        dump_files=args.dump_files,
        dump_smart=args.dump_smart,
        output_format=args.format,
        redact_secrets_flag=not args.no_redact,
        progress_callback=progress_callback
    )
    map_time = time.time() - start_time
    
    print(f"{Colors.GREEN}{Colors.BOLD}Done!{Colors.RESET} Total time: {scan_time + map_time:.2f}s", file=sys.stderr)

if __name__ == "__main__":
    main()