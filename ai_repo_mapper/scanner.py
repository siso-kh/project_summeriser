import os
import json
import pathspec

def load_config() -> dict:
    """Loads configuration, defaulting to safe parameters if missing or invalid."""
    config_path = os.path.join(os.path.dirname(__file__), "config.json")
    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if not isinstance(data, dict):
                print("[Warning] config.json is not a JSON object — using defaults")
                return {"always_ignore": [".git", "node_modules", "venv"], "supported_extensions": [".py"]}
            return data
        except (json.JSONDecodeError, ValueError):
            print("[Warning] Invalid config.json — using defaults")
    return {"always_ignore": [".git", "node_modules", "venv"], "supported_extensions": [".py"]}

def load_gitignore(repo_path: str) -> pathspec.PathSpec:
    """Compiles the gitignore pathspec for rule matching."""
    gitignore_path = os.path.join(repo_path, ".gitignore")
    if not os.path.exists(gitignore_path):
        return pathspec.PathSpec([]) 
    with open(gitignore_path, "r", encoding="utf-8") as f:
        return pathspec.PathSpec.from_lines('gitwildmatch', f)

def get_valid_files(repo_path: str) -> list[str]:
    """Traverses the repository, applying config exclusions and gitignore rules."""
    config = load_config()
    
    # Using a set for directory lookups is O(1), improving traversal speed
    always_ignore = set(config.get("always_ignore", []))
    
    # endswith() requires a tuple
    supported_extensions = tuple(config.get("supported_extensions", []))
    
    spec = load_gitignore(repo_path)
    valid_files = []

    for root, dirs, files in os.walk(repo_path):
        # Prune ignored directories immediately to save I/O cycles
        dirs[:] = [d for d in dirs if d not in always_ignore]
        
        for file in files:
            if not file.endswith(supported_extensions):
                continue
                
            full_path = os.path.join(root, file)
            rel_path = os.path.relpath(full_path, repo_path)
            
            # CRITICAL FIX: Normalize path to POSIX standard for accurate gitignore matching
            posix_rel_path = rel_path.replace(os.sep, '/')
            
            if not spec.match_file(posix_rel_path):
                valid_files.append(full_path)
                
    # CRITICAL FIX: Guarantee deterministic order for optimal LLM context caching
    return sorted(valid_files)