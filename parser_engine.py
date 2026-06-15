import os
from tree_sitter import Language, Parser, Node, Query, QueryCursor
import tree_sitter_python as tspython
import tree_sitter_javascript as tsjavascript

# -----------------------------------------------------------------------------
# TREE-SITTER LANGUAGE CONFIGURATION
# -----------------------------------------------------------------------------

PY_LANG = Language(tspython.language())
JS_LANG = Language(tsjavascript.language())

LANGS = {
    ".py": {
        "lang_obj": PY_LANG,
        "query": """
            (class_definition) @class.root
            (function_definition) @func.root
            (assignment) @global.assign
        """
    },
    ".js": {
        "lang_obj": JS_LANG,
        "query": """
            (class_declaration) @class.root
            (function_declaration) @func.root
            (method_definition) @func.root
            (variable_declarator) @var.root
            (export_statement) @export.root
        """
    }
}

# -----------------------------------------------------------------------------
# AST NODE RECONSTRUCTION ENGINE
# -----------------------------------------------------------------------------

def reconstruct_node(node: Node, source_code: str, capture_type: str, lang: str) -> str:
    """Extracts a clean signature layout from an AST node without cutting string offsets."""
    try:
        start_byte = node.start_byte
        end_byte = node.end_byte
        
        if capture_type in ("class.root", "func.root"):
            body_node = node.child_by_field_name("body")
            if body_node:
                end_byte = body_node.start_byte

        raw_bytes = source_code.encode("utf-8")[start_byte:end_byte]
        raw_text = raw_bytes.decode("utf-8", errors="replace").strip()

        if lang == ".py":
            if capture_type == "class.root":
                return f"{raw_text}"
            if capture_type == "func.root":
                body_node = node.child_by_field_name("body")
                if body_node and len(body_node.children) > 0:
                    first_expr = body_node.children[0]
                    if first_expr.type == "expression_statement":
                        string_node = first_expr.child(0)
                        if string_node and string_node.type == "string":
                            doc_text = source_code[string_node.start_byte:string_node.end_byte].strip()
                            return f"{raw_text} {doc_text.splitlines()[0]}"
                return f"{raw_text}"

        elif lang == ".js":
            if capture_type == "class.root":
                return f"{raw_text} {{"
            if capture_type == "func.root":
                if raw_text.endswith("=>") or node.type == "arrow_function":
                    return f"{raw_text} {{ ... }}"
                return f"{raw_text} {{ ... }}"

        return raw_text
    except Exception:
        return source_code[node.start_byte:node.end_byte].splitlines()[0]


def process_python_assignment(node: Node, source_code: str) -> list[str]:
    """Filters Python assignments to extract uppercase configuration globals."""
    signatures = []
    left_node = node.child_by_field_name("left")
    
    if left_node and left_node.type == "identifier":
        var_name = source_code[left_node.start_byte:left_node.end_byte].strip()
        if var_name.isupper():
            signatures.append(f"{var_name} = ...")
            
    elif left_node and left_node.type == "pattern_list":
        for child in left_node.children:
            if child.type == "identifier":
                var_name = source_code[child.start_byte:child.end_byte].strip()
                if var_name.isupper():
                    signatures.append(f"{var_name} = ...")
                    
    return signatures

# -----------------------------------------------------------------------------
# SIGNATURE EXTRACTION ORCHESTRATOR
# -----------------------------------------------------------------------------

def extract_signatures(file_path: str, extension: str) -> str:
    """Parses a target source file and extracts its isolation context mapping layout."""
    if extension not in LANGS:
        return ""

    if not os.path.exists(file_path):
        return ""

    with open(file_path, "r", encoding="utf-8", errors="replace") as f:
        source_code = f.read()

    lang_config = LANGS[extension]
    
    parser = Parser(lang_config["lang_obj"])
    tree = parser.parse(bytes(source_code, "utf-8"))

    query = Query(lang_config["lang_obj"], lang_config["query"])
    # Fixed constructor assignment
    cursor = QueryCursor(query)
    captures_dict = cursor.captures(tree.root_node)

    processed_nodes = set()
    output_lines = [f"--- File: {file_path} ---"]

    # Flatten and physically sort nodes relative to line arrangement
    flat_captures = []
    for capture_name, nodes in captures_dict.items():
        for node in nodes:
            flat_captures.append((node, capture_name))
    flat_captures.sort(key=lambda x: x[0].start_byte)

    for node, capture_name in flat_captures:
        ancestor_processed = False
        curr_parent = node.parent
        while curr_parent:
            if curr_parent.type in ("class_definition", "class_declaration", "function_definition", "method_definition"):
                break
            if curr_parent in processed_nodes:
                ancestor_processed = True
                break
            curr_parent = curr_parent.parent

        if ancestor_processed:
            continue

        if extension == ".py" and capture_name == "global.assign":
            if node.parent and node.parent.type == "module":
                lines = process_python_assignment(node, source_code)
                for line in lines:
                    output_lines.append(line)
                processed_nodes.add(node)
                
        elif extension == ".js" and capture_name == "var.root":
            grandparent = node.parent.parent if node.parent else None
            if grandparent and grandparent.type == "program":
                var_name = source_code[node.child_by_field_name("name").start_byte:node.child_by_field_name("name").end_byte]
                value_node = node.child_by_field_name("value")
                if value_node and value_node.type in ("arrow_function", "function_expression"):
                    sig = reconstruct_node(value_node, source_code, "func.root", extension)
                    output_lines.append(f"const {var_name} = {sig}")
                else:
                    output_lines.append(f"const {var_name} = ...;")
                processed_nodes.add(node)
                
        else:
            sig = reconstruct_node(node, source_code, capture_name, extension)
            indent = ""
            if node.parent and node.parent.type in ("class_definition", "class_declaration", "class_body"):
                indent = "  "
            
            output_lines.append(f"{indent}{sig}")
            processed_nodes.add(node)

    if len(output_lines) <= 1:
        return ""

    if extension == ".js" and any("class " in line for line in output_lines):
        if not output_lines[-1].strip() == "}":
            output_lines.append("}")

    return "\n".join(output_lines)