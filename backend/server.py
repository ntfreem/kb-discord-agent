import hmac
import logging
import os
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from dotenv import load_dotenv
from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException
from motor.motor_asyncio import AsyncIOMotorClient
from pydantic import BaseModel, Field
from starlette.middleware.cors import CORSMiddleware

load_dotenv(Path(__file__).parent / ".env")

from discord_agent import agent, gridscan, llm  # noqa: E402
from discord_agent.config import MODELS, access_key, anthropic_api_key, default_model, kb_database_url  # noqa: E402
from discord_agent.conversation import TriggerNotFound  # noqa: E402
from discord_agent.identifiers import find_identifiers  # noqa: E402
from discord_agent.kb import get_kb  # noqa: E402
from discord_agent.kb_mock_data import MOCK_KB  # noqa: E402
from discord_agent.llm import LlmJsonError  # noqa: E402
from discord_agent.samples import SAMPLES  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

client = AsyncIOMotorClient(os.environ["MONGO_URL"])
db = client[os.environ["DB_NAME"]]


def check_key(x_access_key: Optional[str] = Header(default=None)):
    key = access_key()
    if key and not hmac.compare_digest((x_access_key or "").encode(), key.encode()):
        raise HTTPException(401, "Invalid or missing X-Access-Key")


def _warnings() -> list[str]:
    out = []
    if not anthropic_api_key():
        out.append("ANTHROPIC_API_KEY is not set")
    if not access_key():
        out.append("DRAFT_AGENT_ACCESS_KEY is not set: the API is open to anyone who can reach it")
    if not kb_database_url():
        out.append("KB_DATABASE_URL is not set: using the MOCK knowledge base")
    if gridscan.mode() == "mock":
        out.append("GRIDSCAN_AGENT_URL is not set: using the MOCK GridScan agent")
    return out


@asynccontextmanager
async def lifespan(_app: FastAPI):
    for w in _warnings():
        logger.warning(w)
    yield
    client.close()


app = FastAPI(title="BridgeBot Discord Draft Agent", lifespan=lifespan)
api = APIRouter(prefix="/api", dependencies=[Depends(check_key)])


class DraftRequest(BaseModel):
    instance_id: str = "demo"
    guild_id: Optional[str] = None
    channel_id: Optional[str] = None
    channel_name: Optional[str] = None
    trigger_message_id: str
    messages: list[dict[str, Any]] = Field(min_length=1)
    model: Optional[str] = None
    dry_run: bool = False
    # The caller's Anthropic key for this run (BridgeBot's Discord key); else ANTHROPIC_API_KEY. Never stored.
    api_key: Optional[str] = Field(default=None, repr=False)


class Run(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    created_at: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    status: str
    model: str
    trigger_preview: str = ""
    request: dict
    result: Optional[dict] = None
    error: str = ""

    def to_mongo(self) -> dict:
        return self.model_dump()

    @classmethod
    def from_mongo(cls, doc: dict) -> "Run":
        doc = {k: v for k, v in doc.items() if k != "_id"}
        return cls(**doc)


@api.get("/health")
async def health():
    return {"ok": True, "default_model": default_model(), "models": MODELS, "kb": await get_kb().status(),
            "gridscan": await gridscan.health(), "llm_key_configured": bool(anthropic_api_key()),
            "kb_url_configured": bool(kb_database_url()), "access_key_required": bool(access_key()),
            "warnings": _warnings()}


@api.get("/samples")
async def samples():
    return {"samples": SAMPLES}


@api.post("/draft")
async def draft(req: DraftRequest):
    model = req.model or default_model()
    if model not in MODELS:
        raise HTTPException(400, f"Unknown model {model}")
    payload = {**req.model_dump(exclude={"api_key"}), "model": model}
    run = Run(status="error", model=model, request=payload)
    token = llm.request_api_key.set((req.api_key or "").strip())
    try:
        result = await agent.run(payload)
        result["key_source"] = llm.key_source()
        run.status, run.result = result["status"], result
        run.trigger_preview = result["trigger"]["content"][:160]
    except TriggerNotFound as e:
        raise HTTPException(400, str(e))
    except LlmJsonError as e:
        run.error = str(e)
        if not req.dry_run:
            await db.draft_runs.insert_one(run.to_mongo())
        raise HTTPException(424, str(e))
    except Exception as e:
        logger.exception("draft failed")
        run.error = f"{type(e).__name__}: {str(e)[:300]}"
        if not req.dry_run:
            await db.draft_runs.insert_one(run.to_mongo())
        raise HTTPException(502, run.error)
    finally:
        llm.request_api_key.reset(token)
    if not req.dry_run:
        await db.draft_runs.insert_one(run.to_mongo())
    return {**run.result, "run_id": run.id, "saved": not req.dry_run, "created_at": run.created_at}


@api.get("/runs")
async def runs():
    docs = await db.draft_runs.find({}, {"result": 0}).sort("created_at", -1).to_list(200)
    return {"runs": [Run.from_mongo(d).model_dump(exclude={"request", "result"}) for d in docs]}


@api.get("/runs/{run_id}")
async def get_run(run_id: str):
    doc = await db.draft_runs.find_one({"id": run_id})
    if not doc:
        raise HTTPException(404, "Run not found")
    return Run.from_mongo(doc).model_dump()


class SearchRequest(BaseModel):
    query: str
    instance_id: str = "demo"


@api.post("/kb/search")
async def kb_search(req: SearchRequest):
    try:
        return await get_kb().search(req.query, req.instance_id)
    except Exception as e:
        raise HTTPException(502, f"KB search failed: {type(e).__name__}: {str(e)[:200]}")


@api.get("/kb/entries")
async def kb_entries():
    return {"mode": get_kb().mode, "entries": MOCK_KB if get_kb().mode == "mock" else []}


class TextRequest(BaseModel):
    text: str


@api.post("/identifiers")
async def check_identifiers(req: TextRequest):
    return {"identifiers": find_identifiers(req.text)}


app.include_router(api)
_origins = [o.strip() for o in os.environ.get("CORS_ORIGINS", "*").split(",") if o.strip()]
# No cookies are used (auth is the X-Access-Key header), so credentials stay off.
app.add_middleware(CORSMiddleware, allow_credentials=False, allow_origins=_origins,
                   allow_methods=["*"], allow_headers=["*"])
