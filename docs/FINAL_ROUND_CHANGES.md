# Final-round changes: ready to switch on

<!-- doc-log:updated -->_Last updated 2026-12-13 14:52 IST. Dated history in the Log at the end._<!-- /doc-log:updated -->

Team-internal. The submitted deck (slide 6) lists the changes the panel is likely to ask for. Each one is already built,
tested, and **off by default**. Nothing here is claimed in the deck. If the panel asks for one of these, switch it on,
walk through the code, run its test, and present it honestly as the change made on the day. If the panel asks for
something else, the same structure (flags, roles table, types table) keeps the change small.

Switch on: set `VAQARD_FEATURES` in `.env` (comma list, or `all`; `all` skips `email_otp`, which also needs SMTP) and run `docker compose up -d`.

| Likely ask (deck) | Flag / where | What it does | Test | Code to show |
|---|---|---|---|---|
| Watermark on downloads | `watermark` | Stamps "Kavach · downloaded by <user> · <time> · CONFIDENTIAL" on every PDF page (+ faint diagonal mark); images get a footer band. Audit row says `watermarked`. | `test_watermark_on_download` | `apps/api/vaqard/watermark.py`, `_serve()` in `main.py` |
| Retention dates | `retention` | Optional expiry date on upload; daily purge job + "Run purge now" (admin). Each purge crypto-shreds the file and logs `purge`. | `test_retention_purge` | `purge_expired()` / `_retention_loop()` in `main.py` |
| Two-person deletion | `two_person_delete` | Admin requests delete (reason) → pending; a *different* admin approves → crypto-shred (ciphertext + wrapped key gone). Same admin → 409. | `test_two_person_delete` | `_decide()` in `main.py`, `Deletions.tsx` |
| New role (e.g. Manager) | none needed: add a row to `apps/api/config/roles.json` and restart; or `roles_ui` for an admin page | Role = scope + permission list. No code change. | `test_new_role_and_type_without_code` | `config/roles.json`, `auth.visible_clause()` |
| New document type | none needed: add to `apps/api/config/doc_types.json`; or `types_ui` for an admin page | Keyword rule; Ollama fallback already exists. | same test | `config/doc_types.json`, `classify.py` |

| Live security proofs (extra) | `proofs_page` | Admin page runs the 8 slide-5 checks against the live vault: entropy, bit-flip tamper, OCR phrase, role on open, role on search, audit coverage, audit integrity (rolled-back UPDATE/DELETE + chain), type detection. | `test_live_proofs_all_pass` | `apps/api/vaqard/proofs.py`, `Proofs.tsx` |
| Who opened my file (extra) | `access_view` | Employee sees every upload, view, download, type change and refused attempt on their own documents, from the audit log. | `test_who_opened_my_file` | `my_access()` in `main.py`, `AccessHistory.tsx` |
| Guide and progress (extra) | `guide` | Role tour (HR 6, admin 7, employee 4), one tip per main screen, a Guide drawer (`?`) with the setup checklist, articles, milestones and the chain streak; vault-health ring on Security. Every tick comes from `GET /api/me/progress`, computed from tables and the audit log. Adds two once-a-day audit entries: `verify` (Verify chain pressed, chain OK) and `access_view`. No confetti. | `test_progress.py`, `guide.test.ts` | `apps/api/vaqard/progress.py`, `components/GuideDrawer.tsx`, `components/Progress.tsx` |
| Public website (extra) | `site` | Pre-rendered marketing site at `/` (Home, Security, Features + 8 feature pages, Pricing, Download, Help, Privacy, Terms, Security disclosure, real 404, sitemap, robots, JSON-LD); dashboard moves to `/app` (sign-in `/app/login`). Built by the web build into `dist/site/`; prices from one data file (`src/site/content.ts`, proposal). | `test_site.py`, `site.test.ts` | `apps/web/src/site/`, web-app routes at the end of `main.py` |
| Email sign-in codes (extra) | `email_otp` + `VAQARD_SMTP_*` | Password, then a 6-digit code emailed to the account on sign-up and on each new browser; the browser is then trusted for 90 days or until the password changes. Codes are HMAC-hashed, 10-minute, 5 tries, resend after 60 s, 10 per hour. Accounts need an email (People > Email). Not "passwordless" and not full MFA for every sign-in: a second check on new browsers. | `test_email_otp.py` | `apps/api/vaqard/otp.py`, `session_or_code()` in `main.py`, `components/OtpStep.tsx` |
| Aadhaar / PAN masking (extra) | `id_masking` | At upload, valid Aadhaar (Verhoeff) and PAN numbers are masked in the search index (`XXXX XXXX 1234`); the encrypted file stays original. Masked counts in the upload result and audit detail. Applies to new uploads, so reset the vault after switching on. | `test_aadhaar_and_pan_masked_in_index`, `test_mask_ids` | `apps/api/vaqard/masking.py`, `store()` in `vault.py` |

| Load-aware search + LLM guard (judge ask, 5 Dec) | `rag_search` + `GEMINI_API_KEY`, local Redis (`VAQARD_REDIS_URL`, the `redis` service in docker-compose) | Low load: Tesseract OCR + FTS5, unchanged. High load (uploads in OCR ≥ `VAQARD_RAG_OCR_BUSY`=2, or concurrent searches ≥ `VAQARD_RAG_SEARCH_BUSY`=8): Haystack RAG (Gemini embeddings + BM25, fused) with a TTL cache in the install's own Redis, values encrypted (`VAQARD_RAG_CACHE_TTL`=300 s) and a one-line Gemini answer. Role filter runs before ranking; cache keys are per install + user + role + visible-file set (HMAC), and every hit is re-authorised on read; a file is listed only on a word match or cosine ≥ `VAQARD_RAG_MIN_SIMILARITY`; a query naming an employee outside scope gets word matches only and no AI answer. Every Gemini call goes through `llm_guard.py`: scope re-check, masks Aadhaar/PAN/phone/email/bank, strips prompt injection from documents, caps context (5 chunks / 6,000 chars), scrubs or blocks the answer, writes an `llm_call` audit row with no raw text. Admin can switch `auto`/`always`/`off` live (`POST /api/search/mode`, audited). No key or Gemini down → FTS5. | `test_rag.py` (15), `test_llm_guard.py` (8 leak attempts) | `apps/api/vaqard/rag.py`, `apps/api/vaqard/llm_guard.py`, `search()` in `main.py` |

| Decoy files + insider alerts (commercial, 6 Dec) | `insider_alerts` (+ optional `VAQARD_ALERT_*`) | Admin marks a believable fake file as a decoy: any view/download raises a high alert, a decoy in someone's search results a medium one. Rules over the audit log after each access/refusal: bulk access (20 in 10 min), refusal burst (5 in 10 min), after-hours access (08:00-20:00 IST, Mon-Sat), pay-file sweep (5 employees in 60 min). Each alert: stored, audit row `alert`, email to admins without file names. Admin page "Alerts and decoys" (close with a note → `alert_ack`). Audit table and chain unchanged (rules run in a subclass after `record`). | `test_insider_alerts.py` (9) | `apps/api/vaqard/alerts.py`, `pages/Alerts.tsx` |
| 72-hour breach kit (commercial, 6 Dec) | `breach_kit` | Admin opens an incident (aware time, window, suspects or files): timeline from the audit log, affected files and people, chain check, 72 h / 6 h deadlines. One Word file: DPDP Board intimation + 72-hour report fields, CERT-In 6-hour fields, a notice per affected person, evidence (chain status, SHA3 fingerprint of the timeline). Audited (`incident_open`, `incident_update`, `breach_report`). | `test_breach_kit.py` (4) | `apps/api/vaqard/breach.py`, `pages/Incidents.tsx` |
| Leak tracer (commercial, 6 Dec) | `leak_tracer` | Each copy gets its own code `ref XXXX-XXXX` in the visible stamp, plus hidden marks (PDF invisible text + metadata, PNG pixel bits + text chunk, Word hidden footer run + identifier, text zero-width chars); code goes into the access audit row (`trace=`). "Trace a leak" page: upload a copy (or type the code from a photo) → who, when, which file, audit row, chain status. Images fall back to OCR of the printed ref. | `test_leak_tracer.py` (9) | `apps/api/vaqard/leaktrace.py`, `watermark.py`, `pages/Trace.tsx` |
| Split recovery key (commercial, 6 Dec) | `split_recovery` | At the recovery step the admin can split the master key into n shares (2-10), any k rebuild it (Shamir over GF(256), OS randomness); ZIP with one file per person, each with key ID + checksum. Confirm with share 1's last 8 characters. Offline rebuild: `python scripts/recover_key.py a.txt b.txt c.txt > secrets/master_key` (checks checksums, threshold and key ID). | `test_split_recovery.py` (8) | `apps/api/vaqard/shamir.py`, `scripts/recover_key.py`, `pages/RecoveryKey.tsx` |

Demo the switch: `VAQARD_FEATURES=...,rag_search` plus `GEMINI_API_KEY` in `.env`, restart. Search "relocation bonus":
badge says "Full-text (FTS5)". Then either run `python apps/api/scripts/load_demo.py --url <server> --user <admin>`
(fires concurrent searches; the path counts flip from fts to rag, then to "rag cached"), or as admin
`POST /api/search/mode {"mode":"always"}`. Show `GET /api/search/status` (load, thresholds, cache backend) and the
`llm_call` rows on the Audit page. For the guard, run `pytest tests/test_llm_guard.py -v`: each test is a leak attempt.

Audit coverage on the proofs page fails on a fresh vault until someone views, downloads and searches once. That is the
honest result: do the four live proofs first, then run the page.

Manager with a real "team" scope (only their reports) would need a `manager_id` on employees and one more scope value:
roughly 30 minutes (schema column + one branch in `visible_clause()` + test).

## Rehearsal
1. `VAQARD_FEATURES=all docker compose up -d`, run `pnpm --filter @vaqard/api test` (or `pytest` in apps/api).
2. Practise each flow once in the browser; note the time each takes.
3. For the day: start with all flags off (matches the deck), flip only the one the panel asks for.

<!-- doc-log:start -->
## Log

- 2026-12-13 14:52 IST · Security headers from the ZAP scan: CORP, no Via (#62)
- 2026-12-13 14:15 IST · Docs: staging ZAP scan record, billing backup and link rotation (#61)
- 2026-12-13 04:17 IST · Billing server: nightly encrypted backup, crash reports fix, GlitchTip without Valkey (#60)
- 2026-12-13 03:19 IST · Price band by the buyer's real country, as Invaq (#59)
- 2026-12-13 02:31 IST · Search: permission check before the cache, bounded TTL, faster RAG under load (#58)
- 2026-12-07 03:35 IST · Docs: time-stamp every md, production-readiness audit, next features
- 2026-12-07 03:07 IST · Rename code identifiers to Vaqard (package, settings, workspace packages, image, service)
- 2026-12-06 22:52 IST · Admin pages for alerts, breach kit, leak tracer and split recovery; docs and checklists
- 2026-12-06 21:26 IST · Commercial hardening: one company and key per install, compulsory watermark, local Redis, guardrails
- 2026-12-06 21:14 IST · Search: scope RAG cache per install and user, add relevance and out-of-scope guards
- 2026-12-05 12:48 IST · Load-aware search: Haystack RAG + Upstash cache under high load, LLM guard harness (#18)
- 2026-12-05 07:18 IST · Email sign-in codes, website polish, installable app (#15)
- 2026-12-05 05:42 IST · Armour design, guide and public website (#12)
- 2026-12-05 02:50 IST · Finale extras behind flags: live security proofs, who opened my file, Aadhaar/PAN masking
- 2026-12-05 02:18 IST · Kavach v1: encrypted document vault with OCR search (#1)
<!-- /doc-log:end -->
