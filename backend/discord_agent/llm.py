import json
import os
import re
import time
import uuid

from emergentintegrations.llm.chat import LlmChat, UserMessage


class LlmJsonError(Exception):
    pass


def _parse(text: str) -> dict:
    m = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.S)
    body = m.group(1) if m else text[text.find("{"): text.rfind("}") + 1]
    try:
        return json.loads(body)
    except Exception as e:
        raise LlmJsonError(f"Model did not return valid JSON: {text[:300]}") from e


async def ask_json(system: str, user: str, model: str) -> tuple[dict, dict]:
    """One single-shot call. Returns (parsed JSON, debug record)."""
    t0 = time.monotonic()
    chat = LlmChat(api_key=os.environ["EMERGENT_LLM_KEY"], session_id=str(uuid.uuid4()),
                   system_message=system).with_model("anthropic", model).with_params(max_tokens=4000)
    text = await chat.send_message(UserMessage(text=user))
    debug = {"system": system, "user": user, "output": text, "ms": int((time.monotonic() - t0) * 1000)}
    return _parse(text), debug
