try:
    import tiktoken
except ImportError:
    tiktoken = None

def estimate_tokens(text_content: str) -> int:
    """
    Calculates the exact token footprint of the generated mapping.
    Uses 'cl100k_base' (Standard for GPT-4/Claude 3) if available.
    Falls back to a standard heuristic (1 token ≈ 4 chars) if tiktoken is missing.
    """
    if not text_content:
        return 0
        
    if tiktoken:
        # cl100k_base is the standard encoding for modern frontier models
        encoding = tiktoken.get_encoding("cl100k_base")
        # Disabling allowed_special prevents crashing on string literals that look like endoftext tokens
        return len(encoding.encode(text_content, allowed_special="all"))
    else:
        # Fallback heuristic: roughly 4 characters per token in dense code
        return len(text_content) // 4

def format_token_count(token_count: int) -> str:
    """Returns a cleanly formatted string for the token metric."""
    if token_count < 1000:
        return f"{token_count} Tokens"
    elif token_count < 1000000:
        return f"{token_count / 1000:.1f}k Tokens"
    else:
        return f"{token_count / 1000000:.2f}M Tokens"