# Requirements: BridgeBot Discord Draft Agent

## Core Value
A standalone agent, with a UI like https://github.com/ntfreem/zendesk-kb-agent and https://github.com/ntfreem/gridscan-api-agent, that the user can integrate with https://github.com/ican-group/discord-pro (BridgeBot). The user is making these repos public: clone them for reference (git clone into /tmp) to match the UI and connection patterns.

User's context (verbatim):
"What BridgeBot does today
- Discord: on_message handles workspace selection, channel settings, mentions, and staff handoff. _discord_reply searches the KB using only the current message, then generates a reply. Claude may have conversation history, but that history isn't used to form the KB search query. Passive messages don't trigger live API lookups.
- GridScan: backend/agent_connection.py already calls a separate agent and receives a reply, tool-call metadata, and optional raw JSON.
- Zendesk: backend/ticket_agent_connection.py already sends a ticket and its history to a separate analysis service. This is the closest pattern for the new Discord agent."

## Personas & Roles
- Just the user, as a developer test bench (private test UI).

## Features
"1. Read the conversation from discord via the bridgebot application. read human messages and replies, and use reply and thread boundaries to keep unrelated conversations apart.
2. Work out what still needs an answer. Use the model to identify the unresolved question, what's already been answered, and any corrections. If staff already answered it or there's no useful contribution to make, skip drafting.
3. Look up the evidence. Search the existing ParadeDB KB through a read-only connection using BM25 and pgvector. Recognize and validate Cardano payment and stake addresses in code. Use the wording to distinguish transaction hashes from block hashes. For relevant live data, pass the identified value and lookup intent to the existing API agent. Keep KB guidance and live lookup results distinct so the reviewer can see what supports each claim.
4. Produce a draft for review. Show the triggering Discord message, a short conversation summary, the proposed reply, and the sources used. If the evidence is insufficient, show Needs agent review. Use the private test UI for this first version."

## Integrations
- AI: Claude Sonnet 5.5 (Emergent universal key).
- ParadeDB KB: runs on the user's local machine and is not reachable here. Use mock data for now; make the read-only DB URL configurable so the user can connect the real one later.
- Existing API agent (GridScan): use mock for now; make its URL configurable for later.
