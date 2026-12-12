"""Load test for search: FTS5 (low load), hybrid RAG (high load, cold and cached) and the automatic switch.

Runs the real app under uvicorn on localhost with a throwaway data dir. Gemini is faked with a fixed network delay
(no key, nothing leaves the machine), Redis is the in-process TTL cache. Prints p50/p95/max latency per scenario.

    cd apps/api && . .venv/bin/activate && python scripts/search_load.py [--docs 300] [--embed-ms 120] [--answer-ms 400]
"""
from __future__ import annotations

import argparse
import hashlib
import os
import random
import socket
import statistics
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("GEMINI_API_KEY", "load-test-fake")
os.environ.pop("VAQARD_REDIS_URL", None)

from vaqard import llm_guard  # noqa: E402
from vaqard import rag as rag_mod  # noqa: E402
from vaqard.config import Settings  # noqa: E402
from vaqard.crypto import write_master_secret  # noqa: E402
from vaqard.main import create_app  # noqa: E402

WORDS = ("salary bonus relocation notice payslip offer letter appraisal leave policy travel reimbursement medical "
         "insurance pan aadhaar passport visa contract renewal probation increment arrears gratuity").split()
PW = "load-test-pass-2026"


def fake_gemini(embed_ms: int, answer_ms: int):
    def vec(t):
        v = [0.0] * 64
        for w in rag_mod._TOKEN.findall(t.lower()):
            v[int(hashlib.md5(w.encode()).hexdigest(), 16) % 64] += 1.0
        return [x + 1e-6 for x in v]

    def transport(url, body, timeout):
        if url.endswith(":batchEmbedContents"):
            if len(body["requests"]) == 1:  # a query; indexing at setup is not part of the measurement
                time.sleep(embed_ms / 1000)
            return {"embeddings": [{"values": vec(r["content"]["parts"][0]["text"])} for r in body["requests"]]}
        time.sleep(answer_ms / 1000)
        return {"candidates": [{"content": {"parts": [{"text": "Found in your documents."}]}}]}
    return transport


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def build(base: str, n_docs: int) -> dict[str, str]:
    c = httpx.Client(base_url=base, timeout=60)
    r = c.post("/api/setup", json={"company": "Orion BPO Services (fictional)", "name": "Asha Rao", "username": "asha",
                                   "password": PW, "employee_id": "E001", "department": "HR",
                                   "setup_code": "load-test-setup-code"})
    r.raise_for_status()
    admin = {"Authorization": f"Bearer {r.json()['token']}"}
    depts = ["Finance", "Ops", "Sales"]
    emps = [(f"E{100 + i}", f"Person{i} Test", depts[i % 3]) for i in range(30)]
    for emp, name, dept in emps:
        c.post("/api/employees", headers=admin, json={"employee_id": emp, "name": name, "department": dept})
    rnd = random.Random(7)
    for i in range(n_docs):
        emp = emps[i % len(emps)][0]
        text = f"Document {i} for {emp}. " + " ".join(rnd.choice(WORDS) for _ in range(120))
        c.post("/api/documents", headers=admin, data={"owner_employee_id": emp},
               files={"file": (f"d{i}.txt", text.encode(), "text/plain")}).raise_for_status()
    tokens = {"admin": admin}
    for name, role, dept, emp in [("fin", "hr", "Finance", None), ("e100", "employee", "Finance", "E100"),
                                  ("e101", "employee", "Ops", "E101")]:
        body = {"username": name, "name": name.title() + " X", "role": role, "department": dept,
                "temporary_password": "temp-pass-2026-x", **({"employee_id": emp} if emp else {})}
        c.post("/api/users", headers=admin, json=body).raise_for_status()
        t = c.post("/api/auth/login", json={"username": name, "password": "temp-pass-2026-x"}).json()["token"]
        t = c.post("/api/me/password", headers={"Authorization": f"Bearer {t}"},
                   json={"current_password": "temp-pass-2026-x", "new_password": "real-pass-2026-x"}).json()["token"]
        tokens[name] = {"Authorization": f"Bearer {t}"}
    return tokens


def run(base, tokens, label, n, conc, queries):
    users = list(tokens.values())
    lat, paths, errors = [], {}, 0
    lock = threading.Lock()

    def one(i):
        nonlocal errors
        with httpx.Client(base_url=base, timeout=30) as c:
            t0 = time.perf_counter()
            r = c.get("/api/search", params={"q": queries[i % len(queries)]}, headers=users[i % len(users)])
            dt = (time.perf_counter() - t0) * 1000
        with lock:
            if r.status_code != 200:
                errors += 1
                return
            lat.append(dt)
            p = r.json().get("path", "?") + (" cached" if r.json().get("cached") else "")
            paths[p] = paths.get(p, 0) + 1

    t0 = time.perf_counter()
    with ThreadPoolExecutor(conc) as ex:
        list(ex.map(one, range(n)))
    wall = time.perf_counter() - t0
    lat.sort()
    p95 = lat[int(len(lat) * 0.95) - 1] if lat else 0
    print(f"{label:<34} conc={conc:<3} n={n:<4} p50={statistics.median(lat):7.1f}ms p95={p95:7.1f}ms "
          f"max={lat[-1]:7.1f}ms rps={len(lat) / wall:6.1f} errors={errors} paths={paths}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--docs", type=int, default=300)
    ap.add_argument("--embed-ms", type=int, default=120)
    ap.add_argument("--answer-ms", type=int, default=400)
    a = ap.parse_args()
    llm_guard._transport = fake_gemini(a.embed_ms, a.answer_ms)
    rag_mod.RagSearch.index_async = rag_mod.RagSearch.index_doc  # index synchronously during setup
    tmp = Path(tempfile.mkdtemp(prefix="vaqard-load-"))
    key = tmp / "secrets" / "master_key"
    write_master_secret(key)
    s = Settings(data_dir=tmp / "data", master_key_file=key, features=frozenset({"rag_search"}), ollama_url="",
                 ollama_model="none", ollama_timeout=1, jwt_ttl_minutes=60, web_dist=None, seed_demo=False,
                 setup_code="load-test-setup-code")
    app = create_app(s)
    port = free_port()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    threading.Thread(target=server.run, daemon=True).start()
    while not server.started:
        time.sleep(0.05)
    base = f"http://127.0.0.1:{port}"
    t0 = time.perf_counter()
    tokens = build(base, a.docs)
    rag = app.state.rag
    rag.cfg.cache_ttl = 600
    print(f"vault: {a.docs} docs, {rag.indexed()} indexed for RAG, setup {time.perf_counter() - t0:.1f}s; "
          f"fake Gemini embed={a.embed_ms}ms answer={a.answer_ms}ms", flush=True)
    rnd = random.Random(11)
    cold = [" ".join(rnd.sample(WORDS, 2)) + f" {i}" for i in range(2000)]  # unique: never a cache hit
    warm = [" ".join(rnd.sample(WORDS, 2)) for _ in range(12)]

    rag.cfg.mode = "off"
    run(base, tokens, "FTS5 only (mode=off)", 400, 16, cold)
    rag.cfg.mode = "always"
    run(base, tokens, "RAG cold (mode=always)", 200, 16, cold[400:])
    run(base, tokens, "RAG warm, cached (mode=always)", 400, 16, warm * 2)
    run(base, tokens, "RAG warm, cached (mode=always)", 400, 16, warm)
    rag.cfg.mode = "auto"
    for conc in (2, 4, 8, 16, 32):
        run(base, tokens, "auto switch", 30 * conc, conc, cold[600 + conc * 40:])
    server.should_exit = True


if __name__ == "__main__":
    main()
