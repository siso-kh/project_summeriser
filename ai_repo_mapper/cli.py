import argparse
import io
import logging
import os
import subprocess
import sys
import time
from .scanner import get_valid_files
from .map_repo import map_validated_files

__version__ = "1.2.0"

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

class CustomHelpFormatter(argparse.RawDescriptionHelpFormatter):
    """Custom help formatter for better readability."""
    pass

def copy_to_clipboard(text: str) -> bool:
    """Copy text to clipboard using platform-specific commands.
    
    Returns True if successful, False otherwise.
    """
    try:
        # Windows
        if sys.platform == 'win32':
            process = subprocess.Popen(['clip'], stdin=subprocess.PIPE)
            process.communicate(text.encode('utf-16le'))
            return process.returncode == 0
        # macOS
        elif sys.platform == 'darwin':
            process = subprocess.Popen(['pbcopy'], stdin=subprocess.PIPE)
            process.communicate(text.encode('utf-8'))
            return process.returncode == 0
        # Linux (try xclip, then xsel)
        else:
            for cmd in [['xclip', '-selection', 'clipboard'], ['xsel', '--clipboard', '--input']]:
                try:
                    process = subprocess.Popen(cmd, stdin=subprocess.PIPE)
                    process.communicate(text.encode('utf-8'))
                    if process.returncode == 0:
                        return True
                except FileNotFoundError:
                    continue
            return False
    except Exception:
        return False

def main():
    # Ensure Unicode output works on Windows (cp1252)
    if sys.stdout.encoding and sys.stdout.encoding != "utf-8":
        sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
        sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")
    
    epilog = """
examples:
  # Basic scan - creates codebase_map.md in current directory
  repo_mapper

  # Scan a specific project directory
  repo_mapper /path/to/project

  # Export as JSON for programmatic use
  repo_mapper --format json --output map.json

  # Export as YAML
  repo_mapper --format yaml --output map.yaml

  # Dump all source code (useful for LLM context)
  repo_mapper --dump all

  # Dump only programming files (.py, .js, .ts, .go)
  repo_mapper --dump logic

  # Dump specific files completely
  repo_mapper --dump-files main.py utils.js

  # Smart dump - dump target file + its local imports
  repo_mapper --dump-smart app.py

  # Copy directly to clipboard (paste anywhere!)
  repo_mapper --clipboard

  # Copy as JSON to clipboard
  repo_mapper --clipboard --format json

  # Verbose mode for debugging
  repo_mapper --verbose

  # Set custom file size limit (5MB)
  repo_mapper --max-file-size 5

  # Disable secret redaction (not recommended)
  repo_mapper --no-redact

supported languages:
  Python (.py), JavaScript (.js), TypeScript (.ts),
  Go (.go), HTML (.html)

security features:
  - Path traversal protection (blocks ../../etc/passwd)
  - Symlink detection (skips by default)
  - Binary file detection (skips .exe, .png, etc.)
  - Secret redaction (hides API keys, passwords)
  - File size limits (default: 10MB)

more info:
  https://github.com/siso-kh/project_summeriser
  https://pypi.org/project/ai-repo-mapper/
"""

    parser = argparse.ArgumentParser(
        prog="repo_mapper",
        description="AI Repository Mapper - Extract code signatures using AST parsing",
        epilog=epilog,
        formatter_class=CustomHelpFormatter
    )
    
    parser.add_argument("--version", "-V", action="version", version=f"repo-mapper {__version__}")
    parser.add_argument("target_dir", type=str, nargs="?", default="./", 
                        help="Target directory to scan (default: current directory)")
    parser.add_argument("--output", "-o", type=str, default="codebase_map.md", 
                        help="Output file path (default: codebase_map.md)")
    parser.add_argument("--format", "-f", choices=["markdown", "json", "yaml"], default="markdown",
                        help="Output format: markdown (default), json, or yaml")
    
    # Code Dumping Flags
    dump_group = parser.add_argument_group('dump options', 'Control how source code is included in output')
    dump_group.add_argument("--dump", choices=["none", "logic", "all"], default="none", 
                            help="Dump mode: none (default), logic (programming files only), all (everything)")
    dump_group.add_argument("--dump-files", nargs="+", default=[], 
                            help="Specific files to dump completely (e.g., --dump-files main.py utils.js)")
    dump_group.add_argument("--dump-smart", nargs="+", default=[], 
                            help="Target file + auto-dump its local imports (e.g., --dump-smart app.py)")
    
    # Security Flags
    security_group = parser.add_argument_group('security options', 'Control security behavior')
    security_group.add_argument("--follow-symlinks", action="store_true", default=False,
                                help="Follow symbolic links (disabled by default for security)")
    security_group.add_argument("--max-file-size", type=int, default=10,
                                help="Maximum file size in MB to process (default: 10)")
    security_group.add_argument("--no-redact", action="store_true", default=False,
                                help="Disable automatic secret redaction in output")
    
    # Clipboard Flag
    parser.add_argument("--clipboard", "-c", action="store_true", default=False,
                        help="Copy output to clipboard instead of saving to file")
    
    # Reliability Flags
    parser.add_argument("--verbose", "-v", action="store_true", default=False,
                        help="Enable verbose/debug logging with timestamps")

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
    
    if args.clipboard:
        # Clipboard mode: capture output and copy to clipboard
        import io as _io
        
        # Redirect stdout to capture the output
        old_stdout = sys.stdout
        sys.stdout = buffer = _io.StringIO()
        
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
        
        # Restore stdout and get captured output
        sys.stdout = old_stdout
        captured_output = buffer.getvalue()
        
        # Copy to clipboard
        if copy_to_clipboard(captured_output):
            print(f"{Colors.GREEN}{Colors.BOLD}Copied to clipboard!{Colors.RESET}", file=sys.stderr)
            print(f"{Colors.CYAN}Paste anywhere with Ctrl+V{Colors.RESET}", file=sys.stderr)
        else:
            print(f"{Colors.RED}Failed to copy to clipboard.{Colors.RESET}", file=sys.stderr)
            print(f"{Colors.YELLOW}Tip: Install xclip or xsel on Linux", file=sys.stderr)
            # Fallback: save to file
            print(f"{Colors.YELLOW}Saving to {args.output} instead...{Colors.RESET}", file=sys.stderr)
            with open(args.output, 'w', encoding='utf-8') as f:
                f.write(captured_output)
    else:
        # Normal mode: save to file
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