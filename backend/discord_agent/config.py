import os

DEFAULT_MODEL = "claude-sonnet-5-5"
MODELS = ["claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5"]
NEEDS_REVIEW = "Needs agent review"
MAX_LOOKUPS = 3
CONVERSATION_GAP_MINUTES = 15


def kb_database_url() -> str:
    """Read-only ParadeDB URL (BridgeBot's KB). Empty means the bundled mock KB."""
    return (os.environ.get("KB_DATABASE_URL") or "").strip()


def gridscan_url() -> str:
    """GridScan API agent base URL. Empty means the mock agent."""
    return (os.environ.get("GRIDSCAN_AGENT_URL") or "").strip().rstrip("/")


def gridscan_token() -> str:
    return (os.environ.get("GRIDSCAN_AGENT_TOKEN") or "").strip()


def access_key() -> str:
    """Optional shared key BridgeBot sends as X-Access-Key. Empty disables the check."""
    return (os.environ.get("DRAFT_AGENT_ACCESS_KEY") or "").strip()
