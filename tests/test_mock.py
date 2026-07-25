import os

# Should be captured: Uppercase global assignment
PROJECT_ROOT = os.path.dirname(__file__)

# Should be ignored: Lowercase assignment
local_cache = {}

class DatabaseConnector:
    """Handles connections to the primary SQL database."""
    
    def __init__(self, host: str):
        self.host = host
        
    def connect(self) -> bool:
        """
        Establishes the connection.
        This multi-line text should be truncated by the parser to just the first line.
        """
        return True

def standalone_helper():
    """A global utility function."""
    pass