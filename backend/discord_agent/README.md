# BridgeBot Discord Draft Agent

A standalone service. BridgeBot posts a Discord conversation to it and gets back a draft for review.

## Endpoints (all under /api)
- `POST /api/draft`: send `{instance_id, guild_id, channel_id, channel_name, trigger_message_id, messages:[{id, author:{id,name,bot,is_staff}, content, created_at, reference_id, thread_id}], model?, dry_run?, api_key?}`. Returns `{status: draft|needs_review|skipped, key_source: request|operator, trigger, conversation{included, excluded, boundary}, analysis, identifiers, kb{mode, query, results[K#]}, live{mode, lookups[L#], rejected}, draft{reply, claims[{claim, kb[], live[]}], reason}, prompts, timings_ms}`.
- `GET /api/health`, `GET /api/samples`, `POST /api/kb/search`, `GET /api/kb/entries`, `POST /api/identifiers`, `GET /api/runs`, `GET /api/runs/{id}`

## Configuration (backend env)
See `backend/.env.example` for every setting. The main ones:
- `ANTHROPIC_API_KEY`: the Anthropic key used for Claude calls (official `anthropic` SDK), unless a `/api/draft` request sends its own `api_key` (BridgeBot's Discord key): that run then uses the request's key. The request key is used for that run only, held in a per-run context, and never stored with the run or logged; `key_source` in the result says which key was used. The default model is `claude-sonnet-5-5` (`DRAFT_AGENT_MODEL` changes it; BridgeBot can override per request). Sonnet and Opus calls use the API's server-side refusal fallback.
- `DRAFT_AGENT_ACCESS_KEY`: every request must include it as the `X-Access-Key` header. The test UI asks for it once and keeps it in the browser. If it's unset, the API is open and `/api/health` warns about it.
- `KB_DATABASE_URL`: the read-only ParadeDB URL. It uses BridgeBot's `knowledge_chunks` and `knowledge_sources_index` tables, BM25 via `paradedb.parse`, and pgvector with bge-small-en-v1.5 (`fastembed`, in requirements). If vectors are unavailable, search falls back to BM25 only. If it's unset, the agent uses a **MOCK** in-memory KB.
- `GRIDSCAN_AGENT_URL`, `GRIDSCAN_AGENT_TOKEN`: the GridScan API agent (`POST /api/chat`). Lookups run in parallel, each in its own session. If unset, the agent uses a **MOCK** agent.
- `MONGO_URL`, `DB_NAME`: run history.

## BridgeBot side
`integration/discord_draft_agent_connection.py` is the client for discord-pro. It follows the same pattern as `ticket_agent_connection.py`. See `integration/INTEGRATION.md` for the hookup.
