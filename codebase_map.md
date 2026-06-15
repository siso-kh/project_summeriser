# Codebase Structural Map

```text
.
├── main.py
├── map_repo.py
├── parser_engine.py
├── run_test.py
└── scanner.py
```

 RUNNING SYSTEMATIC AST STRUCTURAL MAPPING
============================================================

--- File: .\main.py ---
def main():
============================================================
--- File: .\map_repo.py ---
def render_visual_tree(file_list: list[str]) -> list[str]: """Builds a text-based directory tree and returns it as a list of strings."""
def build_tree_lines(node: dict, prefix: str = "") -> list[str]:
def map_validated_files(file_list: list[str], output_file: str = None): iles, prints to console, and writes a Markdown map to disk if specified."""
def log_line(text=""): utput text to both stdout and our file buffer."""
============================================================
--- File: .\parser_engine.py ---
def reconstruct_node(node: Node, source_code: str, capture_type: str, lang: str) -> str: """Extracts a clean signature layout from an AST node without cutting string offsets."""
def process_python_assignment(node: Node, source_code: str) -> list[str]: """Filters Python assignments to extract uppercase configuration globals."""
def extract_signatures(file_path: str, extension: str) -> str: """Parses a target source file and extracts its isolation context mapping layout."""
============================================================
--- File: .\run_test.py ---
def setup_and_execute_tests():
    # Declare mock file path locations
============================================================
--- File: .\scanner.py ---
def load_config() -> dict:
def load_gitignore(repo_path: str) -> pathspec.PathSpec:
def get_valid_files(repo_path: str) -> list[str]:
============================================================