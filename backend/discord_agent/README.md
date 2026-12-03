# BridgeBot Discord Draft Agent

A standalone service. BridgeBot posts a Discord conversation to it and gets back a draft for review.

## Endpoints (all under /api)
- `POST /api/draft`: send `{instance_id, guild_id, channel_id, channel_name, trigger_message_id, messages:[{id, author:{id,name,bot,is_staff}, content, created_at, reference_id, thread_id}], model?, dry_run?}`. Returns `{status: draft|needs_review|skipped, trigger, conversation{included, excluded, boundary}, analysis, identifiers, kb{mode, query, results[K#]}, live{mode, lookups[L#], rejected}, draft{reply, claims[{claim, kb[], live[]}], reason}, prompts, timings_ms}`.
- `GET /api/health`, `GET /api/samples`, `POST /api/kb/search`, `GET /api/kb/entries`, `POST /api/identifiers`, `GET /api/runs`, `GET /api/runs/{id}`

## Configuration (backend env)
- `KB_DATABASE_URL`: the read-only ParadeDB URL. It uses BridgeBot's `knowledge_chunks` and `knowledge_sources_index` tables, BM25 via `paradedb.parse`, and pgvector with bge-small-en-v1.5 (needs `pip install fastembed`). If it's unset, the agent uses a **MOCK** in-memory KB.
- `GRIDSCAN_AGENT_URL`, `GRIDSCAN_AGENT_TOKEN`: the GridScan API agent (`POST /api/chat`). If unset, the agent uses a **MOCK** agent.
- `DRAFT_AGENT_ACCESS_KEY`: optional. When set, every request must include the `X-Access-Key` header.
- `EMERGENT_LLM_KEY`: provided by the platform. The model is `claude-sonnet-5-5`.

## BridgeBot side
`/app/integration/discord_draft_agent_connection.py` is the client for discord-pro. It follows the same pattern as `ticket_agent_connection.py`.
