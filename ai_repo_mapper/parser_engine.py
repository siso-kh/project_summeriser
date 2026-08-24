import os
from tree_sitter import Language, Parser, Node, Query, QueryCursor
import tree_sitter_python as tspython
import tree_sitter_javascript as tsjavascript
import tree_sitter_typescript as tstypescript
import tree_sitter_go as tsgo
import tree_sitter_html as tshtml

# -----------------------------------------------------------------------------
# TREE-SITTER LANGUAGE CONFIGURATION
# -----------------------------------------------------------------------------

PY_LANG = Language(tspython.language())
JS_LANG = Language(tsjavascript.language())
TS_LANG = Language(tstypescript.language_typescript())
GO_LANG = Language(tsgo.language())
HTML_LANG = Language(tshtml.language())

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
        """
    },
    ".ts": {
        "lang_obj": TS_LANG,
        "query": """
            (class_declaration) @class.root
            (interface_declaration) @interface.root
            (type_alias_declaration) @type.root
            (function_declaration) @func.root
            (method_definition) @func.root
            (variable_declarator) @var.root
        """
    },
    ".go": {
        "lang_obj": GO_LANG,
        "query": """
            (function_declaration) @func.root
            (method_declaration) @func.root
            (type_declaration) @type.root
        """
    },
    ".html": {
        "lang_obj": HTML_LANG,
        "query": """
            (script_element) @html.script
            (style_element) @html.style
        """
    }
}

# -----------------------------------------------------------------------------
# AST NODE RECONSTRUCTION ENGINE
# -----------------------------------------------------------------------------

def reconstruct_node(node: Node, source_code: str, capture_type: str, lang: str) -> str:
    """Extracts a clean signature layout from an AST node with byte-offset precision."""
    try:
        start_byte = node.start_byte
        end_byte = node.end_byte
        
        # Trim bodies for block-level structures to keep context concise
        if capture_type in ("class.root", "func.root", "interface.root", "type.root"):
            body_node = node.child_by_field_name("body")
            if body_node:
                end_byte = body_node.start_byte

        raw_bytes = source_code.encode("utf-8")[start_byte:end_byte]
        raw_text = raw_bytes.decode("utf-8", errors="replace").strip()

        if lang == ".py":
            # Docstring extraction for Python
            if capture_type == "func.root":
                body_node = node.child_by_field_name("body")
                if body_node and len(body_node.children) > 0:
                    first_expr = body_node.children[0]
                    if first_expr.type == "expression_statement":
                        string_node = first_expr.child(0)
                        if string_node and string_node.type == "string":
                            doc_bytes = source_code.encode("utf-8")[string_node.start_byte:string_node.end_byte]
                            doc_text = doc_bytes.decode("utf-8", errors="replace").strip()
                            return f"{raw_text} {doc_text.splitlines()[0]}"
            return raw_text

        elif lang in (".js", ".ts"):
            if capture_type in ("class.root", "interface.root"):
                return f"{raw_text} {{"
            return f"{raw_text} {{ ... }}"

        elif lang == ".go":
            first_line = raw_text.splitlines()[0]
            return first_line if first_line.endswith("{") else f"{first_line} {{ ... }}"

        elif lang == ".html":
            tag_name = capture_type.split(".")[1]
            return f"<{tag_name} block> ... </{tag_name}>"

        return raw_text
    except Exception:
        return source_code.encode("utf-8")[node.start_byte:node.end_byte].decode("utf-8", errors="replace").splitlines()[0]


def process_python_assignment(node: Node, source_code: str) -> list[str]:
    """Filters Python assignments to extract uppercase configuration globals."""
    signatures = []
    left_node = node.child_by_field_name("left")
    
    def is_upper_id(n):
        if n and n.type == "identifier":
            val = source_code.encode("utf-8")[n.start_byte:n.end_byte].decode("utf-8").strip()
            return val.isupper(), val
        return False, ""

    is_upper, name = is_upper_id(left_node)
    if is_upper:
        signatures.append(f"{name} = ...")
    elif left_node and left_node.type == "pattern_list":
        for child in left_node.children:
            is_u, n = is_upper_id(child)
            if is_u: 
                signatures.append(f"{n} = ...")
                    
    return signatures

# -----------------------------------------------------------------------------
# SIGNATURE EXTRACTION ORCHESTRATOR
# -----------------------------------------------------------------------------

def extract_signatures(file_path: str, extension: str) -> str:
    """Parses source file and extracts isolation context mapping layout."""
    if extension not in LANGS or not os.path.exists(file_path):
        return ""

    with open(file_path, "r", encoding="utf-8", errors="replace") as f:
        source_code = f.read()

    lang_config = LANGS[extension]
    parser = Parser(lang_config["lang_obj"])
    tree = parser.parse(bytes(source_code, "utf-8"))
    query = Query(lang_config["lang_obj"], lang_config["query"])
    cursor = QueryCursor(query)
    captures_dict = cursor.captures(tree.root_node)

    processed_nodes = set()
    output_lines = [f"--- File: {file_path} ---"]

    flat_captures = sorted([(n, c) for c, nodes in captures_dict.items() for n in nodes], key=lambda x: x[0].start_byte)

    for node, capture_name in flat_captures:
        # Prevent nested node processing
        curr_parent = node.parent
        skip = False
        while curr_parent:
            if curr_parent in processed_nodes:
                # If an ancestor function was processed, skip any nested definitions inside it
                if curr_parent.type in ("function_definition", "method_definition", "function_declaration", "arrow_function"):
                    skip = True
                    break
            # Stop climbing at class boundaries so we don't accidentally skip valid class methods
            if curr_parent.type in ("class_definition", "class_declaration", "interface_declaration"):
                break
            curr_parent = curr_parent.parent
        if skip: 
            continue

        if extension == ".py" and capture_name == "global.assign":
            for line in process_python_assignment(node, source_code):
                output_lines.append(line)
            processed_nodes.add(node)
                
        elif extension in (".js", ".ts") and capture_name == "var.root":
            temp_node = node.parent
            is_global = False
            while temp_node:
                if temp_node.type == "program":
                    is_global = True
                    break
                if temp_node.type in ("statement_block", "class_body", "function_declaration", "arrow_function"):
                    break
                temp_node = temp_node.parent

            if is_global:
                name_node = node.child_by_field_name("name")
                if name_node:
                    n = source_code.encode("utf-8")[name_node.start_byte:name_node.end_byte].decode("utf-8")
                    val_node = node.child_by_field_name("value")
                    sig = reconstruct_node(val_node, source_code, "func.root", extension) if val_node and val_node.type in ("arrow_function", "function_expression") else "..."
                    output_lines.append(f"const {n} = {sig}")
                processed_nodes.add(node)
        else:
            # Climb the tree safely to determine class method indentation
            indent = ""
            temp_node = node.parent
            while temp_node and temp_node.type not in ("module", "program"):
                if temp_node.type in ("class_definition", "class_declaration", "interface_declaration", "class_body"):
                    indent = "  "
                    break
                temp_node = temp_node.parent
            
            output_lines.append(f"{indent}{reconstruct_node(node, source_code, capture_name, extension)}")
            processed_nodes.add(node)

    return "\n".join(output_lines) if len(output_lines) > 1 else ""

def extract_specific_symbols(file_path: str, extension: str, target_symbols: set[str]) -> str:
    """Parses a file and returns ONLY the source code of functions/classes matching target_symbols."""
    if not os.path.exists(file_path) or not target_symbols:
        return ""

    try:
        # Read the file normally to normalize line endings
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            source_code = f.read()
            
        # CRITICAL FIX: Convert to a raw byte array for accurate Tree-sitter slicing
        source_bytes = source_code.encode("utf-8")
    except Exception:
        return ""

    lang_entry = LANGS.get(extension)
    if not lang_entry:
        return ""

    actual_lang_obj = lang_entry.get("lang_obj") if isinstance(lang_entry, dict) else lang_entry
    if not actual_lang_obj:
        return ""

    try:
        parser = Parser(actual_lang_obj)
    except (TypeError, ValueError):
        parser = Parser()
        parser.set_language(actual_lang_obj)

    # Parse the byte array
    tree = parser.parse(source_bytes)
    extracted_blocks = []

    def traverse(node):
        if node.type in {"function_definition", "class_definition", "method_definition", "function_declaration", "type_declaration"}:
            name_node = node.child_by_field_name("name")
            if not name_node:
                for child in node.children:
                    if child.type == "identifier":
                        name_node = child
                        break
            
            if name_node:
                # Slice the BYTE array, then decode back to string
                symbol_name = source_bytes[name_node.start_byte:name_node.end_byte].decode("utf-8", errors="ignore")
                
                if symbol_name in target_symbols:
                    block_text = source_bytes[node.start_byte:node.end_byte].decode("utf-8", errors="ignore")
                    extracted_blocks.append(f"// --- Extracted Symbol: {symbol_name} ---\n{block_text}\n")
                    return # Stop traversing inside the matched function

        for child in node.children:
            traverse(child)

    traverse(tree.root_node)
    return "\n".join(extracted_blocks)