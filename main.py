import argparse
import os
from scanner import get_valid_files
from map_repo import map_validated_files

def main():
    parser = argparse.ArgumentParser(description="AI Repository Structural Mapper")
    parser.add_argument(
        "root_dir", 
        nargs="?", 
        default=".", 
        help="The target repository root directory to map"
    )
    # Feature 2: Added optional argument for output file export
    parser.add_argument(
        "-o", "--output",
        default=None,
        help="Path to save the generated markdown map (e.g., repository_map.md)"
    )
    args = parser.parse_args()

    if not os.path.isdir(args.root_dir):
        print(f"Error: Path '{args.root_dir}' is not a valid directory.")
        return

    print(f"Scanning directory: {os.path.abspath(args.root_dir)}")
    valid_files = get_valid_files(args.root_dir)

    if not valid_files:
        print("No supported source code files found matching extraction criteria.")
        return

    # Pass the output file target path downstream
    map_validated_files(valid_files, output_file=args.output)

if __name__ == "__main__":
    main()