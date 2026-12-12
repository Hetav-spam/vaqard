"""Harkeswanen records database (PostgreSQL in production; SQLite only in tests).

Business records only: never documents, OCR text, employee files or keys (production plan §4c). Money is in paise.
The credit ledger, lifecycle events and the staff audit log are append-only: database triggers refuse UPDATE and
DELETE on them, so a bug or a hurried support fix can't rewrite history.
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (JSON, inspect, BigInteger, Boolean, Column, DateTime, ForeignKey, Integer, MetaData, String, Table,
                        Text, UniqueConstraint, create_engine, event, text)
from sqlalchemy.engine import Engine

md = MetaData()
TS = DateTime(timezone=True)
ID = BigInteger().with_variant(Integer, "sqlite")  # SQLite autoincrement needs INTEGER PRIMARY KEY


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def aware(dt: datetime | None) -> datetime | None:
    """SQLite hands back naive datetimes; everything here is UTC."""
    if dt is None:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


companies = Table(
    "companies", md,
    Column("id", String(36), primary_key=True),
    Column("slug", String(40), nullable=False, unique=True),
    Column("name", String(200), nullable=False),
    Column("gstin", String(15), nullable=False, default=""),
    Column("state", String(2), nullable=False),            # GST place of supply
    Column("country", String(2), nullable=False, default="IN", server_default="IN"),  # ISO code: tax, invoices
    # Price band fixed at sign-up: the pricier of the country's band and the buyer's connection country (Invaq rule)
    Column("band", String(1), nullable=False, default="D", server_default="D"),
    Column("ip_country", String(2), nullable=False, default="", server_default=""),  # connection country at sign-up
    Column("currency", String(3), nullable=False, default="INR", server_default="INR"),  # INR in India, else USD
    Column("address", Text, nullable=False, default=""),
    Column("status", String(20), nullable=False),          # pending_payment | provisioning | live | deleted
    Column("office_hours", JSON, nullable=False),          # {days:[0..6], start:"09:00", end:"19:00", tz, holidays:[]}
    Column("office_hours_set_at", TS, nullable=False),
    Column("office_hours_changed_at", TS, nullable=True),  # last change after setup (30-day lock)
    Column("office_hours_corrected", Boolean, nullable=False, default=False),
    Column("cloud_ai", Boolean, nullable=False, default=False),
    Column("crash_reports", Boolean, nullable=False, default=True),
    Column("hold", Boolean, nullable=False, default=False),  # support hold: lifecycle steps paused (disputes)
    Column("hold_reason", Text, nullable=False, default=""),
    Column("export_until", TS, nullable=True),             # one-time 48 h export window while stopped
    Column("export_used", Boolean, nullable=False, default=False),
    Column("created_at", TS, nullable=False),
)

contacts = Table(
    "contacts", md,
    Column("id", ID, primary_key=True, autoincrement=True),
    Column("company_id", String(36), ForeignKey("companies.id"), nullable=False, index=True),
    Column("kind", String(20), nullable=False),            # owner | billing | technical | after_hours
    Column("name", String(200), nullable=False, default=""),
    Column("email", String(254), nullable=False),
    Column("phone", String(20), nullable=False, default=""),
    Column("created_at", TS, nullable=False),
    UniqueConstraint("company_id", "kind", "email"),
)

subscriptions = Table(
    "subscriptions", md,
    Column("company_id", String(36), ForeignKey("companies.id"), primary_key=True),
    Column("plan", String(20), nullable=False),
    Column("seats", Integer, nullable=False),
    Column("cycle", String(10), nullable=False),           # monthly | yearly
    Column("always_on", Boolean, nullable=False, default=False),
    Column("period_start", TS, nullable=True),
    Column("period_end", TS, nullable=True),
    Column("stage", String(20), nullable=False),           # pending | active | grace | read_only | stopped | deleted
    Column("cancel_at_period_end", Boolean, nullable=False, default=False),
    Column("pending_change", JSON, nullable=True),         # downgrade / Always-on off, applied at renewal
    Column("updated_at", TS, nullable=False),
)

orders = Table(
    "orders", md,
    Column("id", String(36), primary_key=True),
    Column("company_id", String(36), ForeignKey("companies.id"), nullable=False, index=True),
    Column("kind", String(20), nullable=False),            # signup | renewal | change | credits | always_on
    Column("payload", JSON, nullable=False),               # what to apply once paid
    Column("subtotal", BigInteger, nullable=False),
    Column("cgst", BigInteger, nullable=False),
    Column("sgst", BigInteger, nullable=False),
    Column("igst", BigInteger, nullable=False),
    Column("total", BigInteger, nullable=False),
    Column("currency", String(3), nullable=False, default="INR", server_default="INR"),
    Column("gateway", String(20), nullable=False),
    Column("gateway_order_id", String(64), nullable=True, unique=True),
    Column("gateway_payment_id", String(64), nullable=True, unique=True),
    Column("status", String(12), nullable=False),          # created | paid | failed
    Column("created_at", TS, nullable=False),
    Column("paid_at", TS, nullable=True),
)

invoices = Table(
    "invoices", md,
    Column("id", ID, primary_key=True, autoincrement=True),
    Column("number", String(40), nullable=False, unique=True),
    Column("company_id", String(36), ForeignKey("companies.id"), nullable=False, index=True),
    Column("order_id", String(36), ForeignKey("orders.id"), nullable=False, unique=True),
    Column("issued_at", TS, nullable=False),
    Column("lines", JSON, nullable=False),
    Column("seller", JSON, nullable=False),
    Column("buyer", JSON, nullable=False),
    Column("subtotal", BigInteger, nullable=False),
    Column("cgst", BigInteger, nullable=False),
    Column("sgst", BigInteger, nullable=False),
    Column("igst", BigInteger, nullable=False),
    Column("total", BigInteger, nullable=False),
    Column("currency", String(3), nullable=False, default="INR", server_default="INR"),
)

credit_ledger = Table(
    "credit_ledger", md,
    Column("id", ID, primary_key=True, autoincrement=True),
    Column("company_id", String(36), ForeignKey("companies.id"), nullable=False, index=True),
    Column("ts", TS, nullable=False),
    Column("delta", BigInteger, nullable=False),           # credit units (paise); + grant, - use
    Column("reason", String(20), nullable=False),          # pack | after_hours | expiry | adjust
    Column("ref", String(100), nullable=False, default=""),
    Column("expires_at", TS, nullable=True),               # packs: 12 months
    Column("note", Text, nullable=False, default=""),
)

servers = Table(
    "servers", md,
    Column("company_id", String(36), ForeignKey("companies.id"), primary_key=True),
    Column("provider", String(20), nullable=False),
    Column("hostname", String(255), nullable=False),
    Column("ocpus", Integer, nullable=False),
    Column("memory_gb", Integer, nullable=False),
    Column("disk_gb", Integer, nullable=False),
    Column("state", String(20), nullable=False),           # creating | starting | running | stopping | stopped | deleting | deleted | failed
    Column("refs", JSON, nullable=False),                  # provider ids: compartment, instance, public ip, dns
    Column("public_ip", String(45), nullable=False, default=""),
    Column("provision_token_hash", String(64), nullable=False, default=""),
    Column("agent_key", Text, nullable=False, default=""),  # cell agent's Ed25519 public key (PEM)
    Column("version", String(40), nullable=False, default=""),
    Column("last_heartbeat", TS, nullable=True),
    Column("last_activity", TS, nullable=True),
    Column("inflight_writes", Integer, nullable=False, default=0),
    Column("ready_notified", Boolean, nullable=False, default=False),
    Column("error", Text, nullable=False, default=""),
    Column("attempts", Integer, nullable=False, default=0),
    Column("created_at", TS, nullable=False),
    Column("updated_at", TS, nullable=False),
)

server_sessions = Table(
    "server_sessions", md,
    Column("id", ID, primary_key=True, autoincrement=True),
    Column("company_id", String(36), ForeignKey("companies.id"), nullable=False, index=True),
    Column("reason", String(20), nullable=False),          # office_hours | after_hours | always_on | export | system
    Column("started_by", String(254), nullable=False, default=""),
    Column("started_at", TS, nullable=False),
    Column("stopped_at", TS, nullable=True),
    Column("units", BigInteger, nullable=False, default=0),  # after-hours credit units charged
    Column("warned", Boolean, nullable=False, default=False),
)

lifecycle_events = Table(
    "lifecycle_events", md,
    Column("id", ID, primary_key=True, autoincrement=True),
    Column("company_id", String(36), nullable=False, index=True),
    Column("ts", TS, nullable=False),
    Column("event", String(40), nullable=False),
    Column("detail", JSON, nullable=False),
)

notifications = Table(
    "notifications", md,
    Column("id", ID, primary_key=True, autoincrement=True),
    Column("company_id", String(36), nullable=False, index=True),
    Column("key", String(120), nullable=False),            # e.g. renewal:-7:2027-01-06 (idempotency key)
    Column("to", Text, nullable=False),
    Column("subject", String(300), nullable=False),
    Column("status", String(10), nullable=False),          # sent | failed | skipped
    Column("ts", TS, nullable=False),
    UniqueConstraint("company_id", "key"),
)

staff = Table(
    "staff", md,
    Column("id", ID, primary_key=True, autoincrement=True),
    Column("email", String(254), nullable=False, unique=True),
    Column("name", String(200), nullable=False),
    Column("role", String(10), nullable=False),            # owner | support | finance
    Column("password_hash", Text, nullable=False, default=""),  # empty until the invitation is accepted
    Column("totp_secret", String(64), nullable=False, default=""),
    Column("invite_hash", String(64), nullable=False, default=""),  # one-time enrolment link (emailed), hashed
    Column("invite_expires", TS, nullable=True),
    Column("totp_last_step", BigInteger, nullable=False, default=0),  # no code reuse
    Column("active", Boolean, nullable=False, default=True),
    Column("failed", Integer, nullable=False, default=0),
    Column("locked_until", TS, nullable=True),
    Column("created_at", TS, nullable=False),
)

staff_audit = Table(
    "staff_audit", md,
    Column("id", ID, primary_key=True, autoincrement=True),
    Column("ts", TS, nullable=False),
    Column("staff_id", BigInteger, nullable=True),
    Column("email", String(254), nullable=False, default=""),
    Column("action", String(40), nullable=False),
    Column("target", String(100), nullable=False, default=""),
    Column("detail", JSON, nullable=False),
    Column("ip", String(45), nullable=False, default=""),
)

sessions = Table(
    "sessions", md,
    Column("id_hash", String(64), primary_key=True),       # SHA-256 of the cookie value
    Column("kind", String(10), nullable=False),            # staff | owner | gate
    Column("subject", String(254), nullable=False),        # staff id, or company_id + email
    Column("company_id", String(36), nullable=True),
    Column("created_at", TS, nullable=False),
    Column("expires_at", TS, nullable=False),
)

email_codes = Table(
    "email_codes", md,
    Column("id", ID, primary_key=True, autoincrement=True),
    Column("purpose", String(10), nullable=False),         # billing | gate
    Column("company_id", String(36), nullable=False),
    Column("email", String(254), nullable=False),
    Column("code_hash", String(64), nullable=False),
    Column("attempts", Integer, nullable=False, default=0),
    Column("used", Boolean, nullable=False, default=False),
    Column("created_at", TS, nullable=False),
    Column("expires_at", TS, nullable=False),
)

autopay = Table(
    "autopay", md,
    Column("company_id", String(36), ForeignKey("companies.id"), primary_key=True),
    Column("subscription_id", String(64), nullable=False, unique=True),  # gateway subscription (mandate)
    Column("plan_id", String(64), nullable=False),
    Column("amount", BigInteger, nullable=False),          # paise per charge incl. GST, as authorised
    Column("payload", JSON, nullable=False),               # plan, seats, cycle, always_on the charge renews
    Column("status", String(16), nullable=False),          # created | authenticated | active | pending | halted | cancelled
    Column("created_at", TS, nullable=False),
    Column("updated_at", TS, nullable=False),
)

backups = Table(
    "backups", md,
    Column("id", ID, primary_key=True, autoincrement=True),
    Column("company_id", String(36), ForeignKey("companies.id"), nullable=False, index=True),
    Column("object", String(200), nullable=False, unique=True),  # <company_id>/<UTC time>.vbk in the backup bucket
    Column("status", String(10), nullable=False),          # uploading | done | failed | deleted
    Column("par", String(200), nullable=False, default=""),  # id of the write-only upload link, removed when done
    Column("size", BigInteger, nullable=False, default=0),
    Column("sha256", String(64), nullable=False, default=""),
    Column("created_at", TS, nullable=False),
    Column("finished_at", TS, nullable=True),
)

leads = Table(
    "leads", md,                                           # website "Get started" enquiries, sent by the site
    Column("id", ID, primary_key=True, autoincrement=True),
    Column("source_id", String(80), nullable=False, unique=True),  # site + its lead number: a resend is ignored
    Column("ts", TS, nullable=False),
    Column("name", String(200), nullable=False),
    Column("email", String(254), nullable=False, index=True),
    Column("company", String(200), nullable=False),
    Column("employees", Integer, nullable=False),
    Column("phone", String(20), nullable=False, default=""),
    Column("plan", String(20), nullable=False),
    Column("message", Text, nullable=False, default=""),
)

webhook_events = Table(
    "webhook_events", md,
    Column("id", String(80), primary_key=True),            # gateway event id: replays are ignored
    Column("ts", TS, nullable=False),
    Column("event", String(60), nullable=False),
)

counters = Table(
    "counters", md,
    Column("name", String(40), primary_key=True),          # invoice:2026-27
    Column("value", BigInteger, nullable=False),
)

APPEND_ONLY = ("credit_ledger", "lifecycle_events", "staff_audit")


def _append_only_sql(dialect: str) -> list[str]:
    out = []
    if dialect == "postgresql":
        out.append("""
        CREATE OR REPLACE FUNCTION cp_append_only() RETURNS trigger AS $$
        BEGIN RAISE EXCEPTION '% is append-only', TG_TABLE_NAME; END; $$ LANGUAGE plpgsql""")
        for t in APPEND_ONLY:
            out.append(f"DROP TRIGGER IF EXISTS {t}_append_only ON {t}")
            out.append(f"CREATE TRIGGER {t}_append_only BEFORE UPDATE OR DELETE ON {t} "
                       f"FOR EACH ROW EXECUTE FUNCTION cp_append_only()")
    elif dialect == "sqlite":
        for t in APPEND_ONLY:
            for op in ("UPDATE", "DELETE"):
                out.append(f"CREATE TRIGGER IF NOT EXISTS {t}_no_{op.lower()} BEFORE {op} ON {t} "
                           f"BEGIN SELECT RAISE(ABORT, '{t} is append-only'); END")
    return out


def connect(url: str) -> Engine:
    engine = create_engine(url, pool_pre_ping=True, future=True)
    if engine.dialect.name == "sqlite":
        @event.listens_for(engine, "connect")
        def _fk(dbapi_conn, _rec):  # noqa: ANN001
            dbapi_conn.execute("PRAGMA foreign_keys=ON")
    return engine


# Columns added after a table first shipped: (table, column DDL). create_all only creates missing tables.
ADDED_COLUMNS = [
    ("companies", "country VARCHAR(2) NOT NULL DEFAULT 'IN'"),
    ("companies", "currency VARCHAR(3) NOT NULL DEFAULT 'INR'"),
    ("companies", "band VARCHAR(1) NOT NULL DEFAULT 'D'"),
    ("companies", "ip_country VARCHAR(2) NOT NULL DEFAULT ''"),
    ("orders", "currency VARCHAR(3) NOT NULL DEFAULT 'INR'"),
    ("invoices", "currency VARCHAR(3) NOT NULL DEFAULT 'INR'"),
]


def migrate(engine: Engine) -> None:
    """Create missing tables and columns and the append-only triggers. Idempotent; run at every start."""
    md.create_all(engine)
    with engine.begin() as c:
        for table, ddl in ADDED_COLUMNS:
            have = {col["name"] for col in inspect(c).get_columns(table)}
            if ddl.split()[0] not in have:
                c.execute(text(f"ALTER TABLE {table} ADD COLUMN {ddl}"))
        for stmt in _append_only_sql(engine.dialect.name):
            c.execute(text(stmt))


def next_counter(conn, name: str) -> int:  # noqa: ANN001
    """Gap-free sequence for invoice numbers (row lock on PostgreSQL)."""
    row = conn.execute(text("SELECT value FROM counters WHERE name = :n" +
                            (" FOR UPDATE" if conn.dialect.name == "postgresql" else "")), {"n": name}).first()
    if row is None:
        conn.execute(counters.insert().values(name=name, value=1))
        return 1
    conn.execute(counters.update().where(counters.c.name == name).values(value=row[0] + 1))
    return row[0] + 1
