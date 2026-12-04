"""Offline tests: code checks, conversation splitting, the pipeline with Claude stubbed, and the API.

    cd backend && python -m pytest tests/test_unit_pipeline.py -q
"""
import asyncio
import json
from types import SimpleNamespace

import pytest

from discord_agent import agent, gridscan, llm
from discord_agent.config import NEEDS_REVIEW
from discord_agent.conversation import TriggerNotFound, segment
from discord_agent.identifiers import check_cardano, find_identifiers
from discord_agent.kb import MockKB
from discord_agent.kb_mock_data import MOCK_KB
from discord_agent.samples import ADDR_A, BLOCK_1, SAMPLES, STAKE_A, TX_1

SAMPLE = {s["key"]: s["payload"] for s in SAMPLES}


# ---------- identifiers ----------

def test_valid_addresses():
    assert check_cardano(ADDR_A)["valid"] is True
    assert check_cardano(STAKE_A)["valid"] is True


def test_truncated_and_uppercase_addresses_fail():
    assert check_cardano(ADDR_A[:-6])["valid"] is False
    assert "capital" in check_cardano(ADDR_A.upper().replace("ADDR1", "addr1"))["detail"]


def test_tx_vs_block_hash():
    ids = find_identifiers(f"my transaction {TX_1} pending, explorer shows block {BLOCK_1}")
    assert [i["type"] for i in ids] == ["tx_hash", "block_hash"]
    assert find_identifiers("what is " + "a" * 64)[0]["type"] == "ambiguous_hash"


# ---------- conversation ----------

def test_segment_keeps_trigger_conversation():
    p = SAMPLE["night-correction"]
    conv = segment(p["messages"], p["trigger_message_id"])
    assert {m["id"] for m in conv["included"]} == {"101", "103", "105"}
    assert {"102", "104"} <= {m["id"] for m in conv["excluded"]}


def test_segment_thread_boundary():
    p = SAMPLE["tx-vs-block"]
    conv = segment(p["messages"], p["trigger_message_id"])
    assert conv["boundary"] == "thread" and "300" not in {m["id"] for m in conv["included"]}


def test_missing_trigger():
    with pytest.raises(TriggerNotFound):
        segment(SAMPLE["no-evidence"]["messages"], "nope")


# ---------- code checks on model output ----------

def test_validate_lookups_rejects_bad_requests():
    found = find_identifiers(f"addr {ADDR_A}")
    ok, rejected = agent._validate_lookups(
        [{"value": ADDR_A, "intent": "address_balance"}, {"value": ADDR_A, "intent": "block_details"},
         {"value": "addr1nothere", "intent": "address_balance"}, "garbage"], found)
    assert [o["intent"] for o in ok] == ["address_balance"]
    assert len(rejected) == 3
    assert agent._validate_lookups("not a list", found) == ([], [])


def test_check_draft_needs_backing():
    unbacked = agent._check_draft({"status": "draft", "reply": "hi", "claims": [{"claim": "x", "kb": ["K9"]}]}, {"K1"}, set())
    assert unbacked["status"] == "needs_review" and unbacked["reply"] == NEEDS_REVIEW
    backed = agent._check_draft({"status": "draft", "reply": "hi", "claims": [{"claim": "x", "kb": ["K1"]}, "junk"]}, {"K1"}, set())
    assert backed["status"] == "draft" and backed["claims"] == [{"claim": "x", "kb": ["K1"], "live": []}]


# ---------- llm wrapper ----------

def _resp(text, stop="end_turn"):
    return SimpleNamespace(content=[SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text=text)],
                           stop_reason=stop, stop_details=None, model="m", _request_id="req_1",
                           usage=SimpleNamespace(input_tokens=10, output_tokens=5))


class _FakeMessages:
    def __init__(self, resp):
        self.resp, self.calls = resp, []

    async def create(self, **kw):
        self.calls.append(kw)
        return self.resp


def _fake_client(monkeypatch, resp):
    messages = _FakeMessages(resp)
    fake = SimpleNamespace(messages=messages, beta=SimpleNamespace(messages=messages))
    monkeypatch.setattr(llm, "client", lambda: fake)
    return messages


def test_ask_json_parses_and_uses_fallback(monkeypatch):
    m = _fake_client(monkeypatch, _resp('```json\n{"a": 1}\n```'))
    out, debug = asyncio.run(llm.ask_json("sys", "user", "claude-sonnet-5-5"))
    assert out == {"a": 1} and debug["usage"] == {"input_tokens": 10, "output_tokens": 5}
    assert m.calls[0]["fallbacks"] == "default" and m.calls[0]["system"] == "sys"


def test_ask_json_haiku_has_no_fallback(monkeypatch):
    m = _fake_client(monkeypatch, _resp('{"a": 1}'))
    asyncio.run(llm.ask_json("sys", "user", "claude-haiku-5-5"))
    assert "fallbacks" not in m.calls[0]


@pytest.mark.parametrize("text,stop", [("not json", "end_turn"), ("[1, 2]", "end_turn"), ('{"a": 1}', "refusal"), ('{"a"', "max_tokens")])
def test_ask_json_errors(monkeypatch, text, stop):
    _fake_client(monkeypatch, _resp(text, stop))
    with pytest.raises(llm.LlmJsonError):
        asyncio.run(llm.ask_json("sys", "user", "claude-sonnet-5-5"))


# ---------- the pipeline with Claude stubbed ----------

def _stub_claude(monkeypatch, analysis, draft=None):
    calls = []

    async def fake(system, user, model):
        calls.append(system)
        out = analysis if len(calls) == 1 else draft
        return out, {"ms": 1, "usage": {"input_tokens": 100, "output_tokens": 20}}

    monkeypatch.setattr(agent, "ask_json", fake)
    monkeypatch.setattr(agent, "get_kb", lambda: MockKB(MOCK_KB))
    return calls


def test_run_draft_with_parallel_lookups(monkeypatch):
    monkeypatch.setattr(gridscan, "gridscan_url", lambda: "")
    sessions = []
    real = gridscan.lookup

    async def spy(kind, value, intent, question, session):
        sessions.append(session)
        return await real(kind, value, intent, question, session)

    monkeypatch.setattr(gridscan, "lookup", spy)
    calls = _stub_claude(monkeypatch, {
        "decision": "draft", "unresolved_question": "where are my NIGHT tokens",
        "kb_search_query": "NIGHT claim tokens not showing wallet",
        "lookups": [{"value": ADDR_A, "intent": "token_receipts"}, {"value": ADDR_A, "intent": "address_balance"}]},
        {"status": "draft", "reply": "Hi Mira", "claims": [{"claim": "c", "kb": ["K1"], "live": ["L1"]}], "reason": "ok"})
    out = asyncio.run(agent.run(SAMPLE["night-correction"]))
    assert out["status"] == "draft" and len(calls) == 2
    assert [l["ref"] for l in out["live"]["lookups"]] == ["L1", "L2"]
    assert len(set(sessions)) == 2 and all(":105:" in s for s in sessions)
    assert out["usage"] == {"input_tokens": 200, "output_tokens": 40}


def test_run_skip(monkeypatch):
    calls = _stub_claude(monkeypatch, {"decision": "skip", "skip_reason": "staff answered"})
    out = asyncio.run(agent.run(SAMPLE["staff-answered"]))
    assert out["status"] == "skipped" and len(calls) == 1 and out["usage"]["input_tokens"] == 100


def test_run_no_evidence_skips_draft_call(monkeypatch):
    calls = _stub_claude(monkeypatch, {"decision": "draft", "unresolved_question": "CEX listing price",
                                       "kb_search_query": "zzzz qqqq", "lookups": []})
    out = asyncio.run(agent.run(SAMPLE["no-evidence"]))
    assert out["status"] == "needs_review" and len(calls) == 1


# ---------- API ----------

@pytest.fixture
def api(monkeypatch):
    from fastapi.testclient import TestClient
    import server
    _stub_claude(monkeypatch, {"decision": "skip", "skip_reason": "nothing to add"})
    monkeypatch.setattr(server.agent, "ask_json", agent.ask_json)
    return TestClient(server.app), server


def test_api_access_key(api, monkeypatch):
    client, _ = api
    monkeypatch.setenv("DRAFT_AGENT_ACCESS_KEY", "s3cret")
    assert client.get("/api/samples").status_code == 401
    assert client.get("/api/samples", headers={"X-Access-Key": "wrong"}).status_code == 401
    assert client.get("/api/samples", headers={"X-Access-Key": "s3cret"}).status_code == 200


def test_api_draft_dry_run(api, monkeypatch):
    client, _ = api
    monkeypatch.delenv("DRAFT_AGENT_ACCESS_KEY", raising=False)
    r = client.post("/api/draft", json={**SAMPLE["staff-answered"], "dry_run": True})
    assert r.status_code == 200 and r.json()["status"] == "skipped" and r.json()["saved"] is False
    assert client.post("/api/draft", json={**SAMPLE["staff-answered"], "model": "gpt-4", "dry_run": True}).status_code == 400
    assert client.post("/api/draft", json={**SAMPLE["staff-answered"], "trigger_message_id": "x", "dry_run": True}).status_code == 400


def test_api_health_warnings(api, monkeypatch):
    client, _ = api
    monkeypatch.delenv("DRAFT_AGENT_ACCESS_KEY", raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    d = client.get("/api/health").json()
    assert d["llm_key_configured"] is False
    assert any("ANTHROPIC_API_KEY" in w for w in d["warnings"]) and any("DRAFT_AGENT_ACCESS_KEY" in w for w in d["warnings"])
    json.dumps(d)


# ---------- live GridScan client ----------

@pytest.mark.parametrize("chat_status", [200, 500])
def test_gridscan_lookup_deletes_its_session(monkeypatch, chat_status):
    import httpx
    seen = []

    def handler(request):
        seen.append((request.method, request.url.path))
        if request.method == "POST":
            return httpx.Response(chat_status, json={"reply": "1 ADA", "tool_calls": [], "session_id": "s", "tokens_used": {}})
        return httpx.Response(200, json={"ok": True})

    real = httpx.AsyncClient
    monkeypatch.setattr(gridscan.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    monkeypatch.setattr(gridscan, "gridscan_url", lambda: "http://gs")
    out = asyncio.run(gridscan.lookup("payment_address", ADDR_A, "address_balance", "balance?", "bridgebot:i:c:1:L1"))
    assert out["ok"] is (chat_status == 200)
    assert seen == [("POST", "/api/chat"), ("DELETE", "/api/sessions/bridgebot:i:c:1:L1")]
