"""Offline tests for integration/discord_draft_agent_connection.py (BridgeBot's side), with fake discord objects."""
import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace

import httpx
import pytest

import discord_draft_agent_connection as dc

CFG = {dc.ENABLED_FIELD: True, dc.REVIEW_CHANNEL_FIELD: "999", "monitored_channel_ids": ["10"], "staff_role_name": "Support Team"}


class FakeChannel:
    def __init__(self, id, history=(), parent_id=None, name="support"):
        self.id, self.parent_id, self.name, self._history = id, parent_id, name, list(history)

    async def history(self, limit, before):
        for m in reversed([m for m in self._history if m.id < before.id][-limit:]):
            yield m


def msg(id, content, channel, author_id=1, roles=(), bot=False, ref=None):
    author = SimpleNamespace(id=author_id, name=f"u{author_id}", display_name=f"User {author_id}", bot=bot,
                             roles=[SimpleNamespace(name=r) for r in roles])
    return SimpleNamespace(id=id, content=content, channel=channel, author=author, guild=SimpleNamespace(id=5),
                           created_at=datetime(2026, 12, 1, 10, id % 60, tzinfo=timezone.utc),
                           reference=SimpleNamespace(message_id=ref) if ref else None)


@pytest.fixture(autouse=True)
def env(monkeypatch):
    monkeypatch.setenv("DISCORD_DRAFT_AGENT_URL", "http://agent:8002/")
    monkeypatch.setenv("DISCORD_DRAFT_AGENT_ACCESS_KEY", "k")


def test_staff_role_matches_bridgebot_normalisation():
    ch = FakeChannel(10)
    assert dc.has_staff_role(msg(1, "x", ch, roles=["support-team"]).author, "Support Team")
    assert not dc.has_staff_role(msg(1, "x", ch, roles=["member"]).author, "Support Team")


def test_should_draft_rules():
    ch, thread, other = FakeChannel(10), FakeChannel(11, parent_id=10), FakeChannel(20)
    assert dc.should_draft(msg(1, "help?", ch), CFG, is_staff=False)
    assert dc.should_draft(msg(1, "help?", thread), CFG, is_staff=False)  # threads of a watched channel
    assert not dc.should_draft(msg(1, "help?", other), CFG, is_staff=False)
    assert not dc.should_draft(msg(1, "help?", ch), CFG, is_staff=True)
    assert not dc.should_draft(msg(1, "help?", ch, bot=True), CFG, is_staff=False)
    assert not dc.should_draft(msg(1, "help?", ch), {**CFG, dc.ENABLED_FIELD: False}, is_staff=False)
    assert not dc.should_draft(msg(1, "help?", ch), {**CFG, dc.REVIEW_CHANNEL_FIELD: ""}, is_staff=False)


def test_build_payload_order_staff_and_thread():
    thread = FakeChannel(11, parent_id=10)
    a = msg(1, "first", thread, author_id=7)
    b = msg(2, "staff says", thread, author_id=8, roles=["Support Team"], ref=1)
    thread._history = [a, b]
    trig = msg(3, "still stuck", thread, author_id=7)
    p = asyncio.run(dc.build_payload("inst", trig, "support team", model="claude-opus-5-5"))
    assert [m["id"] for m in p["messages"]] == ["1", "2", "3"]
    assert [m["author"]["is_staff"] for m in p["messages"]] == [False, True, False]
    assert p["messages"][1]["reference_id"] == "1" and p["messages"][0]["thread_id"] == "11"
    assert p["trigger_message_id"] == "3" and p["model"] == "claude-opus-5-5"
    p2 = asyncio.run(dc.build_payload("inst", trig, staff_ids={"7"}))
    assert [m["author"]["is_staff"] for m in p2["messages"]] == [True, False, True]


def _client(handler):
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def test_draft_sends_key_and_returns_result():
    seen = {}

    def handler(request):
        seen["url"], seen["key"] = str(request.url), request.headers.get("X-Access-Key")
        return httpx.Response(200, json={"status": "draft", "draft": {"reply": "hi"}})

    out = asyncio.run(dc.draft({"messages": []}, client=_client(handler)))
    assert out["status"] == "draft" and seen == {"url": "http://agent:8002/api/draft", "key": "k"}


@pytest.mark.parametrize("status,body,needle", [(401, {"detail": "no"}, "access key"), (502, {"detail": "boom"}, "boom"),
                                                (200, {"unexpected": True}, "unexpected")])
def test_draft_errors(status, body, needle):
    with pytest.raises(dc.DraftAgentError, match=needle):
        asyncio.run(dc.draft({}, client=_client(lambda r: httpx.Response(status, json=body))))


def test_draft_not_configured(monkeypatch):
    monkeypatch.delenv("DISCORD_DRAFT_AGENT_URL")
    with pytest.raises(dc.DraftAgentError, match="isn't configured"):
        asyncio.run(dc.draft({}))


RESULT = {"status": "draft", "run_id": "r1", "usage": {"input_tokens": 3, "output_tokens": 4},
          "trigger": {"id": "3", "content": "where are my tokens"}, "channel": {"id": "10"},
          "analysis": {"summary": "User claimed NIGHT"}, "draft": {"reply": "x" * 4500, "reason": "backed", "claims": []},
          "kb": {"results": [{"ref": "K1", "title": "Claiming NIGHT", "url": ""}]},
          "live": {"lookups": [{"ref": "L1", "intent": "token_receipts", "value": "addr1" + "q" * 50, "reply": "ok", "ok": True},
                               {"ref": "L2", "intent": "x", "value": "y", "reply": "", "ok": False}]}}


def test_review_view_and_format():
    view = dc.review_view(RESULT)
    assert [s["ref"] for s in view["live_sources"]] == ["L1"] and view["trigger_id"] == "3"
    msgs = dc.format_review(view, guild_id="5")
    assert all(len(m) <= dc.DISCORD_LIMIT for m in msgs) and len(msgs) >= 4
    assert "https://discord.com/channels/5/10/3" in msgs[0] and "KB K1" in msgs[-1]
    assert dc.usage(RESULT) == (3, 4)


def test_dispatcher_posts_review_and_dedupes(monkeypatch):
    posted, calls = [], []

    async def fake_draft(payload, model=None, client=None):
        calls.append(payload)
        await asyncio.sleep(0)
        return RESULT

    monkeypatch.setattr(dc, "draft", fake_draft)

    async def post(channel_id, messages):
        posted.append((channel_id, messages))

    async def go():
        ch = FakeChannel(10)
        trig = msg(3, "where are my tokens", ch)
        d = dc.DraftDispatcher()
        t1 = d.submit(trig, "inst", CFG, post)
        assert d.submit(trig, "inst", CFG, post) is None  # same trigger already running
        await t1

    asyncio.run(go())
    assert len(calls) == 1 and posted and posted[0][0] == "999"


def test_dispatcher_skipped_posts_nothing(monkeypatch):
    async def fake_draft(payload, model=None, client=None):
        return {**RESULT, "status": "skipped", "draft": {"reason": "staff answered"}}

    monkeypatch.setattr(dc, "draft", fake_draft)
    posted = []

    async def post(channel_id, messages):
        posted.append(messages)

    async def go():
        await dc.DraftDispatcher().submit(msg(3, "thanks", FakeChannel(10)), "inst", CFG, post)

    asyncio.run(go())
    assert posted == []
