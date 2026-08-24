import argparse
import io
import logging
import os
import platform
import subprocess
import sys
import time
from collections import Counter
from .scanner import get_valid_files
from .map_repo import map_validated_files

__version__ = "1.4.0"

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
# ASCII ART BANNER
# ---------------------------------------------------------------------------
BANNER = f"""
{Colors.CYAN}{Colors.BOLD}
  ╔═══════════════════════════════════════════════════╗
  ║                                                   ║
  ║   🗺️  AI Repo Mapper v{__version__}                    ║
  ║                                                   ║
  ║   AST-powered code analysis for humans & AI       ║
  ║                                                   ║
  ╚═══════════════════════════════════════════════════╝{Colors.RESET}
"""

# ---------------------------------------------------------------------------
# NOTIFICATION SOUND
# ---------------------------------------------------------------------------
def play_notification():
    """Play a notification sound when done."""
    try:
        if platform.system() == 'Windows':
            # Windows: use PowerShell to play a sound
            subprocess.run(
                ['powershell', '-c', '[System.Media.SystemSounds]::Hand.Play()'],
                capture_output=True,
                timeout=2
            )
        elif platform.system() == 'Darwin':
            # macOS
            subprocess.run(['afplay', '/System/Library/Sounds/Glass.aiff'],
                         capture_output=True, timeout=2)
        else:
            # Linux: try aplay or paplay
            for cmd in [['aplay', '/usr/share/sounds/freedesktop/stereo/complete.oga'],
                       ['paplay', '/usr/share/sounds/freedesktop/stereo/complete.oga']]:
                try:
                    subprocess.run(cmd, capture_output=True, timeout=2)
                    break
                except FileNotFoundError:
                    continue
    except Exception:
        pass  # Silently fail if sound not available

# ---------------------------------------------------------------------------
# FILE TYPE BREAKDOWN
# ---------------------------------------------------------------------------
def get_file_type_breakdown(file_list: list) -> dict:
    """Get breakdown of file types in the list."""
    counter = Counter()
    for f in file_list:
        ext = os.path.splitext(f)[1].lower()
        if ext:
            counter[ext] += 1
        else:
            counter['other'] += 1
    return dict(counter.most_common())

# ---------------------------------------------------------------------------
# PRETTY SUMMARY BOX
# ---------------------------------------------------------------------------
def print_summary(valid_files: list, scan_time: float, map_time: float, 
                  output_file: str, use_clipboard: bool, file_content: str = None):
    """Print a beautiful summary box."""
    total_time = scan_time + map_time
    
    # File type breakdown
    breakdown = get_file_type_breakdown(valid_files)
    
    # Token count estimate
    token_count = 0
    if file_content:
        from .token_counter import estimate_tokens
        token_count = estimate_tokens(file_content)
    
    # Calculate output size
    output_size = len(file_content.encode('utf-8')) if file_content else 0
    
    # Build summary
    summary_lines = []
    summary_lines.append(f"{Colors.BOLD}{'='*55}{Colors.RESET}")
    summary_lines.append(f"{Colors.GREEN}{Colors.BOLD}  ✅  MAPPING COMPLETE{Colors.RESET}")
    summary_lines.append(f"{Colors.BOLD}{'='*55}{Colors.RESET}")
    summary_lines.append("")
    
    # Stats
    summary_lines.append(f"  {Colors.CYAN}📁 Files scanned:{Colors.RESET}    {len(valid_files)}")
    summary_lines.append(f"  {Colors.CYAN}⏱️  Scan time:{Colors.RESET}       {scan_time:.2f}s")
    summary_lines.append(f"  {Colors.CYAN}🔨 Map time:{Colors.RESET}        {map_time:.2f}s")
    summary_lines.append(f"  {Colors.CYAN}⏱️  Total time:{Colors.RESET}      {total_time:.2f}s")
    summary_lines.append("")
    
    # File breakdown
    summary_lines.append(f"  {Colors.YELLOW}📊 File types:{Colors.RESET}")
    for ext, count in breakdown.items():
        summary_lines.append(f"     {ext}: {count}")
    summary_lines.append("")
    
    # Output info
    if output_size > 1024:
        size_str = f"{output_size/1024:.1f} KB"
    else:
        size_str = f"{output_size} B"
    
    summary_lines.append(f"  {Colors.GREEN}📄 Output:{Colors.RESET}          {output_file} ({size_str})")
    if token_count > 0:
        from .token_counter import format_token_count
        summary_lines.append(f"  {Colors.GREEN}🔢 Tokens:{Colors.RESET}          {format_token_count(token_count)}")
    
    if use_clipboard:
        summary_lines.append(f"  {Colors.GREEN}📋 Clipboard:{Colors.RESET}        ✅ Copied!")
    
    summary_lines.append("")
    
    # Quick tips
    summary_lines.append(f"{Colors.YELLOW}💡 Quick tips:{Colors.RESET}")
    summary_lines.append(f"   • Paste clipboard: Ctrl+V anywhere")
    summary_lines.append(f"   • Export JSON:     repo_mapper -f json")
    summary_lines.append(f"   • Copy to LLM:     repo_mapper -c")
    summary_lines.append(f"   • Disable copy:    repo_mapper --no-copy")
    summary_lines.append(f"{Colors.BOLD}{'='*55}{Colors.RESET}")
    
    # Print summary
    for line in summary_lines:
        print(line, file=sys.stderr)
    
    # Play notification sound
    play_notification()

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

# ---------------------------------------------------------------------------
# TREE VIEW
# ---------------------------------------------------------------------------
def print_tree(file_list: list, base_path: str):
    """Print file structure as a tree."""
    # Build tree structure
    tree = {}
    for f in file_list:
        rel_path = os.path.relpath(f, base_path)
        parts = rel_path.replace(os.sep, '/').split('/')
        current = tree
        for part in parts[:-1]:
            if part not in current:
                current[part] = {}
            current = current[part]
        current[parts[-1]] = None  # Leaf node
    
    def print_node(node, prefix="", is_last=True):
        items = sorted(node.items())
        for i, (name, children) in enumerate(items):
            is_last_item = (i == len(items) - 1)
            connector = "└── " if is_last_item else "├── "
            
            if children is None:  # File
                # Color by extension
                ext = os.path.splitext(name)[1].lower()
                if ext in ('.py', '.js', '.ts', '.go'):
                    color = Colors.GREEN
                elif ext in ('.html', '.css'):
                    color = Colors.CYAN
                elif ext in ('.md', '.txt'):
                    color = Colors.YELLOW
                else:
                    color = Colors.RESET
                print(f"{prefix}{connector}{color}{name}{Colors.RESET}")
            else:  # Directory
                print(f"{prefix}{connector}{Colors.BLUE}{Colors.BOLD}{name}/{Colors.RESET}")
                new_prefix = prefix + ("    " if is_last_item else "│   ")
                print_node(children, new_prefix, is_last_item)
    
    print(f"{Colors.BOLD}{os.path.basename(base_path)}/{Colors.RESET}")
    print_node(tree)

# ---------------------------------------------------------------------------
# CODE STATISTICS
# ---------------------------------------------------------------------------
def print_stats(file_list: list):
    """Print code statistics for all files."""
    from .parser_engine import extract_signatures
    
    stats = {
        'total_files': len(file_list),
        'total_lines': 0,
        'total_classes': 0,
        'total_functions': 0,
        'by_language': {},
    }
    
    for f in file_list:
        ext = os.path.splitext(f)[1].lower()
        
        # Count lines
        try:
            with open(f, 'r', encoding='utf-8', errors='ignore') as fh:
                lines = len(fh.readlines())
                stats['total_lines'] += lines
        except Exception:
            pass
        
        # Count classes and functions from signatures
        sig = extract_signatures(f, ext)
        if sig:
            stats['total_classes'] += sig.count('class ')
            stats['total_functions'] += sig.count('def ') + sig.count('function ')
        
        # Language stats
        lang_map = {'.py': 'Python', '.js': 'JavaScript', '.ts': 'TypeScript',
                   '.go': 'Go', '.html': 'HTML'}
        lang = lang_map.get(ext, 'Other')
        if lang not in stats['by_language']:
            stats['by_language'][lang] = {'files': 0, 'lines': 0}
        stats['by_language'][lang]['files'] += 1
        stats['by_language'][lang]['lines'] += lines if 'lines' in dir() else 0
    
    # Print stats
    print(f"\n{Colors.BOLD}{'='*50}{Colors.RESET}")
    print(f"{Colors.GREEN}{Colors.BOLD}  📊 CODE STATISTICS{Colors.RESET}")
    print(f"{Colors.BOLD}{'='*50}{Colors.RESET}\n")
    
    print(f"  {Colors.CYAN}📁 Total files:{Colors.RESET}      {stats['total_files']}")
    print(f"  {Colors.CYAN}📝 Total lines:{Colors.RESET}      {stats['total_lines']:,}")
    print(f"  {Colors.CYAN}🏗️  Classes:{Colors.RESET}          {stats['total_classes']}")
    print(f"  {Colors.CYAN}⚡ Functions:{Colors.RESET}         {stats['total_functions']}\n")
    
    print(f"  {Colors.YELLOW}📊 By Language:{Colors.RESET}")
    for lang, data in sorted(stats['by_language'].items()):
        print(f"     {lang}: {data['files']} files, {data['lines']:,} lines")
    
    print(f"\n{Colors.BOLD}{'='*50}{Colors.RESET}")

class CustomHelpFormatter(argparse.RawDescriptionHelpFormatter):
    """Custom help formatter for better readability."""
    pass

def copy_to_clipboard(text: str) -> bool:
    """Copy text to clipboard using platform-specific commands.
    
    Returns True if successful, False otherwise.
    """
    try:
        # Windows - use subprocess with cmd /c clip
        if sys.platform == 'win32':
            # Use cmd /c clip to handle encoding properly
            process = subprocess.Popen(
                ['cmd', '/c', 'clip'],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            # Encode as UTF-8 with BOM for proper Windows clipboard handling
            encoded = ('\ufeff' + text).encode('utf-8')
            process.communicate(input=encoded)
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
    except Exception as e:
        print(f"Clipboard error: {e}", file=sys.stderr)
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

  # Clipboard is ON by default - paste anywhere with Ctrl+V!
  repo_mapper

  # Disable clipboard (save to file only)
  repo_mapper --no-copy

  # Copy as JSON to clipboard
  repo_mapper --format json

  # Print output to terminal (no file)
  repo_mapper --stdout

  # Show file tree structure
  repo_mapper --tree

  # Show code statistics only
  repo_mapper --stats

  # Sort files by type
  repo_mapper --sort type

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
    
    # Clipboard Flag (ON by default)
    parser.add_argument("--no-copy", action="store_true", default=False,
                        help="Disable clipboard copy (save to file only)")
    
    # Output Options
    output_group = parser.add_argument_group('output options', 'Control how output is displayed')
    output_group.add_argument("--stdout", action="store_true", default=False,
                              help="Print output to terminal instead of saving to file")
    output_group.add_argument("--tree", action="store_true", default=False,
                              help="Show file structure as a tree (no code extraction)")
    output_group.add_argument("--stats", action="store_true", default=False,
                              help="Show code statistics only (no signatures)")
    output_group.add_argument("--sort", choices=["name", "type", "size"], default="name",
                              help="Sort files by: name (default), type, or size")
    
    # Reliability Flags
    parser.add_argument("--verbose", "-v", action="store_true", default=False,
                        help="Enable verbose/debug logging with timestamps")

    args = parser.parse_args()
    
    # Clipboard is ON by default unless --no-copy is specified
    use_clipboard = not args.no_copy
    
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

    # Sort files if requested
    if args.sort == 'type':
        valid_files.sort(key=lambda x: os.path.splitext(x)[1])
    elif args.sort == 'size':
        valid_files.sort(key=lambda x: os.path.getsize(x) if os.path.exists(x) else 0, reverse=True)
    # default 'name' is already sorted by get_valid_files

    print(f"{Colors.GREEN}{Colors.BOLD}Found{Colors.RESET} {len(valid_files)} valid files in {scan_time:.2f}s", file=sys.stderr)
    
    # Tree view mode
    if args.tree:
        print(f"\n{Colors.BOLD}📁 File Structure:{Colors.RESET}\n", file=sys.stderr)
        print_tree(valid_files, args.target_dir)
        print(f"\n{Colors.CYAN}Total: {len(valid_files)} files{Colors.RESET}", file=sys.stderr)
        sys.exit(ExitCode.SUCCESS)
    
    # Stats mode
    if args.stats:
        print_stats(valid_files)
        sys.exit(ExitCode.SUCCESS)
    
    print(f"{Colors.BLUE}{Colors.BOLD}Mapping{Colors.RESET} files...", file=sys.stderr)
    
    start_time = time.time()
    
    def progress_callback(current, total, filename):
        basename = os.path.basename(filename)
        print_progress(current, total, prefix="Progress", suffix=basename)
    
    file_content = None
    if args.stdout:
        # Stdout mode: print directly to terminal
        import io as _io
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
        
        sys.stdout = old_stdout
        file_content = buffer.getvalue()
        print(file_content)
        
        # Also copy to clipboard if enabled
        if use_clipboard and file_content.strip():
            copy_to_clipboard(file_content)
            print(f"\n{Colors.GREEN}{Colors.BOLD}📋 Also copied to clipboard!{Colors.RESET}", file=sys.stderr)
    elif use_clipboard:
        # Clipboard mode: generate file, then read and copy to clipboard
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
        
        # Read the generated file and copy to clipboard
        try:
            with open(args.output, 'r', encoding='utf-8') as f:
                file_content = f.read()
            
            if file_content.strip():
                copy_to_clipboard(file_content)
        except Exception as e:
            print(f"{Colors.RED}Error reading output file: {e}{Colors.RESET}", file=sys.stderr)
    else:
        # File-only mode: save to file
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
        # Read file for summary stats
        try:
            with open(args.output, 'r', encoding='utf-8') as f:
                file_content = f.read()
        except Exception:
            pass
    
    map_time = time.time() - start_time
    
    # Print beautiful summary
    print_summary(valid_files, scan_time, map_time, args.output, use_clipboard, file_content)

if __name__ == "__main__":
    main()