"""KB search: hybrid BM25 + vector with reciprocal rank fusion, like BridgeBot's search_knowledge.

With KB_DATABASE_URL set, searches the user's ParadeDB (read-only session). Otherwise searches a MOCK in-memory KB
with an in-process BM25 and a hashed term-vector stand-in for pgvector.
"""
import asyncio
import logging
import math
import re
import threading
from collections import Counter

from .config import KB_EMBED_MODEL, kb_database_url, kb_embed_cache, kb_min_similarity
from .kb_mock_data import MOCK_KB

logger = logging.getLogger(__name__)
RRF_K = 60
CANDIDATES = 40
TOP_N = 6
MOCK_MIN_SIM = 0.08
_STOP = frozenset("""a about after all am an and any are as at be been but by can could did do does for from had has have how i if in
into is it its just me my no not of on or our so some than that the their them then there these they this to too up was we were what
when where which who why will with would you your hi hello hey please thanks thank help need get got still""".split())


def _tokens(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z0-9]+", (text or "").lower()) if len(w) > 1 and w not in _STOP]


class MockKB:
    mode = "mock"

    def __init__(self, entries):
        self.entries = entries
        self.docs = [_tokens(f"{e['title']} {e['content']}") for e in entries]
        self.avgdl = sum(map(len, self.docs)) / len(self.docs)
        self.df = Counter(t for d in self.docs for t in set(d))

    def _bm25(self, q):
        n, out = len(self.docs), []
        for i, d in enumerate(self.docs):
            tf, score = Counter(d), 0.0
            for t in q:
                if t in tf:
                    idf = math.log(1 + (n - self.df[t] + 0.5) / (self.df[t] + 0.5))
                    score += idf * tf[t] * 2.2 / (tf[t] + 1.2 * (0.25 + 0.75 * len(d) / self.avgdl))
            if score > 0:
                out.append((i, score))
        return sorted(out, key=lambda x: -x[1])[:CANDIDATES]

    @staticmethod
    def _vec(text):
        grams = Counter()
        for w in _tokens(text):
            grams[w] += 1
            grams.update(w[i:i + 3] for i in range(max(1, len(w) - 2)))
        return grams

    def _vector(self, query):
        qv = self._vec(query)
        qn = math.sqrt(sum(v * v for v in qv.values())) or 1
        out = []
        for i, e in enumerate(self.entries):
            dv = self._vec(f"{e['title']} {e['content']}")
            sim = sum(qv[k] * dv.get(k, 0) for k in qv) / (qn * (math.sqrt(sum(v * v for v in dv.values())) or 1))
            if sim >= MOCK_MIN_SIM:
                out.append((i, sim))
        return sorted(out, key=lambda x: -x[1])[:CANDIDATES]

    async def search(self, query: str, instance_id: str = "") -> dict:
        q = _tokens(query)
        if not q:
            return {"mode": self.mode, "query": query, "results": [], "warnings": ["empty query"]}
        rows: dict[int, dict] = {}
        for name, ranking in (("bm25", self._bm25(q)), ("similarity", self._vector(query))):
            for rank, (i, s) in enumerate(ranking, 1):
                r = rows.setdefault(i, {"bm25": None, "similarity": None, "rrf": 0.0})
                r[name] = round(s, 4)
                r["rrf"] += 1.0 / (RRF_K + rank)
        out = []
        for i, r in rows.items():
            e = self.entries[i]
            score = r["rrf"] * (1.0 + (e.get("priority") or 0) * 0.1)
            out.append({"source_id": e["id"], "title": e["title"], "kind": e["type"], "url": e.get("url") or "",
                        "content": e["content"], "priority": e.get("priority") or 0, **r, "rrf": round(r["rrf"], 5),
                        "score": round(score, 5)})
        out.sort(key=lambda x: -x["score"])
        # Weak single-signal matches are dropped so unrelated questions don't find "evidence".
        out = [r for r in out if r["bm25"] and r["bm25"] > 2.0 or (r["similarity"] or 0) > 0.2]
        return {"mode": self.mode, "query": query, "results": out[:TOP_N], "warnings": ["mock_kb"]}

    async def status(self) -> dict:
        return {"mode": self.mode, "connected": True, "entries": len(self.entries), "detail": "MOCK KB (in-memory)"}


class ParadeKB:
    """BridgeBot's knowledge_chunks / knowledge_sources_index tables, read-only."""
    mode = "paradedb"

    def __init__(self, url):
        self.url, self.pool, self.embedder, self.error = url, None, None, ""
        self._pool_lock = asyncio.Lock()
        self._embed_lock = threading.Lock()
        self._embed_failed = False

    async def _pool(self):
        async with self._pool_lock:
            if self.pool is None:
                import asyncpg
                self.pool = await asyncpg.create_pool(self.url, min_size=1, max_size=4, command_timeout=20,
                                                      server_settings={"default_transaction_read_only": "on"})
        return self.pool

    def _embed(self, text):
        """Query vector as a pgvector literal, or None when embeddings are unavailable (BM25 only)."""
        try:
            with self._embed_lock:
                if self.embedder is None and not self._embed_failed:
                    from fastembed import TextEmbedding
                    self.embedder = TextEmbedding(KB_EMBED_MODEL, **({"cache_dir": kb_embed_cache()} if kb_embed_cache() else {}))
            if self.embedder is None:
                return None
            v = next(iter(self.embedder.query_embed([text])))
            return "[" + ",".join(f"{x:.6f}" for x in v) + "]"
        except Exception as e:
            self._embed_failed = True
            self.error = f"vector disabled: {type(e).__name__}"
            logger.warning("KB embeddings unavailable, using BM25 only: %s", e)
            return None

    async def search(self, query: str, instance_id: str = "") -> dict:
        warnings = []
        pool = await self._pool()
        words = " ".join(_tokens(re.sub(r'[+\-!(){}\[\]^"~*?:\\/]', " ", query)))
        sel = ("SELECT c.id, c.source_id, c.title, c.content, c.part, c.parts, s.priority, s.type, s.url, {score} "
               "FROM knowledge_chunks c JOIN knowledge_sources_index s ON s.id = c.source_id "
               "WHERE c.instance_id = $1 AND s.is_active = true AND {cond} ORDER BY {order} LIMIT $3")
        bm25, vec = [], []
        if words:
            async with pool.acquire() as conn:
                bm25 = await conn.fetch(sel.format(score="paradedb.score(c.id) AS bm25",
                                                   cond="c.id @@@ paradedb.parse($2, lenient => true)",
                                                   order="paradedb.score(c.id) DESC"), instance_id, words, CANDIDATES)
        # Embedding is CPU work (and a model download the first time): keep it off the event loop.
        vector = await asyncio.to_thread(self._embed, query)
        if vector:
            try:
                async with pool.acquire() as conn:
                    async with conn.transaction():
                        await conn.execute("SET LOCAL hnsw.iterative_scan = relaxed_order")
                        vec = await conn.fetch(sel.format(score="1 - (c.embedding <=> $2::vector) AS similarity",
                                                          cond="c.embedding IS NOT NULL",
                                                          order="c.embedding <=> $2::vector"), instance_id, vector, CANDIDATES)
                vec = [r for r in vec if r["similarity"] >= kb_min_similarity()]
            except Exception as e:
                # A vector failure must not throw away the BM25 matches.
                logger.warning("KB vector search failed, using BM25 only: %s", e)
                warnings.append(f"vector search failed: {type(e).__name__}")
                vec = []
        else:
            warnings.append(self.error or "vector unavailable")
        rows: dict[str, dict] = {}
        for name, ranking in (("bm25", bm25), ("similarity", vec)):
            for rank, r in enumerate(ranking, 1):
                e = rows.setdefault(r["id"], {**dict(r), "bm25": None, "similarity": None, "rrf": 0.0})
                e[name] = round(float(r[name]), 4)
                e["rrf"] += 1.0 / (RRF_K + rank)
        out = [{"source_id": r["source_id"], "title": r["title"], "kind": r["type"], "url": r.get("url") or "",
                "content": r["content"], "priority": r.get("priority") or 0, "bm25": r["bm25"],
                "similarity": r["similarity"], "rrf": round(r["rrf"], 5),
                "score": round(r["rrf"] * (1.0 + (r.get("priority") or 0) * 0.1), 5)} for r in rows.values()]
        out.sort(key=lambda x: -x["score"])
        return {"mode": self.mode, "query": query, "results": out[:TOP_N], "warnings": warnings}

    async def status(self) -> dict:
        try:
            pool = await self._pool()
            async with pool.acquire() as conn:
                n = await conn.fetchval("SELECT count(*) FROM knowledge_sources_index WHERE is_active = true")
            return {"mode": self.mode, "connected": True, "entries": n, "detail": "ParadeDB (read-only)"}
        except Exception as e:
            return {"mode": self.mode, "connected": False, "entries": 0, "detail": f"{type(e).__name__}: {str(e)[:160]}"}


_kb = None


def get_kb():
    global _kb
    if _kb is None:
        url = kb_database_url()
        _kb = ParadeKB(url) if url else MockKB(MOCK_KB)
    return _kb
