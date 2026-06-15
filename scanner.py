import os
import json
import pathspec

def load_config() -> dict:
    config_path = os.path.join(os.path.dirname(__file__), "config.json")
    if os.path.exists(config_path):
        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"always_ignore": [".git", "node_modules", "venv"], "supported_extensions": [".py"]}

def load_gitignore(repo_path: str) -> pathspec.PathSpec:
    gitignore_path = os.path.join(repo_path, ".gitignore")
    if not os.path.exists(gitignore_path):
        return pathspec.PathSpec([]) 
    with open(gitignore_path, "r", encoding="utf-8") as f:
        return pathspec.PathSpec.from_lines('gitwildmatch', f)

def get_valid_files(repo_path: str) -> list[str]:
    config = load_config()
    always_ignore = set(config.get("always_ignore", []))
    supported_extensions = tuple(config.get("supported_extensions", []))
    
    spec = load_gitignore(repo_path)
    valid_files = []

    for root, dirs, files in os.walk(repo_path):
        dirs[:] = [d for d in dirs if d not in always_ignore]
        
        for file in files:
            if not file.endswith(supported_extensions):
                continue
                
            full_path = os.path.join(root, file)
            rel_path = os.path.relpath(full_path, repo_path)
            
            if not spec.match_file(rel_path):
                valid_files.append(full_path)
                
    return valid_files