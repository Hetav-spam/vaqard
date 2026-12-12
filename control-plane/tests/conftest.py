"""Test harness: SQLite records DB, a fake Oracle, a fake Razorpay API (httpx MockTransport) and a mail outbox.

Set CP_TEST_DATABASE_URL=postgresql+psycopg://... to run the same tests against PostgreSQL.
"""
from __future__ import annotations

import hashlib
import hmac
import itertools
import json
import os
import sys
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from control.config import Settings  # noqa: E402
from control.db import connect, md, migrate  # noqa: E402
from control.gateway import Razorpay  # noqa: E402
from control.main import create_app  # noqa: E402
from control.signing import Signer, generate  # noqa: E402
from control.web import Ctx  # noqa: E402

KEY_SECRET, WEBHOOK_SECRET = "test_key_secret", "test_webhook_secret"
LEADS_SECRET = "test_leads_secret"


class FakeCloud:
    name = "oracle"

    def __init__(self) -> None:
        self.vms: dict[str, str] = {}
        self.calls: list[tuple[str, str]] = []
        self.ids = itertools.count(1)
        self.objects: dict[str, bytes] = {}
        self.links: dict[str, str] = {}

    def backup_upload_url(self, obj, expires):  # noqa: ANN001, ANN201
        link = f"par{next(self.ids)}"
        self.links[link] = obj
        return f"https://objectstorage.example.test/p/{link}/o/{obj}", link

    def backup_link_delete(self, link_id):  # noqa: ANN001, ANN201
        self.links.pop(link_id, None)

    def backup_delete(self, obj):  # noqa: ANN001, ANN201
        self.calls.append(("backup_delete", obj))
        self.objects.pop(obj, None)

    def ensure_server(self, spec, refs):  # noqa: ANN001, ANN201
        refs = dict(refs)
        self.last_user_data = spec.user_data
        if "instance" not in refs:
            refs["instance"] = f"ocid.instance.{next(self.ids)}"
            self.vms[refs["instance"]] = "running"
            self.calls.append(("launch", refs["instance"]))
            return refs, False, ""
        refs.setdefault("ip", "192.0.2.10")
        refs["dns"] = spec.hostname
        return refs, True, refs["ip"]

    def state(self, refs):  # noqa: ANN001, ANN201
        return self.vms.get(refs.get("instance"), "terminated")

    def start(self, refs):  # noqa: ANN001, ANN201
        self.calls.append(("start", refs["instance"]))
        self.vms[refs["instance"]] = "running"

    def stop(self, refs):  # noqa: ANN001, ANN201
        self.calls.append(("stop", refs["instance"]))
        self.vms[refs["instance"]] = "stopped"

    def resize(self, refs, ocpus, mem):  # noqa: ANN001, ANN201
        self.calls.append(("resize", f"{ocpus}/{mem}"))

    def destroy(self, refs):  # noqa: ANN001, ANN201
        refs = dict(refs)
        if refs.pop("dns", None):
            return refs, False
        if refs.get("instance"):
            self.calls.append(("terminate", refs["instance"]))
            self.vms.pop(refs.pop("instance"), None)
            return refs, False
        return refs, True


class Outbox:
    def __init__(self) -> None:
        self.sent: list[tuple[list[str], str, str]] = []

    def send(self, to, subject, body):  # noqa: ANN001, ANN201
        self.sent.append((to, subject, body))

    def subjects(self) -> list[str]:
        return [s for _, s, _ in self.sent]


class FakeRazorpayAPI:
    """Orders and payments as Razorpay would return them."""

    def __init__(self) -> None:
        self.orders: dict[str, dict] = {}
        self.payments: dict[str, dict] = {}
        self.plans: dict[str, dict] = {}
        self.subscriptions: dict[str, dict] = {}
        self.n = itertools.count(1)

    def handler(self, request: httpx.Request) -> httpx.Response:
        assert request.headers["authorization"].startswith("Basic ")
        if request.method == "POST" and request.url.path == "/v1/orders":
            body = json.loads(request.content)
            oid = f"order_{next(self.n)}"
            self.orders[oid] = body
            return httpx.Response(200, json={"id": oid, **body})
        if request.method == "POST" and request.url.path == "/v1/plans":
            pid = f"plan_{next(self.n)}"
            self.plans[pid] = json.loads(request.content)
            return httpx.Response(200, json={"id": pid, **self.plans[pid]})
        if request.method == "POST" and request.url.path == "/v1/subscriptions":
            sid = f"sub_{next(self.n)}"
            self.subscriptions[sid] = {**json.loads(request.content), "status": "created"}
            return httpx.Response(200, json={"id": sid, **self.subscriptions[sid]})
        if request.method == "POST" and request.url.path.endswith("/cancel"):
            sid = request.url.path.split("/")[-2]
            self.subscriptions[sid]["status"] = "cancelled"
            return httpx.Response(200, json={"id": sid, "status": "cancelled"})
        if request.method == "GET" and request.url.path.startswith("/v1/payments/"):
            p = self.payments.get(request.url.path.rsplit("/", 1)[1])
            return httpx.Response(200, json=p) if p else httpx.Response(404, json={})
        return httpx.Response(404, json={})

    def pay(self, order_id: str, amount: int | None = None, status: str = "captured") -> tuple[str, str]:
        pid = f"pay_{next(self.n)}"
        self.payments[pid] = {"id": pid, "order_id": order_id, "status": status, "method": "upi",
                              "amount": self.orders[order_id]["amount"] if amount is None else amount}
        sig = hmac.new(KEY_SECRET.encode(), f"{order_id}|{pid}".encode(), hashlib.sha256).hexdigest()
        return pid, sig

    def charge(self, subscription_id: str, amount: int | None = None, status: str = "captured") -> str:
        """A renewal debit on a mandate, as Razorpay records it."""
        pid = f"pay_{next(self.n)}"
        plan = self.plans[self.subscriptions[subscription_id]["plan_id"]]
        self.payments[pid] = {"id": pid, "order_id": f"order_{next(self.n)}", "status": status, "method": "upi",
                              "amount": plan["item"]["amount"] if amount is None else amount}
        return pid


@pytest.fixture
def env(tmp_path):  # noqa: ANN001, ANN201
    key = tmp_path / "signing.pem"
    generate(str(key))
    url = os.environ.get("CP_TEST_DATABASE_URL") or f"sqlite:///{tmp_path / 'cp.db'}"
    s = Settings(database_url=url, public_url="https://cp.example.test", secret_key="x" * 40,
                 signing_key_file=str(key), cell_domain="vault.example.test", env="test", seller_state="27",
                 seller_gstin="27ABCDE1234F1Z5", razorpay_key_id="rzp_test_1", razorpay_key_secret=KEY_SECRET,
                 razorpay_webhook_secret=WEBHOOK_SECRET, leads_secret=LEADS_SECRET,
                 install_image="ghcr.io/example/vaqard:1",
                 agent_image="ghcr.io/example/agent:1", alert_email="ops@example.test")
    engine = connect(url)
    if engine.dialect.name == "postgresql":
        with engine.begin() as c:
            c.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    migrate(engine)
    api = FakeRazorpayAPI()
    gw = Razorpay(s.razorpay_key_id, KEY_SECRET, WEBHOOK_SECRET,
                  client=httpx.Client(transport=httpx.MockTransport(api.handler)))
    c = Ctx(s=s, engine=engine, gw=gw, cloud=FakeCloud(), mailer=Outbox(), signer=Signer.from_file(str(key)),
            geo=lambda ip: "IN")  # buyers connect from India unless a test says otherwise
    c.api = api  # type: ignore[attr-defined]
    yield c
    engine.dispose()
    _ = md


@pytest.fixture
def client(env):  # noqa: ANN001, ANN201
    return TestClient(create_app(env), base_url="https://cp.example.test")


SIGNUP = {"company": "Acme Logistics Pvt Ltd", "name": "Asha Rao", "email": "asha@acme.example", "phone": "9800000000",
          "state": "27", "gstin": "", "address": "Pune", "plan": "starter", "seats": "50", "cycle": "yearly",
          "days": ["0", "1", "2", "3", "4", "5"], "start": "09:00", "end": "19:00", "tz": "Asia/Kolkata",
          "terms": "on"}
