# Connecting the Discord Draft Agent to BridgeBot

BridgeBot (discord-pro) is the controller. It already receives every Discord message in `on_message`.
For messages in watched channels it hands the conversation to this agent in the background, stores
what comes back, and staff review it on BridgeBot's **Discord Drafts** page, like Zendesk tickets.
The agent never logs in to Discord, and nothing is posted until a reviewer posts it.

```
Discord ──▶ BridgeBot on_message ──(conversation, X-Access-Key)──▶ Draft Agent /api/draft
                 │                                                   │  reads the conversation (Claude)
                 │                                                   │  searches BridgeBot's ParadeDB (read-only)
                 │                                                   │  live chain lookups (GridScan)
                 │                                                   │  drafts + checks claims (Claude)
                 ◀───────────── draft | Needs agent review | skipped ─┘
                 │
                 └──▶ discord_drafts (BridgeBot Mongo) ──▶ Discord Drafts page
                        staff edit, then Post (BridgeBot replies to the member's message), Regenerate or Dismiss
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
stored in `discord_config` like the other Discord settings. The Discord Channel page has a **Draft Agent**
switch for `draft_agent_enabled`.

```python
    draft_agent_enabled: Optional[bool] = None           # off unless true
    draft_agent_channel_ids: Optional[List[str]] = None  # watched channels; empty = monitored_channel_ids (or all)
    draft_agent_model: Optional[str] = None              # optional model override
    draft_agent_hold_replies: Optional[bool] = None      # bot doesn't auto-reply to drafted messages
```

**d. Hook `on_message`.** Next to `_handoff_channels`:

```python
_draft_dispatcher = draftagent.DraftDispatcher()
_draft_store = draftagent.DraftStore(db[draftagent.DRAFTS_COLLECTION])
```

In `on_message`, right before the human-takeover block (`if is_staff and not is_dm:`):

```python
            if draftagent.should_draft(message, live_cfg, is_staff):
                async def _save_draft(result, trigger, _instance_id=instance_id):
                    await _draft_store.save(_instance_id, result,
                                            guild_id=str(trigger.guild.id) if trigger.guild else None,
                                            jump_url=getattr(trigger, "jump_url", "") or "")
                _draft_dispatcher.submit(message, instance_id, live_cfg, _save_draft)
                if draftagent.hold_replies(live_cfg):
                    return  # staff review first: no automatic bot reply
            elif is_staff and not is_dm and live_cfg.get(draftagent.ENABLED_FIELD):
                await _draft_store.note_staff_reply(instance_id, channel_id)  # flags pending drafts there
```

`should_draft` is true only when the agent is configured, the workspace enabled it, and the message is
a non-bot, non-staff guild message in a watched channel or one of its threads. `submit` returns at once.
It waits `DISCORD_DRAFT_DEBOUNCE_SECONDS` (20) after a member's last message, so a burst of messages
gives one draft. `save` stores drafts and "Needs agent review" (skips aren't stored) and dismisses that
member's older pending draft in the channel as superseded.

**e. Review endpoints** (all instance-scoped, like the Zendesk ones):

| Endpoint | What it does |
|---|---|
| `GET /api/discord/drafts?state=pending\|posted\|dismissed` | List, with counts and whether drafting is on |
| `GET /api/discord/drafts/{id}` | Conversation, AI summary, KB and live sources, claims, draft reply |
| `POST /api/discord/drafts/{id}/post` `{text}` | Claims the draft atomically, replies to the member's message as BridgeBot, records who posted |
| `POST /api/discord/drafts/{id}/regenerate` | Re-reads the conversation from Discord and runs the agent again |
| `POST /api/discord/drafts/{id}/dismiss` `{reason?}` / `.../restore` | Dismiss without posting, or bring back to Pending |
| `GET /api/discord/draft-agent/health` | The agent's health and warnings |

A failed post (bot offline, missing permission) returns the draft to Pending. A posted reply is also
saved under Conversations, with `source: discord_draft` and the reviewer.

**f. Frontend.** The `pages/DiscordDrafts.js` page (route `/admin/discord-drafts`, menu entry "Discord
Drafts") has Pending, Posted and Dismissed tabs on the left, and the selected draft on the right: the
conversation, AI summary, sources, and an editable reply with Post, Regenerate and Dismiss.

### Bot replies and drafts in the same channel

With **Hold bot replies for review** on (`draft_agent_hold_replies`), the bot doesn't auto-reply to
messages it sends for drafting; members get only the reviewed reply. With it off, both happen: the bot
replies, and a draft waits for review. To use drafts only, watch channels the bot doesn't reply in
(`draft_agent_channel_ids`), or set the bot to `mention_only` or `passive_mode` there.

## 4. What BridgeBot gets back

`POST /api/draft` returns `status` (`draft` | `needs_review` | `skipped`), the `draft` (reply, claims
with K#/L# sources, reason), the `analysis` and evidence, `usage` (input/output tokens across both
Claude calls) and `run_id`. `DraftStore` keeps what review needs (the agent keeps the full run by
`run_id`). `skipped` stores nothing: staff already answered, or there is nothing useful to add.

Errors raise `DraftAgentError` with a message fit for staff (not configured, unreachable, timeout,
wrong access key). The dispatcher logs these and never touches the Discord channel.

## Tests

`backend/tests/test_unit_integration_client.py` covers this client with fake discord.py objects:
staff role matching, which messages are drafted, payload shape, errors, the debounced dispatcher, and
the review store (save, supersede, one-time post claim, dismiss and restore, staff-reply flag, regenerate).
