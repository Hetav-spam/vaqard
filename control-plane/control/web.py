"""Shared web plumbing: the context object, templates, cookies, client IP, CSRF checks."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from zoneinfo import ZoneInfo

import httpx
from fastapi import HTTPException, Request
from fastapi.responses import HTMLResponse, Response
from fastapi.templating import Jinja2Templates
from sqlalchemy.engine import Engine

from . import auth
from .cloud import Cloud
from .config import Settings
from .gateway import Razorpay
from .mailer import Mailer
from .db import aware
from .pricing import BAND_COUNTRIES, CREDIT_PACKS, PLANS, STATES, money, rupees
from .signing import Signer

HERE = Path(__file__).parent
IST = ZoneInfo("Asia/Kolkata")
templates = Jinja2Templates(directory=str(HERE / "templates"))
templates.env.filters["rupees"] = rupees
templates.env.filters["money"] = money
templates.env.filters["ist"] = lambda dt, fmt="%d %b %Y %H:%M": (
    aware(dt).astimezone(IST).strftime(fmt) if dt else "—")
templates.env.globals.update(PLANS=PLANS, PACKS=CREDIT_PACKS, STATES=STATES,
                              COUNTRIES=sorted(c for cs in BAND_COUNTRIES.values() for c in cs.split() if c != "IN"))


@dataclass
class Ctx:
    s: Settings
    engine: Engine
    gw: Razorpay
    cloud: Cloud
    mailer: Mailer
    signer: Signer
    rl: auth.RateLimit = field(default_factory=auth.RateLimit)
    http: httpx.Client = field(default_factory=httpx.Client)  # outbound calls (Google sign-in)
    geo: Callable[[str], str | None] = lambda ip: None  # buyer IP -> country (geo.Geo in production)


def ctx(request: Request) -> Ctx:
    return request.app.state.ctx


def client_ip(request: Request) -> str:
    """Caddy appends the real client address as the last X-Forwarded-For entry."""
    xff = request.headers.get("x-forwarded-for", "")
    return (xff.split(",")[-1].strip() if xff else "") or (request.client.host if request.client else "")


def page(request: Request, name: str, status: int = 200, **values) -> HTMLResponse:
    c = ctx(request)
    return templates.TemplateResponse(request, name, {"s": c.s, **values}, status_code=status)


def set_cookie(resp: Response, c: Ctx, kind: str, raw: str) -> None:
    resp.set_cookie(auth.COOKIE[kind], raw, max_age=int(auth.LIFETIME[kind].total_seconds()), httponly=True,
                    secure=not c.s.testing, samesite="lax" if kind == "gate" else "strict", path="/")


def require_csrf(request: Request, c: Ctx, kind: str, sent: str | None) -> None:
    if not auth.csrf_ok(c.s.secret_key, request.cookies.get(auth.COOKIE[kind]), sent):
        raise HTTPException(403, "Form expired. Go back, reload the page and try again.")


def limit(request: Request, c: Ctx, name: str, n: int, per: int) -> None:
    if not c.rl.allow(f"{name}:{client_ip(request)}", n, per):
        raise HTTPException(429, "Too many attempts. Please wait a few minutes.")


def limit_to(c: Ctx, name: str, email: str, n: int = 3, per: int = 3600) -> None:
    """Cap codes sent to one inbox, whatever address the requests come from (stops mail bombing a person)."""
    if not c.rl.allow(f"{name}:to:{email}", n, per):
        raise HTTPException(429, "Too many codes for this address. Please wait an hour.")
