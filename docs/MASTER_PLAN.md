# Master plan

<!-- doc-log:updated -->_Last updated 2026-12-13 14:52 IST. Dated history in the Log at the end._<!-- /doc-log:updated -->

Living plan. **Update after every change**: task added, started, finished, decision made.
Brief: [MASTER_PROMPT.md](MASTER_PROMPT.md) · Log: [chat-log.md](chat-log.md) · Checklist: [FINALE_CHECKLIST.md](FINALE_CHECKLIST.md)

_Last updated: 6 Dec 2026, control plane AutoPay + nightly backups_

## Timeline
| When | What |
|---|---|
| 4 Dec night | Build, test, docs, push (this plan) |
| 5 Dec morning | Owner: Ollama key, Docker build on laptop, backup video, deck ticks |
| 5 Dec finale | Present (flags off) → change request → switch on / build in 3 h → present again |

## Status board
| # | Task | Owner | Status |
|---|---|---|---|
| 0.1 | Read deck, playbook, Invaq repo (system design, docs, CI) | Lead | ✅ |
| 0.2 | Questions to owner (account, hosting, AI, keys) | Lead | ✅ answered |
| 0.3 | Private repo `Hetav-spam/kavach` via Composio | Lead | ✅ |
| 1.1 | Monorepo: pnpm + Turborepo, apps/api (Python) + apps/web (React) | Lead | ✅ |
| 1.2 | Crypto: AES-256-GCM per file, hybrid ML-KEM-768 + X25519 wrap, HKDF-SHA3 key derivation | Lead | ✅ |
| 1.3 | OCR in memory (Tesseract stdin/stdout, PyMuPDF render) | Lead | ✅ |
| 1.4 | Type detection: rules table → Ollama (Cloud) → Other; HR correction | Lead | ✅ |
| 1.5 | FTS5 + bm25 search, scope filter in SQL, safe highlighted snippets | Lead | ✅ |
| 1.6 | RBAC: roles table, one gate, role re-read per request | Lead | ✅ |
| 1.7 | Audit: append-only triggers, SHA3-256 chain, ML-DSA-65 checkpoints, verify | Lead | ✅ |
| 1.8 | Web: Login, Documents, Upload, Search, Audit (+ flagged admin pages) | Web agent | ✅ |
| 1.9 | Samples: 10 fictional docs, 4 scans; 6 demo users | Lead | ✅ |
| 2.1 | Finale features behind flags: watermark, retention, two-person delete, roles UI, types UI | Lead | ✅ off by default |
| 2.2 | Tests: deck evidence sheet as code (23) + web unit tests (11) | Lead | ✅ |
| 2.3 | Browser QA of the full demo script (22 checks) | QA agent | ✅ |
| 3.1 | Docker: one image, keygen one-shot, read-only container, compose | Lead | ✅ built + smoke-tested in CI |
| 3.2 | CI: GitHub Actions (api tests, web checks, docker build) | Lead | ✅ green on PR #1 |
| 3.3 | Docs: README, ARCHITECTURE, SECURITY_NOTE, API, runbooks, final-round changes | Lead | ✅ |
| 3.4 | graphify knowledge graph | Lead | ✅ GRAPH_REPORT.md committed |
| 4.1 | Owner manual steps (see checklist) | Owner | 🔄 laptop set up + key backed up (5 Dec 02:30) |
| 5.1 | AI provider switch: Gemini for the product, Ollama kept for the finale | Lead | ✅ PR |
| 2.4 | Finale extras behind flags: live security proofs page, "who opened my file", Aadhaar/PAN masking (+3 tests) | Lead | ✅ PR |
| 6.1 | Gap review vs Invaq (`docs/research/invaq-gap-review-2026-12.md`) | Lead | ✅ |
| 6.2 | Production accounts: first-run setup, People admin, temporary passwords, lockout, session revocation; demo only with `KAVACH_SEED_DEMO=1` | Lead | ✅ PR |
| 6.3 | CI safety nets from Invaq: CodeQL, pnpm audit + pip-audit, gitleaks, Dependabot, pinned actions; vulnerable libs upgraded | Lead | ✅ PR |
| 6.4 | Pricing redo: one server per company, ≥ 50% profit after server cost (pricing doc §0, `costing/per_install.py`) | Lead | ✅ PR; fee level open with owner |
| 6.6 | Restyle web app to the chosen "Armour, refined" design: no sidebar; brand stripe + top-bar tabs + account menu; phone tab bar; tokens; self-hosted Public Sans / IBM Plex Mono; dark follows OS | Lead | ✅ PR |
| 6.7 | Armour branded (navy brand card, split sign-in), skeleton loading, in-app guide (spotlight tour + screen tips, as Invaq), vault set-up checklist with celebration | Lead | ✅ PR 12 |
| 6.7b | Design handoff R3: guide behind `guide` flag. Server-ticked setup checklist, vault health, milestones and streak (`GET /api/me/progress`), Guide drawer (`?`), spec tour per role, spec screen tips, calm celebration card (confetti removed), skeletons after 300ms | Lead | ✅ PR 12 |
| 6.8 | Public product website separate from the dashboard (as Invaq's site), behind `site` flag: pre-rendered pages from `apps/web/src/site/`, dashboard at `/app` | Lead | ✅ PR 12 |
| 6.13 | Redeploy of PR 15 to kavach.vaquah.in; server updates via a read-only deploy key (no token on the server) | Lead | ✅ 5 Dec |
| 6.14 | Auto-deploy on merge (owner, 8 Dec): Deploy workflow on the self-hosted runner after green CI on main, forced-command SSH key on vaqard-ci only (`deploy/vaqard-deploy.sh`), health check | Lead | ✅ PR; owner turns on via OWNER_BABY_STEPS A4b |
| 6.9 | Go-live: Oracle Always Free (Mumbai) + Caddy, `kavach` A record at Hostinger, empty production vault, setup code | Lead | ✅ live at https://kavach.vaquah.in (5 Dec) |
| 6.10 | Email sign-in codes behind `email_otp`: password + 6-digit code on sign-up and new browsers, trusted browser 90 days, SMTP per install (Resend free tier for kavach.vaquah.in) | Lead | ✅ PR; Resend domain + key waiting on owner |
| 6.11 | Website polish: nav colours (dark mode), card hover, pricing cards without placeholder prices, closing CTA; new sign-in/setup screens | Lead | ✅ PR |
| 6.12 | Desktop, Android, iOS: installable web app (manifest scoped to `/app`, install button, /download steps) | Lead | ✅ PR; store builds need paid developer accounts (owner) |
| 7.0 | Pitch pack (owner, 5 Dec): deck v4 as editable PowerPoint + PDF (8 playbook slides + before/after appendix, speaker notes), pitch guide docx (pitch, demo script, final-round plan, judge Q&A, stack, technical depth), narrated demo video (4:32, 1080p, captions) recorded from a real run. Files in the project folder `kavach/` (not in git) | Pitch thread | ✅ |
| 7.1 | Final round (judge ask): load-aware search. FTS5 under low load; Haystack RAG (Gemini embeddings + BM25) with Upstash TTL cache under high load, behind `rag_search`. LLM guard harness for every Gemini call (scope, PII, injection, size cap, answer check, audit) | Lead | ✅ PR |
| 7.2 | **Finale change (judges):** Employee sees own docs, HR sees department; every list/search filtered; direct file links refused; one audit row per view/download, allowed or denied (`view_denied`/`download_denied`, `?outcome=` filter, scope on search rows) | Lead (API) | ✅ 8 tests in `test_access_audit.py` |
| 7.3 | Final-round change, web: file links `#/doc/<id>` + Copy link, refusal screen, audit Outcome column + filter, `docs/CHANGE_NOTE.md`, `access.test.ts` | Lead (kavach-01) | ✅ on harsh_branch, committed (tsc, vitest 32/32, vite build) |
| 7.4 | Demo bug (6 Dec): name-only search listed salary files in RAG mode. Relevance gate, out-of-scope name guard, per-install + per-user HMAC cache keys, signed cache values re-checked on read | Lead | ✅ PR; 5 tests in `test_rag.py` |
| 7.5 | Search re-check (Harsh, 10 Dec): users never pick the mode (admins only), auth + permission checked before any cache read/write, TTL always set (10 s to 1 h), cache key follows the index version so a re-indexed file never serves an old snippet; speed: injection filter linear (was quadratic), O(chunks) role gate in the Haystack store, no FTS run when RAG serves, Redis outage skipped for 30 s. Cold RAG at 16 concurrent 2.3 s → 0.55 s p50 (`apps/api/scripts/search_load.py`) | Lead | ✅ PR |
| 8.1 | Commercial hardening (Harsh, 6 Dec): one company + one master key per install (setup code required, key fingerprint bound at first start), one-time recovery key download + confirm, compulsory watermark on every view/download and type, Upstash → local Redis (private, encrypted values), email codes on when SMTP is set + admin test email, rate limits + body cap + headers (14 tests in `test_commercial.py`) | Lead | ✅ PR |
| 8.3 | Commercial roles (owner, 6 Dec): company-defined ladder (rank), no built-in admin (setup names the top role), permission matrix (doc.read/view/download/upload/retype/delete, upload.request, audit.read/export, people/roles/admin.manage) with guardrails, upload requests (employee uploads only when HR asks), people.manage by level + department | Lead | ✅ PR |
| 8.4 | Approval rules per level (owner, 6 Dec): actions a role holds can need a higher-level approval each time (Clerk uploads by default); Approvals page; set only from above. Also search (off by default) and per-person rules set at registration | Lead | ✅ PR 24 |
| 8.0 | Commercial production plan (owner, 6 Dec): hosting comparison (Oracle paid vs Hostinger vs Cloudflare Containers vs AWS/GCP), control plane + one cell per company, cross-platform access, costing on Oracle, new pricing incl. Enterprise Plus + Private Cloud, commercial gaps (billing, DPDP, CERT-In, SLAs, onboarding). Plan doc in the project; `costing/oracle_per_install.py` | Plan thread | ✅ plan updated 6 Dec; costing re-reviewed with every Harkeswanen cost, CI, edge cases and market (prices unchanged, ≥ 60% per customer, business ≥ 50% from ~25 customers); prices approved 6 Dec 21:47 with the new under-50 Starter (₹169/₹149 + ₹2,199) and the 50–200 plan renamed Basic; CI private mode behind repo variables (runbook); live 7 Dec: repo private, runner `vaqard-ci` (Always Free ARM64) + variables set |
| 8.2 | Control plane: pay-first provisioning on Oracle, wake gate (scale-to-zero), licence, renewal reminders, shutdown day 30, deletion day 90 | — | ⏳ next |
| 8.5 | Commercial feature shortlist (`docs/research/commercial-features-2026-12.md`): 11 ranked ideas (incl. screenshot block) beyond the built flags and the 7 Invaq ports | Lead | ✅ researched; owner picks what to build |
| 8.6 | Commercial features 1-4 (owner picked 1-4 + 11): decoy files + insider alerts (`insider_alerts`), 72-hour breach kit (`breach_kit`), leak tracer (`leak_tracer`), split recovery key (`split_recovery`); API + admin pages, 30 tests; built on PR 25 | Lead | ✅ PR 26 |
| 8.7 | Feature 11: native apps (Capacitor/Tauri) with screenshot protection per platform | Separate thread | 🔄 |
| 8.11 | Project doc set like Invaq (owner, 6 Dec): docs index, CONTRIBUTING, CHANGELOG, MONOREPO_LAYOUT, 15 ADRs (`docs/adr/`), DPDP data map, OWASP Top 10 review, OWNER_SETUP_GUIDE, FUTURE_UPDATES, PRICING, runbooks (release/rollback, backup/restore, key recovery, incident response), ARCHITECTURE refreshed; kept current as PRs merge | Docs thread | ✅ PR 28 |
| 8.8 | OWASP review follow-ups (6 Dec): CSP on app pages, admin two-factor (TOTP + backup codes, reset from above), cosign-signed images on ghcr.io + verified `deploy/update.sh`, uptime via a free outside monitor (hourly Action dropped: Actions minutes) | Lead | ✅ PR, push after Actions reset |
| 8.9 | No secrets on screen or in logs (Harsh, 6 Dec, after the demo video showed a password in the terminal): hidden password prompt in the recording tools and runbook, demo sign-in server-side, masked audit details, query-free access logs, no 422 echo | Lead | ✅ PR 29 |
| 8.12 | Website and README catch-up (owner, 6 Dec): prices from PRICING.md with a per-plan server fee (hidden until approved), company roles, compulsory watermark, Recovery Kit, insider alerts and breach kit pages, FAQ; README diagrams and settings; graphify refreshed | Docs thread | ✅ PR 28 |
| 8.13 | Docs follow-up after PRs 28, 30, 31: CHANGELOG, data map (control-plane records, backups), backup and key-recovery runbooks (nightly backups, passphrase kit), ADR 0006/0011 status, monorepo layout, docs index, README (control plane, layout, roadmap), graphify | Docs thread | ✅ PR |
| 8.14 | Website pricing published (owner approved 6 Dec 21:47): five plans with seat minimums, new under-50 Starter, Basic rename; compare table widened; contact-form id `small` (API in PR 34) | Docs thread | ✅ PR 33 |
| 8.15 | Docs as logs (owner, 6 Dec): every md time-stamped with a dated Log from git (`scripts/doc_log.py`); FUTURE_UPDATES next features; PRODUCTION_READINESS audit | Docs thread | ✅ PR 33 |
| 8.10 | Passphrase-sealed recovery kit (Harsh, 6 Dec): Argon2id + AES-256-GCM, confirm with the kit line, offline `open_kit.py` | Lead | ✅ PR |
| 8.11 | Security and ops gaps (Harsh, 6 Dec): ClamAV upload scan (fail closed), standalone off-server encrypted backups + audit checkpoint copies, restore drill script, Trivy + ZAP + ClamAV in CI, staging setup | Lead | ✅ PR |
| 6.5 | Provisioning runbook, email resets/invites, rate limits, legal pages, export/delete (LAUNCH_CHECKLIST.md) | Lead | ⏳ |
| 8.5 | Commercial rebrand: Kavach is a product of **Harkeswanen** (README, site footer, privacy, terms, disclosure); hackathon history kept as history | Lead | ✅ PR |
| 8.6 | Invaq features (owner approved all 7, 6 Dec), each behind a flag: `analytics` (in-app action tracking + Insights › Usage), `experiments` (website A/B tests), `contact_sales` (/contact form), `support` (Help and feedback form → support inbox), `email_invites` (invite, forgot-password and upload-request emails), `error_reports` (sentry-sdk → self-hosted GlitchTip, scrubbed), `data_requests` (DPDP export ZIP + erasure); `/api/health/ready` for uptime. Built from the 4 Dec gap review; Invaq repo itself still not reachable | Lead | ✅ PR 21 (14 API tests in `test_ops.py`, 4 web tests in `ops.test.ts`) |
| 8.7 | Product rename Kavach → **Vaqard** by Harkeswanen (owner, 6 Dec: everything, incl. domain). Done: visible text, emails, watermark, placeholder logos, docs, `VAQARD_*` settings accepted, live server on **vaqard.vaquah.in** (sender no-reply-vaqard@vaquah.in), `kavach` DNS record deleted | Lead | ✅ PR 21; ✅ identifiers renamed (package `vaqard`, `VAQARD_*` with `KAVACH_*` fallback, `@vaqard/*`, image, service; ADR-0023); ✅ PR 32; ✅ GitHub repo renamed to `Hetav-spam/vaqard` |
| 5.2 | Product track like Invaq: store builds (Play, App Store) of the installable app, BillDesk | Lead | ⏳ owner decides on developer accounts |
| 8.2 | Control plane (`control-plane/`, ADR 0016–0022): pay-first sign-up (Razorpay, UPI), GST invoices, Oracle provisioning per company, cell agent (licence, read-only, activity), scale-to-zero with office hours + 15-min warm-up, wake gate, after-hours credits (per started minute, monthly cap, 20/10/0% alerts, daily summary), Always on, renewal lifecycle (−30…+90, signed deletion certificate), PostgreSQL records DB with append-only ledgers, staff console (TOTP, roles, audit, Excel), self-hosted GlitchTip; UPI AutoPay renewals and nightly encrypted backups (ADR 0007); 58 tests on SQLite + PostgreSQL | Control-plane thread | ✅ PR; waiting on owner: gateway choice, Razorpay + Oracle accounts (OWNER_SETUP_GUIDE.md) |
| 8.16 | Pricing toggle discounts + Buy now (Harsh, 8 Dec): per-plan yearly discount (rounded down) and "Up to 12% off" badge; every plan card links to the control-plane checkout with plan + cycle (`CHECKOUT.live` false until cp is up, so "Get started" opens the contact form); Refund and About pages; control plane takes `?cycle=` and buyers outside India (GST code 96, IGST until an LUT); `docs/RAZORPAY_SETUP.md` 30 baby steps incl. international and the reviewer test account | Razorpay thread | ✅ PR; owner: Razorpay KYC, contact details, control plane live |
| 8.17 | Pricing redesign (Harsh, 10 Dec): one rule for every plan, base price for the first employees + a price per extra employee, non-overlapping ranges, yearly 10–18% off; 60–70% profit after fixed and variable costs from ~30 customers (`docs/PRICING.md`, costing script) | Billing thread | ✅ PR |
| 8.18 | Country price bands as Invaq (Harsh, 10 Dec): A/B/C/D, India in ₹, everyone else in USD (India price ÷ 88 × 2.5 / 1.75 / 1.25 / 1.0); website region picker; control plane stores country/currency, USD orders and invoices behind `CP_INTERNATIONAL` (off until Razorpay international) | Billing thread | ✅ PR |
| 8.19 | Price band by the buyer's real country, as Invaq (Harsh, 13 Dec): pricier band of company country and IP country (local IP database), band stored per company, website region from the billing server, no picker | Billing thread | ✅ PR |
| 8.20 | Go-live safety nets (Harsh, 13 Dec "go ahead"): nightly encrypted backups of the app and the billing server to Object Storage with restore drills, GlitchTip error reports on both, ZAP scan of a temporary staging install | Lead | ✅ PR 60 + scan record |
| 8.1 | Feature #11: native apps (Capacitor: Android, iOS, iPadOS; Tauri: Windows, macOS, Linux) with screenshot protection per platform; `screen_protect` flag: browser blur/print block, capture-attempt audit, admin "Where documents open"; CI builds all apps (`docs/runbooks/native-apps.md`) | Native apps thread | ✅ PR; Play release + device tests waiting (LAUNCH_CHECKLIST §6) |

## Decisions
- **6 Dec: control plane is its own package** (`control-plane/`, outside the pnpm workspace, own CI) so the seven open app PRs and the Vaqard rename are untouched. Read-only and activity tracking live in a cell agent in front of the app. Gateway: Razorpay proposed (owner to confirm vs BillDesk/Cashfree), behind one module. After-hours access = owner-managed email list until the app's permission matrix can sync it. Records DB: PostgreSQL with append-only credit ledger, lifecycle log and staff audit. Crash reports: self-hosted GlitchTip 6. Details: docs/adr/.
| 5.2 | Product track like Invaq: store builds (Play, App Store) of the installable app, Razorpay (replaces BillDesk, owner 6 Dec) | Lead | ⏳ owner decides on developer accounts |
| 8.1 | Feature #11: native apps (Capacitor: Android, iOS, iPadOS; Tauri: Windows, macOS, Linux) with screenshot protection per platform; `screen_protect` flag: browser blur/print block, capture-attempt audit, admin "Where documents open"; CI builds all apps (`docs/runbooks/native-apps.md`) | Native apps thread | ✅ PR; Play release + device tests waiting (LAUNCH_CHECKLIST §6) |

## Decisions
- **7 Dec: hosting.** Test company on the existing Always Free `kavach` instance; control plane on Always Free while testing; paying companies on Oracle PAYG, provisioned automatically on payment. Website stays on Oracle with the app (not Vercel) for now ([ONBOARDING_PLAN.md](ONBOARDING_PLAN.md)).
- **6 Dec (owner): payments move to Razorpay** (replaces BillDesk), set up later. Actions minutes ran out on 6 Dec; the repo was made public the same evening so CI runs free. No Fable model for this project.
- **6 Dec, owner: commercial product of Harkeswanen.** "2AM Coders" was the hackathon team; Harkeswanen is now the company that owns, sells and supports Kavach. Hackathon file names (decks, change note) stay as historical records.
- **6 Dec: admin two-factor is on by default (`KAVACH_ADMIN_2FA`, off only in demo installs)**, not behind `KAVACH_FEATURES`: it closes an OWASP review gap for the commercial product. Required for `admin.manage` or `roles.manage` (the role ladder can grant anything). Uptime uses a free outside monitor (UptimeRobot, 5-minute checks), not an hourly Action, because Actions minutes on the private repo ran out; images are signed keyless with cosign so no signing key needs guarding.
- **6 Dec (owner): commercial model = one server and one master key per company** (decision card). No public sign-up; Harkeswanen provisions each install with its own `KAVACH_SETUP_CODE`. Commercial guardrails (watermark, rate limits, setup lock, recovery key) are on by default, not behind `KAVACH_FEATURES`: the owner asked for them as compulsory. The `watermark` flag name is still accepted so old `.env` files start.
- **6 Dec: RAG cache = local Redis**, not Upstash: a `redis` container per install on an internal Docker network, password generated by keygen into `secrets/`, nothing persisted, values sealed with AES-256-GCM under a key derived from the master key.
- **10 Dec, search cache:** the cache key now uses an in-process index version (random per start, bumped on every index/forget) instead of the chunk count, so an edited file with the same chunk count can't serve a stale snippet and search no longer counts rows. Every entry's TTL is clamped to 10 s .. 1 h. `RagSearch.search` refuses a user without `doc.read` itself, before touching the cache, as a second gate behind the endpoint.
- **6 Dec, RAG cache + relevance:** cache entries are never shared between people (key = HMAC under a per-install key of user + role + scope + visible-file set + index size + masked query); values are signed and re-authorised on read. A file is listed only on a word match or cosine ≥ 0.72 (tunable); a query naming someone outside scope gets word matches only and no AI answer.
- **6 Dec: roles and permissions are on by default (owner: commercial product).** Not behind `KAVACH_FEATURES`, like the 5 Dec access change: it replaces the old fixed roles instead of adding a path. `roles_ui` stays only so existing env values parse. Upload requests replace the 5 Dec employee-upload switch. Older installs upgrade once so each role keeps exactly its old access.
- **6 Dec (owner): native apps, not installable web apps.** Capacitor for Android/iOS/iPadOS, Tauri for desktop, both bundling `apps/web`; first start asks for the company address (one install per company). App ID `com.vaqard.app`, name Vaqard. Apple builds compile but wait for the Apple account (after revenue). Screenshot protection uses the strongest method per platform (banking-app secure layer on iOS); the server tells apps from browsers by Origin for "Where documents open", stated as policy, not attestation.
- **6 Dec (owner: "choose the best"): commercial hosting = Oracle Cloud with scale-to-zero.** Starter/Business servers stop when idle and outside office hours (Oracle stops compute billing for stopped VMs) and wake through a gate that never sees data; Enterprise always on. Prices set for ≥ 56% worst-case profit after every cost incl. AI. AI: local embeddings + small local classifier; cloud answers off by default, opt-in: Gemini 3.5 Flash-Lite primary, Ollama Cloud gemma4 fallback (Hydrogen 5x/3x the price; 3.1 Flash-Lite retires May 2027). Unrenewed plans: read-only after 7 days, stopped day 30, deleted day 90. Master key goes to the owner once at setup (PR 25); Harkeswanen holds none. Earlier text: Recommended Oracle Cloud Pay As You Go, one Arm VM per company in its own compartment (Mumbai, backups in Hyderabad), plus a Harkeswanen control plane for sign-up, provisioning, licence, billing and updates. Cloudflare Containers rejected (temporary disk, key would sit with Cloudflare, no India pinning). No infra change until the owner chooses.
- **5 Dec finale change, on by default (owner):** the access audit is the requested core behaviour, so it is not behind a `KAVACH_FEATURES` flag (an exception to the CLAUDE.md rule). Outcome lives in the existing `action`/`detail` fields; the audit table and hash chain are unchanged. Two sessions work on `harsh_branch` only, split by files (API+docs / web).
- **Backend in Python (FastAPI)**, not TypeScript like Invaq: the deck promises Tesseract + PyMuPDF; Python has the best
  bindings. Monorepo shape, docs and CI style follow Invaq.
- **Post-quantum, stated precisely**: ML-KEM-768 + X25519 hybrid for key wrapping, ML-DSA-65 for audit checkpoints,
  SHA3-256 hashing; AES-256-GCM stays for file contents. Not in the submitted deck: mention when asked.
- **AI via Ollama Cloud** (owner's Mac can't run models); same Ollama `/api/chat` API, so a local Ollama also works.
  Rules classify all samples, so AI is never on the critical path.
- **Finale: laptop demo.** Hostinger shared hosting can't run Docker/Python; Render free tier loses files.
- **Product hosting (5 Dec, owner: ≤ ₹100/month)**: Oracle Cloud Always Free ARM VM running the same compose file +
  Caddy (Let's Encrypt) on kavach.vaquah.in → ₹0/month. DNS stays at Hostinger (one A record): a Cloudflare Tunnel
  would need the whole vaquah.in zone on Cloudflare. Owner chose an empty production vault with prices hidden;
  setup is locked by `KAVACH_SETUP_CODE`. Runbook: docs/runbooks/deploy.md. Waiting on owner's Oracle account + DNS.
- **5 Dec (final round): RAG framework = Haystack.** Kavach needs a small production pipeline with hybrid search and
  metadata filters applied before scoring (the role gate), not a parser (RAGFlow: we already OCR), a connector hub
  (LlamaIndex) or a relationship graph (LightRAG). Haystack's in-memory store + BM25/embedding retrievers + RRF joiner
  fit one container; Gemini (owner's key) for embeddings and the answer, called through our own guarded component.
  "High load" = uploads in OCR ≥ 2 or concurrent searches ≥ 8 (env-configurable). Owner asked for a leak-guard harness
  on everything sent to the LLM: `llm_guard.py`.
- **4 Dec (owner): one install per company** (not a shared multi-company app). Each customer gets their own server;
  prices must leave **≥ 50% profit after that customer's server costs** (replaces the 40% target for this model).
  Production installs start empty: first-run setup creates the company and first admin; demo data only with
  `KAVACH_SEED_DEMO=1`. Gap review vs Invaq: `docs/research/invaq-gap-review-2026-12.md`.
- **5 Dec: email OTP, truthfully named.** Password plus an emailed code on sign-up and new browsers ("email sign-in
  code"), not "passwordless" and not full MFA. Sender changed by the owner on 6 Dec to `no-reply-kavach@vaquah.in` (root domain in Resend, only Resend's DKIM/`send`/`rsend` records; root mail untouched). Was: Kavach's own subdomain, never
  the root vaquah.in, which is used by something else. SMTP is a setting, so each company install can use its own.
- **6 Dec (owner): downloads become native apps** (Capacitor for Android/iOS/iPadOS, Tauri for macOS/Windows/Linux) with screenshot protection per platform (`docs/research/commercial-features-2026-12.md` #11). Google Play account exists; Apple account after first revenue, so iOS/iPadOS/macOS ship then. Replaces the decision below.
- **5 Dec: apps = installable web app first.** One codebase, instant updates, ₹0. Store listings need Google Play
  ($25 once) and Apple ($99/year) accounts: owner's call before any wrapper is built.
- **No paid services.** Base images from `mirror.gcr.io` to avoid Docker Hub pull limits on venue Wi-Fi.
- Finale features are **off by default** in the code. Deck v3/v4 (owner's choice) presents them as built and switchable; the guide says to switch on only `proofs_page,access_view,id_masking,guide` for the first round and show the others' tests if asked.
- **5 Dec: AI provider is a setting** (`KAVACH_AI_PROVIDER`): Gemini for the hosted product, Ollama for the finale (playbook rule).
- Sample company "Orion BPO Services (fictional)"; all people invented.

<!-- doc-log:start -->
## Log

- 2026-12-13 14:52 IST · Security headers from the ZAP scan: CORP, no Via (#62)
- 2026-12-13 14:15 IST · Docs: staging ZAP scan record, billing backup and link rotation (#61)
- 2026-12-13 04:17 IST · Billing server: nightly encrypted backup, crash reports fix, GlitchTip without Valkey (#60)
- 2026-12-13 03:19 IST · Price band by the buyer's real country, as Invaq (#59)
- 2026-12-13 02:31 IST · Search: permission check before the cache, bounded TTL, faster RAG under load (#58)
- 2026-12-10 12:44 IST · Country price bands as Invaq: A/B/C/D, USD outside India behind CP_INTERNATIONAL
- 2026-12-10 12:29 IST · Pricing: website, docs and costing for the one-rule plans
- 2026-12-08 22:33 IST · Pricing: yearly discount badges, Buy now to the Razorpay checkout, Razorpay setup guide
- 2026-12-08 09:04 IST · Auto-deploy vaqard.vaquah.in after green CI on main
- 2026-12-07 23:21 IST · Docs: CI runner live on vaqard-ci, private-mode variables set
- 2026-12-07 20:46 IST · Docs: onboarding and hosting plan (test company on Always Free, paying companies provisioned on sign-up, site stays on Oracle)
- 2026-12-07 03:52 IST · Close security and ops gaps: malware scan, off-server backups, restore drill, CI scans, staging
- 2026-12-07 03:46 IST · Approved prices: under-50 Starter, Basic rename, costing re-check, CI private mode (#34)
- 2026-12-07 03:35 IST · Docs: time-stamp every md, production-readiness audit, next features
- 2026-12-07 03:30 IST · Website: publish the approved prices with seat minimums; docs follow-up for PR 32
- 2026-12-07 03:28 IST · Point repo URLs at Hetav-spam/vaqard after the repo rename
- 2026-12-07 03:08 IST · Docs: follow-up for PRs 28, 30 and 31 (control plane, passphrase kit)
- 2026-12-07 03:07 IST · Rename code identifiers to Vaqard (package, settings, workspace packages, image, service)
- 2026-12-07 02:48 IST · Recovery kit sealed with an admin passphrase; deterministic vault test
- 2026-12-07 02:43 IST · Website, README diagrams and graphify brought up to date with the commercial release
- 2026-12-07 02:36 IST · No secrets on screen or in logs
- 2026-12-07 02:35 IST · Control plane: staff set up their authenticator in the browser from an emailed link
- 2026-12-07 02:10 IST · Control plane: nightly encrypted backups of company servers [skip ci]
- 2026-12-06 23:41 IST · Docs: sync with merged PRs 22-26, cross-links, Razorpay replaces BillDesk
- 2026-12-06 23:41 IST · Uptime: drop the hourly Action for a free outside monitor (Actions minutes)
- 2026-12-06 23:32 IST · Control plane: pay-first provisioning, scale-to-zero wake gate, renewal lifecycle, staff console
- 2026-12-06 22:52 IST · Docs: Vaqard domain live, kavach record removed
- 2026-12-06 22:52 IST · Admin pages for alerts, breach kit, leak tracer and split recovery; docs and checklists
- 2026-12-06 22:52 IST · Native apps with screenshot protection (feature #11)
- 2026-12-06 22:39 IST · Approval rules: search (off by default) and per-person rules set from above
- 2026-12-06 22:36 IST · Commercial features ported from Invaq, each behind a flag
- 2026-12-06 22:32 IST · Docs: native apps on every platform, best screenshot protection per platform
- 2026-12-06 22:22 IST · Docs: add screenshot block to the feature shortlist, per platform
- 2026-12-06 22:17 IST · Docs: ranked shortlist of standout commercial features
- 2026-12-06 21:46 IST · Email sender: no-reply-kavach@vaquah.in (Resend domain + Hostinger records added)
- 2026-12-06 21:44 IST · Approval rules per level: actions that need a higher-level approval each time
- 2026-12-06 21:31 IST · Drop the Recovery Kit copy: one implementation lives in PR 25
- 2026-12-06 21:30 IST · Recovery Kit: master key handed to the setup owner once; plan update (Oracle scale-to-zero, AI stack, lifecycle, prices)
- 2026-12-06 21:26 IST · Commercial hardening: one company and key per install, compulsory watermark, local Redis, guardrails
- 2026-12-06 21:25 IST · Company-defined roles and permissions, upload requests
- 2026-12-06 21:14 IST · Search: scope RAG cache per install and user, add relevance and out-of-scope guards
- 2026-12-06 21:13 IST · Docs: commercial production plan logged; Oracle per-install costing model
- 2026-12-06 21:10 IST · Rebrand: Kavach is a product of Harkeswanen
- 2026-12-05 13:10 IST · Final-round change: role-based access with a per-access audit log
- 2026-12-05 12:58 IST · Docs: finale pitch pack (deck v4, pitch guide, demo video) (#17)
- 2026-12-05 12:52 IST · Docs: server updates use a read-only deploy key (#16)
- 2026-12-05 12:48 IST · Load-aware search: Haystack RAG + Upstash cache under high load, LLM guard harness (#18)
- 2026-12-05 07:18 IST · Email sign-in codes, website polish, installable app (#15)
- 2026-12-05 05:52 IST · Deploy kit for kavach.vaquah.in; setup code; prices hidden; new README (#14)
- 2026-12-05 05:42 IST · Armour design, guide and public website (#12)
- 2026-12-05 04:14 IST · Pricing for one install per company at >= 50% profit after its own server
- 2026-12-05 03:39 IST · Production accounts, demo-only mode, Invaq CI safety nets
- 2026-12-05 02:50 IST · Finale extras behind flags: live security proofs, who opened my file, Aadhaar/PAN masking
- 2026-12-05 02:28 IST · AI provider switch: Gemini for the product, Ollama kept for the finale
- 2026-12-05 02:18 IST · Kavach v1: encrypted document vault with OCR search (#1)
<!-- /doc-log:end -->
