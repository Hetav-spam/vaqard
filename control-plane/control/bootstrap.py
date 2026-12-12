"""Builds the app context from CP_* environment variables (web process and worker)."""
from __future__ import annotations

import logging

from . import crash
from .cloud import Cloud, OracleCloud
from .config import Settings, load
from .db import connect, migrate
from .gateway import Razorpay
from .geo import Geo
from .mailer import SmtpMailer
from .signing import Signer
from .web import Ctx

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")


class LazyCloud:
    """Builds the Oracle client on first use, so sign-up and billing work before Oracle is configured."""
    name = "oracle"

    def __init__(self, s: Settings):
        self.s = s
        self._c: Cloud | None = None

    def __getattr__(self, item: str):  # noqa: ANN204
        if self._c is None:
            self._c = OracleCloud(self.s)
        return getattr(self._c, item)


def build(role: str) -> Ctx:
    s = load()
    crash.init(s, role)
    engine = connect(s.database_url)
    migrate(engine)
    return Ctx(s=s, engine=engine, gw=Razorpay(s.razorpay_key_id, s.razorpay_key_secret, s.razorpay_webhook_secret),
               cloud=LazyCloud(s), mailer=SmtpMailer(s), signer=Signer.from_file(s.signing_key_file),
               geo=Geo(s.geoip_db))

