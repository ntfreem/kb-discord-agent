"""Live lookups through the GridScan API agent (POST /api/chat → {reply, tool_calls, raw_json}).

With GRIDSCAN_AGENT_URL unset, a MOCK agent returns deterministic fake chain data.
"""
import hashlib
import time

import httpx

from .config import gridscan_timeout, gridscan_token, gridscan_url

INTENTS = {
    "payment_address": ["address_balance", "address_transactions", "token_receipts"],
    "stake_address": ["stake_rewards", "stake_delegation", "address_balance"],
    "tx_hash": ["tx_status", "tx_details"],
    "block_hash": ["block_details"],
}


def _headers() -> dict:
    return {"Authorization": f"Bearer {gridscan_token()}"} if gridscan_token() else {}


def mode() -> str:
    return "live" if gridscan_url() else "mock"


def _n(value: str, mod: int, salt: str = "") -> int:
    return int(hashlib.sha256((value + salt).encode()).hexdigest()[:8], 16) % mod


def _mock(kind: str, value: str, intent: str) -> dict:
    if kind == "payment_address":
        ada = _n(value, 900000) / 100 + 2
        night = _n(value, 50000, "n")
        raw = {"address": value, "lovelace": int(ada * 1e6), "assets": [{"unit": "NIGHT", "quantity": night}],
               "recent_txs": [{"tx_hash": hashlib.sha256((value + str(i)).encode()).hexdigest(), "block_time": 1796200000 - i * 86400}
                              for i in range(3)]}
        reply = f"Address holds {ada:,.2f} ADA and {night:,} NIGHT. Latest transaction {raw['recent_txs'][0]['tx_hash'][:16]}… (3 recent)."
        calls = [f"GET /addresses/{value[:14]}…", f"GET /addresses/{value[:14]}…/transactions?count=3"]
    elif kind == "stake_address":
        rew = _n(value, 40000) / 100
        raw = {"stake_address": value, "active": True, "pool_id": "pool1" + hashlib.sha256(value.encode()).hexdigest()[:50], "withdrawable_rewards": int(rew * 1e6)}
        reply = f"Stake address is registered and delegated to {raw['pool_id']}; {rew:,.2f} ADA rewards withdrawable."
        calls = [f"GET /accounts/{value[:14]}…"]
    elif kind == "tx_hash":
        confirmed = _n(value, 4) != 0
        raw = {"hash": value, "found": confirmed, "block_height": 11000000 + _n(value, 99999) if confirmed else None,
               "fees": 170000 + _n(value, 30000), "confirmations": _n(value, 500) + 1 if confirmed else 0}
        reply = (f"Transaction found in block {raw['block_height']} with {raw['confirmations']} confirmations; fee {raw['fees'] / 1e6:.6f} ADA."
                 if confirmed else "Transaction not found on chain: it was never submitted or it expired.")
        calls = [f"GET /txs/{value[:16]}…"]
    else:
        raw = {"hash": value, "height": 11000000 + _n(value, 99999), "epoch": 560 + _n(value, 9), "tx_count": _n(value, 60)}
        reply = f"Block at height {raw['height']} (epoch {raw['epoch']}) containing {raw['tx_count']} transactions."
        calls = [f"GET /blocks/{value[:16]}…"]
    return {"reply": reply, "tool_calls": [{"call": c, "mock": True} for c in calls], "raw_json": raw}


async def lookup(kind: str, value: str, intent: str, question: str, session: str) -> dict:
    t0 = time.monotonic()
    message = f"/raw {question}\n{kind.replace('_', ' ')}: {value}\nIntent: {intent}"
    out = {"kind": kind, "value": value, "intent": intent, "question": question, "message": message, "mode": mode(),
           "ok": False, "reply": "", "tool_calls": [], "raw_json": None, "error": ""}
    try:
        if mode() == "mock":
            out.update(_mock(kind, value, intent), ok=True)
        else:
            async with httpx.AsyncClient(timeout=gridscan_timeout()) as client:
                try:
                    r = await client.post(f"{gridscan_url()}/api/chat", json={"message": message, "session_id": session}, headers=_headers())
                finally:
                    # Each lookup has its own session; GridScan keeps sessions in memory until deleted.
                    try:
                        await client.delete(f"{gridscan_url()}/api/sessions/{session}", headers=_headers(), timeout=5)
                    except Exception:
                        pass
            if r.status_code != 200:
                out["error"] = f"HTTP {r.status_code}: {r.text[:200]}"
            else:
                data = r.json()
                out.update(ok=True, reply=data.get("reply") or "", tool_calls=data.get("tool_calls") or [], raw_json=data.get("raw_json"))
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {str(e)[:200]}"
    out["ms"] = int((time.monotonic() - t0) * 1000)
    return out


async def health() -> dict:
    if mode() == "mock":
        return {"mode": "mock", "ok": True, "detail": "MOCK GridScan agent"}
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.get(f"{gridscan_url()}/api/health", headers=_headers())
        return {"mode": "live", "ok": r.status_code == 200, "detail": f"HTTP {r.status_code}"}
    except Exception as e:
        return {"mode": "live", "ok": False, "detail": type(e).__name__}
