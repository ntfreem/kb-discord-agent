# PRD: BridgeBot Discord Draft Agent

## Original problem
Read /app/memory/product/requirements.md and build it. The goal is a standalone Discord draft agent with a private test UI, modelled on zendesk-kb-agent and gridscan-api-agent, that BridgeBot (discord-pro) calls.

## User choices (2026-12-03, approved defaults)
- **Model:** Claude Sonnet 5.5 (claude-sonnet-5-5), via the Emergent universal key.
- **KB:** a MOCK in-memory KB. Setting `KB_DATABASE_URL` connects the real read-only ParadeDB, using BridgeBot's tables with BM25 and pgvector.
- **GridScan:** a MOCK agent. Setting `GRIDSCAN_AGENT_URL` (plus an optional `GRIDSCAN_AGENT_TOKEN`) connects the real one at `POST /api/chat`.
- **Run history:** stored in MongoDB.
- **Auth:** none. An optional `DRAFT_AGENT_ACCESS_KEY` header check is available.

## Architecture
The backend package lives in `/app/backend/discord_agent/`:
- `conversation`: splits conversations by thread, reply chain, `<@id>` mentions and same-author continuation within 15 minutes.
- `identifiers`: bech32 / CIP-19 checks for addr and stake addresses, and tx vs block hash detection from the wording (explorer URLs first, then the nearest word, preferring the word before the hash).
- `kb`: hybrid BM25 and vector search with RRF and the priority boost, in both mock and ParadeDB modes.
- `gridscan`: the mock agent and the live HTTP client.
- `prompts`, `llm`: emergentintegrations, called single-shot and returning JSON.
- `agent`: the pipeline.

The pipeline runs in this order:
1. Read the conversation (code-checked identifiers are added).
2. Decide whether to skip.
3. Search the KB.
4. Run the live lookups the model asked for, after code validation (the value must be found, valid, and its intent allowed for its type; at most 3).
5. Draft with claims tagged as K# or L# sources.
6. Run a code check, which forces Needs agent review if no claim is supported.

Endpoints: `/api/draft`, `health`, `samples`, `kb/search`, `kb/entries`, `identifiers`, `runs`, and `runs/{id}`.

The frontend has three pages:
- **Workbench:** payload input with samples; draft card (trigger, summary, reply / Needs agent review / Skipped); reading card; identifiers; evidence with separate KB and live columns and a claims table; conversation included / excluded; debug tabs.
- **Knowledge Base:** search and an identifier checker.
- **Run history.**

The BridgeBot client is `/app/integration/discord_draft_agent_connection.py`.

## Implemented (2026-12-03)
- The whole pipeline above, with 6 samples: correction with interleaved chatter, staff already answered, tx vs block in a thread, no evidence, stake lookup, and truncated address.
- Testing agent iteration 1: backend 17/17 passed, frontend about 95%. The follow-up fixes were for overflow, hash wording preference, the run button being disabled on invalid JSON, and a TriggerNotFound exception.

## Backlog
- P0: Connect the real ParadeDB (`KB_DATABASE_URL`, plus `pip install fastembed` for vectors) and the real GridScan agent.
- P1: Wire the client into the discord-pro `on_message` flow (staff-review channel posting), and add a `DELETE /api/runs/{id}` endpoint.
- P1: Link plain-text @name mentions, and add an LLM retry/timeout.
- P2: Discord markdown preview, an evaluation set, and a run comparison view.
