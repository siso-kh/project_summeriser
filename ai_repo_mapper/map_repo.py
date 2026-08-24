import json
import logging
import os
import re
from .parser_engine import extract_signatures, extract_specific_symbols
from .token_counter import estimate_tokens, format_token_count
from .scanner import detect_secrets, redact_secrets

# ---------------------------------------------------------------------------
# LOGGING CONFIGURATION
# ---------------------------------------------------------------------------
logger = logging.getLogger("ai_repo_mapper")

LOGIC_EXTENSIONS = {".py", ".js", ".ts", ".go", ".cpp", ".c", ".java", ".rb", ".php"}

# ---------------------------------------------------------------------------
# EXPORT FORMAT HANDLERS
# ---------------------------------------------------------------------------

def export_json(map_data: dict, output_file: str):
    """Export map data as JSON."""
    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(map_data, f, indent=2, ensure_ascii=False)


def export_yaml(map_data: dict, output_file: str):
    """Export map data as YAML (simple implementation without PyYAML dependency)."""
    lines = []
    
    # Header
    if "metadata" in map_data:
        lines.append("metadata:")
        for key, value in map_data["metadata"].items():
            lines.append(f"  {key}: {value}")
        lines.append("")
    
    # Files
    if "files" in map_data:
        lines.append("files:")
        for file_info in map_data["files"]:
            lines.append(f"  - path: {file_info['path']}")
            lines.append(f"    extension: {file_info['extension']}")
            if file_info.get("mode"):
                lines.append(f"    mode: {file_info['mode']}")
            if file_info.get("signatures"):
                lines.append("    signatures:")
                for sig in file_info["signatures"]:
                    lines.append(f"      - {sig}")
            if file_info.get("source"):
                lines.append(f"    source: |")
                for line in file_info["source"].split("\n"):
                    lines.append(f"      {line}")
            lines.append("")
    
    with open(output_file, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

def parse_smart_imports(target_file: str, all_files: list[str]) -> dict[str, set[str]]:
    """
    Parses a file to find named imports and links them to local project files.
    Returns a mapping of { local_file_path: { set_of_imported_symbols } }
    """
    if not os.path.exists(target_file):
        return {}

    with open(target_file, "r", encoding="utf-8", errors="ignore") as f:
        content = f.read()

    # Patterns to extract both the module name AND the specific symbols being imported
    # Python single-line: from module import func1, ClassA
    py_pattern = r"from\s+([.\w]+)\s+import\s+([\w, ]+)"
    # Python parenthesized: from module import (func1, ClassA)
    py_paren_pattern = r"from\s+([.\w]+)\s+import\s+\(([\s\S]*?)\)"
    # JS/TS: import { func1, ClassA } from "./module"
    js_pattern = r"import\s+{(.*?)}\s+from\s+['\"](.*?)['\"]"

    dependencies = {}

    # Parse Python Imports (single-line)
    for match in re.findall(py_pattern, content):
        module_part, symbols_part = match
        module_name = module_part.split(".")[-1].lower()
        symbols = {s.strip() for s in symbols_part.split(",") if s.strip()}
        
        for file_path in all_files:
            base_name = os.path.splitext(os.path.basename(file_path))[0].lower()
            if base_name == module_name and file_path != target_file:
                dependencies[file_path] = dependencies.get(file_path, set()).union(symbols)

    # Parse Python Imports (parenthesized multi-line)
    for match in re.findall(py_paren_pattern, content):
        module_part, symbols_part = match
        module_name = module_part.split(".")[-1].lower()
        symbols = {s.strip() for s in re.split(r'[\s,]+', symbols_part) if s.strip()}
        
        for file_path in all_files:
            base_name = os.path.splitext(os.path.basename(file_path))[0].lower()
            if base_name == module_name and file_path != target_file:
                dependencies[file_path] = dependencies.get(file_path, set()).union(symbols)

    # Parse JS/TS Imports
    for match in re.findall(js_pattern, content):
        symbols_part, module_part = match
        module_name = module_part.split("/")[-1].split(".")[0].lower()
        symbols = {s.strip() for s in symbols_part.split(",") if s.strip()}

        for file_path in all_files:
            base_name = os.path.splitext(os.path.basename(file_path))[0].lower()
            if base_name == module_name and file_path != target_file:
                dependencies[file_path] = dependencies.get(file_path, set()).union(symbols)

    return dependencies

def map_validated_files(file_list: list[str], output_file: str = "codebase_map.md", dump_mode="none", dump_files=None, dump_smart=None, output_format="markdown", redact_secrets_flag: bool = True, progress_callback=None):
    """Generates an optimized map focusing strictly on requested targets and slices."""
    dump_files = dump_files or []
    dump_smart = dump_smart or []
    
    # Track exactly what output needs to be written
    full_dump_targets = set()
    sliced_dump_targets = {} # file_path -> set of symbols

    # Check if user invoked any specific filtering flag
    is_filtering_active = (dump_mode != "none") or bool(dump_files) or bool(dump_smart)

    # Resolve full dumps (Options 1 & 2)
    if dump_mode == "all":
        full_dump_targets.update(file_list)
    elif dump_mode == "logic":
        full_dump_targets.update([f for f in file_list if os.path.splitext(f)[1] in LOGIC_EXTENSIONS])
    
    for target in dump_files:
        matched = [f for f in file_list if target in f]
        full_dump_targets.update(matched)

    # Resolve Level 1 Smart Slicing (Option 3)
    for target in dump_smart:
        matched = [f for f in file_list if target in f]
        for m in matched:
            full_dump_targets.add(m)  # The parent file is dumped completely
            # Find its internal dependencies
            slices = parse_smart_imports(m, file_list)
            for dep_file, symbols in slices.items():
                if dep_file not in full_dump_targets:
                    sliced_dump_targets[dep_file] = sliced_dump_targets.get(dep_file, set()).union(symbols)

    # Warn user if filtering was active but nothing matched
    if is_filtering_active and not full_dump_targets and not sliced_dump_targets:
        logger.warning("No files matched your filtering criteria. Output will be empty.")

    output_lines = ["# Codebase Map\n"]
    total_files = len(file_list)

    for idx, file_path in enumerate(file_list):
        # Report progress
        if progress_callback:
            progress_callback(idx + 1, total_files, file_path)
        
        ext = os.path.splitext(file_path)[1]
        
        # Scenario A: Full Dump Requested
        if file_path in full_dump_targets:
            output_lines.append(f"### File: {file_path} (FULL SOURCE)")
            output_lines.append(f"```{ext.replace('.', '')}")
            try:
                with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                    output_lines.append(f.read())
            except Exception as e:
                output_lines.append(f"// Error reading file: {e}")
            output_lines.append("```\n")
            
        # Scenario B: Smart Sliced Component Requested
        elif file_path in sliced_dump_targets:
            symbols_to_extract = sliced_dump_targets[file_path]
            sliced_code = extract_specific_symbols(file_path, ext, symbols_to_extract)
            if sliced_code:
                output_lines.append(f"### File: {file_path} (SLICED CONTEXT - Targets: {', '.join(symbols_to_extract)})")
                output_lines.append(f"```{ext.replace('.', '')}")
                output_lines.append(sliced_code)
                output_lines.append("```\n")

        # Scenario C: Regular structural map (Only included if no targeting flags are set)
        elif not is_filtering_active:
            ast_signature = extract_signatures(file_path, ext)
            if ast_signature:
                output_lines.append(ast_signature)
                output_lines.append("=" * 60)

    try:
        # Build structured data for JSON/YAML export
        map_data = {
            "metadata": {
                "total_files": len(file_list),
                "generated_by": "AI Repo Mapper",
            },
            "files": []
        }
        
        for file_path in file_list:
            ext = os.path.splitext(file_path)[1]
            file_entry = {
                "path": file_path,
                "extension": ext,
                "mode": None,
                "signatures": [],
                "source": None
            }
            
            if file_path in full_dump_targets:
                file_entry["mode"] = "full"
                try:
                    with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                        source = f.read()
                    # Security: Detect and redact secrets
                    if redact_secrets_flag:
                        findings = detect_secrets(source)
                        if findings:
                            logger.warning(f"Security: Found {len(findings)} potential secret(s) in {file_path}")
                            source = redact_secrets(source)
                    file_entry["source"] = source
                except Exception:
                    file_entry["source"] = f"// Error reading file"
            elif file_path in sliced_dump_targets:
                file_entry["mode"] = "sliced"
                symbols_to_extract = sliced_dump_targets[file_path]
                sliced_code = extract_specific_symbols(file_path, ext, symbols_to_extract)
                file_entry["signatures"] = list(symbols_to_extract)
                file_entry["source"] = sliced_code if sliced_code else None
            elif not is_filtering_active:
                ast_signature = extract_signatures(file_path, ext)
                if ast_signature:
                    file_entry["signatures"] = ast_signature.split("\n")
            
            map_data["files"].append(file_entry)
        
        # Export based on format
        if output_format == "json":
            export_json(map_data, output_file)
        elif output_format == "yaml":
            export_yaml(map_data, output_file)
        else:  # markdown (default)
            final_output = "\n".join(output_lines)
            with open(output_file, "w", encoding="utf-8") as f:
                f.write(final_output)
        
        logger.info(f"Processed mapping saved to: {output_file}")
        # Report token count for LLM context planning
        final_output = "\n".join(output_lines)
        token_count = estimate_tokens(final_output)
        logger.info(f"Estimated token count: {format_token_count(token_count)}")
    except IOError as e:
        logger.error(f"Failed writing output file: {e}")