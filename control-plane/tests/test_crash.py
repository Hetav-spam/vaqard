"""Crash reports: start-up with a DSN must not fail (sentry-sdk 3 refuses options it no longer knows)."""
from __future__ import annotations

import dataclasses

import sentry_sdk

from control import crash


def test_init_with_a_dsn_starts_and_scrubs(env):
    s = dataclasses.replace(env.s, sentry_dsn="https://public@errors.example.test/1")
    try:
        crash.init(s, "web")
        client = sentry_sdk.get_client()
        assert client.is_active() and client.options["before_send"] is crash.scrub
    finally:
        sentry_sdk.init()  # back to a disabled client for the other tests
    event = crash.scrub({"user": {"email": "a@b.c"}, "request": {"method": "GET", "url": "https://x/y?token=1"}})
    assert "user" not in event and event["request"]["url"] == "https://x/y"
