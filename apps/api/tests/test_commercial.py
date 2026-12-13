"""Commercial release (6 Dec 2026): one company and one master key per install, compulsory watermark, guardrails."""
from __future__ import annotations

import importlib.util
import io
import re
from pathlib import Path

import pytest
from docx import Document
from fastapi.testclient import TestClient
from PIL import Image

from vaqard import otp
from vaqard.config import Settings, load_settings
from vaqard.crypto import write_master_secret
from vaqard.main import create_app
from vaqard.ocr import DOCX_MIME

PW = "Correct-Horse-42"
PASSPHRASE = "orion vault kit 2026"
_spec = importlib.util.spec_from_file_location("open_kit", Path(__file__).parents[1] / "scripts" / "open_kit.py")
open_kit = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(open_kit)
CODE = "orion-provisioned-7731"
SETUP = {"company": "Orion BPO Services (fictional)", "name": "Asha Rao", "username": "asha", "password": PW,
         "employee_id": "E001", "department": "HR"}


def _settings(tmp_path, **kw):
    key = tmp_path / "secrets" / "master_key"
    if not key.exists():
        write_master_secret(key)
    base = dict(data_dir=tmp_path / "data", master_key_file=key, features=frozenset(), ollama_url="",
                ollama_model="none", ollama_timeout=1, jwt_ttl_minutes=60, web_dist=None, seed_demo=False)
    return Settings(**{**base, **kw})


def _admin(c):
    r = c.post("/api/setup", json={**SETUP, "setup_code": CODE})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


# ---- one company, one key ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("code", ["", "short-code"])
def test_fresh_install_without_a_proper_setup_code_is_locked(tmp_path, code):
    c = TestClient(create_app(_settings(tmp_path, setup_code=code)))
    cfg = c.get("/api/config").json()
    assert cfg["setup_needed"] and cfg["setup_code_required"] and cfg["setup_locked"]
    r = c.post("/api/setup", json={**SETUP, "setup_code": code})
    assert r.status_code == 403 and "VAQARD_SETUP_CODE" in r.json()["detail"]
    assert c.get("/api/config").json()["setup_needed"]  # nobody could register a company


def test_setup_with_the_provisioned_code_then_no_second_company(tmp_path):
    c = TestClient(create_app(_settings(tmp_path, setup_code=CODE)))
    assert c.post("/api/setup", json={**SETUP, "setup_code": "guess-guess-guess"}).status_code == 403
    _admin(c)
    again = c.post("/api/setup", json={**SETUP, "company": "Another Co", "username": "evil", "setup_code": CODE})
    assert again.status_code == 409
    assert c.get("/api/config").json()["company"] == "Orion BPO Services (fictional)"


def test_a_different_master_key_cannot_start_an_existing_vault(tmp_path):
    TestClient(create_app(_settings(tmp_path, setup_code=CODE)))
    write_master_secret(other := tmp_path / "other" / "master_key")
    with pytest.raises(RuntimeError, match="different master key"):
        create_app(_settings(tmp_path, master_key_file=other))
    create_app(_settings(tmp_path))  # the original key still starts it


def test_recovery_key_is_offered_once_then_never_again(tmp_path):
    s = _settings(tmp_path, setup_code=CODE)
    c = TestClient(create_app(s))
    assert c.get("/api/config").json()["recovery_key_pending"] is False  # nothing to show before setup
    h = _admin(c)
    assert c.get("/api/config").json()["recovery_key_pending"] is True
    assert c.post("/api/recovery-key/confirm", json={"last_chars": "00000000"}, headers=h).status_code == 409
    assert c.post("/api/recovery-key", json={"passphrase": "short"}, headers=h).status_code == 422
    kit = c.post("/api/recovery-key", json={"passphrase": PASSPHRASE}, headers=h)
    key = s.master_key_file.read_text().strip()
    assert kit.status_code == 200 and key not in kit.text and "cannot" in kit.text and "VQK1-" in kit.text
    assert kit.headers["content-disposition"].startswith('attachment; filename="vaqard-recovery-key-orion')
    line = re.search(r"VQK1-[0-9a-f-]+", kit.text).group(0)
    assert c.post("/api/recovery-key/confirm", json={"last_chars": key[-8:]}, headers=h).status_code == 422
    assert c.post("/api/recovery-key/confirm", json={"last_chars": line[-8:].upper()}, headers=h).json()["confirmed"]
    assert c.get("/api/config").json()["recovery_key_pending"] is False
    gone = c.post("/api/recovery-key", json={"passphrase": PASSPHRASE}, headers=h)
    assert gone.status_code == 410 and key not in gone.text
    # Restore: the offline script opens the kit only with the passphrase, checks the key ID, refuses a terminal
    f = tmp_path / "kit.txt"
    f.write_text(kit.text)
    out = io.StringIO()
    assert open_kit.main([str(f)], ask=lambda _: "wrong passphrase!!", out=out) == 1 and out.getvalue() == ""
    assert open_kit.main([str(f)], ask=lambda _: PASSPHRASE, out=out) == 0 and out.getvalue().strip() == key
    tty = io.StringIO()
    tty.isatty = lambda: True
    assert open_kit.main([str(f)], ask=lambda _: PASSPHRASE, out=tty) == 3 and tty.getvalue() == ""
    actions = [e["action"] for e in c.get("/api/audit", headers=h).json()["entries"]]
    assert "recovery_key_download" in actions and "recovery_key_confirm" in actions


def test_recovery_key_is_admin_only(tmp_path):
    c = TestClient(create_app(_settings(tmp_path, setup_code=CODE)))
    h = _admin(c)
    c.post("/api/employees", json={"employee_id": "E002", "name": "Ravi Shah", "department": "HR"}, headers=h)
    c.post("/api/users", json={"username": "ravi", "name": "Ravi Shah", "role": "employee", "department": "HR",
                               "employee_id": "E002", "temporary_password": "Temp-pass-991"}, headers=h)
    tok = c.post("/api/auth/login", json={"username": "ravi", "password": "Temp-pass-991"}).json()["token"]
    hr = {"Authorization": f"Bearer {tok}"}
    c.post("/api/me/password", json={"current_password": "Temp-pass-991", "new_password": "Fresh-pass-2026x"}, headers=hr)
    tok = c.post("/api/auth/login", json={"username": "ravi", "password": "Fresh-pass-2026x"}).json()["token"]
    assert c.post("/api/recovery-key", json={"passphrase": PASSPHRASE},
                  headers={"Authorization": f"Bearer {tok}"}).status_code == 403


# ---- compulsory watermark ------------------------------------------------------------------------------------------

def _upload(c, h, name, data, mime):
    r = c.post("/api/documents", data={"owner_employee_id": "E001"}, files={"file": (name, data, mime)}, headers=h)
    assert r.status_code == 200, r.text
    return r.json()["id"]


def _docx(text):
    d = Document()
    d.add_paragraph(text)
    out = io.BytesIO()
    d.save(out)
    return out.getvalue()


def _png():
    out = io.BytesIO()
    Image.new("RGB", (400, 200), "white").save(out, format="PNG")
    return out.getvalue()


def test_every_type_is_watermarked_on_view_and_download_even_with_the_flag_off(tmp_path):
    c = TestClient(create_app(_settings(tmp_path, setup_code=CODE)))
    h = _admin(c)
    assert c.get("/api/config").json()["features"]["watermark"] is True
    txt = _upload(c, h, "note.txt", b"Relocation policy note for Orion staff", "text/plain")
    body = c.get(f"/api/documents/{txt}/download", headers=h).content.decode()
    assert "downloaded by asha" in body and "CONFIDENTIAL" in body and "Relocation policy" in body
    assert "viewed by asha" in c.get(f"/api/documents/{txt}/view", headers=h).content.decode()
    dx = _upload(c, h, "letter.docx", _docx("Appointment letter for E001"), DOCX_MIME)
    got = Document(io.BytesIO(c.get(f"/api/documents/{dx}/download", headers=h).content))
    assert "downloaded by asha" in got.sections[0].header.paragraphs[-1].text
    img = _upload(c, h, "id.png", _png(), "image/png")
    r = c.get(f"/api/documents/{img}/view", headers=h)
    assert r.headers["content-type"] == "image/png" and r.content != _png()
    rows = c.get("/api/audit", params={"limit": 50}, headers=h).json()["entries"]
    served = [e for e in rows if e["action"] in ("view", "download")]
    assert served and all(e["detail"] == "allowed; watermarked" for e in served)


def test_legacy_watermark_flag_is_still_accepted(monkeypatch):
    monkeypatch.setenv("VAQARD_FEATURES", "watermark,retention")
    s = load_settings()
    assert s.on("watermark") and s.on("retention") and "watermark" not in s.features


# ---- guardrails ----------------------------------------------------------------------------------------------------

def test_login_is_rate_limited_per_ip(tmp_path):
    c = TestClient(create_app(_settings(tmp_path, setup_code=CODE, rate_limits=True)))
    _admin(c)
    codes = [c.post("/api/auth/login", json={"username": f"nobody{i}", "password": "x" * 12}).status_code
             for i in range(11)]
    assert codes[:10] == [401] * 10 and codes[10] == 429


def test_search_is_rate_limited_per_user_and_audited(tmp_path):
    c = TestClient(create_app(_settings(tmp_path, setup_code=CODE, rate_limits=True)))
    h = _admin(c)
    c.app.state.limiter.limits["search"] = (3, 60)
    codes = [c.get("/api/search", params={"q": "policy"}, headers=h).status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]
    assert c.get("/api/audit", params={"action": "rate_limited"}, headers=h).json()["entries"][0]["username"] == "asha"


def test_oversized_request_is_refused_before_it_is_read(tmp_path):
    c = TestClient(create_app(_settings(tmp_path, setup_code=CODE, max_upload_mb=1)))
    h = _admin(c)
    r = c.post("/api/documents", data={"owner_employee_id": "E001"},
               files={"file": ("big.txt", b"a" * (3 * 1024 * 1024), "text/plain")}, headers=h)
    assert r.status_code == 413


def test_security_headers(tmp_path):
    r = TestClient(create_app(_settings(tmp_path))).get("/api/health")
    assert r.headers["permissions-policy"].startswith("camera=()")
    assert r.headers["cross-origin-opener-policy"] == "same-origin" and r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["cross-origin-resource-policy"] == "same-origin"


# ---- email sign-in codes -------------------------------------------------------------------------------------------

def test_email_codes_turn_on_when_mail_is_configured(monkeypatch):
    monkeypatch.delenv("VAQARD_FEATURES", raising=False)
    monkeypatch.setenv("VAQARD_SMTP_HOST", "smtp.resend.com")
    monkeypatch.setenv("VAQARD_SMTP_FROM", "Kavach <no-reply@kavach.example>")
    assert load_settings().on("email_otp")
    monkeypatch.setenv("VAQARD_EMAIL_OTP", "0")
    assert not load_settings().on("email_otp")


def test_admin_can_send_a_test_email(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(otp, "send", lambda _s, to, subject, text: sent.append((to, subject, text)))
    s = _settings(tmp_path, setup_code=CODE, features=frozenset({"email_otp"}), smtp_host="smtp.example",
                  smtp_from="Kavach <no-reply@kavach.example>")
    c = TestClient(create_app(s))
    r = c.post("/api/setup", json={**SETUP, "setup_code": CODE, "email": "asha@orion.example", "device_id": "b1"})
    code = re.search(r"\d{6}", sent[-1][2])[0]
    token = c.post("/api/auth/otp", json={"challenge": r.json()["challenge"], "code": code,
                                          "device_id": "b1"}).json()["token"]
    out = c.post("/api/settings/test-email", headers={"Authorization": f"Bearer {token}"})
    assert out.status_code == 200 and sent[-1][:2] == ("asha@orion.example", "Vaqard test email")
    assert out.json()["sent_to"].endswith("@orion.example") and "asha@" not in out.json()["sent_to"]
