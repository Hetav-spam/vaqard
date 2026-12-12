"""Pay first, then provision: sign-up, checkout, webhook, invoices, GST, upgrades."""
from __future__ import annotations

import dataclasses
import hashlib
import hmac
import json
import re

from sqlalchemy import func, select

from conftest import SIGNUP, WEBHOOK_SECRET
from control.db import companies, invoices, orders, servers, subscriptions
from control.geo import Geo
from control.pricing import FX, PLANS, band_for_country, checkout_band, period_subtotal, plan_price, rupees, tax
from helpers import company_id, pay, row, signup, verify_email


def test_prices_match_the_plan():
    assert period_subtotal(PLANS["starter"], 50, "yearly", False) == 6335_00 * 12  # smallest Basic bill
    assert period_subtotal(PLANS["business"], 150, "yearly", False) == 10405_00 * 12
    assert period_subtotal(PLANS["enterprise"], 500, "yearly", False) == 50399_00 * 12
    assert period_subtotal(PLANS["enterprise_plus"], 1500, "yearly", False) == 176299_00 * 12
    assert period_subtotal(PLANS["starter"], 60, "monthly", True) == (7199 + 49 * 10 + 1799) * 100
    assert rupees(142500_00) == "1,42,500" and rupees(4199_50) == "4,199.50"


def test_one_rule_no_overlaps_and_the_bill_only_grows():
    plans = sorted(PLANS.values(), key=lambda p: p.rank)
    assert (plans[0].name, plans[1].name) == ("Starter", "Basic")  # stored key "starter" stays the 50-149 plan
    assert period_subtotal(plans[0], 10, "yearly", False) == 4319_00 * 12  # smallest Starter bill
    for small, big in zip(plans, plans[1:]):
        assert big.min_seats == small.max_seats + 1  # ranges touch, never overlap
        top = period_subtotal(small, small.max_seats, "monthly", False)
        assert period_subtotal(big, big.min_seats, "monthly", False) > top  # moving up never gets cheaper
    sleepy = [p for p in plans if p.sleeps]  # Starter, Basic, Business: price per employee falls as companies grow
    assert [p.per_emp_monthly for p in sleepy] == sorted((p.per_emp_monthly for p in sleepy), reverse=True)
    for small, big in zip(sleepy, sleepy[1:]):
        top = period_subtotal(small, small.max_seats, "monthly", False) / small.max_seats
        assert period_subtotal(big, big.min_seats, "monthly", False) / big.min_seats < top
    for p in plans:  # yearly discount steps up by 2 points: 10, 12, 14, 16, 18% off the base
        assert (p.base_monthly - p.base_yearly) * 100 // p.base_monthly == 10 + 2 * p.rank


def test_signup_below_the_minimum_bills_the_minimum(client, env):
    oid = signup(client, env, plan="small", seats="3")
    assert row(env, subscriptions, company_id(env)).seats == 10
    assert env.api.orders[oid]["amount"] == round(4319_00 * 12 * 1.18)


def test_gst_split_by_place_of_supply():
    t = tax(10000, "27", "27")
    assert (t.cgst, t.sgst, t.igst, t.total) == (900, 900, 0, 11800)
    t = tax(10000, "27", "29")
    assert (t.cgst, t.sgst, t.igst, t.total) == (0, 0, 1800, 11800)


def test_buyer_outside_india_pays_igst_and_has_no_gstin(client, env):
    t = tax(10000, "27", "96")
    assert (t.cgst, t.sgst, t.igst, t.total) == (0, 0, 1800, 11800)
    verify_email(client, env)
    r = client.post("/signup", data={**SIGNUP, "state": "96", "country": "US", "gstin": "27AAAAA0000A1Z5"})
    assert r.status_code == 400 and "outside India" in r.text
    r = client.post("/signup", data={**SIGNUP, "state": "96", "country": "US"})
    assert r.status_code == 400 and "opens soon" in r.text  # USD checkout off until Razorpay international is on


def test_country_bands_as_invaq():
    assert band_for_country("IN") == ("D", "INR") and band_for_country("pk") == ("D", "USD")
    assert band_for_country("BR") == ("C", "USD") and band_for_country("ES") == ("B", "USD")
    assert band_for_country("US") == ("A", "USD") and band_for_country("ZZ") == ("A", "USD")  # unlisted: band A
    starter = plan_price(PLANS["small"], "USD", "A")
    assert (starter.base_monthly, starter.base_yearly, starter.per_emp_monthly) == (139_00, 125_00, 169)
    assert plan_price(PLANS["enterprise_plus"], "USD", "D").base_monthly == 2499_00
    for p in PLANS.values():  # every band earns at least the India price, and A > B > C > D
        inr = plan_price(p)
        prices = [plan_price(p, "USD", b) for b in "ABCD"]
        assert [x.base_monthly for x in prices] == sorted((x.base_monthly for x in prices), reverse=True)
        assert prices[-1].base_monthly * FX >= inr.base_monthly and prices[-1].base_yearly * FX >= inr.base_yearly
        assert prices[-1].per_emp_monthly * FX >= inr.per_emp_monthly


def test_usd_checkout_when_international_is_on(env):

    from fastapi.testclient import TestClient

    from control.main import create_app
    env.s = dataclasses.replace(env.s, international=True)
    client = TestClient(create_app(env), base_url="https://cp.example.test")
    oid = signup(client, env, state="96", country="US", seats="60")
    total = round((183_00 + 131 * 10) * 12 * 1.18)  # Basic band A yearly: $183 for 50 + $1.31 x 10, IGST 18%
    assert env.api.orders[oid] == {**env.api.orders[oid], "currency": "USD", "amount": total}
    with env.engine.connect() as c:
        comp = c.execute(select(companies)).first()
    assert (comp.country, comp.currency) == ("US", "USD")
    pay(client, env, oid)
    with env.engine.connect() as c:
        inv = c.execute(select(invoices)).first()
    assert inv.currency == "USD" and inv.total == total
    assert any("USD 2,776.78" in body for _, _, body in env.mailer.sent)


def test_band_follows_the_connection_too_as_invaq():
    assert checkout_band("IN", "IN") == ("D", "INR")
    assert checkout_band("IN", "US") == ("A", "USD")   # VPN or travel: the pricier band, in its currency
    assert checkout_band("PK", "IN") == ("D", "USD")   # tie: the business country decides
    assert checkout_band("BR", "ES") == ("B", "USD")
    assert checkout_band("IN", None) == ("A", "USD")   # unknown connection country counts as band A
    assert Geo("/nonexistent.mmdb")("8.8.8.8") is None


def test_choosing_india_from_abroad_does_not_lower_the_price(client, env):
    env.geo = lambda ip: "US"
    verify_email(client, env)
    r = client.post("/signup", data=SIGNUP)  # Indian state chosen, but connecting from the US
    assert r.status_code == 400 and "opens soon" in r.text  # band A in USD, not band D in rupees
    env.s = dataclasses.replace(env.s, international=True)
    oid = signup(client, env, seats="60")
    assert env.api.orders[oid]["currency"] == "USD"
    with env.engine.connect() as c:
        comp = c.execute(select(companies)).first()
    assert (comp.country, comp.ip_country, comp.band, comp.currency) == ("IN", "US", "A", "USD")


def test_website_region_comes_from_the_connection(client, env):
    for cc, region in (("IN", "IN"), ("PK", "D"), ("BR", "C"), ("US", "A"), (None, "A")):
        env.geo = lambda ip, cc=cc: cc
        r = client.get("/prices/region")
        assert r.json() == {"region": region} and r.headers["access-control-allow-origin"] == "*"


def test_buy_now_link_preselects_plan_and_cycle(client, env):
    assert "Email me a code" in client.get("/signup?plan=small&cycle=monthly").text  # email first
    verify_email(client, env)
    html = client.get("/signup?plan=small&cycle=monthly").text
    assert re.search(r'value="small"\s+checked', html)
    assert re.search(r'value="monthly"\s+selected', html)
    assert re.search(r'value="yearly"\s+selected', client.get("/signup?plan=small&cycle=weekly").text)


def test_signup_creates_no_server_until_paid(client, env):
    oid = signup(client, env)
    cid = company_id(env)
    assert row(env, servers, cid) is None
    assert row(env, subscriptions, cid).stage == "pending"
    assert env.api.orders[oid]["amount"] == round(6335_00 * 12 * 1.18)  # incl. 18% GST, same state
    r = pay(client, env, oid)
    assert "being created" in r.text
    assert row(env, servers, cid).state == "creating"
    sub = row(env, subscriptions, cid)
    assert sub.stage == "active" and sub.period_end is not None
    with env.engine.connect() as c:
        inv = c.execute(select(invoices)).first()
    assert inv.number.startswith("HK/") and inv.cgst == inv.sgst and inv.igst == 0
    assert any("payment received" in s for s in env.mailer.subjects())


def test_forged_or_short_payments_do_not_count(client, env):
    oid = signup(client, env)
    cid = company_id(env)
    pid, _ = env.api.pay(oid)
    r = client.post("/checkout/return", data={"razorpay_order_id": oid, "razorpay_payment_id": pid,
                                              "razorpay_signature": "0" * 64})
    assert r.status_code == 400
    assert row(env, servers, cid) is None
    r = pay(client, env, oid, amount=100)  # signature fine, amount wrong
    assert r.status_code == 202 and row(env, servers, cid) is None
    r = pay(client, env, oid, status="authorized")
    assert r.status_code == 202 and row(env, servers, cid) is None


def _hook(client, body: dict, event_id: str, secret=WEBHOOK_SECRET):  # noqa: ANN001, ANN202
    raw = json.dumps(body).encode()
    sig = hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    return client.post("/webhooks/razorpay", content=raw, headers={"x-razorpay-signature": sig,
                                                                   "x-razorpay-event-id": event_id})


def test_webhook_confirms_once_and_rejects_bad_signatures(client, env):
    oid = signup(client, env)
    cid = company_id(env)
    pid, _ = env.api.pay(oid)
    body = {"event": "payment.captured", "payload": {"payment": {"entity": {"id": pid, "order_id": oid}}}}
    assert _hook(client, body, "evt_1", secret="wrong").status_code == 400
    assert row(env, servers, cid) is None
    assert _hook(client, body, "evt_1").status_code == 200
    assert _hook(client, body, "evt_1").json()["duplicate"] is True
    assert _hook(client, {**body, "event": "order.paid"}, "evt_2").status_code == 200
    with env.engine.connect() as c:
        assert c.execute(select(func.count()).select_from(invoices)).scalar_one() == 1
        assert c.execute(select(orders.c.status)).scalar_one() == "paid"


def test_seat_limits_and_input_checks(client, env):
    verify_email(client, env)
    r = client.post("/signup", data={**SIGNUP, "seats": "250"})
    assert r.status_code == 400 and "up to 149 employees" in r.text
    r = client.post("/signup", data={**SIGNUP, "plan": "small", "seats": "60"})
    assert r.status_code == 400 and "up to 49 employees" in r.text
    r = client.post("/signup", data={**__import__("conftest").SIGNUP, "gstin": "29ABCDE1234F1Z5"})
    assert r.status_code == 400 and "GSTIN" in r.text
    r = client.post("/signup", data={**__import__("conftest").SIGNUP, "start": "07:00", "end": "21:00"})
    assert r.status_code == 400 and "12 hours" in r.text


def test_upgrade_is_prorated_and_downgrade_waits(client, env):
    from control import billing
    pay(client, env, signup(client, env, plan="business", seats="200"))
    cid = company_id(env)
    with env.engine.begin() as c:
        co = billing.change_plan(c, env.s, env.gw, cid, "business", 300)
    assert co is not None and 0 < co.amount <= round(50_00 * 100 * 12 * 1.18)
    with env.engine.begin() as c:
        assert billing.change_plan(c, env.s, env.gw, cid, "business", 180) is None
    assert row(env, subscriptions, cid).pending_change == {"plan": "business", "seats": 180}
    pid, _ = env.api.pay(co.gateway_order_id)
    billing.confirm_payment(env.engine, env.s, env.gw, env.mailer, co.gateway_order_id, pid)
    assert row(env, subscriptions, cid).seats == 300
