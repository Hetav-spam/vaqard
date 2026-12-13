# Architecture

<!-- doc-log:updated -->_Last updated 2026-12-13 14:52 IST. Dated history in the Log at the end._<!-- /doc-log:updated -->

Vaqard (formerly Kavach): one install per company, on that company's own server (ADR-0005). Decisions and their reasons
are in [adr/](adr/README.md); the repo layout is in [MONOREPO_LAYOUT.md](MONOREPO_LAYOUT.md). Diagrams (flow, sequence,
state, ER) are in the [README](../README.md). State as of `main` after PRs 21–31, 7 Dec 2026.

## One install
```
 Browser / native app (React, hash routes; Capacitor or Tauri shell)
        │ HTTPS (Caddy: Let's Encrypt, HSTS)                      docker compose on one server
        ▼
 ┌────────────── caddy ──────────────┐   ┌──────── vaqard (FastAPI + uvicorn, read-only root, user 10001) ────────┐
 │ :80/:443 → vaqard:8000            │──▶│ website (/), dashboard (/app), API (/api)                              │
 └───────────────────────────────────┘   │ require(permission) ─ one gate, role re-read per request               │
                                         │ vault · search · rag · audit · access · org · otp · ops (flagged)      │
                                         └──────┬───────────────────────┬────────────────────────┬────────────────┘
                                                │                       │ private network        │ only if enabled
                         volume /data ──────────┤                ┌──────┴──────┐        Gemini / Ollama (via llm_guard)
                         kavach.db (SQLite WAL) │                │ redis       │        SMTP (Resend), GlitchTip
                         vault/<id>.bin         │                │ password,   │
                         secrets/ (read-only) ──┘                │ no disk/port│
                         master_key, redis_password              └─────────────┘
 keygen (one-shot): creates master_key and redis_password if missing; never overwrites.
```

## Request flows
- **Upload:** permission + scope (or an open upload request) → sniff type, size cap → OCR in memory (`ocr.py`) →
  type: rules → AI provider → "Other" (`classify.py`) → AES-256-GCM with a fresh key, key wrapped by ML-KEM-768 + X25519
  (`crypto.py`) → `vault/<id>.bin` + `documents` row + FTS5 row → audit row. Approval rules may require a ticket first.
- **Search:** permission (+ approval if the role needs it) → FTS5 `MATCH` with the role scope in the same SQL, bm25,
  sanitised `<mark>` snippets. Under high load with `rag_search`: Haystack BM25 + embeddings, filters before scoring,
  relevance gate, sealed per-user Redis cache, answer through `llm_guard.py` → audit row with scope.
- **Open / download:** scope check (403 + `*_denied` row) → "where documents open" policy (`screen_protect`) → unwrap,
  decrypt (GCM tag; 409 + `tamper_detected`) → compulsory watermark (+ trace code with `leak_tracer`) → bytes → audit row.
- **Audit:** every action → append-only `audit_log`, SHA3-256 chain → ML-DSA-65 signed checkpoints on "Seal"; alert
  rules run after `record()` (`insider_alerts`).
- **Sign-in:** Argon2id password, lockout, rate limits → email code on new browsers when SMTP is set → JWT HS256 (8 h)
  held in `sessionStorage`; sessions revoked on password, role or status change.

## Module map (`apps/api/vaqard`)
| Area | Modules |
|---|---|
| Core | `main.py` routes and start-up checks (setup code, key fingerprint) · `config.py` settings and flags · `db.py` schema and forward migrations · `asgi.py` |
| Security (do not touch for features) | `crypto.py` encryption and key derivation · `audit.py` chain and checkpoints |
| Access | `auth.py` sign-in, JWT, the gate · `access.py` permission matrix and guardrails · `org.py` roles, upload and approval requests · `otp.py` email codes · `ratelimit.py`, `quota.py` |
| Documents | `vault.py` pipeline, decrypt, crypto-shred · `ocr.py` · `classify.py` · `watermark.py` · `masking.py` (Aadhaar/PAN) |
| Search | `search.py` FTS5 · `rag.py` load-aware RAG and Redis cache · `llm_guard.py` the only exit to an LLM |
| Audit tools | `audit_export.py` Excel · `proofs.py` live security proofs · `progress.py` guide checklist |
| Commercial (flagged) | `ops.py` registers: `analytics.py`, `experiments.py`, `sales.py`, `support.py`, `account_links.py`, `errors.py`, `dsr.py`, `mailer.py` · `alerts.py` · `breach.py` · `leaktrace.py` · `shamir.py` · `capture.py` |
| Samples | `samples_gen.py`, `samples_loader.py`, `seed.py` (demo data only with `VAQARD_SEED_DEMO=1`) |

## Data model (SQLite, one file)
- **Organisation:** `roles` (rank, label, scope, permissions, approval rules) · `employees` · `users` · `app_settings`
  (incl. `master_key_id`, recovery state) · `doc_types`.
- **Documents:** `documents` (wrapped key, cipher hash, owner, department, type, expiry) · `docs_fts` (FTS5) ·
  `rag_chunks` · `delete_requests` · `upload_requests` · `approval_requests`.
- **Sign-in:** `login_challenges` · `trusted_devices` · `account_tokens`.
- **Audit:** `audit_log` (append-only, hash chain) · `audit_checkpoints` (ML-DSA-65).
- **Flagged features:** `decoys`, `alerts`, `incidents`, `data_requests`, `support_tickets`, `sales_leads`,
  `usage_events`, `exp_events`, `quota_hits`.

## Module map (apps/api/vaqard)
`config.py` settings/env · `crypto.py` AES-GCM, hybrid KEM, ML-DSA, key derivation · `vault.py` upload pipeline,
decrypt, crypto-shred · `ocr.py` extraction/OCR · `classify.py` type rules + Ollama · `search.py` FTS5 query + snippets ·
`auth.py` users, JWT, scope clause · `audit.py` chain + checkpoints · `watermark.py` · `seed.py`/`samples_loader.py` ·
`main.py` routes.

## Control plane (6 Dec 2026)
Sign-up, payment, provisioning, scale-to-zero, renewals and the staff console live in a separate package,
[control-plane/](../control-plane/README.md), with a small cell agent on every company server (Caddy → agent → app).
Decisions: ADR-0011 and ADR-0016 to ADR-0022 ([docs/adr/](adr/README.md)). Operations:
[runbooks/control-plane.md](runbooks/control-plane.md). It never holds documents, OCR text or keys; nightly backups
are encrypted on the company server before upload. Still to come: [FUTURE_UPDATES.md](FUTURE_UPDATES.md).

<!-- doc-log:start -->
## Log

- 2026-12-13 14:52 IST · Security headers from the ZAP scan: CORP, no Via (#62)
- 2026-12-13 14:15 IST · Docs: staging ZAP scan record, billing backup and link rotation (#61)
- 2026-12-13 04:17 IST · Billing server: nightly encrypted backup, crash reports fix, GlitchTip without Valkey (#60)
- 2026-12-13 03:19 IST · Price band by the buyer's real country, as Invaq (#59)
- 2026-12-13 02:31 IST · Search: permission check before the cache, bounded TTL, faster RAG under load (#58)
- 2026-12-07 03:35 IST · Docs: time-stamp every md, production-readiness audit, next features
- 2026-12-07 03:08 IST · Docs: follow-up for PRs 28, 30 and 31 (control plane, passphrase kit)
- 2026-12-07 03:07 IST · Rename code identifiers to Vaqard (package, settings, workspace packages, image, service)
- 2026-12-06 23:32 IST · Control plane: pay-first provisioning, scale-to-zero wake gate, renewal lifecycle, staff console
- 2026-12-06 23:09 IST · Docs: full project doc set for Vaqard (ADRs, data map, OWASP review, owner guide, roadmap, pricing, runbooks)
- 2026-12-05 02:18 IST · Kavach v1: encrypted document vault with OCR search (#1)
<!-- /doc-log:end -->
