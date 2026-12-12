"""Public sign-up, checkout and the gateway webhook, plus the company owner's billing page."""
from __future__ import annotations

import hashlib
import hmac
import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from sqlalchemy import select

from . import auth, autopay, billing, credits, hours, lifecycle, verify
from .billing import BillingError, Checkout
from .core import EMAIL, company, emails, log_event, subscription
from .db import (aware, companies, contacts, credit_ledger, invoices, leads, servers, subscriptions, utcnow,
                 webhook_events)
from .fleet import start
from .gateway import GatewayError
from .mailer import notify
from .pricing import PLANS, band_for_country, monthly_subtotal, pack_price, plan_price
from .web import Ctx, client_ip, ctx, limit, limit_to, page, require_csrf, set_cookie

log = logging.getLogger("control.portal")
router = APIRouter()
C = Annotated[Ctx, Depends(ctx)]


@router.get("/")
def home() -> RedirectResponse:
    return RedirectResponse("/signup", 303)


@router.get("/healthz")
def healthz(c: C) -> dict:
    with c.engine.connect() as conn:
        conn.execute(select(1))
    return {"ok": True}


@router.get("/.well-known/vaqard-signing-key.pem")
def signing_key(c: C) -> Response:
    return Response(c.signer.public_pem(), media_type="application/x-pem-file")


@router.get("/prices/region")
def price_region(request: Request, c: C) -> Response:
    """The website's price region for this visitor, from their connection (IN, else band A-D; unknown is A).
    Public and cacheable per visitor; the website shows these prices, checkout charges by the same rule."""
    limit(request, c, "region", 60, 60)
    cc = c.geo(client_ip(request))
    region = "IN" if cc == "IN" else band_for_country(cc or "XX")[0]
    return JSONResponse({"region": region}, headers={"Access-Control-Allow-Origin": "*",
                                                      "Cache-Control": "private, max-age=3600"})


# -- sign-up -------------------------------------------------------------------------------------------------------

@router.get("/signup")
def signup_form(request: Request, c: C, plan: str = "business", cycle: str = "yearly") -> Response:
    """The website's Buy now buttons link here with the plan and the billing period chosen on the pricing toggle.
    The buyer proves their email first (emailed code or Google), then fills in the company form."""
    plan, cycle = verify.choice(plan, cycle)
    email = verify.verified_email(request, c)
    if email is None:
        return verify.verify_page(request, c, plan, cycle)
    return page(request, "signup.html", form={"plan": plan, "cycle": cycle, "email": email, "state": "",
                                              "office_hours": hours.DEFAULT}, error="")


def _checkout_page(request: Request, c: Ctx, co: Checkout, title: str) -> Response:
    with c.engine.connect() as conn:
        comp = company(conn, co.company_id)
        email = (emails(conn, co.company_id, "billing") or [""])[0]
    return page(request, "checkout.html", co=co, comp=comp, email=email, title=title,
                key_id=c.gw.key_id)


@router.post("/signup")
async def signup(request: Request, c: C) -> Response:
    limit(request, c, "signup", 10, 3600)
    email = verify.verified_email(request, c)
    form = await request.form()
    if email is None:
        return verify.verify_page(request, c, *verify.choice(str(form.get("plan", "")), str(form.get("cycle", ""))),
                                  403, error="Please confirm your email first")
    f = {k: form.get(k, "") for k in ("company", "name", "email", "phone", "state", "country", "gstin", "address",
                                       "plan", "seats", "cycle")}
    f["email"] = email  # only the address the buyer proved, whatever the form says
    f["always_on"] = form.get("always_on") == "on"
    f["office_hours"] = {"days": form.getlist("days"), "start": form.get("start", ""), "end": form.get("end", ""),
                         "tz": form.get("tz", "Asia/Kolkata"), "holidays": []}
    if form.get("terms") != "on":
        return page(request, "signup.html", 400, form=f, error="Please accept the terms and privacy policy")
    try:
        co = billing.start_signup(c.engine, c.s, c.gw, f, c.geo(client_ip(request)))
    except BillingError as exc:
        return page(request, "signup.html", 400, form=f, error=str(exc))
    return _checkout_page(request, c, co, "Pay to create your vault")


@router.post("/checkout/return")
def checkout_return(request: Request, c: C, razorpay_order_id: Annotated[str, Form()] = "",
                    razorpay_payment_id: Annotated[str, Form()] = "",
                    razorpay_signature: Annotated[str, Form()] = "") -> Response:
    limit(request, c, "checkout", 30, 3600)
    if not c.gw.checkout_signature_ok(razorpay_order_id, razorpay_payment_id, razorpay_signature):
        return page(request, "message.html", 400, title="Payment not confirmed",
                    text="We could not confirm this payment. If money was taken, it is confirmed automatically "
                         "within a few minutes, or refunded by the bank.")
    try:
        cid = billing.confirm_payment(c.engine, c.s, c.gw, c.mailer, razorpay_order_id, razorpay_payment_id)
    except GatewayError:
        cid = None
    if cid is None:
        return page(request, "message.html", 202, title="Payment is being confirmed",
                    text="Your bank has not confirmed the payment yet. We will email you as soon as it does.")
    with c.engine.connect() as conn:
        status = company(conn, cid).status
    if status == "provisioning":
        return page(request, "message.html", title="Payment received: your vault is being created",
                    text="Your private server is being set up. This takes about 10 minutes. We will email the "
                         "owner a one-time setup link as soon as it is ready.")
    return page(request, "message.html", title="Payment received", text="Thank you. Your invoice is on the billing "
                "page.", link="/billing")


LEAD_MAX_AGE = 600  # seconds: an old signed body can't be replayed later


@router.post("/hooks/lead")
async def lead_hook(request: Request, c: C) -> Response:
    """A "Get started" enquiry from the website, signed with the shared CP_LEADS_SECRET (HMAC-SHA256 of the body)."""
    body = await request.body()
    if not c.s.leads_secret or len(body) > 8192:
        raise HTTPException(404)
    mac = hmac.new(c.s.leads_secret.encode(), body, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(mac, request.headers.get("x-vaqard-signature", "")):
        raise HTTPException(400, "bad signature")
    try:
        d = json.loads(body)
        sent = datetime.fromtimestamp(float(d["sent_at"]), timezone.utc)
        row = {"source_id": str(d["source_id"])[:80], "name": str(d["name"])[:200],
               "email": str(d["email"]).strip().lower()[:254], "company": str(d["company"])[:200],
               "employees": int(d["employees"]), "phone": str(d.get("phone", ""))[:20],
               "plan": str(d.get("plan", ""))[:20], "message": str(d.get("message", ""))[:2000]}
    except (KeyError, TypeError, ValueError):
        raise HTTPException(422, "bad lead") from None
    if abs((utcnow() - sent).total_seconds()) > LEAD_MAX_AGE:
        raise HTTPException(400, "stale")
    with c.engine.begin() as conn:
        if conn.execute(select(leads.c.id).where(leads.c.source_id == row["source_id"])).first():
            return JSONResponse({"ok": True, "duplicate": True})
        conn.execute(leads.insert().values(ts=sent, **row))
    return JSONResponse({"ok": True})


@router.post("/webhooks/razorpay")
async def webhook(request: Request, c: C) -> Response:
    body = await request.body()
    if not c.gw.webhook_signature_ok(body, request.headers.get("x-razorpay-signature", "")):
        raise HTTPException(400, "bad signature")
    data = json.loads(body)
    event_id = request.headers.get("x-razorpay-event-id") or ""
    event = data.get("event", "")
    with c.engine.begin() as conn:
        if event_id:
            if conn.execute(select(webhook_events.c.id).where(webhook_events.c.id == event_id)).first():
                return JSONResponse({"ok": True, "duplicate": True})
            conn.execute(webhook_events.insert().values(id=event_id, ts=utcnow(), event=event[:60]))
    pay = (data.get("payload", {}).get("payment", {}) or {}).get("entity", {})
    try:
        if event.startswith("subscription."):
            sub = (data.get("payload", {}).get("subscription", {}) or {}).get("entity", {})
            autopay.on_event(c.engine, c.s, c.gw, c.mailer, event, sub, pay)
        elif event in ("payment.captured", "order.paid") and pay.get("id") and pay.get("order_id"):
            billing.confirm_payment(c.engine, c.s, c.gw, c.mailer, pay["order_id"], pay["id"])
        elif event == "payment.failed" and pay.get("order_id"):
            log.info("payment failed for order %s", str(pay["order_id"])[:64].replace("\n", " ").replace("\r", " "))
    except GatewayError:
        if event_id:  # forget the id so the gateway's retry is processed, not dropped as a duplicate
            with c.engine.begin() as conn:
                conn.execute(webhook_events.delete().where(webhook_events.c.id == event_id))
        raise HTTPException(503, "retry later") from None
    return JSONResponse({"ok": True})


# -- owner billing page ------------------------------------------------------------------------------------------

def owner(request: Request, c: Ctx):  # noqa: ANN201
    with c.engine.connect() as conn:
        sess = auth.read_session(conn, "owner", request.cookies.get(auth.COOKIE["owner"]))
    if sess is None:
        raise HTTPException(303, headers={"Location": "/billing/login"})
    return sess


@router.get("/billing/login")
def billing_login_form(request: Request) -> Response:
    return page(request, "billing_login.html", step="email", slug="", email="", error="")


@router.post("/billing/login")
def billing_login(request: Request, c: C, slug: Annotated[str, Form()], email: Annotated[str, Form()]) -> Response:
    limit(request, c, "billing_login", 8, 900)
    slug, email = slug.strip().lower(), email.strip().lower()
    limit_to(c, "billing_login", email)
    with c.engine.begin() as conn:
        comp = conn.execute(select(companies).where(companies.c.slug == slug)).first()
        if comp and comp.status != "deleted" and email in emails(conn, comp.id, "owner", "billing"):
            code = auth.issue_code(conn, "billing", comp.id, email)
            c.mailer.send([email], f"{c.s.product} billing sign-in code: {code}",
                          f"Your code is {code}. It expires in 10 minutes. If you didn't ask for it, ignore this email.")
    # Same answer either way: the page never says whether the address belongs to the company.
    return page(request, "billing_login.html", step="code", slug=slug, email=email, error="")


@router.post("/billing/verify")
def billing_verify(request: Request, c: C, slug: Annotated[str, Form()], email: Annotated[str, Form()],
                   code: Annotated[str, Form()]) -> Response:
    limit(request, c, "billing_verify", 10, 900)
    slug, email = slug.strip().lower(), email.strip().lower()
    with c.engine.begin() as conn:
        comp = conn.execute(select(companies).where(companies.c.slug == slug)).first()
        if comp is None or not auth.check_code(conn, "billing", comp.id, email, code):
            return page(request, "billing_login.html", 400, step="code", slug=slug, email=email,
                        error="That code is wrong or has expired")
        raw = auth.create_session(conn, "owner", email, comp.id)
        log_event(conn, comp.id, "billing_sign_in", email=email, ip=client_ip(request))
    resp = RedirectResponse("/billing", 303)
    set_cookie(resp, c, "owner", raw)
    return resp


@router.post("/billing/logout")
def billing_logout(request: Request, c: C) -> Response:
    with c.engine.begin() as conn:
        auth.end_session(conn, request.cookies.get(auth.COOKIE["owner"]))
    resp = RedirectResponse("/billing/login", 303)
    resp.delete_cookie(auth.COOKIE["owner"], path="/")
    return resp


@router.get("/billing")
def billing_page(request: Request, c: C, msg: str = "", err: str = "") -> Response:
    sess = owner(request, c)
    cid = sess.company_id
    now = utcnow()
    with c.engine.connect() as conn:
        comp, sub = company(conn, cid), subscription(conn, cid)
        srv = conn.execute(select(servers).where(servers.c.company_id == cid)).first()
        ah = conn.execute(select(contacts).where(contacts.c.company_id == cid, contacts.c.kind == "after_hours")
                          .order_by(contacts.c.email)).all()
        ledger = conn.execute(select(credit_ledger).where(credit_ledger.c.company_id == cid)
                              .order_by(credit_ledger.c.id.desc()).limit(20)).all()
        invs = conn.execute(select(invoices).where(invoices.c.company_id == cid)
                            .order_by(invoices.c.id.desc())).all()
        bal = credits.balance(conn, cid)
        used = credits.used_this_month(conn, cid, now)
        ap = autopay.current(conn, cid)
        _, next_amount = autopay.renewal_terms(conn, c.s, cid) if sub.period_end else (None, 0)
    plan = PLANS[sub.plan]
    band = comp.band
    ok, lock_reason, _ = hours.can_change(aware(comp.office_hours_set_at), aware(comp.office_hours_changed_at),
                                          comp.office_hours_corrected, now)
    day = lifecycle.day_number(sub.period_end, now) if sub.period_end else None
    from .auth import csrf_token
    return page(request, "billing.html", comp=comp, sub=sub, plan=plan, srv=srv, after_hours=ah, ledger=ledger,
                invoices=invs, balance=bal, used=used, day=day, hours_ok=ok, hours_lock=lock_reason,
                hours_text=hours.describe(comp.office_hours), end=billing.period_end_text(sub.period_end),
                monthly=monthly_subtotal(plan, sub.seats, sub.cycle, sub.always_on, comp.currency, band),
                price=plan_price(plan, comp.currency, band), band=band, pack_price=pack_price, msg=msg, err=err,
                csrf=csrf_token(c.s.secret_key, request.cookies.get(auth.COOKIE["owner"], "")), me=sess.subject,
                autopay=ap, autopay_text=autopay.describe(ap) if ap else "", next_amount=next_amount,
                upi_limit=autopay.UPI_LIMIT)


def _back(msg: str = "", err: str = "") -> RedirectResponse:
    from urllib.parse import urlencode
    q = urlencode({k: v for k, v in (("msg", msg), ("err", err)) if v})
    return RedirectResponse("/billing" + (f"?{q}" if q else ""), 303)


def _order_or_back(request: Request, c: Ctx, fn, title: str) -> Response:  # noqa: ANN001
    try:
        with c.engine.begin() as conn:
            co = fn(conn)
    except (BillingError, GatewayError) as exc:
        return _back(err=str(exc) if isinstance(exc, BillingError) else "Payment could not be started; try again")
    if co is None:
        return _back(msg="Done. The change applies at your next renewal.")
    return _checkout_page(request, c, co, title)


@router.post("/billing/renew")
def renew(request: Request, c: C, csrf: Annotated[str, Form()] = "") -> Response:
    sess = owner(request, c)
    require_csrf(request, c, "owner", csrf)
    return _order_or_back(request, c, lambda conn: billing.renewal_order(conn, c.s, c.gw, sess.company_id),
                          "Renew your plan")


@router.post("/billing/autopay")
def autopay_switch(request: Request, c: C, action: Annotated[str, Form()], csrf: Annotated[str, Form()] = "") -> Response:
    sess = owner(request, c)
    require_csrf(request, c, "owner", csrf)
    if action == "off":
        with c.engine.begin() as conn:
            autopay.cancel(conn, c.gw, sess.company_id, f"turned off by {sess.subject}")
        return _back(msg="AutoPay is off. Renew by hand before the end date.")
    try:
        with c.engine.begin() as conn:
            ap = autopay.start(conn, c.s, c.gw, sess.company_id)
            comp = company(conn, sess.company_id)
            email = (emails(conn, sess.company_id, "billing") or [""])[0]
    except BillingError as exc:
        return _back(err=str(exc))
    return page(request, "autopay.html", ap=ap, comp=comp, email=email, key_id=c.gw.key_id)


@router.post("/checkout/autopay-return")
def autopay_return(request: Request, c: C, razorpay_subscription_id: Annotated[str, Form()] = "",
                   razorpay_payment_id: Annotated[str, Form()] = "",
                   razorpay_signature: Annotated[str, Form()] = "") -> Response:
    limit(request, c, "checkout", 30, 3600)
    if not autopay.authenticated(c.engine, c.gw, razorpay_subscription_id, razorpay_payment_id, razorpay_signature):
        return page(request, "message.html", 400, title="AutoPay not confirmed",
                    text="We could not confirm the mandate. If you approved it, it is confirmed automatically within "
                         "a few minutes.")
    return page(request, "message.html", title="AutoPay is set up",
                text="Each renewal will be charged on the day your plan ends. You get a notice 24 hours before every "
                     "charge, and you can turn AutoPay off on the billing page or in your UPI app at any time.",
                link="/billing")


@router.post("/billing/plan")
def change_plan(request: Request, c: C, plan: Annotated[str, Form()], seats: Annotated[int, Form()],
                csrf: Annotated[str, Form()] = "") -> Response:
    sess = owner(request, c)
    require_csrf(request, c, "owner", csrf)
    return _order_or_back(request, c, lambda conn: billing.change_plan(conn, c.s, c.gw, sess.company_id, plan, seats),
                          "Upgrade your plan")


@router.post("/billing/always-on")
def always_on(request: Request, c: C, action: Annotated[str, Form()], csrf: Annotated[str, Form()] = "") -> Response:
    sess = owner(request, c)
    require_csrf(request, c, "owner", csrf)
    if action == "off":
        with c.engine.begin() as conn:
            billing.always_on_off(conn, sess.company_id)
        return _back(msg="Always on ends at your next renewal; office hours apply from then.")
    return _order_or_back(request, c, lambda conn: billing.always_on_order(conn, c.s, c.gw, sess.company_id),
                          "Add Always on")


@router.post("/billing/credits")
def buy_credits(request: Request, c: C, pack: Annotated[str, Form()], csrf: Annotated[str, Form()] = "") -> Response:
    sess = owner(request, c)
    require_csrf(request, c, "owner", csrf)
    return _order_or_back(request, c, lambda conn: billing.credits_order(conn, c.s, c.gw, sess.company_id, pack),
                          "Buy after-hours credits")


@router.post("/billing/hours")
async def set_hours(request: Request, c: C) -> Response:
    sess = owner(request, c)
    form = await request.form()
    require_csrf(request, c, "owner", form.get("csrf"))
    now = utcnow()
    with c.engine.begin() as conn:
        comp = company(conn, sess.company_id)
        ok, reason, correction = hours.can_change(aware(comp.office_hours_set_at),
                                                  aware(comp.office_hours_changed_at), comp.office_hours_corrected,
                                                  now)
        if not ok:
            return _back(err=reason)
        try:
            oh = hours.validate({"days": form.getlist("days"), "start": form.get("start"), "end": form.get("end"),
                                 "tz": form.get("tz") or comp.office_hours.get("tz"),
                                 "holidays": [h for h in str(form.get("holidays", "")).split() if h]})
        except ValueError as exc:
            return _back(err=str(exc))
        values = {"office_hours": oh}
        if correction:
            values["office_hours_corrected"] = True
        else:
            values["office_hours_changed_at"] = now
        conn.execute(companies.update().where(companies.c.id == comp.id).values(**values))
        log_event(conn, comp.id, "office_hours_changed", by=sess.subject, hours=oh, free_correction=correction)
    return _back(msg=f"Office hours are now {hours.describe(oh)}.")


@router.post("/billing/after-hours")
def after_hours_people(request: Request, c: C, action: Annotated[str, Form()], email: Annotated[str, Form()] = "",
                       name: Annotated[str, Form()] = "", csrf: Annotated[str, Form()] = "") -> Response:
    sess = owner(request, c)
    require_csrf(request, c, "owner", csrf)
    email = email.strip().lower()
    if not EMAIL.match(email):
        return _back(err="Enter a valid email address")
    with c.engine.begin() as conn:
        exists = conn.execute(select(contacts.c.id).where(contacts.c.company_id == sess.company_id,
                                                          contacts.c.kind == "after_hours",
                                                          contacts.c.email == email)).first()
        if action == "add" and not exists:
            n = len(conn.execute(select(contacts.c.id).where(contacts.c.company_id == sess.company_id,
                                                             contacts.c.kind == "after_hours")).all())
            if n >= 50:
                return _back(err="Up to 50 people can have after-hours access")
            conn.execute(contacts.insert().values(company_id=sess.company_id, kind="after_hours", name=name[:200],
                                                  email=email, created_at=utcnow()))
        elif action == "remove" and exists:
            conn.execute(contacts.delete().where(contacts.c.id == exists.id))
        log_event(conn, sess.company_id, f"after_hours_{action}", email=email, by=sess.subject)
    return _back(msg="After-hours access updated.")


@router.post("/billing/cancel")
def cancel(request: Request, c: C, action: Annotated[str, Form()], csrf: Annotated[str, Form()] = "") -> Response:
    sess = owner(request, c)
    require_csrf(request, c, "owner", csrf)
    with c.engine.begin() as conn:
        conn.execute(subscriptions.update().where(subscriptions.c.company_id == sess.company_id).values(
            cancel_at_period_end=action == "cancel", updated_at=utcnow()))
        log_event(conn, sess.company_id, "cancel" if action == "cancel" else "cancel_undone", by=sess.subject)
        if action == "cancel":
            autopay.cancel(conn, c.gw, sess.company_id, "plan cancelled by owner")
    return _back(msg="Cancelled: the plan runs to the end of the paid period." if action == "cancel"
                 else "Cancellation undone.")


@router.post("/billing/export")
def export_window(request: Request, c: C, csrf: Annotated[str, Form()] = "") -> Response:
    sess = owner(request, c)
    require_csrf(request, c, "owner", csrf)
    now = utcnow()
    with c.engine.begin() as conn:
        comp, sub = company(conn, sess.company_id), subscription(conn, sess.company_id)
        if sub.stage != "stopped" or comp.export_used:
            return _back(err="The one-time export window is for paused vaults and can be used once")
        conn.execute(companies.update().where(companies.c.id == comp.id).values(
            export_until=now + timedelta(hours=48), export_used=True))
        srv = conn.execute(select(servers).where(servers.c.company_id == comp.id)).first()
        if srv and srv.state == "stopped":
            start(conn, c.cloud, srv, "export", sess.subject, now)
        log_event(conn, comp.id, "export_window", by=sess.subject)
        notify(conn, c.mailer, comp.id, f"export:{now.date().isoformat()}", emails(conn, comp.id),
               f"{c.s.product}: 48-hour export window open",
               f"{comp.name}'s vault is open read-only for 48 hours so you can export your files: "
               f"https://{srv.hostname if srv else ''}/app")
    return _back(msg="Your vault is open read-only for 48 hours. It may take a minute to start.")


@router.post("/billing/delete")
def delete_vault(request: Request, c: C, confirm: Annotated[str, Form()], csrf: Annotated[str, Form()] = "") -> Response:
    sess = owner(request, c)
    require_csrf(request, c, "owner", csrf)
    with c.engine.connect() as conn:
        comp = company(conn, sess.company_id)
    if confirm.strip() != comp.name:
        return _back(err="Type the company name exactly to confirm permanent deletion")
    lifecycle.delete_now(c.engine, c.s, c.cloud, c.signer, c.mailer, comp.id, sess.subject)
    return _back(msg="Deletion requested. The certificate of deletion will be emailed when it is done.")


@router.get("/billing/invoices/{number:path}")
def invoice(request: Request, c: C, number: str) -> Response:
    sess = owner(request, c)
    with c.engine.connect() as conn:
        inv = conn.execute(select(invoices).where(invoices.c.number == number,
                                                  invoices.c.company_id == sess.company_id)).first()
    if inv is None:
        raise HTTPException(404)
    return page(request, "invoice.html", inv=inv)
