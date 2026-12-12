"""Load-aware RAG search (VAQARD_FEATURES=rag_search): Haystack + Gemini + local Redis TTL cache, FTS5 under low load.

Gemini and Redis are faked here (no network): embeddings are a bag-of-words hash, so ranking is deterministic.
"""
from __future__ import annotations

import dataclasses
import hashlib
import json

import pytest
from fastapi.testclient import TestClient

from vaqard import llm_guard
from vaqard import rag as rag_mod
from vaqard.auth import load_user
from vaqard.config import Settings
from vaqard.crypto import write_master_secret
from vaqard.main import create_app
from vaqard.masking import verhoeff_ok

ADMIN_PW = "correct horse battery"
SENT: list[str] = []  # every text that would have gone to Gemini


def _aadhaar() -> str:
    base = "23456789012"
    return next(base + str(d) for d in range(10) if verhoeff_ok(base + str(d)))


AADHAAR = _aadhaar()


ANSWER = {"text": "Found in your documents."}


def _vec(t):
    v = [0.0] * 64
    for w in rag_mod._TOKEN.findall(t.lower()):
        v[int(hashlib.md5(w.encode()).hexdigest(), 16) % 64] += 1.0
    return [x + 1e-6 for x in v]


def fake_transport(url, body, timeout):
    """Stands in for Gemini. Records the exact JSON that would leave the server."""
    SENT.append(json.dumps(body))
    if url.endswith(":batchEmbedContents"):
        return {"embeddings": [{"values": _vec(r["content"]["parts"][0]["text"])} for r in body["requests"]]}
    return {"candidates": [{"content": {"parts": [{"text": ANSWER["text"]}]}}]}


@pytest.fixture(autouse=True)
def fake_gemini(monkeypatch):
    SENT.clear()
    ANSWER["text"] = "Found in your documents."
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.delenv("VAQARD_REDIS_URL", raising=False)
    monkeypatch.setenv("VAQARD_RAG_MODE", "auto")
    monkeypatch.setattr(llm_guard, "_transport", fake_transport)
    monkeypatch.setattr(rag_mod.RagSearch, "index_async", rag_mod.RagSearch.index_doc)  # synchronous in tests


def _client(tmp_path, features=("rag_search",)):
    key = tmp_path / "secrets" / "master_key"
    write_master_secret(key)
    s = Settings(data_dir=tmp_path / "data", master_key_file=key, features=frozenset(features), ollama_url="",
                 ollama_model="none", ollama_timeout=1, jwt_ttl_minutes=60, web_dist=None, seed_demo=False,
                 setup_code="test-setup-code-1234")
    return TestClient(create_app(s))


def _h(token):
    return {"Authorization": f"Bearer {token}"}


def _setup(c):
    r = c.post("/api/setup", json={"company": "Orion BPO Services (fictional)", "name": "Asha Rao", "username": "asha",
                                   "password": ADMIN_PW, "employee_id": "E001", "department": "HR",
                                   "setup_code": "test-setup-code-1234"})
    assert r.status_code == 200, r.text
    return _h(r.json()["token"])


def _user(c, h, username, role, dept, emp=None):
    body = {"username": username, "name": username.title() + " X", "role": role, "department": dept,
            "temporary_password": "temp-pass-2026-x"}
    if emp:
        body["employee_id"] = emp
    assert c.post("/api/users", headers=h, json=body).status_code == 201
    t = c.post("/api/auth/login", json={"username": username, "password": "temp-pass-2026-x"}).json()["token"]
    t = c.post("/api/me/password", headers=_h(t), json={"current_password": "temp-pass-2026-x",
                                                         "new_password": "real-pass-2026-x"}).json()["token"]
    return _h(t)


def _vault(c):
    h = _setup(c)
    for emp, name, dept in [("E200", "Arjun M", "Finance"), ("E300", "Neha P", "Ops")]:
        assert c.post("/api/employees", headers=h, json={"employee_id": emp, "name": name, "department": dept}
                      ).status_code == 201
    docs = {"E200": f"Relocation bonus letter for Arjun. Aadhaar {AADHAAR[:4]} {AADHAAR[4:8]} {AADHAAR[8:]}. "
                    "PAN ABCPE1234F. Bonus paid in March.",
            "E300": "Relocation bonus policy for Ops. Notice period is ninety days."}
    for emp, text in docs.items():
        r = c.post("/api/documents", headers=h, data={"owner_employee_id": emp},
                   files={"file": (f"{emp}.txt", text.encode(), "text/plain")})
        assert r.status_code == 200, r.text
    return h


def _mode(c, h, mode):
    assert c.post("/api/search/mode", headers=h, json={"mode": mode}).status_code == 200


def test_off_by_default(tmp_path):
    c = _client(tmp_path, ())
    h = _vault(c)
    r = c.get("/api/search?q=relocation", headers=h).json()
    assert r["total"] == 2 and "path" not in r
    assert c.get("/api/search/status", headers=h).status_code == 404
    assert c.app.state.rag is None and not SENT  # nothing embedded, nothing sent


def test_low_load_stays_on_fts(tmp_path):
    c = _client(tmp_path)
    h = _vault(c)
    r = c.get("/api/search?q=relocation bonus", headers=h).json()
    assert r["path"] == "fts" and r["total"] == 2
    assert c.get("/api/search/status", headers=h).json()["path_now"] == "fts"


def test_high_load_switches_to_rag_and_audits(tmp_path):
    c = _client(tmp_path)
    h = _vault(c)
    meter = c.app.state.rag.meter
    with meter.track("ocr"), meter.track("ocr"):  # two uploads in OCR = default high-load threshold
        assert c.get("/api/search/status", headers=h).json()["path_now"] == "rag"
        r = c.get("/api/search?q=relocation bonus", headers=h).json()
    assert r["path"] == "rag" and r["cached"] is False and r["total"] == 2
    assert r["answer"] == "Found in your documents."
    assert "ocr_in_progress=2" in r["reason"]
    entries = c.get("/api/audit?action=search", headers=h).json()["entries"]
    assert "path=rag" in entries[0]["detail"]


def test_concurrent_search_threshold_is_configurable(tmp_path, monkeypatch):
    monkeypatch.setenv("VAQARD_RAG_SEARCH_BUSY", "1")  # every search counts as busy
    c = _client(tmp_path)
    h = _vault(c)
    assert c.get("/api/search?q=notice", headers=h).json()["path"] == "rag"


def test_role_filter_applies_before_ranking_and_cache_is_per_scope(tmp_path):
    c = _client(tmp_path)
    h = _vault(c)
    _mode(c, h, "always")
    fin = _user(c, h, "fin", "hr", "Finance")
    ops = _user(c, h, "ops", "hr", "Ops")
    emp = _user(c, h, "neha", "employee", "Ops", "E300")

    a = c.get("/api/search?q=relocation bonus", headers=h).json()
    assert a["path"] == "rag" and {x["document"]["owner_employee_id"] for x in a["results"]} == {"E200", "E300"}
    f = c.get("/api/search?q=relocation bonus", headers=fin).json()
    assert f["cached"] is False  # admin's cached result is NOT reused for HR
    assert [x["document"]["owner_employee_id"] for x in f["results"]] == ["E200"]
    o = c.get("/api/search?q=relocation bonus", headers=ops).json()
    assert [x["document"]["owner_employee_id"] for x in o["results"]] == ["E300"]
    e = c.get("/api/search?q=relocation bonus", headers=emp).json()
    assert [x["document"]["owner_employee_id"] for x in e["results"]] == ["E300"]

    again = c.get("/api/search?q=relocation bonus", headers=fin).json()
    assert again["cached"] is True and [x["document"]["owner_employee_id"] for x in again["results"]] == ["E200"]
    assert "path=rag cached" in c.get("/api/audit?action=search", headers=h).json()["entries"][0]["detail"]


def test_cached_answer_never_outlives_a_transfer(tmp_path):
    """Finance HR's cached RAG answer about E200 must not be served after E200 moves to Ops."""
    c = _client(tmp_path)
    h = _vault(c)
    _mode(c, h, "always")
    fin = _user(c, h, "fin", "hr", "Finance")
    first = c.get("/api/search?q=relocation bonus", headers=fin).json()
    assert first["answer"] and [x["document"]["owner_employee_id"] for x in first["results"]] == ["E200"]

    assert c.patch("/api/employees/E200", headers=h, json={"department": "Ops"}).status_code == 200
    after = c.get("/api/search?q=relocation bonus", headers=fin).json()
    assert after["cached"] is False  # the visible set changed, so the old cache key no longer matches
    assert after["total"] == 0 and after["results"] == [] and after["answer"] is None


def test_ids_are_masked_before_gemini_index_and_cache(tmp_path):
    c = _client(tmp_path)
    h = _vault(c)
    _mode(c, h, "always")
    c.get(f"/api/search?q=aadhaar {AADHAAR}", headers=h)
    blob = "\n".join(SENT)
    assert AADHAAR not in blob and AADHAAR[:4] + " " + AADHAAR[4:8] not in blob and "ABCPE1234F" not in blob
    assert "XXXX XXXX " + AADHAAR[8:] in blob
    db = c.app.state.db
    stored = " ".join(r["content"] for r in db.all("SELECT content FROM rag_chunks"))
    assert "ABCPE1234F" not in stored and AADHAAR[4:8] not in stored
    cache = json.dumps(c.app.state.rag.cache._mem)
    assert AADHAAR not in cache and "ABCPE1234F" not in cache


def test_local_redis_gets_hashed_key_and_sealed_value(tmp_path, monkeypatch):
    """The cache is the install's own Redis: hashed keys, TTL, and values encrypted so a dump shows nothing."""
    import redis

    store: dict = {}

    class FakeRedis:
        def get(self, k):
            return store.get(k, (None,))[0]

        def set(self, k, v, ex=None):
            store[k] = (v, ex)

    seen = {}
    monkeypatch.setenv("VAQARD_REDIS_URL", "redis://redis:6379/0")
    pw = tmp_path / "redis_password"
    pw.write_text("s3cret-redis-pw\n")
    monkeypatch.setenv("VAQARD_REDIS_PASSWORD_FILE", str(pw))
    monkeypatch.setattr(redis.Redis, "from_url", lambda url, **kw: seen.update(url=url, **kw) or FakeRedis())
    c = _client(tmp_path)
    h = _vault(c)
    _mode(c, h, "always")
    assert c.get("/api/search/status", headers=h).json()["cache"] == "redis"
    assert seen["url"] == "redis://redis:6379/0" and seen["password"] == "s3cret-redis-pw"
    first = c.get("/api/search?q=relocation bonus", headers=h).json()
    (key, (blob, ttl)), = store.items()
    assert key.startswith("kavach:rag:") and "relocation" not in key and ttl == 300
    assert b"relocation" not in blob and b"hits" not in blob and AADHAAR.encode() not in blob  # sealed
    again = c.get("/api/search?q=relocation bonus", headers=h).json()
    assert again["cached"] is True and again["total"] == first["total"]
    store[key] = (blob[:-1] + bytes([blob[-1] ^ 1]), ttl)  # tampered value: treated as a miss, never trusted
    assert c.get("/api/search?q=relocation bonus", headers=h).json()["cached"] is False


def test_falls_back_to_fts_without_key_or_on_gemini_error(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY")
    c = _client(tmp_path)
    h = _vault(c)
    _mode(c, h, "always")
    r = c.get("/api/search?q=relocation", headers=h).json()
    assert r["path"] == "fts" and r["total"] == 2 and "no GEMINI_API_KEY" in r["reason"]

    monkeypatch.setenv("GEMINI_API_KEY", "test-key")

    def boom(*a, **k):
        raise RuntimeError("quota")

    monkeypatch.setattr(llm_guard, "_transport", boom)
    r = c.get("/api/search?q=relocation", headers=h).json()
    assert r["path"] == "fts" and r["total"] == 2 and "RAG unavailable" in r["reason"]


def test_mode_switch_is_admin_only_and_audited(tmp_path):
    c = _client(tmp_path)
    h = _vault(c)
    hr = _user(c, h, "fin", "hr", "Finance")
    assert c.post("/api/search/mode", headers=hr, json={"mode": "always"}).status_code == 403
    assert c.post("/api/search/mode", headers=h, json={"mode": "fast"}).status_code == 422
    _mode(c, h, "off")
    assert c.get("/api/search?q=relocation", headers=h).json()["path"] == "fts"
    assert c.get("/api/audit?action=search_mode", headers=h).json()["entries"][0]["detail"] == "auto → off"


# ---- cache + relevance guardrails (regression: finale demo, 6 Dec) ---------------------------------------------------
def _payslips(c):
    """Riya (Operations) and Sneha (Finance), one payslip each, as in the demo vault."""
    h = _setup(c)
    for emp, name, dept in [("E142", "Riya Sharma", "Operations"), ("E231", "Sneha Patel", "Finance")]:
        assert c.post("/api/employees", headers=h, json={"employee_id": emp, "name": name, "department": dept}
                      ).status_code == 201
        text = f"Payslip for October. Employee: {name} ({emp}). Basic salary Rs. 40,000. Net pay Rs. 71,850."
        assert c.post("/api/documents", headers=h, data={"owner_employee_id": emp},
                      files={"file": (f"payslip_{emp}.txt", text.encode(), "text/plain")}).status_code == 200
    _mode(c, h, "always")
    return h


def _owners(r):
    return [x["document"]["owner_employee_id"] for x in r["results"]]


def test_demo_regression_name_of_other_employee_lists_nothing(tmp_path):
    """In Riya's session: "salary of riya and salary of sneha", then "sneha", must not list salary files."""
    c = _client(tmp_path)
    h = _payslips(c)
    riya = _user(c, h, "riya", "employee", "Operations", "E142")

    both = c.get("/api/search?q=salary of riya and salary of sneha", headers=riya).json()
    assert both["path"] == "rag" and _owners(both) in ([], ["E142"])  # never Sneha's file
    assert both["answer"] is None  # a query naming someone outside scope gets no AI answer

    only = c.get("/api/search?q=sneha", headers=riya).json()
    assert only["path"] == "rag" and only["total"] == 0 and only["results"] == [] and only["answer"] is None
    again = c.get("/api/search?q=sneha", headers=riya).json()
    assert again["cached"] is True and again["total"] == 0  # the cached answer is the same empty one
    assert "outside_scope_terms=1" in c.get("/api/audit?action=search", headers=h).json()["entries"][0]["detail"]

    own = c.get("/api/search?q=riya salary", headers=riya).json()
    assert _owners(own) == ["E142"]  # her own file still comes back


def test_semantic_only_hits_need_min_similarity(tmp_path):
    """Dense retrieval always returns the nearest files; unrelated ones must not be listed."""
    c = _client(tmp_path)
    h = _payslips(c)
    r = c.get("/api/search?q=passport visa", headers=h).json()
    assert r["path"] == "rag" and r["total"] == 0 and r["answer"] is None


def test_cache_is_never_shared_between_people_with_the_same_role(tmp_path):
    c = _client(tmp_path)
    h = _payslips(c)
    riya = _user(c, h, "riya", "employee", "Operations", "E142")
    sneha = _user(c, h, "sneha", "employee", "Finance", "E231")
    assert _owners(c.get("/api/search?q=payslip salary", headers=riya).json()) == ["E142"]
    s = c.get("/api/search?q=payslip salary", headers=sneha).json()
    assert s["cached"] is False and _owners(s) == ["E231"]


def test_cache_hit_is_reauthorised_on_read(tmp_path):
    c = _client(tmp_path)
    h = _payslips(c)
    riya = _user(c, h, "riya", "employee", "Operations", "E142")
    rag = c.app.state.rag
    db = c.app.state.db
    sneha_doc = db.one("SELECT id FROM documents WHERE owner_employee_id = 'E231'")["id"]
    riya_doc = db.one("SELECT id FROM documents WHERE owner_employee_id = 'E142'")["id"]
    me = load_user(db, "riya")
    key = rag._scope_key(me, "payslip", rag._allowed_ids(me))
    leak = {"hits": [{"id": sneha_doc, "score": 1.0, "snippet_html": "Sneha Patel net pay"}], "answer": "Sneha: 88,420"}

    # 1. An entry naming someone else's file under Riya's key: the file and the answer are dropped on read.
    rag.cache._mem[key] = (10 ** 12, json.dumps(leak))
    r = c.get("/api/search?q=payslip", headers=riya).json()
    assert r["cached"] is True and r["results"] == [] and r["answer"] is None

    # 2. A correctly signed but out-of-scope entry (e.g. stale): filtered on read, and its answer dropped.
    rag.cache.set(key, {**leak, "hits": leak["hits"] + [{"id": riya_doc, "score": 0.5, "snippet_html": "x"}]}, 300)
    out = rag.search(me, "payslip")
    assert out["cached"] is True and [x["id"] for x in out["hits"]] == [riya_doc] and out["answer"] is None


def test_cache_keys_are_per_install(tmp_path):
    c = _client(tmp_path)
    _payslips(c)
    db = c.app.state.db
    me = load_user(db, "asha")
    a = rag_mod.RagSearch(db, cache_key=b"install-a-key-32-bytes-long-xxxx")
    b = rag_mod.RagSearch(db, cache_key=b"install-b-key-32-bytes-long-xxxx")
    allowed = a._allowed_ids(me)
    assert a._scope_key(me, "salary", allowed) != b._scope_key(me, "salary", allowed)

    store: dict = {}

    class FakeRedis:
        def get(self, k):
            return store.get(k)

        def set(self, k, v, ex=None):
            store[k] = v

    ca, cb = rag_mod.TTLCache(b"a" * 32, client=FakeRedis()), rag_mod.TTLCache(b"b" * 32, client=FakeRedis())
    cb.set("k", {"hits": [], "answer": None}, 60)  # another install's entry on a shared Redis
    assert ca.get("k") is None and cb.get("k") == {"hits": [], "answer": None}


# ---- authorisation before the cache, revocation, TTL, speed (thread "Verify secure, fast load-aware search") ---------
def test_lower_privilege_user_never_gets_admins_cached_results(tmp_path):
    c = _client(tmp_path)
    h = _payslips(c)
    riya = _user(c, h, "riya", "employee", "Operations", "E142")
    admin = c.get("/api/search?q=payslip salary", headers=h).json()
    assert sorted(_owners(admin)) == ["E142", "E231"] and admin["cached"] is False
    assert c.get("/api/search?q=payslip salary", headers=h).json()["cached"] is True  # admin's entry is in the cache
    r = c.get("/api/search?q=payslip salary", headers=riya).json()
    assert r["cached"] is False and _owners(r) == ["E142"]  # her own entry, never the admin's
    rag, db = c.app.state.rag, c.app.state.db
    me, boss = load_user(db, "riya"), load_user(db, "asha")
    assert rag._scope_key(me, "payslip salary", rag._allowed_ids(me)) != \
        rag._scope_key(boss, "payslip salary", rag._allowed_ids(boss))


def test_authorisation_is_checked_before_the_cache_is_touched(tmp_path, monkeypatch):
    c = _client(tmp_path)
    h = _payslips(c)
    rag = c.app.state.rag
    touched = []
    monkeypatch.setattr(rag.cache, "get", lambda k: touched.append(k))
    monkeypatch.setattr(rag.cache, "set", lambda *a: touched.append(a))
    assert c.get("/api/search?q=payslip").status_code == 401  # no session
    assert c.get("/api/search?q=payslip", headers=_h("not-a-token")).status_code == 401
    me = load_user(c.app.state.db, "asha")
    with pytest.raises(PermissionError):
        rag.search(dataclasses.replace(me, permissions=frozenset()), "payslip")  # a caller that skipped the gate
    assert touched == []


def test_role_downgrade_and_deactivation_stop_cached_results(tmp_path):
    c = _client(tmp_path)
    h = _vault(c)
    _mode(c, h, "always")
    fin = _user(c, h, "fin", "hr", "Finance")
    assert _owners(c.get("/api/search?q=relocation bonus", headers=fin).json()) == ["E200"]
    assert c.get("/api/search?q=relocation bonus", headers=fin).json()["cached"] is True

    assert c.patch("/api/users/fin", headers=h, json={"role": "employee"}).status_code == 200
    assert c.get("/api/search?q=relocation bonus", headers=fin).status_code == 401  # old session ended at once
    t = c.post("/api/auth/login", json={"username": "fin", "password": "real-pass-2026-x"}).json()["token"]
    r = c.get("/api/search?q=relocation bonus", headers=_h(t)).json()
    assert r["cached"] is False and r["results"] == [] and r["answer"] is None

    assert c.patch("/api/users/fin", headers=h, json={"active": False}).status_code == 200
    assert c.get("/api/search?q=relocation bonus", headers=_h(t)).status_code == 401


def test_reindexed_file_never_serves_an_old_snippet(tmp_path):
    c = _client(tmp_path)
    h = _vault(c)
    _mode(c, h, "always")
    rag, db = c.app.state.rag, c.app.state.db
    doc = db.one("SELECT doc_id FROM docs_fts WHERE content LIKE '%Arjun%'")["doc_id"]
    first = c.get("/api/search?q=relocation bonus", headers=h).json()
    assert any("Bonus" in x["snippet_html"] for x in first["results"])
    with db.tx() as tx:
        tx.execute("UPDATE docs_fts SET content = 'Relocation note, short.' WHERE doc_id = ?", (doc,))
    rag.index_doc(doc)
    assert [d.id for d in rag.store.filter_documents({"field": "meta.doc_id", "operator": "==", "value": doc})] \
        == [f"{doc}:0"]
    again = c.get("/api/search?q=relocation bonus", headers=h).json()
    assert again["cached"] is False  # the index changed, so the old entry is unreachable
    mine = next(x for x in again["results"] if x["document"]["id"] == doc)
    assert "Bonus paid" not in mine["snippet_html"]


def test_every_cache_entry_has_a_bounded_ttl(monkeypatch):
    monkeypatch.setenv("VAQARD_RAG_CACHE_TTL", "99999999")
    assert rag_mod.RagConfig.from_env().cache_ttl == rag_mod.MAX_TTL
    monkeypatch.setenv("VAQARD_RAG_CACHE_TTL", "0")
    assert rag_mod.RagConfig.from_env().cache_ttl == 10
    ttls = []

    class FakeRedis:
        def set(self, k, v, ex=None):
            ttls.append(ex)

    cache = rag_mod.TTLCache(b"k" * 32, client=FakeRedis())
    for ttl in (0, -5, 300, 10 ** 9):
        cache.set("key", {"hits": []}, ttl)
    assert ttls == [1, 1, 300, rag_mod.MAX_TTL]


def test_scoped_store_ranks_exactly_like_haystacks_filter():
    """The fast role gate must give the same documents and scores as Haystack's own `in` filter."""
    import random

    from haystack.document_stores.in_memory import InMemoryDocumentStore

    rnd = random.Random(5)
    words = "salary bonus relocation notice payslip offer letter appraisal leave policy".split()
    docs = [rag_mod.Document(id=f"d{i % 40}:{i}", content=" ".join(rnd.choice(words) for _ in range(30)),
                             embedding=_vec(str(i)), meta={"doc_id": f"d{i % 40}"}) for i in range(200)]
    fast, ref = rag_mod.ScopedStore(embedding_similarity_function="cosine"), \
        InMemoryDocumentStore(embedding_similarity_function="cosine")
    fast.write_documents(docs)
    ref.write_documents(docs)
    for allowed in ([], ["d1"], [f"d{i}" for i in range(0, 40, 3)], [f"d{i}" for i in range(40)]):
        f = {"field": "meta.doc_id", "operator": "in", "value": allowed}
        for a, b in ((fast.bm25_retrieval("salary bonus", f, 15), ref.bm25_retrieval("salary bonus", f, 15)),
                     (fast.embedding_retrieval(_vec("salary"), f, 15), ref.embedding_retrieval(_vec("salary"), f, 15))):
            assert [(d.id, round(d.score, 9)) for d in a] == [(d.id, round(d.score, 9)) for d in b]
            assert {d.meta["doc_id"] for d in a} <= set(allowed)


def test_fts_is_not_run_when_rag_serves(tmp_path, monkeypatch):
    from vaqard import search as search_mod

    c = _client(tmp_path)
    h = _vault(c)
    _mode(c, h, "always")
    monkeypatch.setattr(search_mod, "search", lambda *a, **k: pytest.fail("FTS ran although RAG served"))
    assert c.get("/api/search?q=relocation bonus", headers=h).json()["path"] == "rag"


def test_unreachable_redis_is_skipped_not_waited_on():
    calls = []

    class DownRedis:
        def get(self, k):
            calls.append("get")
            raise ConnectionError("redis down")

        def set(self, k, v, ex=None):
            calls.append("set")
            raise ConnectionError("redis down")

    cache = rag_mod.TTLCache(b"k" * 32, client=DownRedis())
    assert cache.get("a") is None
    cache.set("a", {"hits": []}, 60)
    assert cache.get("b") is None
    assert calls == ["get"]  # one failure, then the cache is skipped for REDIS_RETRY_S
    cache._down_until = 0.0
    assert cache.get("c") is None and calls == ["get", "get"]  # retried after the pause
