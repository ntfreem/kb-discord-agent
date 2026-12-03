"""Offline test setup: env the server needs at import, and the backend dir on sys.path."""
import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND.parent / "integration"))

# Motor connects lazily, so these never touch a database in the offline tests (they use dry_run).
os.environ.setdefault("MONGO_URL", "mongodb://127.0.0.1:1")
os.environ.setdefault("DB_NAME", "draft_agent_test")
