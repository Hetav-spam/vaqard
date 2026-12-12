"""Vaqard cell agent: runs on every company server between Caddy and the app (Caddy -> agent:9000 -> app:8000).

What it does, and nothing more:
1. Registers once with the Harkeswanen control plane using the one-time provisioning token, sending its own
   Ed25519 public key; afterwards every call is a short-lived JWT signed with that key.
2. Every minute: checks the app's health and sends a heartbeat with the time of the last signed-in request and the
   number of uploads/edits in progress (so the control plane can let the server sleep without cutting anyone off).
   No paths, names, documents or IPs leave the server.
3. Verifies the signed licence it gets back (control plane public key from cloud-init) and enforces it: while the
   plan is read-only (days 8-29 after an unpaid end date) it refuses writes, except signing in, changing your own
   password, data-export requests and error reports. A licence stays valid 14 days without the control plane;
   after that the vault turns read-only rather than locking anyone out.
4. Serves /_cell/status (stage and banner) for the web app.
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import logging
import os
import time
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

import httpx
import jwt
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response, StreamingResponse
from starlette.routing import Route

log = logging.getLogger("cell-agent")
VERSION = "1.0.0"
WRITE = {"POST", "PUT", "PATCH", "DELETE"}
READ_ONLY_ALLOW = (  # writes that stay open while read-only (prefix match)
    "/api/auth/", "/api/me/password", "/api/me/sign-out-everywhere", "/api/me/data-requests", "/api/client-errors",
    "/api/events", "/api/x/event", "/api/audit/seal", "/api/proofs/run",
)
HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailers",
       "transfer-encoding", "upgrade", "host", "content-length"}


def _b64d(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def verify_licence(token: str, public_pem: str) -> dict:
    body_s, sig_s = token.split(".")
    key = serialization.load_pem_public_key(public_pem.encode())
    assert isinstance(key, Ed25519PublicKey)
    body = _b64d(body_s)
    key.verify(_b64d(sig_s), body)  # raises InvalidSignature
    return json.loads(body)


class Agent:
    def __init__(self, env: dict[str, str] | None = None, client: httpx.AsyncClient | None = None):
        e = os.environ if env is None else env
        self.company_id = e["CELL_COMPANY_ID"]
        self.control = e["CELL_CONTROL_URL"].rstrip("/")
        self.upstream = e.get("CELL_UPSTREAM", "http://app:8000").rstrip("/")
        self.state = Path(e.get("CELL_STATE_DIR", "/agent"))
        self.provision_token = e.get("CELL_PROVISION_TOKEN", "")
        self.control_key = Path(e.get("CELL_CONTROL_KEY_FILE", "/etc/vaqard/control.pem")).read_text()
        self.client = client or httpx.AsyncClient(timeout=httpx.Timeout(30, read=300))
        self.key = self._key()
        self.last_activity: datetime | None = None
        self.inflight_writes = 0
        self.licence: dict | None = self._cached_licence()

    # -- identity and licence ------------------------------------------------------------------------------------
    def _key(self) -> Ed25519PrivateKey:
        p = self.state / "agent_key.pem"
        if p.exists():
            k = serialization.load_pem_private_key(p.read_bytes(), password=None)
            assert isinstance(k, Ed25519PrivateKey)
            return k
        k = Ed25519PrivateKey.generate()
        self.state.mkdir(parents=True, exist_ok=True)
        p.write_bytes(k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                      serialization.NoEncryption()))
        p.chmod(0o600)
        return k

    def public_pem(self) -> str:
        return self.key.public_key().public_bytes(serialization.Encoding.PEM,
                                                  serialization.PublicFormat.SubjectPublicKeyInfo).decode()

    def _cached_licence(self) -> dict | None:
        p = self.state / "licence.token"
        if p.exists():
            try:
                return verify_licence(p.read_text().strip(), self.control_key)
            except Exception:  # noqa: BLE001
                log.warning("cached licence failed verification; ignoring it")
        return None

    def accept_licence(self, token: str) -> None:
        lic = verify_licence(token, self.control_key)
        if lic.get("company_id") != self.company_id:
            raise ValueError("licence is for another company")
        self.licence = lic
        (self.state / "licence.token").write_text(token)

    def read_only(self) -> bool:
        lic = self.licence
        if lic is None:
            return False  # before the first licence arrives (fresh server during setup)
        if datetime.fromisoformat(lic["valid_until"]) < datetime.now(timezone.utc):
            return True   # 14 days without the control plane: protect the data, don't lock people out
        return bool(lic.get("read_only"))

    def _token(self, body: bytes) -> str:
        now = int(time.time())
        return jwt.encode({"sub": self.company_id, "iat": now, "exp": now + 120,
                           "bh": hashlib.sha256(body).hexdigest()}, self.key, algorithm="EdDSA")

    async def register(self) -> None:
        if (self.state / "registered").exists() or not self.provision_token:
            return
        r = await self.client.post(f"{self.control}/api/cells/register", json={
            "company_id": self.company_id, "provision_token": self.provision_token, "public_key": self.public_pem()})
        if r.status_code == 200:
            (self.state / "registered").write_text(datetime.now(timezone.utc).isoformat())
        else:
            log.warning("registration refused: %s", r.status_code)

    async def heartbeat(self) -> None:
        healthy = False
        try:
            healthy = (await self.client.get(f"{self.upstream}/api/health", timeout=5)).status_code == 200
        except httpx.HTTPError:
            pass
        body = json.dumps({"last_activity": self.last_activity.isoformat() if self.last_activity else None,
                           "inflight_writes": self.inflight_writes, "version": VERSION,
                           "app_healthy": healthy}).encode()
        r = await self.client.post(f"{self.control}/api/cells/{self.company_id}/heartbeat", content=body,
                                   headers={"authorization": f"Bearer {self._token(body)}",
                                            "content-type": "application/json"})
        if r.status_code == 200:
            self.accept_licence(r.json()["licence"])

    async def loop(self) -> None:
        while True:
            try:
                await self.register()
                await self.heartbeat()
            except Exception as exc:  # noqa: BLE001 - control plane down: keep serving, retry next minute
                log.warning("heartbeat failed: %s", exc)
            await asyncio.sleep(60)

    # -- proxy -----------------------------------------------------------------------------------------------------
    async def status(self, _request: Request) -> Response:
        lic = self.licence or {}
        return JSONResponse({"stage": lic.get("stage", "unknown"), "read_only": self.read_only(),
                             "banner": lic.get("banner"), "period_end": lic.get("period_end")})

    async def proxy(self, request: Request) -> Response:
        path = request.url.path
        is_api = path.startswith("/api/")
        write = request.method in WRITE and is_api
        if write and self.read_only() and not path.startswith(READ_ONLY_ALLOW):
            return JSONResponse({"detail": "This vault is read-only because the plan has ended. "
                                           "Ask your owner to renew."}, status_code=423)
        if is_api and "authorization" in request.headers:
            self.last_activity = datetime.now(timezone.utc)
        headers = {k: v for k, v in request.headers.items() if k.lower() not in HOP}
        headers["x-forwarded-host"] = request.headers.get("host", "")
        url = self.upstream + path + (f"?{request.url.query}" if request.url.query else "")
        if write:
            self.inflight_writes += 1
        try:
            req = self.client.build_request(request.method, url, headers=headers, content=request.stream())
            up = await self.client.send(req, stream=True)
        except httpx.HTTPError:
            if write:
                self.inflight_writes -= 1
            return JSONResponse({"detail": "Vaqard is starting. Try again in a moment."}, status_code=503)

        async def body():  # noqa: ANN202
            try:
                async for chunk in up.aiter_raw():
                    yield chunk
            finally:
                await up.aclose()
                if write:
                    self.inflight_writes -= 1

        out = {k: v for k, v in up.headers.items() if k.lower() not in HOP}
        return StreamingResponse(body(), status_code=up.status_code, headers=out)


def create_app(agent: Agent | None = None) -> Starlette:
    agent = agent or Agent()

    @asynccontextmanager
    async def lifespan(_app: Starlette):  # noqa: ANN202
        task = asyncio.create_task(agent.loop())
        yield
        task.cancel()

    methods = ["GET", "HEAD", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
    app = Starlette(routes=[Route("/_cell/status", agent.status),
                            Route("/{path:path}", agent.proxy, methods=methods)], lifespan=lifespan)
    app.state.agent = agent
    return app


if __name__ == "__main__":
    import uvicorn
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)  # its INFO lines print whole URLs; upload links are secrets
    uvicorn.run(create_app(), host="0.0.0.0", port=9000, proxy_headers=True, forwarded_allow_ips="*")
