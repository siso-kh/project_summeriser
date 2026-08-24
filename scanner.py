import logging
import os
import json
import re
import pathspec

# ---------------------------------------------------------------------------
# LOGGING CONFIGURATION
# ---------------------------------------------------------------------------
logger = logging.getLogger("ai_repo_mapper")

# ---------------------------------------------------------------------------
# SECURITY CONSTANTS
# ---------------------------------------------------------------------------
DEFAULT_CONFIG = {"always_ignore": [".git", "node_modules", "venv"], "supported_extensions": [".py"]}

# Default security limits
DEFAULT_MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
DEFAULT_MAX_LINE_LENGTH = 10000

# Secret patterns to detect and redact
SECRET_PATTERNS = [
    r'(?:api[_-]?key|apikey)[\s]*[=:]\s*[\'"](.*?)[\'"]',
    r'(?:secret[_-]?key|secretkey)[\s]*[=:]\s*[\'"](.*?)[\'"]',
    r'(?:password|passwd|pwd)[\s]*[=:]\s*[\'"](.*?)[\'"]',
    r'(?:token)[\s]*[=:]\s*[\'"](.*?)[\'"]',
    r'(?:aws[_-]?access[_-]?key[_-]?id)[\s]*[=:]\s*[\'"](.*?)[\'"]',
    r'(?:aws[_-]?secret[_-]?access[_-]?key)[\s]*[=:]\s*[\'"](.*?)[\'"]',
    r'sk-[a-zA-Z0-9]{20,}',  # OpenAI-style API keys
]

# Binary file signatures (magic bytes)
BINARY_SIGNATURES = [
    b'\x00\x00\x00\x00',  # Null bytes
    b'\x89PNG',             # PNG
    b'\xff\xd8\xff',      # JPEG
    b'GIF87a',              # GIF
    b'GIF89a',              # GIF
    b'PK\x03\x04',         # ZIP/DOCX/XLSX
    b'%PDF',                # PDF
]


def is_safe_path(target_path: str, base_path: str) -> bool:
    """Check if target_path is within base_path (prevents path traversal)."""
    try:
        target = os.path.realpath(target_path)
        base = os.path.realpath(base_path)
        return target.startswith(base + os.sep) or target == base
    except (OSError, ValueError):
        return False


def is_symlink(path: str) -> bool:
    """Check if path is a symbolic link."""
    return os.path.islink(path)


def is_binary_file(file_path: str, check_bytes: int = 8192) -> bool:
    """Check if file is binary by reading first bytes."""
    try:
        with open(file_path, 'rb') as f:
            chunk = f.read(check_bytes)
        # Check for null bytes (strong indicator of binary)
        if b'\x00' in chunk:
            return True
        # Check for known binary signatures
        for sig in BINARY_SIGNATURES:
            if chunk.startswith(sig):
                return True
        return False
    except (OSError, IOError):
        return True  # Assume binary if can't read


def check_file_size(file_path: str, max_size: int = DEFAULT_MAX_FILE_SIZE) -> bool:
    """Check if file exceeds size limit. Returns True if safe."""
    try:
        size = os.path.getsize(file_path)
        return size <= max_size
    except OSError:
        return False


def detect_secrets(text: str) -> list[dict]:
    """Detect potential secrets in text. Returns list of findings."""
    findings = []
    for pattern in SECRET_PATTERNS:
        for match in re.finditer(pattern, text, re.IGNORECASE):
            findings.append({
                "type": "secret",
                "pattern": pattern[:50],
                "line": text[:match.start()].count('\n') + 1,
                "match": match.group()[:100] + "..." if len(match.group()) > 100 else match.group()
            })
    return findings


def redact_secrets(text: str) -> str:
    """Redact potential secrets in text."""
    for pattern in SECRET_PATTERNS:
        text = re.sub(pattern, lambda m: m.group().replace(m.group(1) if m.lastindex else m.group(), '[REDACTED]'), text, flags=re.IGNORECASE)
    return text


# ---------------------------------------------------------------------------
# CONFIG VALIDATION SCHEMA
# ---------------------------------------------------------------------------
REQUIRED_CONFIG_KEYS = {"always_ignore", "supported_extensions"}


def validate_config(config: dict) -> dict:
    """Validate config schema and return cleaned config."""
    if not isinstance(config, dict):
        logger.warning("config.json is not a JSON object — using defaults")
        return DEFAULT_CONFIG.copy()
    
    # Check required keys
    missing_keys = REQUIRED_CONFIG_KEYS - set(config.keys())
    if missing_keys:
        logger.warning(f"config.json missing keys: {missing_keys} — using defaults for missing")
        config = {**DEFAULT_CONFIG, **config}
    
    # Validate types
    if not isinstance(config.get("always_ignore"), list):
        logger.warning("config.json 'always_ignore' is not a list — using defaults")
        config["always_ignore"] = DEFAULT_CONFIG["always_ignore"]
    
    if not isinstance(config.get("supported_extensions"), list):
        logger.warning("config.json 'supported_extensions' is not a list — using defaults")
        config["supported_extensions"] = DEFAULT_CONFIG["supported_extensions"]
    
    # Validate extensions format (must start with .)
    cleaned_extensions = []
    for ext in config["supported_extensions"]:
        if isinstance(ext, str) and ext.startswith("."):
            cleaned_extensions.append(ext)
        else:
            logger.warning(f"Invalid extension format: {ext} — skipped")
    config["supported_extensions"] = cleaned_extensions if cleaned_extensions else DEFAULT_CONFIG["supported_extensions"]
    
    return config


def load_config() -> dict:
    """Loads configuration, defaulting to safe parameters if missing or invalid."""
    config_path = os.path.join(os.path.dirname(__file__), "config.json")
    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return validate_config(data)
        except (json.JSONDecodeError, ValueError) as e:
            logger.warning(f"Invalid config.json ({e}) — using defaults")
    return DEFAULT_CONFIG.copy()

def load_gitignore(repo_path: str) -> pathspec.PathSpec:
    """Compiles the gitignore pathspec for rule matching."""
    gitignore_path = os.path.join(repo_path, ".gitignore")
    if not os.path.exists(gitignore_path):
        return pathspec.PathSpec([]) 
    with open(gitignore_path, "r", encoding="utf-8") as f:
        return pathspec.PathSpec.from_lines('gitwildmatch', f)

def get_valid_files(repo_path: str, follow_symlinks: bool = False, max_file_size: int = None, skip_binary: bool = True) -> list[str]:
    """Traverses the repository, applying config exclusions and gitignore rules.
    
    Security features:
    - Path traversal protection
    - Symlink detection (skips by default)
    - File size limits
    - Binary file detection
    """
    # Validate base path
    repo_path = os.path.realpath(repo_path)
    
    if max_file_size is None:
        max_file_size = DEFAULT_MAX_FILE_SIZE
    
    config = load_config()
    
    # Using a set for directory lookups is O(1), improving traversal speed
    always_ignore = set(config.get("always_ignore", []))
    
    # endswith() requires a tuple
    supported_extensions = tuple(config.get("supported_extensions", []))
    
    spec = load_gitignore(repo_path)
    valid_files = []

    for root, dirs, files in os.walk(repo_path, followlinks=follow_symlinks):
        # Security: Skip symlinks unless explicitly allowed
        if not follow_symlinks:
            dirs[:] = [d for d in dirs if d not in always_ignore and not is_symlink(os.path.join(root, d))]
        else:
            dirs[:] = [d for d in dirs if d not in always_ignore]
        
        for file in files:
            if not file.endswith(supported_extensions):
                continue
                
            full_path = os.path.join(root, file)
            
            # Security: Path traversal check
            if not is_safe_path(full_path, repo_path):
                logger.warning(f"Security: Skipped path traversal attempt: {full_path}")
                continue
            
            # Security: Skip symlinks unless explicitly allowed
            if not follow_symlinks and is_symlink(full_path):
                continue
            
            # Security: File size check
            if not check_file_size(full_path, max_file_size):
                logger.info(f"Security: Skipped large file ({max_file_size // 1024}KB limit): {full_path}")
                continue
            
            # Security: Binary file check
            if skip_binary and is_binary_file(full_path):
                continue
            
            rel_path = os.path.relpath(full_path, repo_path)
            
            # CRITICAL FIX: Normalize path to POSIX standard for accurate gitignore matching
            posix_rel_path = rel_path.replace(os.sep, '/')
            
            if not spec.match_file(posix_rel_path):
                valid_files.append(full_path)
                
    # CRITICAL FIX: Guarantee deterministic order for optimal LLM context caching
    return sorted(valid_files)