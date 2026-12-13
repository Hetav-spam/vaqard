"""Kavach API. Every route goes through `current_user` + `require(...)`: one gate, no exceptions."""

import asyncio
import contextlib
import hashlib
import hmac
import io
import json
import logging
import re
import sqlite3
import threading
import zipfile
from datetime import date, datetime, timedelta, timezone
from typing import Annotated, Callable
from urllib.parse import quote

from cryptography.exceptions import InvalidTag
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Query, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import mailer, ops
from . import alerts as alerts_mod
from . import breach as breach_mod
from . import kit as kit_mod
from . import leaktrace, malware
from . import access, capture, org
from . import otp as otp_mod
from . import progress as progress_mod
from . import proofs as proofs_mod
from . import search as search_mod
from . import shamir
from . import totp as totp_mod
from . import watermark
from .audit import AuditLog, now_iso
from .auth import (LOCKOUT_MINUTES, LoginRefused, User, authenticate, can_open, hash_password, issue_token,
                   password_problem, user_from_token, visible_clause)
from .config import ALL_FEATURES, ALWAYS_ON, MIN_SETUP_CODE, VERSION, Settings, load_settings
from .crypto import FILE_CIPHER_NAME, KEY_WRAP_NAME, KeyRing, read_master_secret, shannon_entropy
from .db import Database
from .masking import mask_ids
from .ocr import tesseract_available
from .quota import Quota
from .ratelimit import RateLimiter
from .seed import DEMO_LOGINS, DEMO_PASSWORD, seed_config, seed_people
from .vault import VaultError, crypto_shred, doc_types, open_plaintext, store

# App and website pages: scripts only from this server (no inline script, no eval), no plug-ins, no framing by other
# sites, and requests only back to this server. Inline style attributes stay allowed for React's style props;
# blob: is for documents opened in the viewer (decrypted in memory, never on disk).
PAGE_CSP = ("default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:;"
            " font-src 'self'; connect-src 'self'; frame-src 'self' blob:; worker-src 'self'; manifest-src 'self';"
            " object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'self'")

AUDIT_CHAIN_NAME = "SHA3-256 hash chain, ML-DSA-65 signed checkpoints"

log = logging.getLogger("vaqard")

DOC_COLUMNS = ("SELECT d.id, d.filename, d.mime, d.size, d.doc_type, d.type_source, d.type_confidence, d.department,"
               " d.owner_employee_id, e.name AS owner_name, d.is_scan, d.ocr_chars, d.uploaded_by, d.created_at,"
               " d.expires_at, EXISTS(SELECT 1 FROM delete_requests r WHERE r.doc_id = d.id AND r.status='pending')"
               " AS delete_pending,"
               " EXISTS(SELECT 1 FROM users u WHERE u.username = d.uploaded_by AND u.employee_id = d.owner_employee_id)"
               " AS self_submitted FROM documents d JOIN employees e ON e.employee_id = d.owner_employee_id")


def _doc_json(row) -> dict:
    d = dict(row)
    d["is_scan"] = bool(d["is_scan"])
    d["delete_pending"] = bool(d["delete_pending"])
    d["self_submitted"] = bool(d["self_submitted"])  # uploaded by the document's owner, not issued by HR
    return d


_EMAIL = r"^[^@\s]{1,64}@[^@\s]{1,190}\.[^@\s]{2,}$"
_DEVICE = Field(default="", max_length=128)


def masked_name(text: str) -> str:
    """'r•••• (9 chars)': enough to spot repeated guesses, too little to rebuild a password typed in the wrong box."""
    text = text.strip()
    return f"{text[:1]}•••• ({len(text)} chars)" if text else "?"


class DemoLoginBody(BaseModel):
    username: str = Field(max_length=64)
    device_id: str = _DEVICE


class LoginBody(BaseModel):
    username: str = Field(max_length=64)
    password: str = Field(max_length=256)
    device_id: str = _DEVICE  # random id the browser keeps; used only by VAQARD_FEATURES=email_otp


class OtpBody(BaseModel):
    challenge: str = Field(max_length=64)
    code: str = Field(pattern=r"^\s*\d{6}\s*$")
    device_id: str = _DEVICE


class OtpResendBody(BaseModel):
    challenge: str = Field(max_length=64)


class RetypeBody(BaseModel):
    doc_type: str = Field(max_length=64)


class DeleteRequestBody(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class ProtectedViewingBody(BaseModel):
    mode: str = Field(max_length=16)


class CaptureEventBody(BaseModel):
    kind: str = Field(max_length=16)
    doc_id: str | None = Field(default=None, max_length=64)
    detail: str = Field(default="", max_length=80, pattern=r"^[\w .,:+-]*$")


class SearchModeBody(BaseModel):
    mode: str = Field(pattern=r"^(auto|always|off)$")


class TypeBody(BaseModel):
    name: str = Field(min_length=2, max_length=64)
    keywords: list[str] = Field(default_factory=list, max_length=50)


_USERNAME = r"^[a-z0-9][a-z0-9._-]{1,63}$"
_EMP_ID = r"^[A-Za-z0-9][A-Za-z0-9_-]{0,31}$"


class SetupBody(BaseModel):
    company: str = Field(min_length=2, max_length=120)
    name: str = Field(min_length=2, max_length=80)
    username: str = Field(pattern=_USERNAME)
    password: str = Field(max_length=256)
    employee_id: str = Field(pattern=_EMP_ID)
    department: str = Field(min_length=2, max_length=60)
    setup_code: str = Field(default="", max_length=256)
    # Title of the first account's role, created at the top of the ladder with every permission. The company names
    # it (Director, Owner, HR Head, ...); there is no built-in administrator role.
    role_label: str = Field(default="Administrator", min_length=2, max_length=60)
    email: str | None = Field(None, pattern=_EMAIL, max_length=254)
    device_id: str = _DEVICE


class TotpCodeBody(BaseModel):
    code: str = Field(min_length=6, max_length=12)  # 6 digits from the app, or a backup code like "k7f3-9q2m"


class TotpLoginBody(TotpCodeBody):
    challenge: str = Field(max_length=1024)


class TotpDisableBody(TotpCodeBody):
    password: str = Field(max_length=256)


class PasswordBody(BaseModel):
    current_password: str = Field(max_length=256)
    new_password: str = Field(max_length=256)


class EmployeeBody(BaseModel):
    employee_id: str = Field(pattern=_EMP_ID)
    name: str = Field(min_length=2, max_length=80)
    department: str = Field(min_length=2, max_length=60)


class EmployeePatch(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=80)
    department: str | None = Field(None, min_length=2, max_length=60)


class NewUserBody(BaseModel):
    username: str = Field(pattern=_USERNAME)
    name: str = Field(min_length=2, max_length=80)
    role: str = Field(max_length=32)
    department: str = Field(min_length=2, max_length=60)
    employee_id: str | None = Field(None, pattern=_EMP_ID)
    temporary_password: str = Field(max_length=256)
    email: str | None = Field(None, pattern=_EMAIL, max_length=254)
    approvals: list[str] | None = Field(None, max_length=8)  # this person's own approval rules; None = the role's


class UserPatch(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=80)
    role: str | None = Field(None, max_length=32)
    department: str | None = Field(None, min_length=2, max_length=60)
    employee_id: str | None = Field(None, pattern=_EMP_ID)
    active: bool | None = None
    email: str | None = Field(None, pattern=_EMAIL, max_length=254)
    approvals: list[str] | None = Field(None, max_length=8)  # explicit null = back to the role's rules


class RecoveryKitBody(BaseModel):
    passphrase: str = Field(min_length=kit_mod.MIN_PASSPHRASE, max_length=256)


class RecoveryConfirmBody(BaseModel):
    last_chars: str = Field(pattern=r"^\s*[0-9a-fA-F]{8}\s*$")  # last 8 characters of the recovery key, typed back


class ResetBody(BaseModel):
    temporary_password: str = Field(max_length=256)


def master_key_id(jwt_secret: bytes) -> str:
    """Public fingerprint of the install's master key (derived, one-way): identifies the key, reveals nothing."""
    return hmac.new(jwt_secret, b"kavach-master-key-id", hashlib.sha3_256).hexdigest()[:24]


def _bind_master_key(db: Database, jwt_secret: bytes) -> None:
    """One install, one company, one master key. The first start records the key's fingerprint; a later start with
    any other key is refused, so a swapped or second key can never write a vault the real key cannot open."""
    key_id = master_key_id(jwt_secret)
    row = db.one("SELECT value FROM app_settings WHERE key = 'master_key_id'")
    if row is None:
        with db.tx() as c:
            c.execute("INSERT INTO app_settings VALUES ('master_key_id', ?)", (key_id,))
    elif not hmac.compare_digest(row["value"], key_id):
        raise RuntimeError("This vault was created with a different master key. Start Vaqard with the original "
                           "secrets/master_key (restore it from the offline backup); a new key cannot open this data.")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or load_settings()
    if settings.on("email_otp") and not (settings.smtp_host and settings.smtp_from):
        raise RuntimeError("VAQARD_FEATURES=email_otp needs VAQARD_SMTP_HOST and VAQARD_SMTP_FROM")
    ops.check_setup(settings)
    keys = KeyRing(read_master_secret(settings.master_key_file))
    db = Database(settings.db_path)
    audit = (alerts_mod.WatchedAuditLog if settings.on("insider_alerts") else AuditLog)(db, keys)
    _bind_master_key(db, keys.jwt_secret)
    seed_config(db)
    if settings.seed_demo and seed_people(db):
        from .samples_loader import load_samples

        load_samples(db, keys, settings)
    rag = None
    if settings.on("rag_search"):  # imported only when on: Haystack is not loaded otherwise
        from .rag import RagSearch

        rag = RagSearch(db, record=lambda actor, role, detail: audit.record(actor, role, "llm_call", detail=detail),
                        cache_key=hmac.new(keys.jwt_secret, b"kavach-rag-cache", hashlib.sha256).digest())

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI):
        task = asyncio.create_task(_retention_loop()) if settings.on("retention") else None
        if rag and rag.ready:
            asyncio.create_task(asyncio.to_thread(rag.backfill))  # embed documents that have no vectors yet
        yield
        if task:
            task.cancel()

    app = FastAPI(title="Vaqard", version=VERSION, lifespan=lifespan, docs_url="/api/docs", openapi_url="/api/openapi.json")
    app.state.settings, app.state.db, app.state.keys, app.state.audit, app.state.rag = settings, db, keys, audit, rag
    limiter = app.state.limiter = RateLimiter()

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        """422 without echoing what was sent: a too-long password or code must not come back in the response."""
        return JSONResponse({"detail": [{"loc": e.get("loc"), "msg": e.get("msg"), "type": e.get("type")}
                                        for e in exc.errors()]}, status_code=422)
    body_cap = (settings.max_upload_mb + 1) * 1024 * 1024  # largest upload plus form overhead

    def client_ip(request: Request) -> str:
        if settings.trust_proxy:  # Caddy writes the real client address as the last X-Forwarded-For entry
            fwd = request.headers.get("x-forwarded-for", "").split(",")[-1].strip()
            if fwd:
                return fwd[:64]
        return request.client.host if request.client else "?"

    def throttle(bucket: str, who: str, user: "User | None" = None) -> None:
        if not settings.rate_limits:
            return
        wait = limiter.hit(bucket, who)
        if wait:
            if user is not None:
                audit.record(user.username, user.role, "rate_limited", detail=f"{bucket}: retry in {wait}s")
            raise HTTPException(429, f"Too many requests. Try again in {wait} seconds.",
                                headers={"Retry-After": str(wait)})

    def ip_limit(bucket: str) -> Callable[[Request], None]:
        def dep(request: Request) -> None:
            throttle(bucket, client_ip(request))
        return dep

    @app.middleware("http")
    async def guardrails(request, call_next):
        if request.url.path.startswith("/api/"):
            size = request.headers.get("content-length")
            if size and (not size.isdigit() or int(size) > body_cap):
                return JSONResponse({"detail": f"Request too large (limit {settings.max_upload_mb} MB)"}, 413)
            if settings.rate_limits:
                wait = limiter.hit("api", client_ip(request))
                if wait:
                    return JSONResponse({"detail": f"Too many requests. Try again in {wait} seconds."}, 429,
                                        headers={"Retry-After": str(wait)})
        return await call_next(request)
    # The native apps (apps/mobile, apps/desktop) call the API from their own origins; auth is a bearer token, no cookies.
    app.add_middleware(CORSMiddleware, allow_origins=[*settings.cors_origins, *capture.APP_ORIGINS],
                       allow_headers=["*"], allow_methods=["*"])

    @app.middleware("http")
    async def security_headers(request, call_next):
        resp = await call_next(request)
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "no-referrer")
        resp.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        resp.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()")
        resp.headers.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        # No other site may embed our files or API answers as no-cors loads; the native apps call the API with CORS.
        resp.headers.setdefault("Cross-Origin-Resource-Policy", "same-origin")
        if request.url.path.startswith("/api/"):
            resp.headers.setdefault("Cache-Control", "no-store")
        if resp.headers.get("content-type", "").startswith("text/html"):  # files served from the vault set their own
            resp.headers.setdefault("Content-Security-Policy", PAGE_CSP)
        return resp

    # ---- the gate ------------------------------------------------------------------------------------------------
    def current_user(authorization: Annotated[str | None, Header()] = None) -> User:
        if not authorization or not authorization.lower().startswith("bearer "):
            raise HTTPException(401, "Sign in required")
        return user_from_token(db, authorization[7:].strip(), keys.jwt_secret)

    def totp_required(user: User) -> bool:
        """Company settings or the role ladder (which can grant anything) need an authenticator app."""
        return settings.admin_2fa and (user.can("admin.manage") or user.can("roles.manage"))

    def needs_2fa_setup(user: User) -> bool:
        return totp_required(user) and not user.totp_enabled

    def require(permission: str) -> Callable[[User], User]:
        def dep(user: Annotated[User, Depends(current_user)]) -> User:
            if user.must_change_password:
                raise HTTPException(403, "Change your temporary password first")
            if needs_2fa_setup(user):
                raise HTTPException(403, "Set up two-factor sign-in first")
            if not user.can(permission):
                audit.record(user.username, user.role, "denied", detail=f"missing permission {permission}")
                raise HTTPException(403, "Not allowed for your role")
            return user
        return dep

    def recovery_key_state() -> str:
        row = db.one("SELECT value FROM app_settings WHERE key = 'recovery_key'")
        return row["value"] if row else "pending"

    def recovery_key_pending() -> bool:
        """After setup, the first admin must download the recovery key and confirm it is stored safely."""
        if settings.seed_demo or db.one("SELECT 1 FROM users LIMIT 1") is None:
            return False
        return recovery_key_state() != "confirmed"

    def can_upload(user: Annotated[User, Depends(current_user)]) -> User:
        """doc.upload for the role's scope, or an employee answering an open upload request for their own record."""
        if user.must_change_password:
            raise HTTPException(403, "Change your temporary password first")
        if needs_2fa_setup(user):
            raise HTTPException(403, "Set up two-factor sign-in first")
        if user.can("doc.upload") or org.open_request_count(db, user.employee_id):
            return user
        reason = "no open upload request" if user.employee_id else "missing permission doc.upload"
        audit.record(user.username, user.role, "denied", detail=f"upload: {reason}")
        raise HTTPException(403, "You can upload only when HR has asked you for a document"
                                 if user.employee_id else "Not allowed for your role")

    def feature(name: str) -> Callable[[], None]:
        def dep() -> None:
            if not settings.on(name):
                raise HTTPException(404, "Not found")
        return dep

    def email_upload_request(req: dict) -> None:
        """email_invites: tell the employee by email (in the background, so a slow SMTP server never blocks HR)."""
        if not settings.on("email_invites"):
            return
        emails = [r["email"] for r in db.all("SELECT email FROM users WHERE employee_id = ? AND active = 1"
                                             " AND email IS NOT NULL", (req["employee_id"],))]
        what = req["doc_type"] or "the documents HR needs"
        if req["note"]:
            what += f" ({req['note']})"

        def run() -> None:
            for to in emails:
                try:
                    mailer.upload_request(settings, to, _company(), req["requested_by"], what, req["expires_at"][:10])
                except Exception:  # noqa: BLE001 - the request stands; the employee still sees it in the app
                    log.warning("upload request email to an employee failed")
        threading.Thread(target=run, daemon=True).start()

    org.mount(app, db, audit, require, current_user, lambda: doc_types(db), email_upload_request)
    require_any = app.state.require_any

    def visible_doc(user: User, doc_id: str, access: str | None = None) -> dict:
        """Return the document if the user's role scope covers it. `access` ("view"/"download") marks a file
        access: refusals are then audited as "<access>_denied", including links to ids that don't exist."""
        row = db.one(f"{DOC_COLUMNS} WHERE d.id = ?", (doc_id,)) if can_open(db, user, doc_id) else None
        if row is None:
            exists = db.one("SELECT filename FROM documents WHERE id = ?", (doc_id,))
            if exists is None:
                if access:
                    audit.record(user.username, user.role, f"{access}_denied", doc_id[:64], None,
                                 "denied: no such document")
                raise HTTPException(404, "Document not found")
            if access:
                audit.record(user.username, user.role, f"{access}_denied", doc_id, exists["filename"],
                             "denied: outside role scope")
            else:
                audit.record(user.username, user.role, "denied", doc_id, exists["filename"], "outside role scope")
            raise HTTPException(403, "Not allowed for your role")
        return _doc_json(row)

    # ---- public ------------------------------------------------------------------------------------------------
    @app.get("/api/health")
    def health():
        return {"ok": True, "version": VERSION, "ocr": tesseract_available()}

    @app.get("/api/config")
    def config():
        return {
            "features": {f: settings.on(f) for f in (*ALL_FEATURES, *ALWAYS_ON)},
            "doc_types": list(doc_types(db)),
            "departments": [r["department"] for r in db.all("SELECT DISTINCT department FROM employees ORDER BY 1")],
            "company": _company(),
            "setup_needed": db.one("SELECT 1 FROM users LIMIT 1") is None,
            "protected_viewing": capture.get_mode(db) if settings.on("screen_protect") else None,
            "recovery_key_pending": recovery_key_pending(),
            "setup_code_required": True,  # no public sign-up: a fresh install opens only with the server's code
            "setup_locked": len(settings.setup_code) < MIN_SETUP_CODE,
            "demo": {"logins": DEMO_LOGINS} if settings.seed_demo else None,  # the password never leaves the server
            "key_wrap": KEY_WRAP_NAME,
            "file_cipher": FILE_CIPHER_NAME,
            "audit_chain": AUDIT_CHAIN_NAME,
            "version": VERSION,
        }

    @app.post("/api/auth/login", dependencies=[Depends(ip_limit("login"))])
    def login(body: LoginBody):
        username = body.username.strip().lower()
        try:
            user = authenticate(db, username, body.password)
        except LoginRefused as exc:
            # An unknown name may be a password typed in the wrong box: keep only a hint of it in the audit log.
            who = username[:64] if exc.reason != "unknown user" else masked_name(username)
            audit.record(who, "-", "login_failed", detail=exc.reason)
            if exc.locked:
                raise HTTPException(429, f"Too many failed attempts. Try again in {LOCKOUT_MINUTES} minutes "
                                         "or ask an admin to reset your password.")
            raise HTTPException(401, "Wrong username or password")
        return session_or_code(user, body.device_id)

    @app.post("/api/auth/demo", dependencies=[Depends(ip_limit("login"))])
    def demo_login(body: DemoLoginBody):
        """Demo mode only: one-click sign-in for the fictional demo accounts, so the shared password is never shown."""
        username = body.username.strip().lower()
        if not settings.seed_demo or username not in {d["username"] for d in DEMO_LOGINS}:
            raise HTTPException(404, "Not found")
        try:
            user = authenticate(db, username, DEMO_PASSWORD)
        except LoginRefused as exc:
            audit.record(username, "-", "login_failed", detail=f"demo: {exc.reason}")
            raise HTTPException(401, "This demo account is not available")
        return session_or_code(user, body.device_id)

    def session_or_code(user: User, device_id: str) -> dict:
        """Issue the session, or (email_otp, browser not yet trusted) email a code and return a challenge."""
        if not settings.on("email_otp") or otp_mod.device_trusted(db, keys.jwt_secret, user, device_id):
            return finish_sign_in(user, "password")
        row = db.one("SELECT email FROM users WHERE username = ?", (user.username,))
        if not row or not row["email"]:
            audit.record(user.username, user.role, "login_failed", detail="no email on file for the sign-in code")
            raise HTTPException(403, "Your account has no email for sign-in codes. Ask an admin to add it.")
        hour_ago = datetime.now(timezone.utc) - timedelta(hours=1)
        sent = db.one("SELECT COUNT(*) FROM audit_log WHERE username = ? AND action = 'otp_sent' AND ts > ?",
                      (user.username, hour_ago.isoformat(timespec="seconds")))[0]
        if sent >= 10:
            raise HTTPException(429, "Too many sign-in codes this hour. Try again later.")
        try:
            challenge = otp_mod.start(db, settings, keys.jwt_secret, user, row["email"], device_id, _company())
        except otp_mod.OtpError as exc:
            audit.record(user.username, user.role, "login_failed", detail="sign-in code email failed")
            raise HTTPException(exc.status, exc.message)
        audit.record(user.username, user.role, "otp_sent", detail="new browser: code emailed")
        return {"otp_required": True, "challenge": challenge, "email": otp_mod.mask_email(row["email"])}

    @app.post("/api/auth/otp", dependencies=[Depends(feature("email_otp")), Depends(ip_limit("otp"))])
    def otp_verify(body: OtpBody):
        pending = db.one("SELECT username FROM login_challenges WHERE id = ?", (body.challenge,))
        try:
            username = otp_mod.verify(db, keys.jwt_secret, body.challenge, body.code, body.device_id)
        except otp_mod.OtpError as exc:
            audit.record(pending["username"] if pending else "?", "-", "login_failed", detail=f"code: {exc.message}")
            raise HTTPException(exc.status, exc.message)
        return finish_sign_in(load_user_or_401(username), "email code")

    def finish_sign_in(user: User, via: str) -> dict:
        """Last step of every sign-in: the session, or a two-factor challenge when the account uses an app."""
        if user.totp_enabled:
            audit.record(user.username, user.role, "totp_challenge", detail=f"after {via}")
            return {"totp_required": True, "challenge": totp_mod.issue_challenge(keys.jwt_secret, user.username,
                                                                                 user.token_version, via)}
        audit.record(user.username, user.role, "login", detail="" if via == "password" else
                     "new browser verified by email code")
        return session(user)

    def session(user: User) -> dict:
        return {"token": issue_token(user, keys.jwt_secret, settings.jwt_ttl_minutes), "user": user_json(user)}

    def user_json(user: User) -> dict:
        return {**user.public(), "totp_required": totp_required(user)}

    def check_second_factor(user: User, code: str) -> str:
        """Accept an authenticator code (once per 30 s step) or an unused backup code. Returns "app" or "backup"."""
        row = db.one("SELECT totp_secret, totp_last_step, totp_backup FROM users WHERE username = ?", (user.username,))
        if not row or not row["totp_secret"]:
            raise HTTPException(409, "Two-factor sign-in is not set up for this account")
        throttle("otp", f"totp:{user.username}", user)
        step = totp_mod.match_step(totp_mod.unseal(keys.jwt_secret, user.username, row["totp_secret"]), code,
                                   row["totp_last_step"])
        with db.tx() as c:
            if step is not None:
                c.execute("UPDATE users SET totp_last_step = ? WHERE username = ?", (step, user.username))
                return "app"
            left = totp_mod.use_backup_code(keys.jwt_secret, row["totp_backup"], code)
            if left is not None:
                c.execute("UPDATE users SET totp_backup = ? WHERE username = ?", (left, user.username))
                return "backup"
        audit.record(user.username, user.role, "login_failed", detail="two-factor: wrong code")
        raise HTTPException(401, "That code didn't work. Use the current code from your authenticator app.")

    @app.post("/api/auth/totp", dependencies=[Depends(ip_limit("otp"))])
    def totp_verify(body: TotpLoginBody):
        claims = totp_mod.read_challenge(keys.jwt_secret, body.challenge)
        user = load_user_or_401(claims["sub"]) if claims else None
        if user is None or claims.get("ver") != user.token_version:
            raise HTTPException(410, "This sign-in has expired. Enter your password again.")
        how = check_second_factor(user, body.code)
        left = ""
        if how == "backup":
            n = len(json.loads(db.one("SELECT totp_backup FROM users WHERE username = ?",
                                      (user.username,))["totp_backup"] or "[]"))
            left = f"; backup code used, {n} left"
        audit.record(user.username, user.role, "login", detail=f"two-factor ({how}) after {claims.get('via')}{left}")
        return session(user)

    # ---- two-factor enrolment -------------------------------------------------------------------------------------
    @app.post("/api/me/2fa/start")
    def totp_start(user: Annotated[User, Depends(current_user)]):
        """Begin enrolment: a new secret (shown once as a QR code and as text) that becomes active after one code."""
        if user.totp_enabled:
            raise HTTPException(409, "Two-factor sign-in is already on")
        throttle("otp", f"totp-start:{user.username}", user)
        secret = totp_mod.new_secret()
        with db.tx() as c:
            c.execute("UPDATE users SET totp_pending = ? WHERE username = ?",
                      (totp_mod.seal(keys.jwt_secret, user.username, secret), user.username))
        issuer = f"{_company()} (Vaqard)" if _company() else "Vaqard"
        uri = totp_mod.otpauth_uri(secret, user.username, issuer)
        return {"secret": " ".join(secret[i:i + 4] for i in range(0, len(secret), 4)), "uri": uri,
                "qr": totp_mod.qr_svg_data_uri(uri)}

    @app.post("/api/me/2fa/enable")
    def totp_enable(body: TotpCodeBody, user: Annotated[User, Depends(current_user)]):
        row = db.one("SELECT totp_pending FROM users WHERE username = ?", (user.username,))
        if not row or not row["totp_pending"]:
            raise HTTPException(409, "Start the set-up again")
        throttle("otp", f"totp:{user.username}", user)
        secret = totp_mod.unseal(keys.jwt_secret, user.username, row["totp_pending"])
        step = totp_mod.match_step(secret, body.code, 0)
        if step is None:
            raise HTTPException(422, "That code didn't match. Check the time on your phone and try the newest code.")
        codes, hashes = totp_mod.new_backup_codes(keys.jwt_secret)
        with db.tx() as c:  # other sessions end: they were opened without the second factor
            c.execute("UPDATE users SET totp_secret = totp_pending, totp_pending = NULL, totp_last_step = ?,"
                      " totp_backup = ?, token_version = token_version + 1 WHERE username = ?",
                      (step, hashes, user.username))
        fresh = load_user_or_401(user.username)
        audit.record(user.username, user.role, "2fa_enable", detail="authenticator app; other sessions signed out")
        return {**session(fresh), "backup_codes": codes}

    @app.post("/api/me/2fa/disable")
    def totp_disable(body: TotpDisableBody, user: Annotated[User, Depends(current_user)]):
        if totp_required(user):
            raise HTTPException(409, "Admins must keep two-factor sign-in on")
        try:
            authenticate(db, user.username, body.password)
        except LoginRefused:
            raise HTTPException(422, "Password is wrong")
        check_second_factor(user, body.code)
        with db.tx() as c:
            c.execute("UPDATE users SET totp_secret = NULL, totp_pending = NULL, totp_backup = NULL,"
                      " totp_last_step = 0, token_version = token_version + 1 WHERE username = ?", (user.username,))
        audit.record(user.username, user.role, "2fa_disable")
        return session(load_user_or_401(user.username))

    @app.post("/api/auth/otp/resend", status_code=204,
              dependencies=[Depends(feature("email_otp")), Depends(ip_limit("otp"))])
    def otp_resend(body: OtpResendBody):
        def email_for(username: str) -> str:
            row = db.one("SELECT email FROM users WHERE username = ? AND active = 1", (username,))
            if not row or not row["email"]:
                raise otp_mod.OtpError(410, "This sign-in has expired. Enter your password again.")
            return row["email"]
        try:
            otp_mod.resend(db, settings, keys.jwt_secret, body.challenge, email_for, _company())
        except otp_mod.OtpError as exc:
            raise HTTPException(exc.status, exc.message)
        return Response(status_code=204)

    def _company() -> str:
        row = db.one("SELECT value FROM app_settings WHERE key = 'company'")
        return row["value"] if row else ""

    alerts = None
    if settings.on("insider_alerts"):
        alert_mail = ((lambda to, subject, text: [otp_mod.send(settings, t, subject, text) for t in to])
                      if settings.smtp_host and settings.smtp_from else None)
        alerts = alerts_mod.Alerts(db, audit.record, alert_mail, _company)
        audit.watcher = alerts
        alerts_mod.routes(app, alerts, audit, require, feature)

    if settings.on("breach_kit"):
        breach_mod.routes(app, breach_mod.BreachKit(db, audit, _company), audit, require, feature)

    if settings.on("leak_tracer"):
        leaktrace.routes(app, db, audit, require, feature)

    @app.post("/api/setup", dependencies=[Depends(ip_limit("setup"))])
    def setup(body: SetupBody):
        """First run only: create the company and its first admin. Refused once any user exists.
        No public sign-up: the setup code is set on the server when the install is provisioned for one company."""
        if db.one("SELECT 1 FROM users LIMIT 1"):
            raise HTTPException(409, "Vaqard is already set up. Sign in instead.")
        if len(settings.setup_code) < MIN_SETUP_CODE:
            raise HTTPException(403, f"Setup is locked. Set VAQARD_SETUP_CODE (at least {MIN_SETUP_CODE} characters)"
                                     " on the server, restart, and enter it here.")
        if not hmac.compare_digest(body.setup_code.strip().encode(), settings.setup_code.encode()):
            audit.record("?", "-", "setup_denied", detail="wrong setup code")
            raise HTTPException(403, "Wrong setup code. Use the VAQARD_SETUP_CODE set on the server.")
        problem = password_problem(body.password, body.username)
        if problem:
            raise HTTPException(422, problem)
        if settings.on("email_otp") and not body.email:
            raise HTTPException(422, "Add your email: sign-in codes are sent there")
        pw = hash_password(body.password)
        with db.tx() as c:
            if c.execute("SELECT 1 FROM users LIMIT 1").fetchone():
                raise HTTPException(409, "Vaqard is already set up. Sign in instead.")
            c.execute("INSERT OR REPLACE INTO app_settings VALUES ('company', ?)", (body.company.strip(),))
            top = org.slug(body.role_label)
            if access.role_row(c, top):
                raise HTTPException(409, f"{body.role_label.strip()} is already a role on the ladder. Choose another title.")
            top_rank = (c.execute("SELECT MAX(rank) FROM roles").fetchone()[0] or 0) + 10
            c.execute("INSERT INTO roles (name, search_scope, permissions, rank, label, description) VALUES"
                      " (?, 'all', ?, ?, ?, 'Created at setup: every permission.')",
                      (top, json.dumps(sorted(access.KNOWN)), top_rank, body.role_label.strip()))
            c.execute("INSERT OR IGNORE INTO employees VALUES (?,?,?)",
                      (body.employee_id, body.name.strip(), body.department.strip()))
            c.execute("INSERT INTO users (username, name, password_hash, role, department, employee_id, created_at,"
                      " email) VALUES (?,?,?,?,?,?,?,?)",
                      (body.username, body.name.strip(), pw, top, body.department.strip(), body.employee_id,
                       now_iso(), body.email.strip().lower() if body.email else None))
        user = load_user_or_401(body.username)
        audit.record(user.username, user.role, "setup", detail=f"company={body.company.strip()}")
        return session_or_code(user, body.device_id)

    def load_user_or_401(username: str) -> User:
        from .auth import load_user
        user = load_user(db, username)
        if user is None:
            raise HTTPException(401, "Account not found or deactivated")
        return user

    # ---- recovery key: shown once, then never again ----------------------------------------------------------------
    def recovery_key_or_410(user: User) -> str:
        if not recovery_key_pending():
            audit.record(user.username, user.role, "denied", detail="recovery key: already confirmed, not shown again")
            raise HTTPException(410, "The recovery key was already saved and confirmed. Vaqard cannot show it again.")
        return settings.master_key_file.read_text().strip()

    @app.get("/api/recovery-key")
    def recovery_key_split(user: Annotated[User, Depends(require("admin.manage"))],
                           shares: int = Query(5, ge=2, le=10), threshold: int = Query(3, ge=2, le=10)):
        """Split kit (split_recovery): n shares, any k rebuild the key. The single-file kit is POST with a passphrase."""
        hex_key = recovery_key_or_410(user)
        return split_recovery_kit(user, hex_key, _company(), now_iso(), shares, threshold)

    @app.post("/api/recovery-key")
    def recovery_key(body: RecoveryKitBody, user: Annotated[User, Depends(require("admin.manage"))]):
        """The install's master key as a recovery kit, sealed with the admin's passphrase (Argon2id + AES-256-GCM).
        Downloadable until an admin confirms it is stored safely; after that Vaqard never serves it again."""
        hex_key = recovery_key_or_410(user)
        company, ts, key_id = _company(), now_iso(), master_key_id(keys.jwt_secret)
        line = kit_mod.seal(hex_key, body.passphrase, key_id)
        kit = (f"VAQARD RECOVERY KEY\n===================\n\nCompany:  {company}\nCreated:  {ts}\n"
               f"Key ID:   {key_id}\n\nRecovery key, locked with your passphrase:\n\n    {line}\n\n"
               "This key is the only way to decrypt your company's documents. Vaqard does not keep a copy and cannot "
               "recover it, reset it or show it again. The passphrase you chose is needed to open it: Vaqard does not "
               "know it either.\n\n"
               "Store this file offline in at least two safe places (for example a password manager and a sealed "
               "printout in a safe), and keep the passphrase separately. Do not email either.\n\n"
               "To restore: on a new server run\n"
               "    python scripts/open_kit.py this-file.txt > secrets/master_key\n"
               "type the passphrase when asked (it is not shown), restore your /data backup, then start Vaqard. "
               "The script checks the key ID before writing.\n")
        with db.tx() as c:
            c.execute("INSERT OR REPLACE INTO app_settings VALUES ('recovery_key', 'issued')")
            c.execute("INSERT OR REPLACE INTO app_settings VALUES ('recovery_check', ?)", (line[-8:],))
        audit.record(user.username, user.role, "recovery_key_download", detail="recovery kit downloaded (passphrase-sealed)")
        name = f"vaqard-recovery-key-{re.sub(r'[^A-Za-z0-9]+', '-', company).strip('-').lower() or 'company'}.txt"
        return Response(content=kit, media_type="text/plain; charset=utf-8",
                        headers={"Content-Disposition": f'attachment; filename="{name}"'})

    def split_recovery_kit(user: User, hex_key: str, company: str, ts: str, n: int, k: int) -> Response:
        """VAQARD_FEATURES=split_recovery: the key as n shares, any k of which rebuild it (Shamir, GF(256)).
        Each share goes to a different person; no single share reveals anything about the key."""
        if not settings.on("split_recovery"):
            raise HTTPException(404, "Not found")
        if k > n:
            raise HTTPException(422, "The threshold cannot be more than the number of shares")
        key_id = master_key_id(keys.jwt_secret)
        lines = [shamir.encode(k, x, key_id, y) for x, y in shamir.split(bytes.fromhex(hex_key), n, k)]
        slug = re.sub(r"[^A-Za-z0-9]+", "-", company).strip("-").lower() or "company"
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            for x, line in enumerate(lines, 1):
                z.writestr(f"vaqard-recovery-share-{x}-of-{n}-{slug}.txt", (
                    f"KAVACH RECOVERY SHARE {x} OF {n}\n===============================\n\nCompany:   {company}\n"
                    f"Created:   {ts}\nKey ID:    {key_id}\nThreshold: any {k} of the {n} shares rebuild the key\n\n"
                    f"Share {x}:\n\n    {line}\n\n"
                    f"Give this file to ONE person only (for example one director). Alone it reveals nothing about the "
                    f"key. Any {k} shares together rebuild it; with fewer than {k}, the company's documents cannot be "
                    "decrypted, and Kavach keeps no copy.\n\nStore it offline: a password manager or a sealed printout. "
                    "Never email it or put several shares in the same place.\n\n"
                    f"To restore: bring any {k} shares to the new server and run\n"
                    "    python scripts/recover_key.py share-a.txt share-b.txt share-c.txt > secrets/master_key\n"
                    "then restore your /data backup and start Kavach. The script checks the key ID before writing.\n"))
            z.writestr("README.txt", f"{n} shares, threshold {k}. Hand each share file to a different person, then "
                                     "delete this ZIP from this computer.\n")
        with db.tx() as c:
            c.execute("INSERT OR REPLACE INTO app_settings VALUES ('recovery_key', 'issued')")
            c.execute("INSERT OR REPLACE INTO app_settings VALUES ('recovery_check', ?)", (lines[0][-8:],))
        audit.record(user.username, user.role, "recovery_key_download",
                     detail=f"split recovery kit downloaded: {n} shares, any {k} rebuild the key")
        return Response(content=buf.getvalue(), media_type="application/zip",
                        headers={"Content-Disposition": f'attachment; filename="vaqard-recovery-shares-{slug}.zip"'})

    @app.post("/api/recovery-key/confirm")
    def recovery_key_confirm(body: RecoveryConfirmBody, user: Annotated[User, Depends(require("admin.manage"))]):
        if not recovery_key_pending():
            return {"confirmed": True}
        throttle("otp", f"recovery:{user.username}", user)
        if recovery_key_state() != "issued":
            raise HTTPException(409, "Download the recovery key first")
        check = db.one("SELECT value FROM app_settings WHERE key = 'recovery_check'")
        if check is None:
            raise HTTPException(409, "Download the recovery key first")
        expect = check["value"]
        if not hmac.compare_digest(body.last_chars.strip().lower(), expect):
            audit.record(user.username, user.role, "recovery_key_confirm", detail="failed: characters did not match")
            raise HTTPException(422, "Those characters don't match. Open the file you downloaded (share 1 for a split kit) and type the last 8 characters of the key line.")
        with db.tx() as c:
            c.execute("INSERT OR REPLACE INTO app_settings VALUES ('recovery_key', 'confirmed')")
        audit.record(user.username, user.role, "recovery_key_confirm", detail="admin confirmed the key is stored safely")
        return {"confirmed": True}

    @app.get("/api/me")
    def me(user: Annotated[User, Depends(current_user)]):
        return {**user_json(user), "open_upload_requests": org.open_request_count(db, user.employee_id)}

    @app.post("/api/me/password")
    def change_password(body: PasswordBody, user: Annotated[User, Depends(current_user)]):
        try:
            authenticate(db, user.username, body.current_password)
        except LoginRefused as exc:
            audit.record(user.username, user.role, "login_failed", detail=f"password change: {exc.reason}")
            raise HTTPException(429 if exc.locked else 422,
                                "Too many failed attempts" if exc.locked else "Current password is wrong")
        problem = password_problem(body.new_password, user.username)
        if problem or body.new_password == body.current_password:
            raise HTTPException(422, problem or "Choose a password different from the current one")
        with db.tx() as c:
            c.execute("UPDATE users SET password_hash = ?, must_change_password = 0, token_version = token_version + 1"
                      " WHERE username = ?", (hash_password(body.new_password), user.username))
        fresh = load_user_or_401(user.username)
        audit.record(user.username, user.role, "password_change", detail="other sessions signed out")
        return session(fresh)

    @app.post("/api/me/sign-out-everywhere", status_code=204)
    def sign_out_everywhere(user: Annotated[User, Depends(current_user)]):
        with db.tx() as c:
            c.execute("UPDATE users SET token_version = token_version + 1 WHERE username = ?", (user.username,))
        audit.record(user.username, user.role, "sign_out_all")
        return Response(status_code=204)

    # ---- documents ---------------------------------------------------------------------------------------------
    @app.get("/api/documents")
    def list_documents(user: Annotated[User, Depends(require("doc.read"))]):
        cond, params = visible_clause(user, "d")
        return [_doc_json(r) for r in db.all(f"{DOC_COLUMNS} WHERE {cond} ORDER BY d.created_at DESC", params)]

    @app.get("/api/employees")
    def employees(user: Annotated[User, Depends(require_any("doc.upload", "upload.request", "people.manage"))]):
        if user.search_scope == "all":
            rows = db.all("SELECT * FROM employees ORDER BY department, name")
        else:
            rows = db.all("SELECT * FROM employees WHERE department = ? ORDER BY name", (user.department,))
        return [dict(r) for r in rows]

    @app.post("/api/documents")
    async def upload(user: Annotated[User, Depends(can_upload)], file: UploadFile = File(...),
                     owner_employee_id: str = Form(...), doc_type: str | None = Form(None),
                     expires_at: str | None = Form(None), request_id: int | None = Form(None)):
        throttle("upload", user.username, user)
        self_upload = not user.can("doc.upload")  # an employee answering an upload request
        req = None
        if self_upload:
            if owner_employee_id != user.employee_id:
                audit.record(user.username, user.role, "denied",
                             detail=f"upload for {owner_employee_id[:32]}: employees can only upload to their own record")
                raise HTTPException(403, "You can only upload documents to your own record")
            req = org.open_request(db, request_id, user.employee_id) if request_id else None
            if req is None:
                audit.record(user.username, user.role, "denied", detail=f"upload: request #{request_id} not open for you")
                raise HTTPException(403, "That upload request is closed or expired. Ask HR for a new one.")
            with db.tx() as c:  # claim it first, so one request can never take two uploads
                if c.execute("UPDATE upload_requests SET status = 'fulfilled', closed_by = ?, closed_at = ?"
                             " WHERE id = ? AND status = 'open'", (user.username, now_iso(), req["id"])).rowcount == 0:
                    raise HTTPException(409, "That upload request was just used")
            doc_type = req["doc_type"] or doc_type
        owner = db.one("SELECT department FROM employees WHERE employee_id = ?", (owner_employee_id,))
        if owner is None:
            raise HTTPException(422, "Unknown employee")
        if not self_upload and user.search_scope != "all" and owner["department"] != user.department:
            audit.record(user.username, user.role, "denied", detail=f"upload for {owner_employee_id} outside dept")
            raise HTTPException(403, "You can only upload for your own department")
        ticket = 0 if self_upload else org.take_approval(db, user, "doc.upload", employee_id=owner_employee_id)
        if ticket is None:
            audit.record(user.username, user.role, "denied",
                         detail=f"upload for {owner_employee_id}: needs an approved request")
            raise HTTPException(403, "Your role needs approval before each upload. Ask on the Approvals page.")
        if expires_at:
            if not settings.on("retention"):
                expires_at = None
            else:
                try:
                    date.fromisoformat(expires_at[:10])
                except ValueError:
                    raise HTTPException(422, "expires_at must be YYYY-MM-DD")
                expires_at = expires_at[:10]
        data = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
        try:
            if settings.clamd_host and len(data) <= settings.max_upload_mb * 1024 * 1024:
                await asyncio.to_thread(malware.scan, settings.clamd_host, settings.clamd_port, data)
            with rag.meter.track("ocr") if rag else contextlib.nullcontext():  # OCR in progress = load signal
                stored = await asyncio.to_thread(store, db, keys, settings, data=data, filename=file.filename or "",
                                                 owner_employee_id=owner_employee_id, uploaded_by=user.username,
                                                 doc_type=doc_type or None, expires_at=expires_at)
        except VaultError as exc:
            if ticket:  # give the approval back so the upload can be retried
                with db.tx() as c:
                    c.execute("UPDATE approval_requests SET status = 'approved', used_at = NULL WHERE id = ?", (ticket,))
            if req:  # give the request back so the employee can try again
                with db.tx() as c:
                    c.execute("UPDATE upload_requests SET status = 'open', closed_by = NULL, closed_at = NULL"
                              " WHERE id = ?", (req["id"],))
            if isinstance(exc, malware.Infected):
                audit.record(user.username, user.role, "malware_blocked", None, (file.filename or "")[:200],
                             f"signature={exc.signature}; file not stored")
            if isinstance(exc, malware.ScannerDown):
                raise HTTPException(503, str(exc))
            raise HTTPException(422, str(exc))
        if req:
            with db.tx() as c:
                c.execute("UPDATE upload_requests SET doc_id = ? WHERE id = ?", (stored.doc_id, req["id"]))
        if rag:
            rag.index_async(stored.doc_id)  # Gemini embeddings in the background; upload does not wait
        c = stored.classification
        doc = _doc_json(db.one(f"{DOC_COLUMNS} WHERE d.id = ?", (stored.doc_id,)))
        masked = f"; masked aadhaar={stored.masked['aadhaar']} pan={stored.masked['pan']}" if stored.masked else ""
        audit.record(user.username, user.role, "upload", doc["id"], doc["filename"],
                     f"type={c.doc_type} via {c.source}; scan={doc['is_scan']}; ocr_chars={doc['ocr_chars']}{masked}"
                     + (f"; self-submitted for request #{req['id']}" if req else "")
                     + (f"; approved ticket #{ticket}" if ticket else ""))
        return {**doc, "classification": {"doc_type": c.doc_type, "source": c.source, "confidence": c.confidence,
                                          "matched": c.matched}, "masked": stored.masked}

    @app.patch("/api/documents/{doc_id}")
    def retype(doc_id: str, body: RetypeBody, user: Annotated[User, Depends(require("doc.retype"))]):
        doc = visible_doc(user, doc_id)
        if body.doc_type not in doc_types(db):
            raise HTTPException(422, "Unknown document type")
        ticket = org.take_approval(db, user, "doc.retype", doc_id=doc_id)
        if ticket is None:
            audit.record(user.username, user.role, "denied", doc_id, doc["filename"], "retype: needs an approved request")
            raise HTTPException(403, "Your role needs approval to change this type. Ask on the Approvals page.")
        with db.tx() as c:
            c.execute("UPDATE documents SET doc_type = ?, type_source = 'manual', type_confidence = 1 WHERE id = ?",
                      (body.doc_type, doc_id))
        audit.record(user.username, user.role, "retype", doc_id, doc["filename"], f"{doc['doc_type']} → {body.doc_type}"
                     + (f"; approved ticket #{ticket}" if ticket else ""))
        return _doc_json(db.one(f"{DOC_COLUMNS} WHERE d.id = ?", (doc_id,)))

    Origin = Annotated[str | None, Header()]
    Client = Annotated[str | None, Header(alias="X-Vaqard-Client")]

    def _serve(doc_id: str, user: User, action: str, origin: str | None = None, client: str | None = None) -> Response:
        throttle("download", user.username, user)
        if not user.can(f"doc.{action}"):  # the role may list documents but not open or download them
            row = db.one("SELECT filename FROM documents WHERE id = ?", (doc_id,))
            audit.record(user.username, user.role, f"{action}_denied", doc_id[:64], row["filename"] if row else None,
                         f"denied: role lacks doc.{action}")
            raise HTTPException(403, f"Your role is not allowed to {action} documents")
        doc = visible_doc(user, doc_id, action)
        if settings.on("screen_protect"):
            mode, platform = capture.get_mode(db), capture.client_platform(origin, client)
            if not capture.viewing_allowed(mode, platform):
                audit.record(user.username, user.role, f"{action}_denied", doc_id, doc["filename"],
                             f"denied: protected viewing ({mode}), opened in {platform or 'a browser'}")
                raise HTTPException(403, capture.refusal(mode))
        ticket = org.take_approval(db, user, f"doc.{action}", doc_id=doc_id)
        if ticket is None:
            audit.record(user.username, user.role, f"{action}_denied", doc_id, doc["filename"],
                         "denied: needs an approved request")
            raise HTTPException(403, f"Your role needs approval to {action} this document. Ask on the Approvals page.")
        try:
            data, row = open_plaintext(db, keys, settings, doc_id)
        except InvalidTag:
            audit.record(user.username, user.role, "tamper_detected", doc_id, doc["filename"], "GCM tag check failed")
            raise HTTPException(409, "This file failed its integrity check (it was modified on disk) and cannot be opened")
        except FileNotFoundError:
            audit.record(user.username, user.role, f"{action}_denied", doc_id, doc["filename"],
                         "denied: ciphertext missing")
            raise HTTPException(410, "Ciphertext missing from the vault")
        when = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        ref = leaktrace.new_code() if settings.on("leak_tracer") else ""
        try:  # compulsory: every copy carries who and when; a file that can't be stamped is not sent at all
            data, mime = watermark.apply(data, row["mime"], user.username, when, action, ref)
            if ref:
                try:
                    data = leaktrace.embed(data, mime, ref)
                except Exception as exc:  # noqa: BLE001 - never send a copy without its trace code
                    raise watermark.WatermarkError(f"trace mark: {exc}") from exc
        except watermark.WatermarkError as exc:
            audit.record(user.username, user.role, f"{action}_denied", doc_id, doc["filename"],
                         f"denied: watermark failed ({str(exc)[:80]})")
            raise HTTPException(422, "This file could not be watermarked, so it cannot be opened. Ask HR to re-upload it.")
        detail = "allowed; watermarked" + (f"; approved ticket #{ticket}" if ticket else "") + (f"; trace={ref}" if ref else "")
        audit.record(user.username, user.role, action, doc_id, doc["filename"], detail)
        disp = "attachment" if action == "download" else "inline"
        filename = doc["filename"] if mime == row["mime"] else doc["filename"].rsplit(".", 1)[0] + ".png"
        return Response(content=data, media_type=mime, headers={
            "Content-Disposition": f"{disp}; filename*=UTF-8''{quote(filename)}",
            "Content-Security-Policy": "default-src 'none'; img-src 'self' data:; style-src 'unsafe-inline'; sandbox",
        })

    @app.get("/api/documents/{doc_id}/view")
    def view(doc_id: str, user: Annotated[User, Depends(require("doc.read"))], origin: Origin = None,
             client: Client = None):
        return _serve(doc_id, user, "view", origin, client)

    @app.get("/api/documents/{doc_id}/download")
    def download(doc_id: str, user: Annotated[User, Depends(require("doc.read"))], origin: Origin = None,
                 client: Client = None):
        return _serve(doc_id, user, "download", origin, client)

    @app.get("/api/documents/{doc_id}/vault-proof")
    def vault_proof(doc_id: str, user: Annotated[User, Depends(require("audit.read"))]):
        doc = visible_doc(user, doc_id)
        path = settings.vault_dir / f"{doc_id}.bin"
        blob = path.read_bytes()
        return {"path": f"vault/{path.name}", "size": len(blob), "head_hex": blob[:256].hex(),
                "entropy_bits_per_byte": round(shannon_entropy(blob), 4), "key_wrap": KEY_WRAP_NAME,
                "file_cipher": FILE_CIPHER_NAME, "filename": doc["filename"]}

    # ---- search ------------------------------------------------------------------------------------------------
    @app.get("/api/search")
    def search(user: Annotated[User, Depends(require("doc.read"))], q: str = Query("", max_length=200)):
        q = " ".join(q.split())  # control characters and runs of whitespace collapse to one space
        if q:
            throttle("search", user.username, user)
        ticket = org.take_approval(db, user, "doc.search") if q else 0
        if ticket is None:
            audit.record(user.username, user.role, "denied", detail=f'search q="{q[:120]}": needs an approved request')
            raise HTTPException(403, "Your account needs approval before each search. Ask on the Approvals page.")
        extra: dict = {}
        guarded = 0
        with rag.meter.track("search") if rag else contextlib.nullcontext():
            hits, out = [], None
            if rag and q:
                use, reason = rag.should_use()
                out = rag.search(user, q) if use else None
                if out is not None:
                    hits = out["hits"]
                guarded = (out or {}).get("outside_scope_terms", 0)
                extra = {"path": "rag" if out is not None else "fts", "cached": bool(out and out["cached"]),
                         "answer": out["answer"] if out else None,
                         "reason": reason if out is not None or not use else f"{reason}; RAG unavailable"}
            if q and out is None:  # FTS5 only when RAG is not serving: no double work under load
                hits = search_mod.search(db, user, q)
        docs = {}
        if hits:
            ids = [h["id"] for h in hits]
            marks = ",".join("?" * len(ids))
            cond, params = visible_clause(user, "d")  # re-checked here too, so a cached hit can never leak
            docs = {r["id"]: _doc_json(r)
                    for r in db.all(f"{DOC_COLUMNS} WHERE d.id IN ({marks}) AND {cond}", (*ids, *params))}
        # Snippets and answers are document text: only for roles that may open documents.
        reads = user.can("doc.view")
        results = [{"document": docs[h["id"]], "score": h["score"], "snippet_html": h["snippet_html"] if reads else ""}
                   for h in hits if h["id"] in docs]
        if not reads and extra.get("answer"):
            extra["answer"] = None
        if alerts and results:
            alerts.on_search(user.username, [r["document"]["id"] for r in results])
        if extra.get("answer") and len(results) < len(hits):
            extra["answer"] = None  # the answer was built from a file this user may no longer see: never return it
        if q:
            via = f' path={extra["path"]}{" cached" if extra["cached"] else ""}' if extra else ""
            if extra and guarded:
                via += f" outside_scope_terms={guarded}"
            audit.record(user.username, user.role, "search",
                         detail=f'q="{mask_ids(q[:120])[0]}" scope={user.search_scope} results={len(results)}{via}'
                                + (f"; approved ticket #{ticket}" if ticket else ""))
        return {"query": q, "scope": user.search_scope, "total": len(results), "results": results, **extra}

    @app.get("/api/search/status", dependencies=[Depends(feature("rag_search"))])
    def search_status(user: Annotated[User, Depends(require("audit.read"))]):
        return rag.status()

    @app.post("/api/search/mode", dependencies=[Depends(feature("rag_search"))])
    def search_mode(body: SearchModeBody, user: Annotated[User, Depends(require("admin.manage"))]):
        """Live switch for demos and incidents: auto (load decides), always (RAG) or off (FTS5 only)."""
        old, rag.cfg.mode = rag.cfg.mode, body.mode
        audit.record(user.username, user.role, "search_mode", detail=f"{old} → {body.mode}")
        return rag.status()

    # ---- audit -------------------------------------------------------------------------------------------------
    @app.get("/api/audit")
    def audit_list(user: Annotated[User, Depends(require("audit.read"))], limit: int = Query(100, ge=1, le=500),
                   offset: int = Query(0, ge=0), action: str | None = None,
                   outcome: str | None = Query(None, pattern=r"^(allowed|denied)$")):
        total, entries = audit.list(limit, offset, action or None, outcome)
        return {"total": total, "entries": entries}

    @app.get("/api/audit/export.xlsx")
    def audit_export(user: Annotated[User, Depends(require("audit.export"))], action: str | None = None,
                     outcome: str | None = Query(None, pattern=r"^(allowed|denied)$")):
        """The audit log as an Excel file, with the same filters as the Audit page. The export is itself audited."""
        from .audit_export import build_xlsx  # openpyxl loaded only when someone exports

        ts = now_iso()
        data, rows = build_xlsx(audit, action=action or None, outcome=outcome, company=_company(),
                                exported_by=f"{user.username} ({user.role})", exported_at=ts, chain=audit.verify())
        audit.record(user.username, user.role, "audit_export",
                     detail=f"rows={rows} action={action or 'all'} outcome={outcome or 'all'}")
        name = f"vaqard-audit-{ts[:10]}{'-' + outcome if outcome else ''}.xlsx"
        return Response(content=data, headers={"Content-Disposition": f'attachment; filename="{name}"'},
                        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    @app.get("/api/audit/verify")
    def audit_verify(user: Annotated[User, Depends(require("audit.read"))], record: bool = False):
        """record=true marks a verify the user asked for (the Verify button), which the guide's checklist counts."""
        result = audit.verify()
        if record and settings.on("guide") and result["ok"] and not progress_mod.seen_today(db, user.username, "verify"):
            audit.record(user.username, user.role, "verify", detail=f"chain intact, {result['checked']} entries")
        return result

    @app.post("/api/audit/seal")
    def audit_seal(user: Annotated[User, Depends(require("audit.read"))]):
        try:
            cp = audit.seal()
        except ValueError as exc:
            raise HTTPException(409, str(exc))
        audit.record(user.username, user.role, "seal", detail=f"checkpoint #{cp['id']} up to entry #{cp['upto_id']}")
        return cp

    # ---- finale features (feature-flagged) ---------------------------------------------------------------------
    @app.post("/api/proofs/run", dependencies=[Depends(feature("proofs_page"))])
    def proofs_run(user: Annotated[User, Depends(require("audit.read"))]):
        results = proofs_mod.run_all(db, keys, audit, settings)
        passed = sum(r["passed"] for r in results)
        audit.record(user.username, user.role, "proofs_run", detail=f"{passed}/{len(results)} passed")
        return {"passed": passed, "total": len(results), "results": results, "ran_at": now_iso()}

    @app.get("/api/my-access", dependencies=[Depends(feature("access_view"))])
    def my_access(user: Annotated[User, Depends(current_user)], limit: int = Query(200, ge=1, le=1000)):
        """Every action anyone took on documents that belong to the signed-in employee ("who opened my file")."""
        if not user.employee_id:
            return {"entries": [], "documents": 0}
        if settings.on("guide") and not progress_mod.seen_today(db, user.username, "access_view"):
            audit.record(user.username, user.role, "access_view")
        rows = db.all(
            "SELECT a.id, a.ts, a.username, a.role, a.action, a.doc_id, a.doc_name, a.detail FROM audit_log a"
            " JOIN documents d ON d.id = a.doc_id WHERE d.owner_employee_id = ?"
            " AND a.action IN ('upload','view','download','retype','denied','view_denied','download_denied','delete_request','delete_approve',"
            "'delete_reject','tamper_detected') ORDER BY a.id DESC LIMIT ?", (user.employee_id, limit))
        n = db.one("SELECT COUNT(*) n FROM documents WHERE owner_employee_id = ?", (user.employee_id,))["n"]
        return {"entries": [dict(r) for r in rows], "documents": n}

    @app.get("/api/me/progress", dependencies=[Depends(feature("guide"))])
    def my_progress(user: Annotated[User, Depends(current_user)]):
        """Guide checklist, vault health, milestones and chain streak, all from the database and audit log."""
        return progress_mod.compute(db, user, watermark=settings.on("watermark"),
                                    two_person_delete=settings.on("two_person_delete"),
                                    access_view=settings.on("access_view"))

    @app.post("/api/documents/{doc_id}/delete-request", dependencies=[Depends(feature("two_person_delete"))])
    def delete_request(doc_id: str, body: DeleteRequestBody, user: Annotated[User, Depends(require("doc.delete"))]):
        doc = visible_doc(user, doc_id)
        if db.one("SELECT 1 FROM delete_requests WHERE doc_id = ? AND status = 'pending'", (doc_id,)):
            raise HTTPException(409, "A delete request is already pending for this document")
        with db.tx() as c:
            cur = c.execute("INSERT INTO delete_requests (doc_id, doc_name, requested_by, reason, created_at)"
                            " VALUES (?,?,?,?,?)", (doc_id, doc["filename"], user.username, body.reason, now_iso()))
        audit.record(user.username, user.role, "delete_request", doc_id, doc["filename"], body.reason)
        return {"id": cur.lastrowid, "status": "pending"}

    @app.get("/api/deletions", dependencies=[Depends(feature("two_person_delete"))])
    def deletions(user: Annotated[User, Depends(require("doc.delete"))]):
        return [dict(r) for r in db.all("SELECT * FROM delete_requests ORDER BY id DESC")]

    def shred(doc_id: str) -> None:
        crypto_shred(db, settings, doc_id)
        if rag:
            rag.forget(doc_id)

    def _decide(req_id: int, user: User, approve: bool) -> dict:
        req = db.one("SELECT * FROM delete_requests WHERE id = ?", (req_id,))
        if req is None or req["status"] != "pending":
            raise HTTPException(404, "No pending request with that id")
        if req["requested_by"] == user.username:
            raise HTTPException(409, "Two-person rule: a second admin must approve or reject this request")
        with db.tx() as c:
            c.execute("UPDATE delete_requests SET status = ?, decided_by = ?, decided_at = ? WHERE id = ?",
                      ("approved" if approve else "rejected", user.username, now_iso(), req_id))
        if approve:
            shred(req["doc_id"])
        audit.record(user.username, user.role, "delete_approve" if approve else "delete_reject", req["doc_id"],
                     req["doc_name"], f"request #{req_id} by {req['requested_by']}")
        return {"id": req_id, "status": "approved" if approve else "rejected"}

    @app.post("/api/deletions/{req_id}/approve", dependencies=[Depends(feature("two_person_delete"))])
    def approve(req_id: int, user: Annotated[User, Depends(require("doc.delete"))]):
        return _decide(req_id, user, True)

    @app.post("/api/deletions/{req_id}/reject", dependencies=[Depends(feature("two_person_delete"))])
    def reject(req_id: int, user: Annotated[User, Depends(require("doc.delete"))]):
        return _decide(req_id, user, False)

    def purge_expired(actor: str, role: str) -> int:
        today = date.today().isoformat()
        rows = db.all("SELECT id, filename, expires_at FROM documents WHERE expires_at IS NOT NULL AND expires_at <= ?",
                      (today,))
        for r in rows:
            shred(r["id"])
            audit.record(actor, role, "purge", r["id"], r["filename"], f"retention expired {r['expires_at']}")
        return len(rows)

    async def _retention_loop():
        while True:
            try:
                await asyncio.to_thread(purge_expired, "system", "system")
            except Exception:
                log.exception("retention purge failed")
            await asyncio.sleep(24 * 3600)

    @app.post("/api/retention/purge", dependencies=[Depends(feature("retention"))])
    def retention_purge(user: Annotated[User, Depends(require("admin.manage"))]):
        return {"purged": purge_expired(user.username, user.role)}

    @app.get("/api/doc-types", dependencies=[Depends(feature("types_ui"))])
    def list_types(user: Annotated[User, Depends(require("admin.manage"))]):
        return [{"name": k, "keywords": v} for k, v in doc_types(db).items()]

    @app.post("/api/doc-types", dependencies=[Depends(feature("types_ui"))])
    def create_type(body: TypeBody, user: Annotated[User, Depends(require("admin.manage"))]):
        name = body.name.strip()
        if name in doc_types(db):
            raise HTTPException(409, "Type already exists")
        kws = [k.strip().lower() for k in body.keywords if k.strip()]
        with db.tx() as c:
            c.execute("INSERT INTO doc_types VALUES (?,?)", (name, json.dumps(kws)))
        audit.record(user.username, user.role, "type_create", detail=f"{name}: {', '.join(kws)}")
        return {"name": name, "keywords": kws}

    # ---- people ------------------------------------------------------------------------------------------------
    # people.manage: add and edit employees and accounts. A manager works only on levels below their own (holders
    # of roles.manage also on their own level) and, unless their role sees all departments, only in their department.
    def _employee_exists(employee_id: str | None) -> sqlite3.Row | None:
        if not employee_id:
            return None
        row = db.one("SELECT * FROM employees WHERE employee_id = ?", (employee_id,))
        if row is None:
            raise HTTPException(422, f"Unknown employee {employee_id}")
        return row

    def _refuse(user: User, what: str):
        audit.record(user.username, user.role, "denied", detail=what)
        raise HTTPException(403, what[0].upper() + what[1:])

    def _check_dept(user: User, department: str | None, what: str) -> None:
        if user.search_scope != "all" and department is not None and department != user.department:
            _refuse(user, f"{what}: outside your department")

    def _check_role(user: User, role: str, what: str) -> None:
        with db.lock:
            if access.role_row(db.conn, role) is None:
                raise HTTPException(422, f"Unknown role {role}")
            if not access.can_assign(db.conn, user.role, user.permissions, role):
                _refuse(user, f"{what}: {role} is not below your level")

    _USER_FIELDS = ("SELECT u.username, u.name, u.role, r.label AS role_label, r.rank, u.department, u.employee_id,"
                    " u.active, u.must_change_password, u.locked_until, u.created_at, u.email, u.approvals_override,"
                    " r.approvals AS role_approvals, r.permissions AS role_permissions, u.totp_secret IS NOT NULL AS totp_enabled"
                    " FROM users u"
                    " JOIN roles r ON r.name = u.role")

    def _user_json(row) -> dict:
        d = dict(row)
        d["active"], d["must_change_password"] = bool(d["active"]), bool(d["must_change_password"])
        override, perms = d.pop("approvals_override"), frozenset(json.loads(d.pop("role_permissions")))
        d["approvals"] = sorted(access.effective_approvals(d.pop("role_approvals"), override, perms))
        d["approvals_own"] = override is not None  # set for this person, not inherited from the role
        d["totp_enabled"] = bool(d["totp_enabled"])
        return d

    def _check_approvals(user: User, role: str, rules: list[str] | None, who: str) -> str | None:
        """A person's own approval rules are set only by someone ranked above their role. Returns the stored value."""
        if rules is None:
            return None
        with db.lock:
            row = access.role_row(db.conn, role)
        if row["rank"] >= user.rank:
            _refuse(user, f"set approval rules for {who}: only someone above their level can")
        bad = access.approval_problems(set(rules), set(json.loads(row["permissions"])))
        if bad:
            raise HTTPException(422, "; ".join(bad))
        return json.dumps(sorted(set(rules)))

    def _target(user: User, username: str, what: str) -> sqlite3.Row:
        """The account another manager wants to change, if it is in their reach."""
        row = db.one(f"{_USER_FIELDS} WHERE u.username = ?", (username,))
        if row is None:
            raise HTTPException(404, "User not found")
        if username != user.username:
            _check_dept(user, row["department"], f"{what} {username}")
            _check_role(user, row["role"], f"{what} {username}")
        return row

    @app.post("/api/settings/protected-viewing", dependencies=[Depends(feature("screen_protect"))])
    def set_protected_viewing(body: ProtectedViewingBody, user: Annotated[User, Depends(require("admin.manage"))]):
        """Admin setting: open documents anywhere, only in the apps, or only in the apps with a real capture block."""
        if body.mode not in capture.MODES:
            raise HTTPException(422, "Unknown mode")
        old = capture.get_mode(db)
        capture.set_mode(db, body.mode)
        audit.record(user.username, user.role, "setting_change", detail=f"protected_viewing: {old} → {body.mode}")
        return {"protected_viewing": body.mode}

    @app.post("/api/capture-events", status_code=204, dependencies=[Depends(feature("screen_protect"))])
    def capture_event(body: CaptureEventBody, user: Annotated[User, Depends(current_user)], origin: Origin = None,
                      client: Client = None):
        """A screenshot, recording, PrintScreen or print attempt reported by an app or the browser: audited."""
        if body.kind not in capture.EVENTS:
            raise HTTPException(422, "Unknown event")
        if capture.allow_event(user.username):
            doc_id = doc_name = None
            if body.doc_id and can_open(db, user, body.doc_id):
                row = db.one("SELECT filename FROM documents WHERE id = ?", (body.doc_id,))
                doc_id, doc_name = (body.doc_id, row["filename"]) if row else (None, None)
            audit.record(user.username, user.role, "capture_attempt", doc_id, doc_name,
                         capture.event_detail(body.kind, capture.client_platform(origin, client), body.detail))
        return Response(status_code=204)

    @app.post("/api/settings/test-email", dependencies=[Depends(feature("email_otp"))])
    def test_email(user: Annotated[User, Depends(require("admin.manage"))]):
        """Admin check that this install's mail settings work: sends one message to the admin's own address."""
        throttle("otp", f"test-email:{user.username}", user)
        row = db.one("SELECT email FROM users WHERE username = ?", (user.username,))
        if not row or not row["email"]:
            raise HTTPException(422, "Add your own email in People first")
        try:
            otp_mod.send(settings, row["email"], "Vaqard test email",
                         f"Mail from Vaqard for {_company() or 'your company'} works. Sign-in codes will arrive "
                         "from this address.\n")
        except Exception as exc:
            audit.record(user.username, user.role, "test_email", detail=f"failed: {type(exc).__name__}")
            raise HTTPException(503, f"Sending failed ({type(exc).__name__}). Check the VAQARD_SMTP_* settings.")
        audit.record(user.username, user.role, "test_email", detail="sent")
        return {"sent_to": otp_mod.mask_email(row["email"])}

    @app.get("/api/role-names")
    def role_names(user: Annotated[User, Depends(require("people.manage"))]):
        """Roles this manager may give out, lowest first."""
        with db.lock:
            return [{"name": r["name"], "label": r["label"]} for r in access.all_roles(db.conn)
                    if access.can_assign(db.conn, user.role, user.permissions, r["name"])]

    @app.get("/api/users")
    def list_users(user: Annotated[User, Depends(require("people.manage"))]):
        where, params = ("", ()) if user.search_scope == "all" else (" WHERE u.department = ?", (user.department,))
        rows = db.all(f"{_USER_FIELDS}{where} ORDER BY u.active DESC, r.rank DESC, u.department, u.name", params)
        return [{**_user_json(r), "manageable": r["username"] == user.username or (
            r["rank"] < user.rank or (r["rank"] == user.rank and user.can("roles.manage")))} for r in rows]

    @app.post("/api/users", status_code=201)
    def create_user(body: NewUserBody, user: Annotated[User, Depends(require("people.manage"))]):
        _check_role(user, body.role, f"create {body.username}")
        _check_dept(user, body.department.strip(), f"create {body.username}")
        emp = _employee_exists(body.employee_id)
        if emp is not None:
            _check_dept(user, emp["department"], f"create {body.username}")
        problem = password_problem(body.temporary_password, body.username)
        if problem:
            raise HTTPException(422, problem)
        if settings.on("email_otp") and not body.email:
            raise HTTPException(422, "Add the person's email: sign-in codes are sent there")
        override = _check_approvals(user, body.role, body.approvals, body.username)
        with db.tx() as c:
            if c.execute("SELECT 1 FROM users WHERE username = ?", (body.username,)).fetchone():
                raise HTTPException(409, "Username already taken")
            c.execute("INSERT INTO users (username, name, password_hash, role, department, employee_id,"
                      " must_change_password, created_at, email, approvals_override) VALUES (?,?,?,?,?,?,1,?,?,?)",
                      (body.username, body.name.strip(), hash_password(body.temporary_password), body.role,
                       body.department.strip(), body.employee_id, now_iso(),
                       body.email.strip().lower() if body.email else None, override))
        audit.record(user.username, user.role, "user_create", detail=f"{body.username} role={body.role}"
                     + (f" approvals={','.join(body.approvals) or 'none'}" if override is not None else ""))
        return _user_json(db.one(f"{_USER_FIELDS} WHERE u.username = ?", (body.username,)))

    @app.patch("/api/users/{username}")
    def update_user(username: str, body: UserPatch, user: Annotated[User, Depends(require("people.manage"))]):
        changes = body.model_dump(exclude_unset=True)
        if not changes:
            raise HTTPException(422, "Nothing to change")
        target = _target(user, username, "change")
        if "approvals" in changes:
            if username == user.username:
                _refuse(user, "change your own approval rules: ask someone above you")
            rules = changes.pop("approvals")  # None = back to the role's rules; the same authority check applies
            stored = _check_approvals(user, changes.get("role") or target["role"], rules or [], username)
            changes["approvals_override"] = stored if rules is not None else None
        if username == user.username and ("role" in changes or "department" in changes):
            _refuse(user, "change your own role or department: ask someone above you")
        if "role" in changes:
            _check_role(user, changes["role"], f"change {username}")
        if "department" in changes:
            _check_dept(user, changes["department"], f"move {username}")
        emp = _employee_exists(changes.get("employee_id"))
        if emp is not None:
            _check_dept(user, emp["department"], f"link {username}")
        with db.tx() as c:
            if username == user.username and changes.get("active") is False:
                raise HTTPException(409, "You cannot deactivate your own account")
            if "active" in changes:
                changes["active"] = int(changes["active"])
            if changes.get("email"):
                changes["email"] = changes["email"].strip().lower()
            sets = ", ".join(f"{k} = ?" for k in changes)
            # Any change to access ends the user's current sessions so it applies immediately.
            c.execute(f"UPDATE users SET {sets}, token_version = token_version + 1 WHERE username = ?",
                      (*changes.values(), username))
            problem = access.lockout_problem(c)
            if problem:
                raise HTTPException(409, problem)
        shown = {k: (otp_mod.mask_email(v) if k == "email" and v else v) for k, v in changes.items()}
        audit.record(user.username, user.role, "user_update",
                     detail=f"{username}: " + ", ".join(f"{k}={v}" for k, v in shown.items()))
        return _user_json(db.one(f"{_USER_FIELDS} WHERE u.username = ?", (username,)))

    @app.post("/api/users/{username}/reset-2fa")
    def reset_2fa(username: str, user: Annotated[User, Depends(require("people.manage"))]):
        """Lost phone: a manager above them turns the person's two-factor off; they set it up again at next sign-in."""
        if username == user.username:
            raise HTTPException(409, "Another admin must reset your two-factor sign-in")
        _target(user, username, "reset two-factor of")
        with db.tx() as c:
            c.execute("UPDATE users SET totp_secret = NULL, totp_pending = NULL, totp_backup = NULL,"
                            " totp_last_step = 0, token_version = token_version + 1 WHERE username = ?", (username,))
        audit.record(user.username, user.role, "2fa_reset", detail=f"{username}: two-factor removed, sessions ended")
        return _user_json(db.one(f"{_USER_FIELDS} WHERE u.username = ?", (username,)))

    @app.post("/api/users/{username}/reset-password")
    def reset_password(username: str, body: ResetBody, user: Annotated[User, Depends(require("people.manage"))]):
        _target(user, username, "reset password of")
        problem = password_problem(body.temporary_password, username)
        if problem:
            raise HTTPException(422, problem)
        with db.tx() as c:
            c.execute("UPDATE users SET password_hash = ?, must_change_password = 1, failed_logins = 0,"
                      " locked_until = NULL, token_version = token_version + 1 WHERE username = ?",
                      (hash_password(body.temporary_password), username))
        audit.record(user.username, user.role, "password_reset", detail=f"{username}: temporary password set, unlocked")
        return _user_json(db.one(f"{_USER_FIELDS} WHERE u.username = ?", (username,)))

    @app.post("/api/employees", status_code=201)
    def create_employee(body: EmployeeBody, user: Annotated[User, Depends(require("people.manage"))]):
        _check_dept(user, body.department.strip(), f"add employee {body.employee_id}")
        with db.tx() as c:
            if c.execute("SELECT 1 FROM employees WHERE employee_id = ?", (body.employee_id,)).fetchone():
                raise HTTPException(409, "Employee ID already exists")
            c.execute("INSERT INTO employees VALUES (?,?,?)",
                      (body.employee_id, body.name.strip(), body.department.strip()))
        audit.record(user.username, user.role, "employee_create",
                     detail=f"{body.employee_id} {body.name.strip()} dept={body.department.strip()}")
        return {"employee_id": body.employee_id, "name": body.name.strip(), "department": body.department.strip()}

    @app.patch("/api/employees/{employee_id}")
    def update_employee(employee_id: str, body: EmployeePatch,
                        user: Annotated[User, Depends(require("people.manage"))]):
        changes = {k: v.strip() for k, v in body.model_dump(exclude_unset=True).items() if v}
        if not changes:
            raise HTTPException(422, "Nothing to change")
        row = db.one("SELECT * FROM employees WHERE employee_id = ?", (employee_id,))
        if row is None:
            raise HTTPException(404, "Employee not found")
        _check_dept(user, row["department"], f"change employee {employee_id}")
        if "department" in changes:  # a transfer out of your department is for someone who sees both
            _check_dept(user, changes["department"], f"move employee {employee_id}")
        with db.tx() as c:
            c.execute(f"UPDATE employees SET {', '.join(f'{k} = ?' for k in changes)} WHERE employee_id = ?",
                      (*changes.values(), employee_id))
            if "department" in changes:
                # A transfer moves the employee's documents to the new department's HR scope.
                c.execute("UPDATE documents SET department = ? WHERE owner_employee_id = ?",
                          (changes["department"], employee_id))
        audit.record(user.username, user.role, "employee_update",
                     detail=f"{employee_id}: " + ", ".join(f"{k}={v}" for k, v in changes.items()))
        return dict(db.one("SELECT * FROM employees WHERE employee_id = ?", (employee_id,)))

    # ---- commercial features (ops.py): each behind its own flag --------------------------------------------------
    ops.register_all(app, ops.Ctx(settings, db, keys, audit, current_user, require, feature, _company, rag,
                                  Quota(db, keys.jwt_secret)))

    # ---- web app -----------------------------------------------------------------------------------------------
    if settings.web_dist and (settings.web_dist / "index.html").exists():
        dist = settings.web_dist
        site_dir = dist / "site"
        # VAQARD_FEATURES=site: the public website (pre-rendered by the web build) owns "/", the dashboard moves to /app.
        use_site = settings.on("site") and (site_dir / "index.html").exists()
        # Brand icons from the logo kit (favicon, PWA, Apple touch icon). Allowlist: nothing else at the root is served.
        # Also under /app/, so the installed app (desktop, Android, iOS) finds its manifest next to the dashboard.
        root_files = ("favicon.svg", "favicon.ico", "apple-touch-icon.png", "icon-192.png", "icon-512.png",
                      "icon-maskable-192.png", "icon-maskable-512.png", "site.webmanifest")
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")
        if use_site:
            app.mount("/app/assets", StaticFiles(directory=dist / "assets"), name="app-assets")
            app.mount("/site", StaticFiles(directory=site_dir), name="site")

            @app.get("/app", include_in_schema=False)
            @app.get("/app/{rest:path}", include_in_schema=False)
            def dashboard(rest: str = ""):
                if rest in root_files and (dist / rest).exists():
                    return _root_file(rest)
                return FileResponse(dist / "index.html")

        @app.get("/", include_in_schema=False)
        def index():
            return FileResponse(site_dir / "index.html" if use_site else dist / "index.html")

        def _root_file(path: str) -> FileResponse:
            media = "application/manifest+json" if path.endswith(".webmanifest") else None
            return FileResponse(dist / path, media_type=media)

        site_page = re.compile(r"[a-z0-9-]+(/[a-z0-9-]+)?")

        @app.get("/{path:path}", include_in_schema=False)
        def root_file(path: str):
            if path in root_files and (dist / path).exists():
                return _root_file(path)
            if use_site and not path.startswith("api/"):
                if path in ("robots.txt", "sitemap.xml"):
                    return FileResponse(site_dir / path)
                page = site_dir / f"{path.rstrip('/')}.html"
                if site_page.fullmatch(path.rstrip("/")) and page.is_file():
                    return FileResponse(page)
                return FileResponse(site_dir / "404.html", status_code=404)
            raise HTTPException(404, "Not found")

    return app
