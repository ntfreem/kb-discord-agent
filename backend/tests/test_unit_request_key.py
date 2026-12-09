"""A key sent with /api/draft is used for that run only, and never stored."""
import asyncio

from discord_agent import llm


def test_request_key_selects_its_own_client(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-ant-operator-key")
    monkeypatch.setattr(llm, "_client", None)
    llm._request_clients.clear()
    operator = llm.client()
    assert llm.key_source() == "operator" and operator.api_key == "sk-ant-operator-key"

    async def run(key):
        token = llm.request_api_key.set(key)
        try:
            await asyncio.sleep(0)
            return llm.client(), llm.key_source()
        finally:
            llm.request_api_key.reset(token)

    async def both():
        return await asyncio.gather(run("sk-ant-discord-key-a"), run(""))
    (a_client, a_source), (b_client, b_source) = asyncio.run(both())
    assert a_source == "request" and a_client.api_key == "sk-ant-discord-key-a"
    assert b_source == "operator" and b_client is operator   # concurrent runs don't mix keys
    assert llm.client() is operator and llm.key_source() == "operator"   # reset after the run


def test_draft_request_never_stores_the_key():
    import server
    req = server.DraftRequest(trigger_message_id="1", messages=[{"id": "1"}], api_key="sk-ant-secret")
    assert "api_key" not in req.model_dump(exclude={"api_key"})
    assert "sk-ant-secret" not in repr(req)
