# Kavach vs Invaq: production gap review (4 Dec 2026)

<!-- doc-log:updated -->_Last updated 2026-12-13 14:52 IST. Dated history in the Log at the end._<!-- /doc-log:updated -->

Owner feedback (4 Dec, 21:56 UTC): "We don't have to build a prototype, we need to build the actual production
application" and "you haven't gone through Invaq's repo thoroughly". This file compares Kavach with the Invaq repo
(`sai-ac-services-micro-app` at PR #126) area by area and lists what Kavach needs to match it.

## What Invaq is, in one paragraph
A multi-tenant SaaS: anyone signs up (Google, Apple or a 6-digit code sent by email), gets a tenant, and works in an
Expo app that ships to Android, iOS and the web. A Tauri shell ships the same UI to desktops. A Hono API on Cloudflare
Workers holds money and security state: entitlements, quotas, coupons, webhooks, account export and deletion, rate
limits and AI failover. Everything is documented as ADRs, runbooks, security reviews, a 1,000-line launch checklist and
an owner setup guide. Separate workflows cover CI, CodeQL, the dependency audit, web deploy, mobile build, preview and
OTA updates, desktop release, Firestore rules, lifecycle emails and the AI accuracy eval.

## Gap table

| Area | Invaq | Kavach today | Gap |
|---|---|---|---|
| **Tenancy** | Tenant per sign-up; member roles owner/admin/staff; tenant id never from the request body | One company per install | **Owner decision 4 Dec: keep one install per company** (each customer's own server), priced for ≥ 50% profit after server cost. Needs a provisioning runbook instead of tenants |
| **Sign-in** | Google, Apple, email one-time code (Resend, HMAC-stored, 5 tries, per-IP and per-email limits, disposable-domain block), no account enumeration | Username + password; lockout after 5 failures (this branch) | Email identity, email OTP and password reset by email, invites by email |
| **Accounts** | In-app account deletion (store policy), data export, re-auth for destructive actions | None | Export + delete (DPDP DSR, Play policy) |
| **Billing** | `packages/billing`: plans, periods, features, coupons (owner-only), trial ledger; Razorpay (web/desktop) + RevenueCat (stores); signed webhooks, re-fetch state, idempotent events; one entitlement record; seat counts | Pricing research only | Plans, seat limits, trial, checkout (BillDesk when ready; same adapter shape), webhooks, coupons, entitlement gate on the API |
| **Rate limits / idempotency** | Upstash Redis per user + per IP, hashed truncated IPs, fail-open | Login lockout only | Per-route limits (login, upload, search, OTP) |
| **AI** | Own adapters, failover between providers, prompt-injection tests, accuracy eval workflow, redacted traces | Provider switch (Gemini / Ollama / none), rules first | Failover + injection tests + small eval set |
| **Apps** | Expo (Android/iOS/web), Tauri 2 desktop, EAS build/submit/OTA, desktop release + publish workflows, store listing + screenshot brief | React web only | Expo app + Tauri shell + release workflows (planned task 5.2) |
| **Legal / compliance** | Privacy, terms, refund, cookies, DSR form; consent record; ADR-0013 data map (DPDP/GDPR/CCPA); LEGAL_DECISIONS, LEGAL_VERIFICATION | SECURITY_NOTE only | Legal pages, consent, DPDP data map, retention policy page |
| **Observability** | Sentry (PII scrubbed), PostHog (consent-gated, flags, experiments), uptime worker, lifecycle emails, bug report + feedback, contact sales | Logs only | Error reporting, uptime check, in-app feedback, contact sales |
| **CI/CD + security** | ci + CodeQL + `pnpm audit` + Dependabot + gitleaks + ZAP; actions pinned to SHAs; deploy needs owner approval (GitHub Environment `prod`) | One `ci.yml` (tests + Docker build) | CodeQL, audit, Dependabot, gitleaks, pinned actions, deploy workflow |
| **Docs** | ARCHITECTURE (mermaid), MONOREPO_LAYOUT, 13 ADRs, OWNER_SETUP_GUIDE, LAUNCH_CHECKLIST (owner rule), FUTURE_UPDATES, runbooks (release, deploy, uptime, retention, payments), security reviews (OWASP, hardening, ZAP triage), store docs, costing model | ARCHITECTURE, API, SECURITY_NOTE, finale docs, 1 runbook | ADRs, launch checklist, owner setup guide, OWASP review, runbooks |
| **Repo rules** | `.claude/settings.json` enables Ponytail | Missing | Add (same file) |
| **Packages** | `packages/core`, `billing`, `config` shared across apps | Web types hand-written in `api.ts` | Shared API types once the Expo app exists |

## What Kavach already does better (keep)
Per-file AES-256-GCM with a post-quantum hybrid key wrap, OCR inside scans, role scope applied in SQL before ranking,
an append-only hash-chained audit log with signed checkpoints, Aadhaar/PAN masking, and a live security proof page.
Invaq encrypts fields; Kavach encrypts whole files. Both stay.

## Order of work (recommended)
1. **Now, without touching the finale demo:** production accounts (first-run setup, people admin, temporary
   passwords, lockout, sign out everywhere; demo data only in demo mode), CodeQL + audit + Dependabot + gitleaks,
   Ponytail settings, LAUNCH_CHECKLIST, ADRs 0001–0006, OWASP review.
2. **After the finale (5 Dec):** per-company provisioning runbook + pricing redo (≥ 50% after server cost); email for
   resets and invites (Resend); rate limits; export and deletion; legal pages; Sentry + uptime.
3. **Billing:** plans/seats/trial on the API, BillDesk adapter when the owner's account is live (Razorpay-style shape),
   RevenueCat for store builds.
4. **Apps:** Expo (Android/iOS/web) + Tauri, EAS + desktop release workflows, Play internal testing (owner confirms
   before submission).
5. **Hosting:** Oracle Cloud Always Free + Cloudflare Tunnel (MASTER_PLAN decision), deploy workflow with approval.

<!-- doc-log:start -->
## Log

- 2026-12-13 14:52 IST · Security headers from the ZAP scan: CORP, no Via (#62)
- 2026-12-13 14:15 IST · Docs: staging ZAP scan record, billing backup and link rotation (#61)
- 2026-12-13 04:17 IST · Billing server: nightly encrypted backup, crash reports fix, GlitchTip without Valkey (#60)
- 2026-12-13 03:19 IST · Price band by the buyer's real country, as Invaq (#59)
- 2026-12-13 02:31 IST · Search: permission check before the cache, bounded TTL, faster RAG under load (#58)
- 2026-12-07 03:35 IST · Docs: time-stamp every md, production-readiness audit, next features
- 2026-12-05 03:39 IST · Production accounts, demo-only mode, Invaq CI safety nets
<!-- /doc-log:end -->
