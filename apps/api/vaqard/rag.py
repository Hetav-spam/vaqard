"""Load-aware search (VAQARD_FEATURES=rag_search).

Low load: the normal path (Tesseract OCR at upload, SQLite FTS5 + bm25 at search) stays exactly as it is.
High load: search switches to a RAG path built on Haystack:
    Gemini query embedding ─┐
                            ├─ reciprocal-rank fusion ─ top documents (+ optional one-line Gemini answer)
    BM25 over chunks ───────┘
with results cached in the install's own Redis (a private container, no public port) for a short TTL, so repeated
queries under load cost one local GET. Cached values are encrypted (AES-256-GCM, key derived from the master key).

"High load" (configurable, see RagConfig): uploads being OCR'd right now >= VAQARD_RAG_OCR_BUSY (default 2), OR
searches running right now >= VAQARD_RAG_SEARCH_BUSY (default 8). One uvicorn process, so in-process counters are exact.

Safety rules (same as the rest of Kavach):
- Role filter first: the set of document ids the user may open comes from `visible_clause()` (the same SQL gate used
  for listing, opening and FTS search) and is passed to the retrievers as a filter, so nothing outside scope is ranked.
- Cache keys are an HMAC (per-install secret) over install + user + role + scope + the exact visible-file set + index
  version, so nothing is ever shared between users, roles or installs; values hold only ids, scores, masked snippets
  and the guarded answer, are sealed in Redis (AES-256-GCM, bound to the key: a tampered or foreign entry is a miss),
  and every hit is re-authorised against the user's current scope on read.
- Relevance gate: a file is listed only if it matches a query word (BM25) or is semantically close
  (VAQARD_RAG_MIN_SIMILARITY). Dense retrieval alone always returns *something*, which used to list a user's own
  salary slip for a query that only named another employee.
- Names or IDs of employees outside the user's scope in the query: semantic-only hits are dropped (only exact word
  matches in the user's own files remain), no AI answer is generated, and the search audit row says so.
- Every Gemini call goes through llm_guard.LlmGuard: scope re-check, PII masking (Aadhaar, PAN, phone, email, bank
  account), prompt-injection stripping, a context cap, an answer check, and an `llm_call` audit row with no raw text.
  Chunks are stored in rag_chunks already masked, whether or not the id_masking flag is on.
- No key, no Redis, a Gemini error or an empty index: fall back to FTS5. Search never fails because of this path.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import re
import threading
import time
from array import array
from contextlib import contextmanager
from dataclasses import dataclass, replace

os.environ.setdefault("HAYSTACK_TELEMETRY_ENABLED", "False")  # never send usage data from a vault

from cryptography.hazmat.primitives.ciphers.aead import AESGCM  # noqa: E402
from haystack import Document, Pipeline, component  # noqa: E402
from haystack.components.joiners import DocumentJoiner  # noqa: E402
from haystack.components.retrievers.in_memory import InMemoryBM25Retriever, InMemoryEmbeddingRetriever  # noqa: E402
from haystack.document_stores.in_memory import InMemoryDocumentStore  # noqa: E402

from .auth import User, visible_clause  # noqa: E402
from .db import Database  # noqa: E402
from .llm_guard import LlmGuard, redact  # noqa: E402
from .search import _END, _START, _TOKEN, safe_snippet  # noqa: E402

log = logging.getLogger("vaqard.rag")
GEMINI = "https://generativelanguage.googleapis.com/v1beta/models"
MODES = ("auto", "always", "off")
CHUNK, OVERLAP = 900, 150
REDIS_RETRY_S = 30  # after a Redis error, search skips the cache this long (no 1 s timeout per request)
MAX_TTL = 3600  # every cache entry expires: VAQARD_RAG_CACHE_TTL is clamped to 10 s .. 1 h


def _int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


def _float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return default


@dataclass
class RagConfig:
    mode: str = "auto"            # auto: switch on load | always: RAG for every search (demo) | off: FTS only
    ocr_busy: int = 2             # uploads in OCR at once that count as high load
    search_busy: int = 8          # concurrent searches that count as high load
    cache_ttl: int = 300          # seconds a cached result lives in Redis
    top_k: int = 25
    answer: bool = True           # one-line Gemini answer from the masked top chunks
    embed_model: str = "gemini-embedding-001"
    embed_dim: int = 768
    gen_model: str = "gemini-3.8-flash"
    timeout: float = 8.0
    min_similarity: float = 0.72  # cosine a semantic-only hit needs; lexical (BM25) hits always pass

    @classmethod
    def from_env(cls) -> "RagConfig":
        mode = os.environ.get("VAQARD_RAG_MODE", "auto").strip().lower()
        return cls(mode=mode if mode in MODES else "auto", ocr_busy=max(1, _int("VAQARD_RAG_OCR_BUSY", 2)),
                   search_busy=max(1, _int("VAQARD_RAG_SEARCH_BUSY", 8)),
                   cache_ttl=min(MAX_TTL, max(10, _int("VAQARD_RAG_CACHE_TTL", 300))), top_k=max(1, _int("VAQARD_RAG_TOP_K", 25)),
                   answer=os.environ.get("VAQARD_RAG_ANSWER", "1") != "0",
                   embed_model=os.environ.get("GEMINI_EMBED_MODEL", "gemini-embedding-001"),
                   embed_dim=_int("GEMINI_EMBED_DIM", 768),
                   gen_model=os.environ.get("GEMINI_MODEL", "gemini-3.8-flash"),
                   min_similarity=_float("VAQARD_RAG_MIN_SIMILARITY", 0.72))


# ---- load ----------------------------------------------------------------------------------------------------------
class LoadMeter:
    """Thread-safe in-flight counters. `with meter.track("ocr"):` around uploads, `track("search")` around searches."""

    def __init__(self):
        self._lock = threading.Lock()
        self._n = {"ocr": 0, "search": 0}

    @contextmanager
    def track(self, kind: str):
        with self._lock:
            self._n[kind] += 1
        try:
            yield
        finally:
            with self._lock:
                self._n[kind] -= 1

    def snapshot(self) -> dict[str, int]:
        with self._lock:
            return dict(self._n)

    def high(self, cfg: RagConfig) -> tuple[bool, str]:
        n = self.snapshot()
        if n["ocr"] >= cfg.ocr_busy:
            return True, f"ocr_in_progress={n['ocr']}>={cfg.ocr_busy}"
        if n["search"] >= cfg.search_busy:
            return True, f"concurrent_searches={n['search']}>={cfg.search_busy}"
        return False, f"ocr_in_progress={n['ocr']} concurrent_searches={n['search']}"


# ---- cache -----------------------------------------------------------------------------------------------------------
class TTLCache:
    """Local Redis when VAQARD_REDIS_URL is set (the `redis` service in docker-compose); else an in-process TTL map.

    Redis runs next to Kavach on a private network with a password and no published port. Values are sealed with
    AES-256-GCM (key derived from the master key, bound to the cache key) so even a Redis dump reveals nothing.
    """

    def __init__(self, seal_key: bytes | None = None, client=None):
        self.url = os.environ.get("VAQARD_REDIS_URL", "").strip()
        self._redis = client
        if self._redis is None and self.url:
            import redis  # only when configured

            pw_file = os.environ.get("VAQARD_REDIS_PASSWORD_FILE", "")
            password = open(pw_file).read().strip() if pw_file and os.path.exists(pw_file) else None
            self._redis = redis.Redis.from_url(self.url, password=password, socket_timeout=1.0,
                                               socket_connect_timeout=1.0, decode_responses=False)
        self.backend = "redis" if self._redis is not None else "memory"
        self._aead = AESGCM(seal_key or os.urandom(32))
        self._mem: dict[str, tuple[float, str]] = {}
        self._lock = threading.Lock()
        self._down_until = 0.0  # Redis unreachable: skip it for a while instead of waiting 1 s on every search

    def _redis_ok(self) -> bool:
        return time.monotonic() >= self._down_until

    def _redis_failed(self, exc: Exception) -> None:
        self._down_until = time.monotonic() + REDIS_RETRY_S
        log.warning("cache unreachable (%s): searching without it for %ss", type(exc).__name__, REDIS_RETRY_S)

    def _seal(self, key: str, raw: str) -> bytes:
        nonce = os.urandom(12)
        return nonce + self._aead.encrypt(nonce, raw.encode(), key.encode())

    def _open(self, key: str, blob: bytes) -> str:
        return self._aead.decrypt(blob[:12], blob[12:], key.encode()).decode()

    def get(self, key: str) -> dict | None:
        if self.backend == "redis":
            if not self._redis_ok():
                return None
            try:
                blob = self._redis.get(key)
            except Exception as exc:
                self._redis_failed(exc)
                return None
        try:
            if self.backend == "redis":
                raw = self._open(key, blob) if blob else None
            else:
                with self._lock:
                    exp, raw = self._mem.get(key, (0.0, None))
                    if exp < time.monotonic():
                        self._mem.pop(key, None)
                        raw = None
            return json.loads(raw) if isinstance(raw, str) else None
        except Exception as exc:  # value not ours (tampered, other install) = cache miss
            log.warning("cache get failed: %s", type(exc).__name__)
            return None

    def set(self, key: str, value: dict, ttl: int) -> None:
        ttl = min(MAX_TTL, max(1, int(ttl)))  # never an entry without an expiry
        raw = json.dumps(value, separators=(",", ":"))
        if self.backend == "redis" and not self._redis_ok():
            return
        try:
            if self.backend == "redis":
                self._redis.set(key, self._seal(key, raw), ex=ttl)
            else:
                with self._lock:
                    if len(self._mem) > 2000:
                        self._mem.clear()
                    self._mem[key] = (time.monotonic() + ttl, raw)
        except Exception as exc:
            if self.backend == "redis":
                self._redis_failed(exc)
            else:
                log.warning("cache set failed: %s", type(exc).__name__)


# ---- Gemini, only through the guard harness (llm_guard.py) -----------------------------------------------------------
def _key() -> str:
    return os.environ.get("GEMINI_API_KEY", "")


def mask(text: str) -> str:
    return redact(text)


@component
class GeminiQueryEmbedder:
    """Haystack component; the query goes through LlmGuard (masked, injection-stripped, audited) like everything else."""

    def __init__(self, guard: LlmGuard, actor: str, role: str):
        self.guard, self.actor, self.role = guard, actor, role

    @component.output_types(embedding=list[float])
    def run(self, text: str):
        return {"embedding": self.guard.embed([text], "RETRIEVAL_QUERY", self.actor, self.role, "embed_query")[0]}


# ---- scoped store ----------------------------------------------------------------------------------------------------
_HAS_CONTENT = {"field": "content", "operator": "!=", "value": None}


def _scope_ids(filters: dict | None) -> frozenset[str] | None:
    """The role-gate filter ({"field": "meta.doc_id", "operator": "in", ...}), alone or AND-ed with the content check
    Haystack's BM25 adds. None for any other filter (handled by Haystack as usual)."""
    if not filters:
        return None
    if filters.get("field") == "meta.doc_id" and filters.get("operator") == "in":
        return frozenset(filters["value"])
    conds = filters.get("conditions") or []
    if filters.get("operator") == "AND" and len(conds) == 2 and conds[0] == _HAS_CONTENT:
        return _scope_ids(conds[1])
    return None


class ScopedStore(InMemoryDocumentStore):
    """InMemoryDocumentStore with an O(chunks) role gate. Haystack's generic `in` filter compares every chunk with
    every allowed id (and date-parses each one): O(chunks x allowed), ~40 ms of CPU per search on 300 files and far
    worse for a department. Same result: only chunks of allowed files are ranked at all."""

    def filter_documents(self, filters: dict | None = None) -> list[Document]:
        ids = _scope_ids(filters)
        if ids is None:
            return super().filter_documents(filters)
        docs = [d for d in self.storage.values() if d.meta.get("doc_id") in ids and d.content is not None]
        return docs if self.return_embedding else [replace(d, embedding=None) for d in docs]

    def embedding_retrieval(self, query_embedding: list[float], filters: dict | None = None, top_k: int = 10,
                            scale_score: bool = False, return_embedding: bool | None = False) -> list[Document]:
        ids = _scope_ids(filters)
        if ids is None:
            return super().embedding_retrieval(query_embedding, filters, top_k, scale_score, return_embedding)
        docs = [d for d in self.storage.values() if d.meta.get("doc_id") in ids and d.embedding is not None]
        if not docs or top_k <= 0:
            return []
        scores = self._compute_query_embedding_similarity_scores(query_embedding, docs, scale_score)
        keep = self.return_embedding if return_embedding is None else return_embedding
        top = sorted(zip(docs, scores, strict=True), key=lambda x: x[1], reverse=True)[:top_k]
        return [replace(d, score=float(sc), embedding=d.embedding if keep else None) for d, sc in top]


# ---- index -----------------------------------------------------------------------------------------------------------
SCHEMA = """
CREATE TABLE IF NOT EXISTS rag_chunks (
    doc_id TEXT NOT NULL, chunk_no INTEGER NOT NULL, content TEXT NOT NULL, embedding BLOB NOT NULL,
    PRIMARY KEY (doc_id, chunk_no)
);
"""


def chunks(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []
    return [text[i:i + CHUNK] for i in range(0, max(1, len(text) - OVERLAP), CHUNK - OVERLAP)]


def _snippet(content: str, query: str) -> str:
    words = [w.lower() for w in _TOKEN.findall(query) if len(w) >= 2]
    low = content.lower()
    hit = min((p for p in (low.find(w) for w in words) if p >= 0), default=0)
    start = max(0, hit - 80)
    piece = content[start:start + 240]
    for w in sorted(set(words), key=len, reverse=True):
        piece = re.sub(rf"(?i)(?<!\w)({re.escape(w)}\w*)", f"{_START}\\1{_END}", piece)
    return safe_snippet(("… " if start else "") + piece + (" …" if start + 240 < len(content) else ""))


class RagSearch:
    def __init__(self, db: Database, record=None, cfg: RagConfig | None = None, cache_key: bytes | None = None):
        """record(actor, role, detail) writes an `llm_call` audit row for every Gemini call (via LlmGuard)."""
        self.db, self.cfg = db, cfg or RagConfig.from_env()
        cache_key = cache_key or os.urandom(32)  # per install (derived from the master key in main.py)
        self._key_secret = hmac.new(cache_key, b"kavach rag cache key name", hashlib.sha256).digest()
        self.guard = LlmGuard(record or (lambda *a: None), embed_model=self.cfg.embed_model,
                              embed_dim=self.cfg.embed_dim, gen_model=self.cfg.gen_model, timeout=self.cfg.timeout)
        self.meter, self.cache = LoadMeter(), TTLCache(cache_key)
        self.store = ScopedStore(embedding_similarity_function="cosine")
        self._lock = threading.RLock()
        # Index version for cache keys: bumped whenever a file's chunks change or go, so a re-OCR'd or retyped file
        # never serves an old snippet. Random per start (one process), so entries from before a restart are unreachable.
        self._epoch, self._gen = os.urandom(6).hex(), 0
        with db.tx() as c:
            c.execute(SCHEMA.strip().rstrip(";"))
        self._load()

    @property
    def ready(self) -> bool:
        return bool(_key())

    def _load(self) -> None:
        docs = [Document(id=f"{r['doc_id']}:{r['chunk_no']}", content=r["content"],
                         embedding=list(array("f", r["embedding"])), meta={"doc_id": r["doc_id"]})
                for r in self.db.all("SELECT * FROM rag_chunks")]
        if docs:
            with self._lock:
                self.store.write_documents(docs, policy="overwrite")

    def indexed(self) -> int:
        return self.db.one("SELECT COUNT(DISTINCT doc_id) AS n FROM rag_chunks")["n"]

    def index_doc(self, doc_id: str) -> int:
        """Chunk the (masked) index text of one document, embed with Gemini, persist and add to the store."""
        row = self.db.one("SELECT content FROM docs_fts WHERE doc_id = ?", (doc_id,))
        parts = [mask(p) for p in chunks(row["content"] if row else "")]
        if not parts or not self.ready:
            return 0
        vectors = self.guard.embed(parts, "RETRIEVAL_DOCUMENT", "system", "system", "embed_index")
        with self.db.tx() as c:
            c.execute("DELETE FROM rag_chunks WHERE doc_id = ?", (doc_id,))
            c.executemany("INSERT INTO rag_chunks VALUES (?,?,?,?)",
                          [(doc_id, i, p, array("f", v).tobytes()) for i, (p, v) in enumerate(zip(parts, vectors))])
        with self._lock:
            old = [d.id for d in self.store.filter_documents({"field": "meta.doc_id", "operator": "==", "value": doc_id})]
            if old:
                self.store.delete_documents(old)  # a shorter new text must not keep the old tail chunks
            self.store.write_documents([Document(id=f"{doc_id}:{i}", content=p, embedding=v, meta={"doc_id": doc_id})
                                        for i, (p, v) in enumerate(zip(parts, vectors))], policy="overwrite")
            self._gen += 1
        return len(parts)

    def index_async(self, doc_id: str) -> None:
        if self.ready:
            threading.Thread(target=self._safe_index, args=(doc_id,), daemon=True).start()

    def _safe_index(self, doc_id: str) -> None:
        try:
            self.index_doc(doc_id)
        except Exception as exc:
            log.warning("RAG indexing of %s failed (FTS still works): %s", doc_id, exc)

    def backfill(self) -> None:
        """Embed documents uploaded before the flag was on (or while Gemini was unreachable)."""
        if not self.ready:
            return
        for r in self.db.all("SELECT id FROM documents WHERE id NOT IN (SELECT DISTINCT doc_id FROM rag_chunks)"):
            self._safe_index(r["id"])

    def forget(self, doc_id: str) -> None:
        with self.db.tx() as c:
            c.execute("DELETE FROM rag_chunks WHERE doc_id = ?", (doc_id,))
        with self._lock:
            ids = [d.id for d in self.store.filter_documents({"field": "meta.doc_id", "operator": "==", "value": doc_id})]
            if ids:
                self.store.delete_documents(ids)
            self._gen += 1

    # ---- query -------------------------------------------------------------------------------------------------------
    def should_use(self) -> tuple[bool, str]:
        if self.cfg.mode == "off":
            return False, "mode=off"
        if not self.ready:
            return False, "no GEMINI_API_KEY"
        if self.cfg.mode == "always":
            return True, "mode=always"
        return self.meter.high(self.cfg)

    def _scope_key(self, user: User, q: str, allowed: list[str]) -> str:
        # The exact set of files this user may see is part of the key: a transfer, delete or upload changes it,
        # so a cached answer can never outlive a change in who may see what.
        allowed_hash = hashlib.sha256("\n".join(sorted(allowed)).encode()).hexdigest()
        scope = {"all": "all", "dept": f"dept:{user.department}:{user.employee_id}"}.get(
            user.search_scope, f"own:{user.employee_id}")
        # v4: per-user (never shared between people, even with the same role), keyed with the install's secret so
        # two installs on one Redis can never read each other's entries. Older-version entries are never read again.
        raw = f"v4|{user.username}|{user.role}|{scope}|{allowed_hash}|{self._epoch}.{self._gen}|{mask(q).lower()}"
        return "kavach:rag:" + hmac.new(self._key_secret, raw.encode(), hashlib.sha256).hexdigest()

    def _outside_terms(self, user: User, q: str) -> list[str]:
        """Query words that name (or give the ID of) an employee outside the user's scope, and nobody inside it."""
        if user.search_scope == "all":
            return []
        words = {w.lower() for w in _TOKEN.findall(q) if len(w) >= 3}
        if not words:
            return []
        inside: set[str] = set()
        outside: set[str] = set()
        for r in self.db.all("SELECT employee_id, name, department FROM employees"):
            mine = r["employee_id"] == user.employee_id or (
                user.search_scope == "dept" and r["department"] == user.department)
            toks = {t.lower() for t in _TOKEN.findall(r["name"]) if len(t) >= 3} | {r["employee_id"].lower()}
            (inside if mine else outside).update(toks)
        return sorted(words & (outside - inside))

    def _allowed_ids(self, user: User) -> list[str]:
        cond, params = visible_clause(user, "d")
        return [r["id"] for r in self.db.all(f"SELECT d.id FROM documents d WHERE {cond}", params)]

    def _pipeline(self, user: User) -> Pipeline:
        p = Pipeline()
        p.add_component("embed", GeminiQueryEmbedder(self.guard, user.username, user.role))
        p.add_component("dense", InMemoryEmbeddingRetriever(self.store, top_k=self.cfg.top_k))
        p.add_component("bm25", InMemoryBM25Retriever(self.store, top_k=self.cfg.top_k))
        p.add_component("join", DocumentJoiner(join_mode="reciprocal_rank_fusion", top_k=self.cfg.top_k))
        p.connect("embed.embedding", "dense.query_embedding")
        p.connect("dense", "join")
        p.connect("bm25", "join")
        return p

    def search(self, user: User, q: str) -> dict | None:
        """Return {"hits": [...], "answer": str|None, "cached": bool} or None to fall back to FTS5.

        `user` must come from the request's auth gate (a valid, active session, reloaded from the database). The
        permission is checked again here, before the cache is read or written, so no caller can skip it."""
        if not user.can("doc.read"):
            raise PermissionError("doc.read required")
        allowed = self._allowed_ids(user)
        allowed_set = set(allowed)
        outside = self._outside_terms(user, q)
        guard = {"outside_scope_terms": len(outside)}
        key = self._scope_key(user, q, allowed)
        hit = self.cache.get(key)
        if hit is not None:
            # Re-authorise on read: never trust what came back from the cache.
            hits = [h for h in hit.get("hits", []) if isinstance(h, dict) and h.get("id") in allowed_set]
            answer = hit.get("answer") if len(hits) == len(hit.get("hits", [])) and not outside else None
            return {"hits": hits, "answer": answer, "cached": True, **guard}
        if not allowed:
            return {"hits": [], "answer": None, "cached": False, **guard}
        filters = {"field": "meta.doc_id", "operator": "in", "value": allowed}  # role gate BEFORE ranking
        mq = mask(q)
        try:
            out = self._pipeline(user).run({"embed": {"text": mq}, "dense": {"filters": filters},
                                            "bm25": {"query": mq, "filters": filters}},
                                           include_outputs_from={"dense", "bm25"})
        except Exception as exc:  # Gemini down, quota, index being written: never fail a search
            log.warning("RAG search failed, using FTS5: %s", exc)
            return None
        # Relevance gate. Lexical: the chunk contains a query word (BM25L scores are > 0 only then). Semantic: cosine
        # at or above min_similarity. A query naming someone outside scope gets lexical matches only.
        lexical = {d.id for d in out["bm25"]["documents"]}
        semantic = set() if outside else {d.id for d in out["dense"]["documents"]
                                          if (d.score or 0) >= self.cfg.min_similarity}
        chunks_ = [d for d in out["join"]["documents"]
                   if d.meta.get("doc_id") in allowed_set and (d.id in lexical or d.id in semantic)]
        best: dict[str, Document] = {}
        for d in chunks_:  # one result per document: its best chunk
            if d.meta["doc_id"] not in best:
                best[d.meta["doc_id"]] = d
        hits = [{"id": i, "score": round(float(d.score or 0), 4), "snippet_html": _snippet(d.content or "", q)}
                for i, d in best.items()]
        answer = None
        if self.cfg.answer and hits and not outside:
            answer = self.guard.answer(q, [(d.meta["doc_id"], d.content or "") for d in best.values()], allowed_set,
                                       lambda: self._outside(allowed_set), user.username, user.role)
        value = {"hits": hits, "answer": answer}
        self.cache.set(key, value, self.cfg.cache_ttl)
        return {**value, "cached": False, **guard}

    def _outside(self, allowed: set[str]) -> list[str]:
        """Chunks the user may NOT see: the guard blocks an answer that repeats any of them."""
        return [r["content"] for r in self.db.all("SELECT doc_id, content FROM rag_chunks") if r["doc_id"] not in allowed]

    def status(self) -> dict:
        use, reason = self.should_use()
        return {"mode": self.cfg.mode, "path_now": "rag" if use else "fts", "reason": reason,
                "load": self.meter.snapshot(), "thresholds": {"ocr_in_progress": self.cfg.ocr_busy,
                                                              "concurrent_searches": self.cfg.search_busy},
                "gemini": self.ready, "cache": self.cache.backend, "cache_ttl_seconds": self.cfg.cache_ttl,
                "min_similarity": self.cfg.min_similarity,
                "indexed_documents": self.indexed(), "embed_model": self.cfg.embed_model, "framework": "Haystack",
                "llm_guard": {"max_chunks": self.guard.max_chunks, "max_chars": self.guard.max_chars}}
