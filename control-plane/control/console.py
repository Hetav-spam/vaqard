"""Harkeswanen staff console: customers, revenue, renewals, servers, credits, export to Excel.

Staff only: password + TOTP, roles owner / support / finance, every page view and every change written to the
append-only staff audit log. Optional IP allow-list (CP_STAFF_IP_ALLOW).
"""
from __future__ import annotations

import io
from collections import Counter
from datetime import timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse, Response, StreamingResponse
from sqlalchemy import func, or_, select

from . import auth, backups, credits, hours
from .core import company, log_event, subscription
from .db import (aware, companies, contacts, credit_ledger, invoices, leads, lifecycle_events, notifications, orders,
                 server_sessions, servers, staff, staff_audit, subscriptions, utcnow)
from .pricing import PLANS, monthly_subtotal, to_inr
from .web import Ctx, client_ip, ctx, limit, page, require_csrf, set_cookie

router = APIRouter(prefix="/staff")
C = Annotated[Ctx, Depends(ctx)]
ROLES = {"owner", "support", "finance"}


def audit(c: Ctx, request: Request, who, action: str, target: str = "", **detail) -> None:  # noqa: ANN001
    with c.engine.begin() as conn:
        conn.execute(staff_audit.insert().values(ts=utcnow(), staff_id=who.id if who else None,
                                                 email=who.email if who else "", action=action, target=target,
                                                 detail=detail, ip=client_ip(request)))


def _ip_ok(request: Request, c: Ctx) -> None:
    if c.s.staff_ip_allow and client_ip(request) not in c.s.staff_ip_allow:
        raise HTTPException(404)


def me(request: Request, c: Ctx, *roles: str):  # noqa: ANN201
    _ip_ok(request, c)
    with c.engine.connect() as conn:
        sess = auth.read_session(conn, "staff", request.cookies.get(auth.COOKIE["staff"]))
        who = conn.execute(select(staff).where(staff.c.id == int(sess.subject))).first() if sess else None
    if who is None or not who.active:
        raise HTTPException(303, headers={"Location": "/staff/login"})
    if roles and who.role not in roles and who.role != "owner":
        audit(c, request, who, "denied", request.url.path)
        raise HTTPException(403, "Your role can't do this")
    return who


def _csrf(request: Request, c: Ctx) -> str:
    return auth.csrf_token(c.s.secret_key, request.cookies.get(auth.COOKIE["staff"], ""))


@router.get("/login")
def login_form(request: Request, c: C) -> Response:
    _ip_ok(request, c)
    return page(request, "staff_login.html", error="")


@router.post("/login")
def login(request: Request, c: C, email: Annotated[str, Form()], password: Annotated[str, Form()],
          code: Annotated[str, Form()]) -> Response:
    _ip_ok(request, c)
    limit(request, c, "staff_login", 10, 900)
    with c.engine.begin() as conn:
        who = auth.staff_login(conn, email, password, code)
        raw = auth.create_session(conn, "staff", str(who.id)) if who else None
    audit(c, request, who, "sign_in" if who else "sign_in_failed", email.strip().lower()[:100])
    if who is None:
        return page(request, "staff_login.html", 401, error="Email, password or code is wrong (or the account is "
                                                            "locked for 15 minutes)")
    resp = RedirectResponse("/staff", 303)
    set_cookie(resp, c, "staff", raw)
    return resp


@router.get("/enrol")
def enrol_form(request: Request, c: C, t: str = "") -> Response:
    """Invitation link: set up the authenticator (QR code in the browser) and a password. Nothing secret is ever
    printed in a terminal or written to a log."""
    _ip_ok(request, c)
    limit(request, c, "staff_enrol", 20, 900)
    with c.engine.begin() as conn:
        row = auth.invited(conn, t)
        if row is not None and not row.totp_secret:
            conn.execute(staff.update().where(staff.c.id == row.id).values(totp_secret=auth.new_totp_secret()))
            row = auth.invited(conn, t)
    if row is None:
        return page(request, "message.html", 410, title="Link expired",
                    text="This link has expired or was already used. Ask the owner for a new one.")
    return _enrol_page(request, row, t, "")


def _enrol_page(request: Request, row, t: str, error: str, status: int = 200) -> Response:  # noqa: ANN001
    import segno
    uri = auth.otpauth_uri(row.totp_secret, row.email)
    resp = page(request, "staff_enrol.html", status, who=row, t=t, error=error,
                qr=segno.make(uri, error="m").svg_data_uri(scale=5, border=2), key=row.totp_secret)
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Cache-Control"] = "no-store"
    return resp


@router.post("/enrol")
def enrol(request: Request, c: C, t: Annotated[str, Form()], password: Annotated[str, Form()],
          password2: Annotated[str, Form()], code: Annotated[str, Form()]) -> Response:
    _ip_ok(request, c)
    limit(request, c, "staff_enrol", 20, 900)
    with c.engine.begin() as conn:
        row = auth.invited(conn, t)
        error = "The two passwords don't match." if password != password2 else auth.accept_invite(
            conn, t, password, code)
    if row is None:
        return page(request, "message.html", 410, title="Link expired",
                    text="This link has expired or was already used. Ask the owner for a new one.")
    if error:
        return _enrol_page(request, row, t, error, 400)
    audit(c, request, row, "enrolled", row.email)
    return page(request, "message.html", title="You're set up",
                text="Sign in with your email, the password you chose and the code from your authenticator app.",
                link="/staff/login")


@router.post("/logout")
def logout(request: Request, c: C) -> Response:
    with c.engine.begin() as conn:
        auth.end_session(conn, request.cookies.get(auth.COOKIE["staff"]))
    resp = RedirectResponse("/staff/login", 303)
    resp.delete_cookie(auth.COOKIE["staff"], path="/")
    return resp


def _company_mrr(r) -> int:  # noqa: ANN001
    """Monthly ex-GST in paise (USD companies converted at FX); r has plan, seats, cycle, always_on, country, currency."""
    m = monthly_subtotal(PLANS[r.plan], r.seats, r.cycle, r.always_on, r.currency, r.band)
    return to_inr(m, r.currency)


def _mrr(conn) -> tuple[int, Counter]:  # noqa: ANN001
    total, by_plan = 0, Counter()
    for r in conn.execute(select(subscriptions, companies.c.band, companies.c.currency)
                          .join(companies, companies.c.id == subscriptions.c.company_id)
                          .where(subscriptions.c.stage.in_(("active", "grace", "read_only")))):
        m = _company_mrr(r)
        total += m
        by_plan[r.plan] += m
    return total, by_plan


@router.get("")
def dashboard(request: Request, c: C) -> Response:
    who = me(request, c)
    audit(c, request, who, "view", "dashboard")
    now = utcnow()
    with c.engine.connect() as conn:
        mrr, mrr_plan = _mrr(conn)
        stages = Counter(r.stage for r in conn.execute(select(subscriptions.c.stage)))
        plans = Counter(r.plan for r in conn.execute(select(subscriptions.c.plan).where(
            subscriptions.c.stage != "pending")))
        due = conn.execute(select(companies.c.id, companies.c.name, subscriptions.c.period_end, subscriptions.c.plan)
                           .join(subscriptions, subscriptions.c.company_id == companies.c.id)
                           .where(subscriptions.c.period_end.between(now, now + timedelta(days=30)),
                                  subscriptions.c.stage == "active")
                           .order_by(subscriptions.c.period_end)).all()
        overdue = conn.execute(select(companies.c.id, companies.c.name, subscriptions.c.stage,
                                      subscriptions.c.period_end)
                               .join(subscriptions, subscriptions.c.company_id == companies.c.id)
                               .where(subscriptions.c.stage.in_(("grace", "read_only", "stopped")))
                               .order_by(subscriptions.c.period_end)).all()
        fleet = Counter(r.state for r in conn.execute(select(servers.c.state)))
        month = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        revenue_month = sum(to_inr(o.subtotal, o.currency) for o in conn.execute(
            select(orders.c.subtotal, orders.c.currency).where(orders.c.status == "paid", orders.c.paid_at >= month)))
        credit_total = int(conn.execute(select(func.coalesce(func.sum(credit_ledger.c.delta), 0))).scalar_one())
        stuck = conn.execute(select(servers.c.company_id, servers.c.error, servers.c.attempts)
                             .where(servers.c.error != "")).all()
    return page(request, "staff_dashboard.html", who=who, mrr=mrr, mrr_plan=mrr_plan, stages=stages, plans=plans,
                due=due, overdue=overdue, fleet=fleet, revenue_month=revenue_month, credit_total=credit_total,
                stuck=stuck, csrf=_csrf(request, c))


@router.get("/customers")
def customers(request: Request, c: C, q: str = "") -> Response:
    who = me(request, c)
    audit(c, request, who, "view", "customers", q=q[:100])
    with c.engine.connect() as conn:
        stmt = (select(companies, subscriptions.c.plan, subscriptions.c.seats, subscriptions.c.stage,
                       subscriptions.c.period_end, servers.c.state.label("server_state"))
                .join(subscriptions, subscriptions.c.company_id == companies.c.id)
                .outerjoin(servers, servers.c.company_id == companies.c.id).order_by(companies.c.created_at.desc()))
        if q:
            like = f"%{q.strip().lower()}%"
            ids = select(contacts.c.company_id).where(func.lower(contacts.c.email).like(like))
            stmt = stmt.where(or_(func.lower(companies.c.name).like(like), companies.c.slug.like(like),
                                  companies.c.gstin.like(like.upper()), companies.c.id.in_(ids)))
        rows = conn.execute(stmt.limit(500)).all()
    return page(request, "staff_customers.html", who=who, rows=rows, q=q, csrf=_csrf(request, c))


@router.get("/leads")
def leads_page(request: Request, c: C, q: str = "") -> Response:
    """Website enquiries, each matched by email to a company that signed up: paid, not paid yet, or enquiry only."""
    who = me(request, c)
    audit(c, request, who, "view", "leads", q=q[:100])
    with c.engine.connect() as conn:
        stmt = select(leads).order_by(leads.c.ts.desc())
        if q:
            like = f"%{q.strip().lower()}%"
            stmt = stmt.where(or_(func.lower(leads.c.company).like(like), leads.c.email.like(like)))
        rows = conn.execute(stmt.limit(500)).all()
        emails = {r.email for r in rows}
        matches = {}
        if emails:
            for m in conn.execute(select(func.lower(contacts.c.email).label("email"), companies.c.id, companies.c.name,
                                         subscriptions.c.stage)
                                  .join(companies, companies.c.id == contacts.c.company_id)
                                  .join(subscriptions, subscriptions.c.company_id == companies.c.id)
                                  .where(func.lower(contacts.c.email).in_(emails))):
                best = matches.get(m.email)
                if best is None or (best.stage == "pending" and m.stage != "pending"):
                    matches[m.email] = m
    return page(request, "staff_leads.html", who=who, rows=rows, matches=matches, q=q, csrf=_csrf(request, c))


@router.get("/customers/{cid}")
def customer(request: Request, c: C, cid: str) -> Response:
    who = me(request, c)
    audit(c, request, who, "view", f"company:{cid}")
    with c.engine.connect() as conn:
        comp = company(conn, cid)
        if comp is None:
            raise HTTPException(404)
        data = dict(
            comp=comp, sub=subscription(conn, cid),
            srv=conn.execute(select(servers).where(servers.c.company_id == cid)).first(),
            backup=backups.last_done(conn, cid),
            people=conn.execute(select(contacts).where(contacts.c.company_id == cid).order_by(contacts.c.kind)).all(),
            orders=conn.execute(select(orders).where(orders.c.company_id == cid).order_by(orders.c.created_at.desc())
                                .limit(50)).all(),
            invoices=conn.execute(select(invoices).where(invoices.c.company_id == cid)
                                  .order_by(invoices.c.id.desc())).all(),
            ledger=conn.execute(select(credit_ledger).where(credit_ledger.c.company_id == cid)
                                .order_by(credit_ledger.c.id.desc()).limit(50)).all(),
            sessions=conn.execute(select(server_sessions).where(server_sessions.c.company_id == cid)
                                  .order_by(server_sessions.c.id.desc()).limit(30)).all(),
            events=conn.execute(select(lifecycle_events).where(lifecycle_events.c.company_id == cid)
                                .order_by(lifecycle_events.c.id.desc()).limit(100)).all(),
            mails=conn.execute(select(notifications).where(notifications.c.company_id == cid)
                               .order_by(notifications.c.id.desc()).limit(50)).all(),
            balance=credits.balance(conn, cid), hours_text=hours.describe(comp.office_hours),
        )
    return page(request, "staff_customer.html", who=who, csrf=_csrf(request, c), **data)


@router.post("/customers/{cid}/hold")
def hold(request: Request, c: C, cid: str, action: Annotated[str, Form()], reason: Annotated[str, Form()] = "",
         csrf: Annotated[str, Form()] = "") -> Response:
    who = me(request, c, "support")
    require_csrf(request, c, "staff", csrf)
    on = action == "on"
    if on and len(reason.strip()) < 5:
        raise HTTPException(400, "Give a reason for the hold")
    with c.engine.begin() as conn:
        conn.execute(companies.update().where(companies.c.id == cid).values(hold=on, hold_reason=reason[:500]))
        log_event(conn, cid, "hold_on" if on else "hold_off", by=who.email, reason=reason[:200])
    audit(c, request, who, "hold_on" if on else "hold_off", f"company:{cid}", reason=reason[:200])
    return _to_customer(c, cid)


def _to_customer(c: Ctx, cid: str) -> Response:
    """Back to the customer page, built from the stored id (never from the request) so it can't redirect elsewhere."""
    with c.engine.connect() as conn:
        real = conn.execute(select(companies.c.id).where(companies.c.id == cid)).scalar()
    if real is None:
        raise HTTPException(404)
    return RedirectResponse(f"/staff/customers/{real}", 303)


@router.post("/customers/{cid}/credits")
def adjust_credits(request: Request, c: C, cid: str, rupees_delta: Annotated[int, Form()],
                   note: Annotated[str, Form()], csrf: Annotated[str, Form()] = "") -> Response:
    who = me(request, c, "finance")
    require_csrf(request, c, "staff", csrf)
    if not rupees_delta or abs(rupees_delta) > 100_000 or len(note.strip()) < 5:
        raise HTTPException(400, "Amount (non-zero, up to Rs 1,00,000) and a note are required")
    with c.engine.begin() as conn:
        credits.grant(conn, cid, rupees_delta * 100, ref=f"staff:{who.id}", note=note[:300], reason="adjust",
                      valid_days=None if rupees_delta < 0 else 365)
    audit(c, request, who, "credits_adjust", f"company:{cid}", rupees=rupees_delta, note=note[:300])
    return _to_customer(c, cid)


@router.post("/customers/{cid}/extend")
def extend(request: Request, c: C, cid: str, days: Annotated[int, Form()], note: Annotated[str, Form()],
           csrf: Annotated[str, Form()] = "") -> Response:
    """Goodwill extension of the paid period (owner only), e.g. after an outage."""
    who = me(request, c, "owner")
    require_csrf(request, c, "staff", csrf)
    if not 1 <= days <= 90 or len(note.strip()) < 5:
        raise HTTPException(400, "1 to 90 days and a note")
    with c.engine.begin() as conn:
        sub = subscription(conn, cid)
        if sub.period_end is None or sub.stage == "deleted":
            raise HTTPException(400, "Nothing to extend")
        end = aware(sub.period_end) + timedelta(days=days)
        stage = "active" if end > utcnow() else sub.stage
        conn.execute(subscriptions.update().where(subscriptions.c.company_id == cid).values(
            period_end=end, stage=stage, updated_at=utcnow()))
        log_event(conn, cid, "extended", by=who.email, days=days, note=note[:200])
    audit(c, request, who, "extend", f"company:{cid}", days=days, note=note[:200])
    return _to_customer(c, cid)


@router.get("/revenue")
def revenue(request: Request, c: C) -> Response:
    who = me(request, c, "finance")
    audit(c, request, who, "view", "revenue")
    with c.engine.connect() as conn:
        paid = conn.execute(select(orders, companies.c.name).join(companies, companies.c.id == orders.c.company_id)
                            .where(orders.c.status == "paid").order_by(orders.c.paid_at.desc()).limit(500)).all()
        mrr, mrr_plan = _mrr(conn)
    by_month: dict[str, list[int]] = {}
    for o in paid:
        k = aware(o.paid_at).strftime("%Y-%m")
        m = by_month.setdefault(k, [0, 0, 0])
        m[0] += to_inr(o.subtotal, o.currency)
        m[1] += to_inr(o.cgst + o.sgst + o.igst, o.currency)
        m[2] += 1
    return page(request, "staff_revenue.html", who=who, paid=paid, by_month=sorted(by_month.items(), reverse=True),
                mrr=mrr, mrr_plan=mrr_plan, csrf=_csrf(request, c))


@router.get("/servers")
def fleet(request: Request, c: C) -> Response:
    who = me(request, c)
    audit(c, request, who, "view", "servers")
    with c.engine.connect() as conn:
        rows = conn.execute(select(servers, companies.c.name, companies.c.slug)
                            .join(companies, companies.c.id == servers.c.company_id)
                            .order_by(servers.c.state, companies.c.name)).all()
    return page(request, "staff_servers.html", who=who, rows=rows, csrf=_csrf(request, c))


@router.get("/audit")
def audit_log(request: Request, c: C) -> Response:
    who = me(request, c, "owner")
    audit(c, request, who, "view", "staff_audit")
    with c.engine.connect() as conn:
        rows = conn.execute(select(staff_audit).order_by(staff_audit.c.id.desc()).limit(500)).all()
    return page(request, "staff_audit.html", who=who, rows=rows, csrf=_csrf(request, c))


def _cell(v) -> object:  # noqa: ANN001
    """Text that could be read as a spreadsheet formula is written as plain text."""
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + v
    return v


@router.get("/export.xlsx")
def export(request: Request, c: C) -> Response:
    who = me(request, c, "finance")
    audit(c, request, who, "export", "excel")
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "Customers"
    ws.append(["Company", "Workspace", "GSTIN", "State", "Plan", "Seats", "Cycle", "Always on", "Stage",
               "Period end", "MRR (Rs, USD at FX)", "Server", "Created"])
    with c.engine.connect() as conn:
        for r in conn.execute(select(companies, subscriptions.c.plan, subscriptions.c.seats, subscriptions.c.cycle,
                                     subscriptions.c.always_on, subscriptions.c.stage, subscriptions.c.period_end,
                                     servers.c.state.label("srv"))
                              .join(subscriptions, subscriptions.c.company_id == companies.c.id)
                              .outerjoin(servers, servers.c.company_id == companies.c.id)):
            mrr = _company_mrr(r) / 100
            ws.append([_cell(x) for x in (r.name, r.slug, r.gstin, r.state, r.plan, r.seats, r.cycle, r.always_on,
                                          r.stage, aware(r.period_end).date().isoformat() if r.period_end else "",
                                          mrr if r.stage in ("active", "grace", "read_only") else 0, r.srv or "",
                                          aware(r.created_at).date().isoformat())])
        ws2 = wb.create_sheet("Payments")
        ws2.append(["Paid at", "Company", "Kind", "Currency", "Subtotal", "CGST", "SGST", "IGST", "Total",
                    "Gateway payment"])
        for o in conn.execute(select(orders, companies.c.name).join(companies, companies.c.id == orders.c.company_id)
                              .where(orders.c.status == "paid").order_by(orders.c.paid_at)):
            ws2.append([_cell(x) for x in (aware(o.paid_at).isoformat(), o.name, o.kind, o.currency, o.subtotal / 100,
                                           o.cgst / 100, o.sgst / 100, o.igst / 100, o.total / 100,
                                           o.gateway_payment_id or "")])
        ws3 = wb.create_sheet("Invoices")
        ws3.append(["Number", "Issued", "Buyer", "Buyer GSTIN", "Currency", "Subtotal", "CGST", "SGST", "IGST", "Total"])
        for i in conn.execute(select(invoices).order_by(invoices.c.id)):
            ws3.append([_cell(x) for x in (i.number, aware(i.issued_at).date().isoformat(), i.buyer.get("name", ""),
                                           i.buyer.get("gstin", ""), i.currency, i.subtotal / 100, i.cgst / 100, i.sgst / 100,
                                           i.igst / 100, i.total / 100)])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    name = f"harkeswanen-records-{utcnow().date().isoformat()}.xlsx"
    return StreamingResponse(buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                             headers={"Content-Disposition": f'attachment; filename="{name}"'})

