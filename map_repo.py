import os
from parser_engine import extract_signatures

def render_visual_tree(file_list: list[str]) -> list[str]:
    """Builds a text-based directory tree and returns it as a list of strings."""
    tree = {}
    for file_path in file_list:
        clean_path = os.path.normpath(file_path)
        parts = clean_path.split(os.sep)
        if parts[0] == '.':
            parts = parts[1:]
            
        current_layer = tree
        for part in parts:
            current_layer = current_layer.setdefault(part, {})

    def build_tree_lines(node: dict, prefix: str = "") -> list[str]:
        lines = []
        items = sorted(node.keys())
        for index, item in enumerate(items):
            is_last = (index == len(items) - 1)
            connector = "└── " if is_last else "├── "
            lines.append(f"{prefix}{connector}{item}")
            if node[item]:
                next_prefix = prefix + ("    " if is_last else "│   ")
                lines.extend(build_tree_lines(node[item], next_prefix))
        return lines

    return ["."] + build_tree_lines(tree)


def map_validated_files(file_list: list[str], output_file: str = None):
    """Processes files, prints to console, and writes a Markdown map to disk if specified."""
    output_buffer = []

    def log_line(text=""):
        """Helper to output text to both stdout and our file buffer."""
        print(text)
        output_buffer.append(text)

    log_line("=" * 60)
    log_line(" PROJECT STRUCTURE HIERARCHY")
    log_line("=" * 60)
    
    # Generate tree lines and append to buffer
    tree_lines = render_visual_tree(file_list)
    for line in tree_lines:
        log_line(line)
        
    log_line("\n" + "=" * 60)
    log_line(" RUNNING SYSTEMATIC AST STRUCTURAL MAPPING")
    log_line("=" * 60 + "\n")

    # Extract code definitions
    for file_path in file_list:
        if not os.path.exists(file_path):
            continue
            
        ext = os.path.splitext(file_path)[1]
        try:
            map_output = extract_signatures(file_path, ext)
            if map_output:
                log_line(map_output)
                log_line("=" * 60)
        except Exception as e:
            log_line(f"--- Error Parsing File: {file_path} ---")
            log_line(f"Details: {e}\n" + "=" * 60)

    # Serialize to disk if flag is specified
    if output_file:
        try:
            # Wrap output inside markdown blocks for clean LLM ingestion
            with open(output_file, "w", encoding="utf-8") as f:
                f.write("# Codebase Structural Map\n\n")
                f.write("```text\n")
                f.write("\n".join(tree_lines))
                f.write("\n```\n\n")
                f.write("\n".join(output_buffer[len(tree_lines) + 4:])) # Skip tree header lines
            print(f"\n[Success] Codebase structural map written to: {output_file}")
        except Exception as e:
            print(f"\n[Error] Failed to write output file: {e}")