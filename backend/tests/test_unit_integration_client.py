"""Offline tests for integration/discord_draft_agent_connection.py (BridgeBot's side), with fake discord objects."""
import asyncio
from datetime import datetime, timezone
from types import SimpleNamespace

import httpx
import pytest

import discord_draft_agent_connection as dc

CFG = {dc.ENABLED_FIELD: True, "monitored_channel_ids": ["10"], "staff_role_name": "Support Team"}


class FakeChannel:
    def __init__(self, id, history=(), parent_id=None, name="support"):
        self.id, self.parent_id, self.name, self._history = id, parent_id, name, list(history)

    async def history(self, limit, before=None, after=None, oldest_first=None):
        if after is not None:
            for m in [m for m in self._history if m.id > after.id][:limit]:
                yield m
            return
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
    assert dc.should_draft(msg(1, "help?", other), {**CFG, "monitored_channel_ids": []}, is_staff=False)  # none listed = all



def test_hold_replies_needs_drafting_on():
    assert dc.hold_replies({**CFG, dc.HOLD_FIELD: True})
    assert not dc.hold_replies(CFG)
    assert not dc.hold_replies({**CFG, dc.ENABLED_FIELD: False, dc.HOLD_FIELD: True})


def test_answer_after_skip_only_for_held_skips():
    held = {**CFG, dc.HOLD_FIELD: True}
    greeting = {"status": "skipped", "analysis": {"decision": "skip", "staff_answered": False}}
    assert dc.answer_after_skip(greeting, held)
    assert not dc.answer_after_skip(greeting, CFG)  # not held: the bot already replied
    assert not dc.answer_after_skip({"status": "skipped", "analysis": {"staff_answered": True}}, held)
    assert not dc.answer_after_skip({"status": "draft"}, held)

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


def _fake_agent(monkeypatch, result=RESULT, calls=None):
    async def fake_draft(payload, model=None, client=None):
        if calls is not None:
            calls.append(payload)
        return result
    monkeypatch.setattr(dc, "draft", fake_draft)


def test_dispatcher_debounces_a_burst(monkeypatch):
    calls, results = [], []
    _fake_agent(monkeypatch, calls=calls)

    async def on_result(result, trigger):
        results.append(trigger.id)

    async def go():
        ch = FakeChannel(10)
        d = dc.DraftDispatcher(debounce=0.05)
        first = d.submit(msg(3, "hi", ch), "inst", CFG, on_result)
        d.submit(msg(4, "my tokens are missing", ch), "inst", CFG, on_result)
        other = d.submit(msg(5, "unrelated", ch, author_id=2), "inst", CFG, on_result)  # another member
        await asyncio.sleep(0.2)
        assert first.cancelled() or first.done()
        await other

    asyncio.run(go())
    assert sorted(results) == [4, 5] and len(calls) == 2


def test_dispatcher_swallows_agent_errors(monkeypatch):
    async def failing(payload, model=None, client=None):
        raise dc.DraftAgentError("down")
    monkeypatch.setattr(dc, "draft", failing)
    seen = []

    async def on_result(result, trigger):
        seen.append(result)

    async def go():
        await dc.DraftDispatcher(debounce=0).submit(msg(3, "help", FakeChannel(10)), "inst", CFG, on_result)

    asyncio.run(go())
    assert seen == []


# ---------- review store ----------

mongomock_motor = pytest.importorskip("mongomock_motor")


def _result(trigger_id, author_id="7", status="draft", reply="Hi there"):
    return {**RESULT, "status": status, "channel": {"id": "10", "name": "support", "guild_id": "5"},
            "trigger": {"id": trigger_id, "author_id": author_id, "author_name": "Mira", "content": "where are my tokens",
                        "created_at": "2026-12-01T10:00:00Z"},
            "conversation": {"included": [{"id": trigger_id, "ref": "m1", "author_name": "Mira", "role": "user",
                                           "content": "where are my tokens", "is_trigger": True}], "excluded": [{}, {}]},
            "draft": {"status": status, "reply": reply if status == "draft" else "Needs agent review", "reason": "r", "claims": []}}


def _store():
    return dc.DraftStore(mongomock_motor.AsyncMongoMockClient()["bb"][dc.DRAFTS_COLLECTION])


def test_store_save_list_and_supersede():
    async def go():
        st = _store()
        assert await st.save("inst", {**_result("1"), "status": "skipped"}) is None
        a = await st.save("inst", _result("1"), jump_url="https://discord.com/channels/5/10/1")
        assert a["state"] == "pending" and a["draft_reply"] == "Hi there" and a["excluded_count"] == 2
        assert a["kb_sources"][0]["title"] == "Claiming NIGHT" and [l["ref"] for l in a["live_sources"]] == ["L1"]
        await st.save("inst", _result("2", author_id="8", status="needs_review"))  # another member
        await st.save("inst", _result("3"))  # same member, newer message
        pending = await st.list("inst", "pending")
        assert {d["id"] for d in pending} == {"inst:3", "inst:2"}
        old = await st.get("inst", "inst:1")
        assert old["state"] == "dismissed" and old["dismiss_reason"] == dc.SUPERSEDED
        assert (await st.get("inst", "inst:2"))["draft_reply"] == ""  # Needs agent review has no reply
        assert await st.counts("inst") == {"pending": 2, "posted": 0, "dismissed": 1}
        assert await st.list("other", "pending") == []
    asyncio.run(go())


def test_store_post_flow_is_claimed_once():
    async def go():
        st = _store()
        await st.save("inst", _result("1"))
        assert await st.claim_for_post("inst", "inst:1", "ana") is not None
        assert await st.claim_for_post("inst", "inst:1", "bo") is None  # already being posted
        await st.release("inst", "inst:1")
        assert await st.claim_for_post("inst", "inst:1", "bo") is not None
        done = await st.mark_posted("inst", "inst:1", "bo", "Hi there, edited", "555")
        assert done["state"] == "posted" and done["edited"] is True and done["posted_message_id"] == "555"
        assert await st.dismiss("inst", "inst:1", "bo") and (await st.get("inst", "inst:1"))["state"] == "posted"
    asyncio.run(go())


def test_store_dismiss_restore_staff_reply_and_regenerate():
    async def go():
        st = _store()
        await st.save("inst", _result("1"))
        await st.note_staff_reply("inst", "10")
        assert (await st.get("inst", "inst:1"))["staff_replied_at"]
        d = await st.dismiss("inst", "inst:1", "ana", "answered in voice")
        assert d["state"] == "dismissed" and d["dismissed_by"] == "ana"
        assert (await st.restore("inst", "inst:1"))["state"] == "pending"
        r = await st.replace_result("inst", "inst:1", _result("1", reply="Better reply"))
        assert r["draft_reply"] == "Better reply" and r["regenerate_note"] == ""
        r = await st.replace_result("inst", "inst:1", {"status": "skipped", "draft": {"reason": "staff answered"}})
        assert r["draft_reply"] == "Better reply" and "staff answered" in r["regenerate_note"]
        assert dc.detail_view(r)["id"] == "inst:1"
    asyncio.run(go())


def test_store_retarget_moves_the_draft_even_on_skip():
    async def go():
        st = _store()
        await st.save("inst", _result("1"), jump_url="https://discord.com/channels/5/10/1")
        await st.note_staff_reply("inst", "10")
        r = await st.replace_result("inst", "inst:1", _result("4", reply="About your new question"), retarget=True,
                                    jump_url="https://discord.com/channels/5/10/4")
        assert r["trigger"]["id"] == "4" and r["draft_reply"] == "About your new question"
        assert r["jump_url"].endswith("/4") and r["staff_replied_at"] is None and r["regenerate_note"] == ""
        skip = {**_result("6"), "status": "skipped", "draft": {"status": "skipped", "reply": "", "reason": "just a greeting"}}
        r = await st.replace_result("inst", "inst:1", skip, retarget=True)
        assert r["trigger"]["id"] == "6" and r["draft_reply"] == "" and "just a greeting" in r["regenerate_note"]
        await st.dismiss("inst", "inst:1", "ana")
        r = await st.replace_result("inst", "inst:1", _result("7"), retarget=True)
        assert r["trigger"]["id"] == "6"  # only pending drafts change
    asyncio.run(go())


def test_newer_messages_lists_what_came_after():
    ch = FakeChannel(10)
    ch._history = [msg(1, "q", ch, author_id=7), msg(2, "on it", ch, author_id=8, roles=["Support Team"]),
                   msg(3, "also this?", ch, author_id=7), msg(4, "bot", ch, author_id=9, bot=True)]
    out = asyncio.run(dc.newer_messages(ch, "1", "support team"))
    assert [(m["id"], m["role"]) for m in out] == [("2", "staff"), ("3", "user"), ("4", "bot")]


@pytest.mark.parametrize("text", ["hi", "Hello", "hello?", "heelo", "heel are you there", "Hey guys", "gm all",
                                  "Hello is anyone here", "anyone here?", "are you there", "hiii", "good morning",
                                  "<@123> hello", "\N{WAVING HAND SIGN}"])
def test_is_greeting(text):
    assert dc.is_greeting(text)


@pytest.mark.parametrize("text", ["I claimed my NIGHT tokens but they don't show", "hi, where are my tokens?",
                                  "hello can someone help me stake", "thanks", "ok", "", "what the hell happened to my tx",
                                  "is the explorer down"])
def test_is_not_greeting(text):
    assert not dc.is_greeting(text)


def test_greeting_response():
    from datetime import timedelta as td
    now = datetime(2026, 12, 4, 18, 0, tzinfo=timezone.utc)
    assert dc.greeting_response(now, None, None, False) == "wave"                  # first greeting: 👋
    assert dc.greeting_response(now, now - td(minutes=3), None, False) == "reply"  # another greeting: how can I help
    assert dc.greeting_response(now, now - td(minutes=20), None, False) == "wave"  # a while later: a fresh start
    assert dc.greeting_response(now, now - td(minutes=1), now - td(minutes=2), False) == "wave"  # replied just now
    assert dc.greeting_response(now, now - td(minutes=1), now - td(minutes=6), False) == "reply"
    assert dc.greeting_response(now, now - td(minutes=1), None, True) == "wave"    # question waiting: 👀 is on it
    assert dc.greeting_reply("Mira") == "Hi Mira! \N{WAVING HAND SIGN} How can I help?"


def test_store_has_pending():
    async def go():
        st = _store()
        await st.save("inst", _result("1", author_id="7"))
        assert await st.has_pending("inst", "10", "7") and not await st.has_pending("inst", "10", "8")
        await st.dismiss("inst", "inst:1", "ana")
        assert not await st.has_pending("inst", "10", "7")
    asyncio.run(go())
