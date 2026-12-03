"""Normalise BridgeBot's Discord messages and keep only the conversation the trigger belongs to."""
import re
from datetime import datetime, timedelta, timezone

from .config import CONVERSATION_GAP_MINUTES

_MENTION_RE = re.compile(r"<@!?(\d+)>")


class TriggerNotFound(ValueError):
    pass


def _ts(v) -> datetime:
    if not v:
        return datetime.min.replace(tzinfo=timezone.utc)
    d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def role(m: dict) -> str:
    if m.get("is_bot"):
        return "bot"
    return "staff" if m.get("is_staff") else "user"


def normalise(raw: dict) -> dict:
    author = raw.get("author") or {}
    return {
        "id": str(raw.get("id")),
        "author_id": str(raw.get("author_id") or author.get("id") or ""),
        "author_name": raw.get("author_name") or author.get("name") or author.get("username") or "unknown",
        "is_bot": bool(raw.get("is_bot", author.get("bot", False))),
        "is_staff": bool(raw.get("is_staff", author.get("is_staff", False))),
        "content": raw.get("content") or "",
        "created_at": raw.get("created_at") or raw.get("timestamp") or "",
        "reference_id": str(raw.get("reference_id") or raw.get("reply_to") or "") or None,
        "thread_id": str(raw.get("thread_id") or "") or None,
    }


class _UF:
    def __init__(self, ids):
        self.p = {i: i for i in ids}

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        self.p[self.find(a)] = self.find(b)


def segment(raw_messages: list[dict], trigger_id: str) -> dict:
    """Split by thread first, then by reply chains, mentions and same-author continuations."""
    msgs = sorted((normalise(m) for m in raw_messages), key=lambda m: _ts(m["created_at"]))
    by_id = {m["id"]: m for m in msgs}
    trigger = by_id.get(str(trigger_id))
    if not trigger:
        raise TriggerNotFound(f"trigger_message_id {trigger_id} is not in messages")

    excluded = []
    scope = []
    for m in msgs:
        if m["thread_id"] == trigger["thread_id"]:
            scope.append(m)
        else:
            excluded.append({**m, "reason": "different thread" if m["thread_id"] else "main channel, trigger is in a thread"})

    links: dict[str, str] = {}
    if trigger["thread_id"]:
        included = scope
        boundary = "thread"
    else:
        uf = _UF([m["id"] for m in scope])
        ids = set(uf.p)
        gap = timedelta(minutes=CONVERSATION_GAP_MINUTES)
        last_by_author: dict[str, dict] = {}
        for m in scope:
            if m["reference_id"] in ids:
                uf.union(m["id"], m["reference_id"])
                links[m["id"]] = f"reply to {m['reference_id']}"
            else:
                mentioned = [last_by_author[a] for a in _MENTION_RE.findall(m["content"]) if a in last_by_author]
                prev = last_by_author.get(m["author_id"])
                if mentioned:
                    uf.union(m["id"], mentioned[-1]["id"])
                    links[m["id"]] = f"mentions {mentioned[-1]['author_name']}"
                elif prev and not m["reference_id"] and _ts(m["created_at"]) - _ts(prev["created_at"]) <= gap:
                    uf.union(m["id"], prev["id"])
                    links[m["id"]] = "same author, continued"
            last_by_author[m["author_id"]] = m
        root = uf.find(trigger["id"])
        included = [m for m in scope if uf.find(m["id"]) == root]
        excluded += [{**m, "reason": "separate reply chain / unrelated"} for m in scope if uf.find(m["id"]) != root]
        boundary = "reply chain"

    for i, m in enumerate(included, 1):
        m["ref"] = f"m{i}"
        m["role"] = role(m)
        m["link"] = links.get(m["id"], "")
        m["is_trigger"] = m["id"] == trigger["id"]
    excluded.sort(key=lambda m: _ts(m["created_at"]))
    return {"trigger": trigger, "included": included, "excluded": excluded, "boundary": boundary}


def transcript(included: list[dict]) -> str:
    lines = []
    ref_of = {m["id"]: m["ref"] for m in included}
    for m in included:
        tag = f" (reply to {ref_of[m['reference_id']]})" if m["reference_id"] in ref_of else ""
        trig = "  <== TRIGGER" if m["is_trigger"] else ""
        lines.append(f"[{m['ref']}] {m['created_at']} {m['author_name']} [{m['role']}]{tag}{trig}:\n{m['content']}")
    return "\n\n".join(lines)
