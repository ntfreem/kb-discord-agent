"""Claude calls through the official Anthropic SDK, with one operator key (ANTHROPIC_API_KEY)."""
import json
import re
import time

import anthropic

from .config import anthropic_api_key, llm_timeout

# Room for adaptive thinking plus the JSON answer.
MAX_TOKENS = 16000
# Server-side refusal fallback ("default" routes by refusal category). Haiku 5.5 has none.
FALLBACK_BETA = "server-side-fallback-2026-07-01"
FALLBACK_MODELS = frozenset({"claude-sonnet-5-5", "claude-opus-5-5"})


class LlmJsonError(Exception):
    """The model's answer couldn't be used (not JSON, cut off, or declined)."""


_client = None


def client() -> anthropic.AsyncAnthropic:
    global _client
    if _client is None:
        # With ANTHROPIC_API_KEY unset the SDK falls back to its other credential sources.
        _client = anthropic.AsyncAnthropic(api_key=anthropic_api_key() or None, timeout=llm_timeout(), max_retries=2)
    return _client


def _parse(text: str) -> dict:
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    body = m.group(1) if m else text[text.find("{"): text.rfind("}") + 1]
    try:
        out = json.loads(body)
    except Exception as e:
        raise LlmJsonError(f"Model did not return valid JSON: {text[:300]}") from e
    if not isinstance(out, dict):
        raise LlmJsonError(f"Model returned JSON that is not an object: {text[:300]}")
    return out


async def ask_json(system: str, user: str, model: str) -> tuple[dict, dict]:
    """One single-shot call. Returns (parsed JSON, debug record)."""
    t0 = time.monotonic()
    params = {"model": model, "max_tokens": MAX_TOKENS, "system": system,
              "messages": [{"role": "user", "content": user}]}
    if model in FALLBACK_MODELS:
        resp = await client().beta.messages.create(**params, betas=[FALLBACK_BETA], fallbacks="default")
    else:
        resp = await client().messages.create(**params)
    text = "".join(b.text for b in resp.content if b.type == "text")
    usage = getattr(resp, "usage", None)
    debug = {"system": system, "user": user, "output": text, "ms": int((time.monotonic() - t0) * 1000),
             "model": getattr(resp, "model", model), "stop_reason": resp.stop_reason,
             "request_id": getattr(resp, "_request_id", None),
             "usage": {"input_tokens": getattr(usage, "input_tokens", 0) or 0,
                       "output_tokens": getattr(usage, "output_tokens", 0) or 0}}
    if resp.stop_reason == "refusal":
        details = getattr(resp, "stop_details", None)
        raise LlmJsonError(f"Model declined the request ({getattr(details, 'category', None) or 'no category'}).")
    if resp.stop_reason == "max_tokens":
        raise LlmJsonError("Model answer was cut off at the token limit.")
    return _parse(text), debug
