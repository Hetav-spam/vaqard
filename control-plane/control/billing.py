"""Sign-up, orders, payment confirmation, GST invoices.

Pay first, then provision (production plan §4b): a sign-up creates the company record and an order, nothing else.
Only `confirm_payment` (called from the checkout return and from the signed webhook, whichever comes first) turns a
paid order into a subscription period, credits or an add-on, and it does so exactly once per order.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select, update
from sqlalchemy.engine import Connection, Engine

from . import credits, hours
from .config import Settings
from .core import EMAIL, GSTIN, add_months, company, emails, fy, log_event, subscription, unique_slug
from .db import (aware, companies, contacts, invoices, next_counter, orders, servers, subscriptions, utcnow)
from .gateway import GatewayError, Razorpay
from .mailer import Mailer, notify
from .pricing import (COUNTRY, CREDIT_PACKS, MONTHS, OUTSIDE_INDIA, PLANS, STATES, Plan, billable_seats, check_seats,
                      checkout_band, money, pack_price, period_subtotal, plan_price, prorate, rupees, tax)

IST = ZoneInfo("Asia/Kolkata")
RESTORE_AFTER = timedelta(days=30)  # renewing after the server was stopped starts a fresh period from payment day


class BillingError(ValueError):
    pass


@dataclass(frozen=True)
class Checkout:
    order_id: str
    gateway_order_id: str
    amount: int
    company_id: str
    currency: str = "INR"


def _plan(key: str) -> Plan:
    if key not in PLANS:
        raise BillingError("Unknown plan")
    return PLANS[key]


def currency_band(conn: Connection, company_id: str) -> tuple[str, str]:
    """The company's currency and the price band fixed at sign-up."""
    c = company(conn, company_id)
    return c.currency, c.band


def _order(conn: Connection, s: Settings, gw: Razorpay, company_id: str, kind: str, payload: dict,
           subtotal: int, description: str) -> Checkout:
    c = company(conn, company_id)
    t = tax(subtotal, s.seller_state, c.state)
    oid = str(uuid.uuid4())
    payload = {**payload, "description": description}
    conn.execute(orders.insert().values(id=oid, company_id=company_id, kind=kind, payload=payload,
                                        subtotal=t.subtotal, cgst=t.cgst, sgst=t.sgst, igst=t.igst, total=t.total,
                                        currency=c.currency, gateway=gw.name, status="created", created_at=utcnow()))
    gid = gw.create_order(t.total, receipt=oid, notes={"order": oid, "company": company_id, "kind": kind},
                          currency=c.currency)
    conn.execute(orders.update().where(orders.c.id == oid).values(gateway_order_id=gid))
    return Checkout(oid, gid, t.total, company_id, c.currency)


# -- sign-up -------------------------------------------------------------------------------------------------------

def start_signup(engine: Engine, s: Settings, gw: Razorpay, f: dict, ip_country: str | None = None) -> Checkout:
    """f: company, name, email, phone, state, country, gstin, address, plan, seats, cycle, always_on, office_hours.
    ip_country: the country the buyer connects from (None when unknown: band A)."""
    plan = _plan(f.get("plan", ""))
    try:
        seats = int(f.get("seats", 0))
    except (TypeError, ValueError) as exc:
        raise BillingError("Number of employees must be a number") from exc
    try:
        check_seats(plan, seats)
    except ValueError as exc:
        raise BillingError(str(exc)) from exc
    seats = billable_seats(plan, seats)
    cycle = f.get("cycle", "")
    if cycle not in MONTHS:
        raise BillingError("Choose monthly or yearly billing")
    name = " ".join(str(f.get("company", "")).split())[:200]
    if len(name) < 2:
        raise BillingError("Company name is required")
    email = str(f.get("email", "")).strip().lower()
    if not EMAIL.match(email):
        raise BillingError("A valid work email is required")
    state = str(f.get("state", ""))
    if state not in STATES:
        raise BillingError("Choose your state (GST place of supply)")
    country = "IN" if state != OUTSIDE_INDIA else str(f.get("country", "")).strip().upper()
    if not COUNTRY.match(country) or (state == OUTSIDE_INDIA and country == "IN"):
        raise BillingError("Choose your country")
    ip_country = ip_country if ip_country and COUNTRY.match(ip_country) else ""
    band, currency = checkout_band(country, ip_country)
    if currency != "INR" and not s.international:
        raise BillingError("Online payment from outside India opens soon. Please contact sales for now.")
    gstin = str(f.get("gstin", "")).strip().upper()
    if gstin and state == OUTSIDE_INDIA:
        raise BillingError("Leave GSTIN empty for a company outside India")
    if gstin and (not GSTIN.match(gstin) or gstin[:2] != state):
        raise BillingError("GSTIN does not look right for the chosen state")
    always_on = bool(f.get("always_on")) and plan.sleeps
    try:
        oh = hours.validate(f.get("office_hours") or hours.DEFAULT)
    except ValueError as exc:
        raise BillingError(str(exc)) from exc
    if not gw.configured:
        raise BillingError("Online payment is not available yet. Please contact sales.")

    now = utcnow()
    cid = str(uuid.uuid4())
    with engine.begin() as conn:
        conn.execute(companies.insert().values(
            id=cid, slug=unique_slug(conn, name), name=name, gstin=gstin, state=state, country=country, currency=currency,
            band=band, ip_country=ip_country,
            address=str(f.get("address", ""))[:500], status="pending_payment", office_hours=oh,
            office_hours_set_at=now, cloud_ai=False, crash_reports=True, created_at=now))
        for kind in ("owner", "billing"):
            conn.execute(contacts.insert().values(company_id=cid, kind=kind, name=str(f.get("name", ""))[:200],
                                                  email=email, phone=str(f.get("phone", ""))[:20], created_at=now))
        conn.execute(subscriptions.insert().values(company_id=cid, plan=plan.key, seats=seats, cycle=cycle,
                                                   always_on=always_on, stage="pending", updated_at=now))
        log_event(conn, cid, "signup", plan=plan.key, seats=seats, cycle=cycle, always_on=always_on)
        try:
            return _order(conn, s, gw, cid, "signup", {"plan": plan.key, "seats": seats, "cycle": cycle,
                                                       "always_on": always_on},
                          period_subtotal(plan, seats, cycle, always_on, currency, band),
                          f"{s.product} {plan.name}, {seats} employees, {cycle}" + (", Always on" if always_on else ""))
        except GatewayError as exc:
            raise BillingError("Payment could not be started. Please try again in a minute.") from exc


# -- orders from the billing page --------------------------------------------------------------------------------

def renewal_order(conn: Connection, s: Settings, gw: Razorpay, company_id: str) -> Checkout:
    sub = subscription(conn, company_id)
    if sub.stage in ("pending", "deleted"):
        raise BillingError("This plan can't be renewed")
    ch = sub.pending_change or {}
    plan = _plan(ch.get("plan", sub.plan))
    seats = int(ch.get("seats", sub.seats))
    cycle = ch.get("cycle", sub.cycle)
    always_on = bool(ch.get("always_on", sub.always_on)) and plan.sleeps
    return _order(conn, s, gw, company_id, "renewal",
                  {"plan": plan.key, "seats": seats, "cycle": cycle, "always_on": always_on},
                  period_subtotal(plan, seats, cycle, always_on, *currency_band(conn, company_id)),
                  f"{s.product} {plan.name} renewal, {seats} employees, {cycle}")


def _remaining(sub) -> tuple[float, float]:  # noqa: ANN001
    start, end, now = aware(sub.period_start), aware(sub.period_end), utcnow()
    return max(0.0, (end - now).total_seconds()), max(1.0, (end - start).total_seconds())


def change_plan(conn: Connection, s: Settings, gw: Razorpay, company_id: str, plan_key: str,
                seats: int) -> Checkout | None:
    """Upgrades (more seats or a bigger plan) are charged pro-rata now; downgrades wait for the renewal."""
    sub = subscription(conn, company_id)
    if sub.stage not in ("active", "grace"):
        raise BillingError("Renew the plan first")
    new, old = _plan(plan_key), _plan(sub.plan)
    try:
        check_seats(new, seats)
    except ValueError as exc:
        raise BillingError(str(exc)) from exc
    seats = billable_seats(new, seats)
    always_on = sub.always_on and new.sleeps
    cb = currency_band(conn, company_id)
    old_amt = period_subtotal(old, sub.seats, sub.cycle, sub.always_on, *cb)
    new_amt = period_subtotal(new, seats, sub.cycle, always_on, *cb)
    if new.rank < old.rank or new_amt <= old_amt:
        conn.execute(subscriptions.update().where(subscriptions.c.company_id == company_id).values(
            pending_change={**(sub.pending_change or {}), "plan": new.key, "seats": seats}, updated_at=utcnow()))
        log_event(conn, company_id, "change_scheduled", plan=new.key, seats=seats)
        return None
    left, total = _remaining(sub)
    return _order(conn, s, gw, company_id, "change", {"plan": new.key, "seats": seats},
                  prorate(new_amt - old_amt, left, total),
                  f"Upgrade to {new.name}, {seats} employees (rest of current period)")


def always_on_order(conn: Connection, s: Settings, gw: Razorpay, company_id: str) -> Checkout:
    sub = subscription(conn, company_id)
    plan = _plan(sub.plan)
    if not plan.sleeps or sub.always_on:
        raise BillingError("Always on is already included")
    if sub.stage not in ("active", "grace"):
        raise BillingError("Renew the plan first")
    left, total = _remaining(sub)
    return _order(conn, s, gw, company_id, "always_on", {},
                  prorate(plan_price(plan, *currency_band(conn, company_id)).always_on * MONTHS[sub.cycle], left, total),
                  "Always-on add-on (rest of current period)")


def always_on_off(conn: Connection, company_id: str) -> None:
    sub = subscription(conn, company_id)
    conn.execute(subscriptions.update().where(subscriptions.c.company_id == company_id).values(
        pending_change={**(sub.pending_change or {}), "always_on": False}, updated_at=utcnow()))
    log_event(conn, company_id, "always_on_off_scheduled")


def credits_order(conn: Connection, s: Settings, gw: Razorpay, company_id: str, pack_key: str) -> Checkout:
    pack = CREDIT_PACKS.get(pack_key)
    sub = subscription(conn, company_id)
    if pack is None or not PLANS[sub.plan].sleeps:
        raise BillingError("Credit packs are for Starter, Basic and Business plans")
    if sub.stage not in ("active", "grace"):
        raise BillingError("Renew the plan first")
    return _order(conn, s, gw, company_id, "credits", {"pack": pack.key, "credits": pack.credits},
                  pack_price(pack, *currency_band(conn, company_id)),
                  f"After-hours credits, {pack.key} pack ({rupees(pack.credits)} credits)")


# -- payment confirmation ------------------------------------------------------------------------------------------

def confirm_payment(engine: Engine, s: Settings, gw: Razorpay, mailer: Mailer, gateway_order_id: str,
                    payment_id: str) -> str | None:
    """Re-check the payment with the gateway and apply the order once. Returns the company id, or None."""
    pay = gw.fetch_payment(payment_id)
    with engine.begin() as conn:
        o = conn.execute(select(orders).where(orders.c.gateway_order_id == gateway_order_id)
                         .with_for_update()).first()
        if o is None:
            return None
        if o.status == "paid":
            return o.company_id
        if pay.order_id != gateway_order_id or pay.status != "captured" or pay.amount != o.total:
            log_event(conn, o.company_id, "payment_rejected", order=o.id, status=pay.status, amount=pay.amount)
            return None
        n = conn.execute(update(orders).where(orders.c.id == o.id, orders.c.status == "created")
                         .values(status="paid", paid_at=utcnow(), gateway_payment_id=pay.id))
        if n.rowcount != 1:
            return o.company_id
        apply_paid(conn, s, o, mailer, pay.method, manual=True, gw=gw)
        return o.company_id


def apply_paid(conn: Connection, s: Settings, o, mailer: Mailer, method: str, manual: bool,  # noqa: ANN001
               gw: Razorpay | None = None) -> str:
    """Apply a paid order once: subscription/credits/add-on, GST invoice, log, receipt email."""
    _apply(conn, s, o)
    inv = _invoice(conn, s, o)
    log_event(conn, o.company_id, "payment", order=o.id, kind=o.kind, total=o.total, method=method, invoice=inv)
    if manual and o.kind == "renewal" and gw is not None:
        from . import autopay  # a hand-paid renewal ends the mandate, so it can't charge the same period again
        autopay.cancel(conn, gw, o.company_id, "renewed by hand")
    notify(conn, mailer, o.company_id, f"receipt:{o.id}", emails(conn, o.company_id),
           f"{s.product}: payment received, invoice {inv}",
           f"Thank you. We received {money(o.total, o.currency)} for: {o.payload.get('description', o.kind)}.\n\n"
           f"Invoice {inv} is on your billing page: {s.public_url}/billing\n\n{s.seller_name}")
    return inv


def _apply(conn: Connection, s: Settings, o) -> None:  # noqa: ANN001
    now, p, cid = utcnow(), o.payload, o.company_id
    sub = subscription(conn, cid)
    if o.kind in ("signup", "renewal"):
        plan = PLANS[p["plan"]]
        if o.kind == "signup" or sub.period_end is None:
            start = now
        else:
            end = aware(sub.period_end)
            start = end if now < end + RESTORE_AFTER else now
        conn.execute(subscriptions.update().where(subscriptions.c.company_id == cid).values(
            plan=plan.key, seats=p["seats"], cycle=p["cycle"], always_on=p["always_on"], period_start=start,
            period_end=add_months(start, MONTHS[p["cycle"]]), stage="active", pending_change=None,
            cancel_at_period_end=False, updated_at=now))
        if o.kind == "signup":
            conn.execute(companies.update().where(companies.c.id == cid).values(status="provisioning"))
            conn.execute(servers.insert().values(
                company_id=cid, provider="oracle", hostname=f"{company(conn, cid).slug}.{s.cell_domain}",
                ocpus=plan.ocpus, memory_gb=plan.memory_gb, disk_gb=plan.disk_gb, state="creating", refs={},
                created_at=now, updated_at=now))
        else:
            _maybe_resize(conn, cid, plan)
    elif o.kind == "change":
        plan = PLANS[p["plan"]]
        conn.execute(subscriptions.update().where(subscriptions.c.company_id == cid).values(
            plan=plan.key, seats=p["seats"], always_on=sub.always_on and plan.sleeps, updated_at=now))
        _maybe_resize(conn, cid, plan)
    elif o.kind == "always_on":
        conn.execute(subscriptions.update().where(subscriptions.c.company_id == cid).values(
            always_on=True, updated_at=now))
    elif o.kind == "credits":
        credits.grant(conn, cid, int(p["credits"]), ref=f"order:{o.id}", note=f"{p['pack']} pack")


def _maybe_resize(conn: Connection, cid: str, plan: Plan) -> None:
    srv = conn.execute(select(servers).where(servers.c.company_id == cid)).first()
    if srv and (srv.ocpus, srv.memory_gb) != (plan.ocpus, plan.memory_gb):
        refs = {**srv.refs, "resize_to": [plan.ocpus, plan.memory_gb]}
        conn.execute(servers.update().where(servers.c.company_id == cid).values(refs=refs, updated_at=utcnow()))
        log_event(conn, cid, "resize_queued", ocpus=plan.ocpus, memory_gb=plan.memory_gb)


def _invoice(conn: Connection, s: Settings, o) -> str:  # noqa: ANN001
    now = utcnow()
    c = company(conn, o.company_id)
    n = next_counter(conn, f"invoice:{fy(now.astimezone(IST))}")
    number = f"{s.invoice_prefix}/{fy(now.astimezone(IST))}/{n:06d}"
    owner = emails(conn, o.company_id, "billing")
    conn.execute(invoices.insert().values(
        number=number, company_id=o.company_id, order_id=o.id, issued_at=now,
        lines=[{"description": o.payload.get("description", o.kind), "sac": "998315", "amount": o.subtotal}],
        seller={"name": s.seller_name, "gstin": s.seller_gstin, "state": s.seller_state, "address": s.seller_address},
        buyer={"name": c.name, "gstin": c.gstin, "state": c.state, "address": c.address,
               "email": owner[0] if owner else ""},
        subtotal=o.subtotal, cgst=o.cgst, sgst=o.sgst, igst=o.igst, total=o.total, currency=o.currency))
    return number


def mark_failed(engine: Engine, gateway_order_id: str) -> None:
    with engine.begin() as conn:
        conn.execute(orders.update().where(orders.c.gateway_order_id == gateway_order_id,
                                           orders.c.status == "created").values(status="failed"))


def period_end_text(dt: datetime | None) -> str:
    return aware(dt).astimezone(IST).strftime("%-d %b %Y") if dt else "—"
