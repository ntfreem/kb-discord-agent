"""Discord Draft Agent connection for BridgeBot (drop into discord-pro/backend/).

Mirrors ticket_agent_connection.py: BridgeBot sends a Discord conversation to the separate draft agent and
gets back a reviewed draft, or "Needs agent review", or a skip.

Env (server operator): DISCORD_DRAFT_AGENT_URL (e.g. http://127.0.0.1:8002), DISCORD_DRAFT_AGENT_ACCESS_KEY (optional).
"""
from __future__ import annotations

import os
from typing import Any, Dict, List, Optional

import httpx

DEFAULT_NAME = "Discord Draft Agent"
DRAFT_TIMEOUT = 300.0
NEEDS_REVIEW = "Needs agent review"


class DraftAgentError(Exception):
    pass


def agent_url() -> str:
    return (os.environ.get("DISCORD_DRAFT_AGENT_URL") or "").strip().rstrip("/")


def _headers() -> Dict[str, str]:
    key = (os.environ.get("DISCORD_DRAFT_AGENT_ACCESS_KEY") or "").strip()
    return {"X-Access-Key": key} if key else {}


def message_payload(message, staff_role_name: str = "") -> Dict[str, Any]:
    """One discord.py Message in the agent's shape."""
    roles = [r.name.lower() for r in getattr(message.author, "roles", []) or []]
    ref = getattr(message, "reference", None)
    channel = message.channel
    return {
        "id": str(message.id),
        "author": {"id": str(message.author.id), "name": message.author.display_name, "bot": message.author.bot,
                   "is_staff": bool(staff_role_name) and staff_role_name.lower() in roles},
        "content": message.content or "",
        "created_at": message.created_at.isoformat(),
        "reference_id": str(ref.message_id) if ref and ref.message_id else None,
        "thread_id": str(channel.id) if getattr(channel, "parent_id", None) else None,
    }


async def build_payload(instance_id: str, trigger, staff_role_name: str = "", limit: int = 40) -> Dict[str, Any]:
    """The trigger plus recent history from the same channel or thread."""
    history: List = [m async for m in trigger.channel.history(limit=limit, before=trigger)]
    messages = [message_payload(m, staff_role_name) for m in reversed(history)] + [message_payload(trigger, staff_role_name)]
    return {"instance_id": instance_id, "guild_id": str(trigger.guild.id) if trigger.guild else None,
            "channel_id": str(trigger.channel.id), "channel_name": getattr(trigger.channel, "name", ""),
            "trigger_message_id": str(trigger.id), "messages": messages}


async def draft(payload: Dict[str, Any], model: Optional[str] = None) -> Dict[str, Any]:
    url = agent_url()
    if not url:
        raise DraftAgentError(f"{DEFAULT_NAME} isn't configured (DISCORD_DRAFT_AGENT_URL).")
    body = {**payload, **({"model": model} if model else {})}
    try:
        async with httpx.AsyncClient(timeout=DRAFT_TIMEOUT) as client:
            r = await client.post(f"{url}/api/draft", json=body, headers=_headers())
    except httpx.HTTPError as e:
        raise DraftAgentError(f"{DEFAULT_NAME} isn't reachable: {type(e).__name__}.") from e
    if r.status_code >= 400:
        raise DraftAgentError(f"{DEFAULT_NAME} error {r.status_code}: {r.text[:300]}")
    return r.json()


def review_view(result: Dict[str, Any]) -> Dict[str, Any]:
    """What a reviewer needs: status, trigger, summary, reply and the two kinds of sources."""
    d = result.get("draft") or {}
    return {
        "status": result.get("status"),
        "trigger": (result.get("trigger") or {}).get("content", ""),
        "summary": (result.get("analysis") or {}).get("summary", ""),
        "reply": d.get("reply") or NEEDS_REVIEW,
        "reason": d.get("reason", ""),
        "kb_sources": [{"ref": k["ref"], "title": k["title"], "url": k.get("url")} for k in (result.get("kb") or {}).get("results", [])],
        "live_sources": [{"ref": l["ref"], "intent": l["intent"], "value": l["value"], "reply": l["reply"]}
                         for l in (result.get("live") or {}).get("lookups", []) if l.get("ok")],
        "claims": d.get("claims", []),
    }
