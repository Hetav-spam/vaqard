"""Crash reports for the control plane itself, sent to Harkeswanen's self-hosted GlitchTip (Sentry protocol).

Before anything leaves, `scrub` drops the user, cookies, headers, request bodies, query strings, stack-frame locals
and breadcrumbs, and masks emails, tokens, GSTINs and long numbers. Company servers report to their own GlitchTip
project with the same rules (apps/api, VAQARD_FEATURES=error_reports).
"""
from __future__ import annotations

import re
from typing import Any

from .config import VERSION, Settings

_EMAIL = re.compile(r"[\w.+-]+@[\w-]+(\.[\w-]+)+")
_TOKEN = re.compile(r"\b(eyJ[\w-]+\.[\w-]+\.[\w-]+|Bearer\s+\S+|rzp_\w+|[A-Za-z0-9_-]{32,})\b")
_GSTIN = re.compile(r"\b\d{2}[A-Z]{5}\d{4}[A-Z][1-9A-Z]Z[0-9A-Z]\b")
_DIGITS = re.compile(r"\b\d{9,}\b")


def clean(text: str) -> str:
    text = _TOKEN.sub("[token]", _EMAIL.sub("[email]", text))
    return _DIGITS.sub("[number]", _GSTIN.sub("[gstin]", text))


def _walk(v: Any) -> Any:
    if isinstance(v, str):
        return clean(v)
    if isinstance(v, list):
        return [_walk(x) for x in v]
    if isinstance(v, dict):
        return {k: _walk(x) for k, x in v.items() if k != "vars"}
    return v


def scrub(event: dict, _hint: Any = None) -> dict:
    for k in ("user", "breadcrumbs", "server_name"):
        event.pop(k, None)
    req = event.get("request")
    if isinstance(req, dict):
        event["request"] = {"method": req.get("method"), "url": str(req.get("url", "")).split("?")[0]}
    return _walk(event)


def init(s: Settings, role: str) -> None:
    if not s.sentry_dsn:
        return
    import sentry_sdk
    off = {"mode": "off"}
    # sentry-sdk 3 dropped send_default_pii (passing it crashed start-up): collect nothing personal at the source,
    # as apps/api/vaqard/errors.py does; `scrub` is the second line of defence.
    sentry_sdk.init(dsn=s.sentry_dsn, release=f"control@{VERSION}", environment=s.env, max_breadcrumbs=0,
                    traces_sample_rate=0, before_send=scrub, server_name=role,
                    data_collection={"user_info": False, "cookies": off, "http_headers": {"request": off},
                                     "http_bodies": [], "url_query_params": off, "database_query_data": False,
                                     "stack_frame_variables": False, "frame_context_lines": 0})
