import os
import sys

# Ensure project root is on the path so parser_engine can be imported
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from parser_engine import extract_signatures

# -----------------------------------------------------------------------------
# TEST FIXTURES CONTEXT GENERATION
# -----------------------------------------------------------------------------

PYTHON_TEST_CODE = """\"\"\"
System Architecture Core Module v2.4
This global docstring must be preserved by the engine.
\"\"\"
import os
import sys

# Core Configuration Targets (Should be extracted as uppercase globals)
MAX_USERS = 5000
DEFAULT_TIMEOUT = 30
IS_PRODUCTION = False

# Non-uppercase assignment configurations (Should be bypassed by engine)
database_url = "postgresql://localhost:5432/db"
retry_count = 3

class UserManager:
    \"\"\"Class internal docstring (Ignored by structural body boundary filter)\"\"\"
    
    def __init__(self, repo):
        self.repo = repo
        self.initialized = True

    def delete_system_user(self, user_id: int) -> bool:
        \"\"\"Internal method docstring (Ignored)\"\"\"
        if not self.initialized:
            raise RuntimeError("Engine offline")
        print(f"Purging user: {user_id}")
        return True

def global_utility_worker():
    # Internal variables inside global scope block (Should be bypassed)
    LOCAL_UTILITY_VAL = 99
    return LOCAL_UTILITY_VAL
"""

JAVASCRIPT_TEST_CODE = """// Global Module Imports
import { DB } from './db.js';
export const config = {};

// Bug 1 & 2 Test: Overlapping variable/arrow function bindings and multi-line formatting
const computeMetrics = (
    rawData, 
    factor = 1.5
) => {
    const internalMultiplier = 42;
    return rawData.map(x => x * factor * internalMultiplier);
};

// Fixed Comment Token: Standard JavaScript slashes protect AST mapping boundaries
const doubleValue = (x) => x * 2;

// Multi-variable expression declaration layout
const alpha = 1, beta = 2, gamma = 3;

class Box {
    constructor(width, height) {
        this.width = width;
        this.height = height;
    }

    area() {
        return this.width * this.height;
    }
}
"""

# -----------------------------------------------------------------------------
# EXECUTION HARNESS
# -----------------------------------------------------------------------------

def setup_and_execute_tests():
    # Declare mock file path locations
    py_fixture_path = "test_sample.py"
    js_fixture_path = "test_sample.js"

    # Write code strings down to disk
    with open(py_fixture_path, "w", encoding="utf-8") as f:
        f.write(PYTHON_TEST_CODE)
        
    with open(js_fixture_path, "w", encoding="utf-8") as f:
        f.write(JAVASCRIPT_TEST_CODE)

    print("=" * 60)
    print("EXECUTING TREE-SITTER STRUCTURAL PARSER EXTRACTION")
    print("=" * 60)

    try:
        # Run extraction loops
        py_output = extract_signatures(py_fixture_path, ".py")
        if py_output:
            print(py_output)
            
        print("=" * 60)
        
        js_output = extract_signatures(js_fixture_path, ".js")
        if js_output:
            print(js_output)
            
        print("=" * 60)

    finally:
        # Clean up temporary verification fixtures from workspace disk array
        for path in (py_fixture_path, js_fixture_path):
            if os.path.exists(path):
                os.remove(path)

if __name__ == "__main__":
    setup_and_execute_tests()