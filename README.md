# BridgeBot Discord Draft Agent

A standalone service that BridgeBot (discord-pro) calls with a Discord conversation. It reads the
conversation with Claude, checks it against BridgeBot's knowledge base (ParadeDB, read-only) and live
chain data, and returns a draft reply for staff review, "Needs agent review", or a skip.
BridgeBot stays the controller: it decides which messages to send and where drafts are posted.

| Part | What it is |
|---|---|
| `backend/` | FastAPI service (`/api/draft` and friends); pipeline in `backend/discord_agent/` ([README](backend/discord_agent/README.md)) |
| `frontend/` | Private test UI: workbench, KB search and identifier checker, run history |
| `integration/` | BridgeBot's client and the hookup guide ([INTEGRATION.md](integration/INTEGRATION.md)) |

## Run locally

```bash
# Backend (Python 3.12)
cd backend
cp .env.example .env            # set ANTHROPIC_API_KEY, DRAFT_AGENT_ACCESS_KEY, MONGO_URL
pip install -r requirements.txt
uvicorn server:app --host 127.0.0.1 --port 8002

# Test UI
cd frontend
cp .env.example .env            # REACT_APP_BACKEND_URL=http://localhost:8002
yarn install && yarn start
```

Without `KB_DATABASE_URL` or `GRIDSCAN_AGENT_URL`, the agent uses built-in mock data, and
`/api/health` says so.

## Tests

```bash
cd backend
python -m pytest -q             # offline: code checks, pipeline with Claude stubbed, API, BridgeBot client
REACT_APP_BACKEND_URL=http://localhost:8002 python -m pytest -q   # also runs end-to-end against a live server (real Claude calls)
```
