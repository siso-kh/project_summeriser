# Codebase Map

### File: ./main.py (FULL SOURCE)
```py
import argparse
import sys
from scanner import get_valid_files
from map_repo import map_validated_files

def main():
    # Corrected: Initialize the ArgumentParser directly
    parser = argparse.ArgumentParser(description="AI Repository Mapper with Code Dumping")
    
    parser.add_argument("target_dir", type=str, nargs="?", default="./", help="Target directory to scan")
    parser.add_argument("--output", type=str, default="codebase_map.md", help="Output Markdown file")
    
    # Code Dumping Flags
    parser.add_argument("--dump", choices=["none", "logic", "all"], default="none", 
                        help="Dump full source code. 'logic' for programming files, 'all' for nuclear option.")
    parser.add_argument("--dump-files", nargs="+", default=[], 
                        help="Specific files to dump completely (e.g., --dump-files main.py utils.js)")
    parser.add_argument("--dump-smart", nargs="+", default=[], 
                        help="Target file to dump, plus automatically attempt to dump its local imports.")

    args = parser.parse_args()

    print(f"Scanning target directory: {args.target_dir}")
    valid_files = get_valid_files(args.target_dir)

    if not valid_files:
        print("No valid files found. Exiting.")
        sys.exit(0)

    print(f"Found {len(valid_files)} valid files. Starting AST mapping...")
    map_validated_files(valid_files, args.output, dump_mode=args.dump, dump_files=args.dump_files, dump_smart=args.dump_smart)

if __name__ == "__main__":
    main()
```
