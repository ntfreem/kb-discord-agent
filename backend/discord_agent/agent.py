"""The pipeline: conversation → reading → evidence (KB + live) → draft | Needs agent review | skipped."""
import asyncio
import time

from . import gridscan, identifiers as idents
from .config import MAX_LOOKUPS, NEEDS_REVIEW, default_model
from .conversation import segment, transcript
from .kb import get_kb
from .llm import ask_json
from .prompts import ANALYZE_SYSTEM, DRAFT_SYSTEM, analyze_user, draft_user


def _validate_lookups(requested: list, found: list[dict]) -> tuple[list, list]:
    """Code decides which model-requested lookups may run."""
    by_value = {i["value"]: i for i in found}
    ok, rejected = [], []
    for req in requested if isinstance(requested, list) else []:
        if not isinstance(req, dict):
            rejected.append({"value": str(req)[:120], "reason": "malformed lookup request"})
            continue
        value = str(req.get("value") or "").strip()
        ident = by_value.get(value) or by_value.get(value.lower())
        intent = req.get("intent") or ""
        if not ident:
            rejected.append({**req, "reason": "value not found in the conversation by the code checks"})
        elif not ident["valid"]:
            rejected.append({**req, "reason": f"code check: {ident['detail']}"})
        elif intent not in gridscan.INTENTS.get(ident["type"], []):
            rejected.append({**req, "reason": f"intent '{intent}' not allowed for {ident['type']}"})
        elif len(ok) >= MAX_LOOKUPS:
            rejected.append({**req, "reason": f"more than {MAX_LOOKUPS} lookups"})
        else:
            ok.append({"kind": ident["type"], "value": ident["value"], "intent": intent,
                       "question": req.get("question") or intent.replace("_", " ")})
    return ok, rejected


def _check_draft(draft: dict, kb_refs: set, live_refs: set) -> dict:
    claims = []
    raw_claims = draft.get("claims")
    for c in raw_claims if isinstance(raw_claims, list) else []:
        if not isinstance(c, dict):
            continue
        claims.append({"claim": c.get("claim", ""), "kb": [r for r in c.get("kb") or [] if r in kb_refs],
                       "live": [r for r in c.get("live") or [] if r in live_refs]})
    status = draft.get("status")
    reason = draft.get("reason") or ""
    if status == "draft" and (not (draft.get("reply") or "").strip() or not any(c["kb"] or c["live"] for c in claims)):
        status, reason = "needs_review", "Draft had no claims backed by the provided evidence. " + reason
    return {"status": "draft" if status == "draft" else "needs_review",
            "reply": (draft.get("reply") or "").strip() if status == "draft" else NEEDS_REVIEW,
            "claims": claims, "reason": reason}


def _usage(prompts: dict) -> dict:
    """Token totals across the run's Claude calls, for BridgeBot's usage accounting."""
    u = [p.get("usage") or {} for p in prompts.values()]
    return {"input_tokens": sum(x.get("input_tokens", 0) for x in u), "output_tokens": sum(x.get("output_tokens", 0) for x in u)}


async def run(payload: dict) -> dict:
    t0 = time.monotonic()
    model = payload.get("model") or default_model()
    timings, prompts = {}, {}
    conv = segment(payload.get("messages") or [], str(payload.get("trigger_message_id")))
    included = conv["included"]
    trigger = next(m for m in included if m["is_trigger"])
    text = transcript(included)
    found = idents.collect(included)

    analysis, prompts["analyze"] = await ask_json(ANALYZE_SYSTEM, analyze_user(text, found, trigger["ref"]), model)
    timings["analyze"] = prompts["analyze"]["ms"]
    result = {"model": model, "instance_id": payload.get("instance_id") or "", "channel": {
        "id": payload.get("channel_id"), "name": payload.get("channel_name"), "guild_id": payload.get("guild_id")},
        "trigger": trigger, "conversation": conv | {"trigger": None}, "identifiers": found, "analysis": analysis,
        "kb": {"mode": get_kb().mode, "query": "", "results": [], "warnings": []},
        "live": {"mode": gridscan.mode(), "lookups": [], "rejected": []}, "prompts": prompts, "timings_ms": timings}

    if analysis.get("decision") == "skip" or (analysis.get("staff_answered") and not analysis.get("unresolved_question")):
        result["draft"] = {"status": "skipped", "reply": "", "claims": [],
                           "reason": analysis.get("skip_reason") or "Staff already answered or nothing useful to add."}
        result["status"] = "skipped"
        result["usage"] = _usage(prompts)
        timings["total"] = int((time.monotonic() - t0) * 1000)
        return result

    t1 = time.monotonic()
    query = analysis.get("kb_search_query") or analysis.get("unresolved_question") or trigger["content"]
    try:
        kb = await get_kb().search(query, result["instance_id"])
    except Exception as e:
        kb = {"mode": get_kb().mode, "query": query, "results": [], "warnings": [f"KB search failed: {type(e).__name__}: {str(e)[:160]}"]}
    for i, r in enumerate(kb["results"], 1):
        r["ref"] = f"K{i}"
    result["kb"] = kb
    timings["kb"] = int((time.monotonic() - t1) * 1000)

    t2 = time.monotonic()
    allowed, rejected = _validate_lookups(analysis.get("lookups"), found)
    # Lookups run in parallel, each in its own GridScan session, so no two lookups (or two users) share chat history.
    session = f"bridgebot:{result['instance_id']}:discord-draft:{payload.get('channel_id')}:{trigger['id']}"
    answers = await asyncio.gather(*(gridscan.lookup(r["kind"], r["value"], r["intent"], r["question"], f"{session}:L{i}")
                                     for i, r in enumerate(allowed, 1)))
    lookups = [{"ref": f"L{i}", **a} for i, a in enumerate(answers, 1)]
    result["live"] = {"mode": gridscan.mode(), "lookups": lookups, "rejected": rejected}
    timings["live"] = int((time.monotonic() - t2) * 1000)

    live_ok = [l for l in lookups if l["ok"]]
    if not kb["results"] and not live_ok:
        result["draft"] = {"status": "needs_review", "reply": NEEDS_REVIEW, "claims": [],
                           "reason": "No KB guidance or live data found for the unresolved question; the model was not asked to draft."}
    else:
        raw, prompts["draft"] = await ask_json(DRAFT_SYSTEM, draft_user(text, analysis, kb["results"], live_ok), model)
        timings["draft"] = prompts["draft"]["ms"]
        result["draft"] = _check_draft(raw, {k["ref"] for k in kb["results"]}, {l["ref"] for l in live_ok})
    result["status"] = result["draft"]["status"]
    result["usage"] = _usage(prompts)
    timings["total"] = int((time.monotonic() - t0) * 1000)
    return result
