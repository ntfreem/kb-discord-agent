import os

DEFAULT_MODEL = "claude-sonnet-5-5"
MODELS = ["claude-haiku-5-5", "claude-sonnet-5-5", "claude-opus-5-5"]
NEEDS_REVIEW = "Needs agent review"
MAX_LOOKUPS = 3
CONVERSATION_GAP_MINUTES = 15
# Same embedding model and similarity floor BridgeBot uses to fill knowledge_chunks.embedding.
KB_EMBED_MODEL = "BAAI/bge-small-en-v1.5"


def _float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name) or default)
    except ValueError:
        return default


def anthropic_api_key() -> str:
    """The one Anthropic key the agent uses for every model call."""
    return (os.environ.get("ANTHROPIC_API_KEY") or "").strip()


def default_model() -> str:
    model = (os.environ.get("DRAFT_AGENT_MODEL") or "").strip()
    return model if model in MODELS else DEFAULT_MODEL


def llm_timeout() -> float:
    """Seconds per Claude call (the SDK retries twice on top)."""
    return _float("LLM_TIMEOUT_SECONDS", 120.0)


def kb_database_url() -> str:
    """Read-only ParadeDB URL (BridgeBot's KB). Empty means the bundled mock KB."""
    return (os.environ.get("KB_DATABASE_URL") or "").strip()


def kb_min_similarity() -> float:
    """Vector matches below this cosine similarity are ignored (BridgeBot's KB_MIN_SIMILARITY)."""
    return _float("KB_MIN_SIMILARITY", 0.52)


def kb_embed_cache() -> str:
    return (os.environ.get("KB_EMBED_CACHE") or "").strip()


def gridscan_url() -> str:
    """GridScan API agent base URL. Empty means the mock agent."""
    return (os.environ.get("GRIDSCAN_AGENT_URL") or "").strip().rstrip("/")


def gridscan_token() -> str:
    return (os.environ.get("GRIDSCAN_AGENT_TOKEN") or "").strip()


def gridscan_timeout() -> float:
    """Seconds per live lookup; lookups run in parallel."""
    return _float("GRIDSCAN_TIMEOUT_SECONDS", 90.0)


def access_key() -> str:
    """Shared key BridgeBot sends as X-Access-Key. Empty disables the check (local testing only)."""
    return (os.environ.get("DRAFT_AGENT_ACCESS_KEY") or "").strip()
