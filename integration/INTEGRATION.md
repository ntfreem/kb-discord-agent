# Connecting the Discord Draft Agent to BridgeBot

BridgeBot (discord-pro) is the controller. It already receives every Discord message in `on_message`.
For messages in watched channels it hands the conversation to this agent in the background, and posts
what comes back to a private staff channel. The agent never logs in to Discord.

```
Discord ──▶ BridgeBot on_message ──(conversation, X-Access-Key)──▶ Draft Agent /api/draft
                 │                                                   │  reads the conversation (Claude)
                 │                                                   │  searches BridgeBot's ParadeDB (read-only)
                 │                                                   │  live chain lookups (GridScan)
                 │                                                   │  drafts + checks claims (Claude)
                 ◀───────────── draft | Needs agent review | skipped ─┘
                 │
                 └──▶ staff review channel (BridgeBot posts it; staff copy, edit or ignore)
```

BridgeBot's normal reply path is unchanged and never waits on the agent.

## 1. Run the agent

```bash
cd backend
cp .env.example .env          # fill in ANTHROPIC_API_KEY, DRAFT_AGENT_ACCESS_KEY, MONGO_URL, KB_DATABASE_URL
pip install -r requirements.txt
uvicorn server:app --host 127.0.0.1 --port 8002
curl -H "X-Access-Key: $DRAFT_AGENT_ACCESS_KEY" http://127.0.0.1:8002/api/health
```

`/api/health` lists `warnings` for anything still on the mock (KB, GridScan) or missing (keys).

## 2. Give it read-only access to BridgeBot's ParadeDB

The agent only reads `knowledge_sources_index` and `knowledge_chunks`, and its connection also sets
`default_transaction_read_only`. Use a role that can only read:

```sql
CREATE ROLE draft_agent_ro LOGIN PASSWORD '<strong password>';
GRANT CONNECT ON DATABASE <bridgebot_db> TO draft_agent_ro;
GRANT USAGE ON SCHEMA public, paradedb TO draft_agent_ro;
GRANT SELECT ON knowledge_sources_index, knowledge_chunks TO draft_agent_ro;
```

Then set `KB_DATABASE_URL=postgresql://draft_agent_ro:<password>@<host>:5432/<bridgebot_db>`.
Embeddings use the same model as BridgeBot (`BAAI/bge-small-en-v1.5`, 384 dimensions), so vector
search reads the vectors BridgeBot already stored. The `instance_id` BridgeBot sends picks the workspace's KB.

## 3. Changes in discord-pro

**a. Copy the client.** Put `integration/discord_draft_agent_connection.py` in `discord-pro/backend/`.

**b. Server env** (same pattern as `TICKET_AGENT_URL` / `TICKET_AGENT_ACCESS_KEY`):

```
DISCORD_DRAFT_AGENT_URL=http://127.0.0.1:8002
DISCORD_DRAFT_AGENT_ACCESS_KEY=<same value as the agent's DRAFT_AGENT_ACCESS_KEY>
```

**c. Workspace settings.** Add these optional fields to `DiscordConfigUpdate` in `server.py`. They are
stored in `discord_config` like the other Discord settings:

```python
    draft_agent_enabled: Optional[bool] = None           # off unless true
    draft_agent_review_channel_id: Optional[str] = None  # private staff channel for drafts
    draft_agent_channel_ids: Optional[List[str]] = None  # watched channels; empty = monitored_channel_ids
    draft_agent_model: Optional[str] = None              # optional model override
```

**d. Hook `on_message`.** Near the other imports in `server.py`:

```python
import discord_draft_agent_connection as draftagent
_draft_dispatcher = draftagent.DraftDispatcher()
```

In `on_message`, put this right before the human-takeover block (`if is_staff and not is_dm:`), after
`is_staff` has been worked out. BridgeBot's own REST role check stays the source of truth: the
trigger's author is never staff here. Staff replies earlier in the history are recognised by
`staff_role_name`, using the same normalisation as BridgeBot.

```python
            if draftagent.should_draft(message, live_cfg, is_staff):
                async def _post_review(channel_id: str, chunks: list[str]):
                    ch = _shared_discord_client.get_channel(int(channel_id)) \
                        or await _shared_discord_client.fetch_channel(int(channel_id))
                    for chunk in chunks:
                        await ch.send(chunk)
                _draft_dispatcher.submit(message, instance_id, live_cfg, _post_review)
```

`should_draft` is true only when the agent is configured, the workspace enabled it, a review channel
is set, and the message is a non-bot, non-staff guild message in a watched channel or one of its
threads. `submit` returns at once and runs one draft per trigger message.

**e. (Optional) health on the admin page.** Next to the ticket agent's health check, call
`await draftagent.health()`.

### Bot replies and drafts in the same channel

If BridgeBot also answers automatically in a watched channel, both happen: the bot replies, and
staff get a draft. To use drafts only, either watch channels the bot doesn't reply in
(`draft_agent_channel_ids`), or set the bot to `mention_only` or `passive_mode` there.

## 4. What BridgeBot gets back

`POST /api/draft` returns `status` (`draft` | `needs_review` | `skipped`), the `draft` (reply, claims
with K#/L# sources, reason), the `analysis` and evidence, `usage` (input/output tokens across both
Claude calls) and `run_id`. `review_view()` and `format_review()` turn that into staff-channel
messages. `skipped` posts nothing: staff already answered, or there is nothing useful to add.

Errors raise `DraftAgentError` with a message fit for staff (not configured, unreachable, timeout,
wrong access key). The dispatcher logs these and never touches the user-facing channel.

## Tests

`backend/tests/test_unit_integration_client.py` covers this client with fake discord.py objects:
staff role matching, which messages are drafted, payload shape, errors, the review format, and the dispatcher.
