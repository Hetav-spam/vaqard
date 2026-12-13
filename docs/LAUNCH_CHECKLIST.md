# Launch checklist: everything before Kavach goes to a paying company

<!-- doc-log:updated -->_Last updated 2026-12-13 14:59 IST. Dated history in the Log at the end._<!-- /doc-log:updated -->

Owner rule (from Invaq): every PR that creates something to do before production adds it here; tick an item only when
it is done and verified. The finale (5 Dec) has its own list: [FINALE_CHECKLIST.md](FINALE_CHECKLIST.md).

Model (owner, 4 Dec): **one install per company**, priced for ≥ 50% profit after that company's server costs.

## 1. Accounts and access
- [x] No default accounts in production: a fresh install shows first-time setup (company + first admin)
- [ ] vaqard.vaquah.in carries finale demo accounts (emp.riya, emp.arjun, hr.ops, hr.fin, admin2; shared password) and 10 fictional samples: deactivate the accounts after the finale, and reset the vault before a real company uses it
- [x] Admin People page: employees, accounts, roles, deactivate, reset password (temporary, must change)
- [x] Company-defined role ladder and permission matrix (Roles and permissions page; `test_roles_permissions.py`); employees upload only on an HR upload request
- [ ] kavach.vaquah.in: after deploying the roles PR, check the live roles upgraded (Roles and permissions page shows Employee, HR, Admin with view/download ticked) and the old employee-upload switch is gone
- [x] Password policy (≥ 10 chars, not the username), Argon2id, lockout after 5 failures for 15 min
- [x] Sessions end on password change, reset, deactivation, role change and "sign out everywhere"
- [x] Email for password reset and invites (`email_invites` flag, `test_ops.py`)
- [ ] Turn on `email_invites` per install: set `VAQARD_PUBLIC_URL` (the install's https address) and SMTP
- [x] Upload-request email (`email_invites`): the employee's active accounts with an email get the request and a link to Upload (`test_ops.py`)
- [ ] Support inbox: create the Harkeswanen support and sales mailboxes, set `VAQARD_SUPPORT_EMAIL` / `VAQARD_SALES_EMAIL`, turn on `support` (every install) and `contact_sales` (the website install only)
- [ ] GlitchTip: stand it up (production plan thread), create one project per install, set `VAQARD_SENTRY_DSN`, turn on `error_reports`; add an uptime monitor on `https://<install>/api/health/ready` (13 Dec: GlitchTip runs at errors.vaqard.vaquah.in; vaqard.vaquah.in reports to it, test event received; billing server reports too since 13 Dec 04:20 IST, test event sent; uptime monitors on `vaqard.vaquah.in/api/health/ready` and `cp.vaqard.vaquah.in/healthz` every 60 s, both up; alerts need
  a GlitchTip owner account and GlitchTip email settings)
- [ ] Decide `analytics` (usage tracking) per customer and mention it in their DPA; `experiments` only on the website install
- [ ] Data requests: legal review of the erasure wording and of which HR records must be kept despite a request (payroll, tax)
- [ ] Merge the per-form caps in `quota.py` with PR 25's rate limiter once both are on main
- [x] Email sign-in code on sign-up and new browsers (`email_otp` flag, SMTP per install; `test_email_otp.py`)
- [x] Email sender `no-reply-vaqard@vaquah.in` (was no-reply-kavach before the rename): `vaquah.in` added to Resend and its DKIM/SPF/MX/return-path records added at Hostinger (6 Dec)
- [ ] vaqard.vaquah.in email codes: create a sending-only Resend key for `vaquah.in`, put it in `/opt/kavach/.env` as `VAQARD_SMTP_PASSWORD` (owner types it) with `VAQARD_SMTP_HOST=smtp.resend.com`, `VAQARD_SMTP_USER=resend`, `VAQARD_SMTP_FROM=Vaqard <no-reply-vaqard@vaquah.in>`, add the admin's email in People, restart, send a test email
- [x] Two-factor sign-in (authenticator app, TOTP) required for admins (`admin.manage` or `roles.manage`), optional for everyone else; 10 one-time backup codes; a manager above resets a lost phone (`test_two_factor.py`). `VAQARD_ADMIN_2FA=0` turns the requirement off (demo installs default to off)
- [ ] vaqard.vaquah.in: after deploying, the admin scans the QR code with an authenticator app at next sign-in and saves the backup codes offline
- [x] Per-IP rate limits on login, codes, setup and all API calls; per-user limits on upload, search, view/download (`ratelimit.py`, `test_commercial.py`)
- [x] No public sign-up: setup needs `VAQARD_SETUP_CODE` (12+ characters); a different master key cannot start an existing vault
- [x] Recovery key step after setup (download once, confirm last 8 characters, never shown again); the single-file kit is sealed with a passphrase the admin chooses (`vaqard/kit.py`, `scripts/open_kit.py`)
- [ ] Restore drill once with a passphrase kit: `python scripts/open_kit.py kit.txt > secrets/master_key` on a fresh server, then start with the /data backup
- [ ] vaqard.vaquah.in: after deploying this release the admin sees the recovery key step once; download it there, then confirm
- [ ] Each install: `VAQARD_SETUP_CODE` of 12+ characters in `/opt/kavach/.env` before first start (provisioning)


## 2. Data protection and compliance (DPDP Act 2023)
- [ ] Privacy policy, terms, refund policy, cookie notice pages (Invaq `apps/site` pattern); lawyer review
- [ ] Data processing agreement template for customer companies (Kavach is their processor)
- [ ] Data map + retention policy (what, where, how long), as Invaq ADR-0013: data map written ([compliance/DATA_MAP.md](compliance/DATA_MAP.md)); retention policy page still open
- [x] Employee data export (ZIP) and erasure (crypto-shred) on request, built behind `data_requests` (`vaqard/dsr.py`); turning it on per install waits on the legal review in §1
- [ ] Master key escrow procedure per customer (lost key = lost data): runbook + owner sign-off
- [x] Encrypted off-site backups for standalone installs: `cellagent.backup push` (AES-256-GCM, key from the master key, bound to `BACKUP_ID`) to a write-only Object Storage link, with a copy of the signed audit checkpoints; nightly systemd timer (`deploy/docker-compose.backup.yml`, `deploy/systemd/`)
- [x] vaqard.vaquah.in backups: bucket `vaqard-backups` + retention rule + write-only pre-authenticated request, `BACKUP_PAR_URL` in `/opt/kavach/.env`, install the timer, run once ([runbooks/backup-and-restore.md](runbooks/backup-and-restore.md)) (done 13 Dec: nightly timer on, first backup uploaded)
- [x] Restore drill script: `deploy/restore-drill.sh BACKUP.vbk CHECKPOINTS.json` (decrypts every document, verifies the audit chain, compares with the off-server checkpoint copy; `scripts/verify_restore.py`, `test_restore_drill.py`)
- [x] First restore drill done (date, time taken): 13 Dec 2026 03:35 IST, 2 s for vaqard.vaquah.in (10 of 10 documents decrypt, audit chain of 220 entries verified)

- [ ] Breach kit (`breach_kit`): a lawyer reviews the Word templates (Board intimation, 72-hour report, per-person notice, CERT-In fields) before a customer relies on them
- [ ] Insider alerts (`insider_alerts`): each install sets office hours/time zone if not IST Mon-Sat, gives admins an email so alerts reach them, and plants at least one decoy file after go-live
- [ ] Split recovery key (`split_recovery`): owner decides whether it is on for customers; the runbook explains how to rebuild the key from shares (`scripts/recover_key.py`) and a restore drill is done once with shares

## 3. Per-company server
- [x] Server per customer priced: Hostinger KVM 1/2/4 by tier, platform fee ₹2,699 (Starter, Business), ≥ 50% worst case (pricing §0)
- [ ] Owner confirms the platform fee and India-only hosting
- [x] Provisioning runbook: [docs/runbooks/deploy.md](runbooks/deploy.md) (Oracle Always Free, Caddy HTTPS, Hostinger A record, setup code)
- [x] vaqard.vaquah.in live (5 Dec): Oracle Always Free server, `vaqard` A record at Hostinger, Caddy HTTPS (Let's Encrypt, HSTS)
- [ ] First admin created at /app with the setup code (owner)
- [x] GitHub token `REPLACE_WITH_READ_ONLY_TOKEN` deleted on GitHub (6 Dec, via Chrome; still to do: delete `/opt/kavach-bootstrap.sh` on the server, a copy is in the instance user-data and `/opt/kavach-bootstrap.sh`, delete that file too); updates now use the read-only deploy key (added 5 Dec)
- [ ] Server master key `/opt/kavach/secrets/master_key` backed up offline (owner)
- [ ] Reserve the public IP in Oracle (it is ephemeral now: a stop/start can change it, then the A record must change)
- [ ] `VAQARD_SEED_DEMO=0`, `VAQARD_FEATURES` chosen per plan, `VAQARD_CORS_ORIGINS` unset (watermark is now always on; email codes switch on by themselves once `VAQARD_SMTP_HOST` and `VAQARD_SMTP_FROM` are set)
- [ ] Website (`site` flag): prices approved and published (6 Dec: Starter, Basic, Business, Enterprise, Enterprise Plus with seat minimums); still open: a lawyer reviews Privacy and Terms, and a real security contact address replaces "your Kavach contact or vaquah.in" on the disclosure page
- [ ] Decide whether `guide` is on for customers (tour, Guide drawer, checklist, vault health); it adds two once-a-day audit entries per user (`verify`, `access_view`)
- [ ] Uptime check per install with a free outside monitor (owner creates the account): UptimeRobot free plan, HTTP(S) monitor on `https://<host>/api/health` every 5 minutes, expect status 200 and keyword `"ok":true`, email alert to the owner. No GitHub Actions minutes used (hourly Action dropped 6 Dec, minutes ran out)
- [ ] Error reporting (Sentry, PII scrubbed)
- [x] Signed images: `release.yml` builds on every push to main, pushes `ghcr.io/hetav-spam/vaqard` (`:main`, `:sha-…`) with SBOM and provenance, signs with cosign (keyless, GitHub OIDC); `deploy/update.sh` verifies the signature and runs only that digest
- [ ] Each server: install cosign, `docker login ghcr.io` with a token that can only read packages (owner creates it), then switch updates from `git pull` + `--build` to `sudo sh deploy/update.sh`
- [ ] Update procedure (pull image, migrate, roll back) tested on a staging install

## 4. Billing
- [x] Control plane built (`control-plane/`, ADR 0016–0021): pay first then provision, renewal reminders −30/−14/−7/−3/−1, grace 7 days, read-only to day 30, stop day 30, delete day 90 with a signed certificate; wake gate; after-hours credits; Always on; staff console
- [x] Gateway: Razorpay (owner, 6 Dec)
- [ ] Open the Harkeswanen merchant account (KYC)
- [ ] Razorpay end to end with live keys (owner, 10 Dec: no test-mode run): sign-up → one small real payment → server ready email → refund it from the Razorpay dashboard
- [ ] Google sign-up: OAuth client (Web application) in Google Cloud with redirect `https://cp.vaqard.vaquah.in/auth/google/callback`, consent screen published; `CP_GOOGLE_CLIENT_ID` / `CP_GOOGLE_CLIENT_SECRET` in the billing server's control.env, restart
- [ ] Razorpay webhook `/webhooks/razorpay` with `payment.captured`, `order.paid`, `payment.failed` and a secret
- [ ] Oracle Pay As You Go tenancy: compartment `vaqard-companies`, VCN/subnet (80/443 only), OCI DNS zone `vault.vaqard.vaquah.in` delegated from Hostinger by NS records, provisioner user with the least-privilege policy (runbook control-plane.md §1)
- [ ] Measure VM wake time on Oracle Mumbai (target < 60 s) and confirm whether reserved public IPs are billed
- [ ] Control-plane server: deploy compose (web, worker, PostgreSQL, GlitchTip, Caddy), signing key backed up offline, first staff owner with TOTP, nightly encrypted `pg_dump` to Object Storage (Hyderabad) + restore drill
- [x] Billing server nightly backup on (timer 02:00 IST), first backup uploaded and restore drill passed (13 Dec, 5 s)
- [x] App backup upload link replaced after it showed in the server log (old link deleted, 13 Dec); logs no longer print it
- [ ] Billing server backup: copy `control-plane/deploy/secrets/backup_key` to the encrypted USB with the signing key (lost key = unreadable backups)
- [ ] GHCR images published by tagging a release (`release-images.yml`, arm64); packages:read token for company servers
- [ ] Seller details for GST invoices (legal name, GSTIN, state code, address); SAC 998315 checked by the accountant
- [ ] Alembic migrations for the records database before the first schema change after launch
- [ ] App follow-ups after the rename: banner from `/_cell/status`, after-hours permission synced from the permission matrix, cloud-AI admin switch + Gemini → Ollama fallback in the app
- [x] Nightly encrypted backups of each company server built (ADR 0022; deleted on day 90)
- [ ] Backup bucket `vaqard-backups` in Hyderabad + policy + `CP_OCI_BACKUP_*` set (runbook control-plane.md §5), then one restore drill on a test company
- [x] Recovery Kit merged (PR 25, ADR-0006): the owner holds the master key, which a backup restore needs
- [x] UPI AutoPay renewals built (Razorpay Subscriptions; mandate re-approval when the amount changes; hand renewal cancels the mandate)
- [ ] Enable Subscriptions on the Razorpay account and add the `subscription.*` webhook events (authenticated, activated, charged, pending, halted, cancelled, completed)
- [x] Owner approved the 6 Dec prices (21:47) and added Starter for under 50 (₹169/₹149 + ₹2,199, at least 10 billed); the 50–200 plan is now Basic (key `starter` kept)
- [x] Owner approved the 10 Dec redesign: one rule for every plan (base price for the first employees + a price per extra employee), ranges 10–49 / 50–149 / 150–499 / 500–1,499 / 1,500–10,000, yearly 10–18% off (docs/PRICING.md)
- [ ] Country price bands (A/B/C/D, USD outside India): enable Razorpay international payments and USD on the account, then set `CP_INTERNATIONAL=1` in control.env and run one small USD payment + refund
- [ ] Buyer country from IP: after deploying the billing server, check `https://cp.vaqard.vaquah.in/prices/region` answers `{"region": "IN"}` from an Indian connection and band A through a US VPN (the IP database comes with the Docker build; the server log says "IP country database missing" if not). Redeploy now and then to refresh it
- [x] Website shows the approved plans (Starter, Basic, Business, Enterprise, Enterprise Plus) and flips `PRICING.published` (PR 33)
- [ ] Website and order form say "billed for at least 50 / 75 / 300 / 1,500 employees" (website done in PR 33, with Starter's 10); seat adds pro-rata, removals at renewal; refund is first purchase only
- [x] CI private mode built behind repo variables (`CI_MODE`, `LINUX_RUNNER`); off while public
- [x] Repo private; self-hosted runner `vaqard-ci` (Oracle Always Free, ARM64, label `kavach-linux`) registered as a service; `CI_MODE=private` and `LINUX_RUNNER=kavach-linux` set (7 Dec)
- [ ] Plans and seat limits enforced by the API (Invaq `packages/billing` pattern)
- [x] Razorpay checkout + signed webhook (owner, 6 Dec: Razorpay replaces BillDesk); invoices with GST (built in the control plane, PR 30)
- [x] Website plan cards link to the checkout (`CHECKOUT` in `apps/web/src/site/content.ts`); yearly discount per plan and "Up to 12% off" on the toggle; Refund and About pages (8 Dec)
- [ ] Public contact details (support email, phone, business address) on the Contact page and footer, needed for Razorpay's website check ([RAZORPAY_SETUP.md](RAZORPAY_SETUP.md) step 3)
- [ ] Billing server stage 1 on `vaqard-cp` with `cp-setup.sh` (test keys), A records `cp.vaqard` + `errors.vaqard`, webhook, signing key backed up (OWNER_BABY_STEPS B5 quick path)
- [ ] Flip `CHECKOUT.live` to true once cp.vaqard.vaquah.in takes test payments ([RAZORPAY_SETUP.md](RAZORPAY_SETUP.md) step 28)
- [ ] International cards activated, purpose code + HS code 85238020 set; LUT filed, then foreign invoices switched to 0% IGST ([RAZORPAY_SETUP.md](RAZORPAY_SETUP.md) Part 4)
- [ ] Razorpay sample invoice PDF for the website check (control-plane invoice, fictional buyer, real seller details)
- [ ] Leads to the staff console: same random secret as `CP_LEADS_SECRET` (control plane) and `VAQARD_LEADS_SECRET` + `VAQARD_LEADS_URL` (vaqard.vaquah.in only); turn on `contact_sales` there ([RAZORPAY_SETUP.md](RAZORPAY_SETUP.md) step 15)
- [ ] Demo reviewer account on staging only, deactivated after Razorpay approves ([RAZORPAY_SETUP.md](RAZORPAY_SETUP.md) step 10)
- [ ] Trial length and what happens when it ends

## 5. CI/CD and security
- [x] CI: API tests, web lint/typecheck/test/build, Docker build + first-run smoke test
- [x] CodeQL (Python, TypeScript, Actions), weekly + every PR
- [x] Dependency audit (`pnpm audit`, `pip-audit`) and gitleaks on every PR; Dependabot weekly
- [x] Actions pinned to commit SHAs
- [x] Turn on Dependabot alerts + security updates: GitHub → Settings → Code security (6 Dec, via Chrome; malware alerts on too)
- [x] OWASP Top 10 review written ([security/OWASP_TOP10_REVIEW.md](security/OWASP_TOP10_REVIEW.md)); its open gaps: CSP, admin TOTP, signed images, uptime alerts, malware scan
- [x] No secrets in terminal output, logs or audit details (demo password server-side only, masked failed-login names, masked IDs in search audit, masked emails, query-free access logs, no 422 echo, key recovery refuses a terminal; `test_no_leaks.py`)
- [ ] Re-record the demo video with the updated recording tools (terminal now reads the password hidden)
- [x] Content-Security-Policy on every HTML page (`script-src 'self'`, `object-src 'none'`, `frame-ancestors 'self'`); API responses keep `default-src 'none'`
- [x] CI: Trivy container scan (fixable HIGH/CRITICAL fail), OWASP ZAP baseline against the running app (`.zap/rules.tsv`), real ClamAV EICAR test
- [x] Malware scan of uploads (ClamAV clamd, fail closed, `malware_blocked` audit; `deploy/docker-compose.clamav.yml`, `test_malware.py`)
- [ ] vaqard.vaquah.in: add `-f deploy/docker-compose.clamav.yml` to the compose command (needs ~1.5 GB RAM free), upload a test file
- [x] Auto-deploy on merge built: `.github/workflows/deploy.yml` + `deploy/vaqard-deploy.sh` (forced-command key on the runner, health check after)
- [x] Auto-deploy on (8 Dec): key bound on the server, test deploy of 38673a4 passed, site shows Vaqard
- [x] Staging setup documented: `deploy/staging.env.example`, [runbooks/staging.md](runbooks/staging.md)
- [x] ZAP full scan against a staging install (13 Dec 2026, temporary Oracle VM, demo data only): website
  83 URLs and API 167 endpoints signed out, and signed in as HR, 0 failures each; VM deleted after
  ([security/ZAP_SCAN_2026-12-13.md](security/ZAP_SCAN_2026-12-13.md)). Warnings to close below
- [x] ZAP warnings: `Cross-Origin-Resource-Policy: same-origin` on every answer, Caddy's `Via` header removed (13 Dec)
- [ ] ZAP warning left: the page CSP still allows inline styles (`style-src 'unsafe-inline'`); move inline styles to classes
- [ ] Permanent staging server (`staging.vaqard` A record) before the outside VAPT firm starts
- [ ] External security test (VAPT) by an outside firm against staging (owner picks a CERT-In empanelled firm)

- [x] RAG cache moved from Upstash to the install's own Redis container (private network, password in `secrets/redis_password`, encrypted values)
- [ ] Each existing install: pull, `docker compose up -d` (keygen adds `secrets/redis_password`), check `docker compose ps` shows `redis`; remove the old `UPSTASH_*` lines from `.env` and delete the Upstash database
- [ ] `rag_search` in production: Gemini key with a spend cap, decide whether sending masked excerpts to Gemini is acceptable under each customer's DPA (DPDP Act); `VAQARD_RAG_ANSWER=0` keeps generation off and only embeds
- [ ] Tune `VAQARD_RAG_MIN_SIMILARITY` (default 0.72) on real Gemini embeddings with the sample vault: name-only queries for another employee must list nothing, real topic queries must still match
- [ ] Load-test the high-load thresholds (`VAQARD_RAG_OCR_BUSY`, `VAQARD_RAG_SEARCH_BUSY`) on the real server size

## 6. Apps
- [x] Installable app on desktop (Chrome/Edge), Android (Chrome) and iPhone/iPad (Safari Add to Home Screen): manifest scoped to `/app`, install button on sign-in, steps on /download
- [ ] Store apps, only if wanted: Google Play ($25 once) and Apple App Store ($99/year) developer accounts (owner decides, costs money), then Capacitor or Tauri wrappers around the same web app
- [ ] Test the install on a real iPhone and Android phone against vaqard.vaquah.in
- [x] ~~Installable web app~~ replaced by native apps (owner, 6 Dec): Capacitor (Android, iPhone, iPad) and Tauri (Windows, macOS, Linux) around the same web app, ID `com.vaqard.app`, screenshot protection per platform ([runbook](runbooks/native-apps.md)); the in-app "Install" button is gone
- [x] CI builds every app on each change to `apps/mobile` or `apps/desktop` (`Native apps` workflow: APK, iOS simulator build, Windows/macOS/Linux installers, all unsigned)
- [ ] Android release: create the Play upload key (owner keeps it, never in git), signed AAB, Play Console listing for `com.vaqard.app` (privacy policy URL, data safety form: no data collected by the app itself), internal testing track first
- [ ] Real-device checks before each release (runbook "Test on real devices"): Android and Windows captures black; iOS secure layer still blank on the newest iOS
- [ ] Where users download the desktop installers (GitHub Releases is private; a public download page on the website or the company's own server); then update /download
- [ ] Windows code-signing certificate (SmartScreen warns on unsigned installers)
- [ ] Apple Developer account (after revenue): sign and ship iPhone/iPad to the App Store, notarise the Mac app
- [ ] `screen_protect` on in production once the apps are in users' hands; companies choose "Where documents open" on the People page
- [ ] Optional later: app attestation (Play Integrity, App Attest) so "apps only" can't be faked by a script with a stolen token

## Finale change (5 Dec)
- [ ] Deploy the access-audit change to vaqard.vaquah.in (needs SSH to the Oracle VM: git pull + `docker compose up -d --build`)
- [ ] Run the full API test suite where Tesseract is installed (CI or Docker): the dev PC has no Tesseract, so the 6 scan-OCR tests were not run locally
- [ ] Move `ssh-key-2026-12-05.key` out of the repo folder into a safe place (now git-ignored via `*.key`)
- [ ] Identifier rename (ADR-0023): on the next server update use `up -d --build --remove-orphans` (the Compose service is now `vaqard`); `.env` may keep its `KAVACH_*` names
- [x] GitHub repo renamed `Hetav-spam/kavach` → `vaqard` (6 Dec)
- [ ] On the server, once: `git remote set-url origin git@github.com:Hetav-spam/vaqard.git` (GitHub also redirects the old name)

<!-- doc-log:start -->
## Log

- 2026-12-13 14:59 IST · Docs: signed-in scan result, staging VM deleted, uptime monitors
- 2026-12-13 14:52 IST · Security headers from the ZAP scan: CORP, no Via (#62)
- 2026-12-13 14:15 IST · Docs: staging ZAP scan record, billing backup and link rotation (#61)
- 2026-12-13 04:17 IST · Billing server: nightly encrypted backup, crash reports fix, GlitchTip without Valkey (#60)
- 2026-12-13 03:19 IST · Price band by the buyer's real country, as Invaq (#59)
- 2026-12-13 02:31 IST · Search: permission check before the cache, bounded TTL, faster RAG under load (#58)
- 2026-12-10 14:57 IST · Sign-up: confirm the buyer's email (code or Google) and tighten rate limits (#53)
- 2026-12-10 12:44 IST · Country price bands as Invaq: A/B/C/D, USD outside India behind CP_INTERNATIONAL
- 2026-12-10 12:29 IST · Pricing: website, docs and costing for the one-rule plans
- 2026-12-09 00:19 IST · Billing server: one-command stage-1 setup (cp-setup.sh) and owner quick path
- 2026-12-08 22:55 IST · Staff console Leads: website enquiries matched to payments
- 2026-12-08 22:33 IST · Pricing: yearly discount badges, Buy now to the Razorpay checkout, Razorpay setup guide
- 2026-12-08 22:20 IST · Docs: auto-deploy is on, site shows Vaqard
- 2026-12-08 09:04 IST · Auto-deploy vaqard.vaquah.in after green CI on main
- 2026-12-07 23:21 IST · Docs: CI runner live on vaqard-ci, private-mode variables set
- 2026-12-07 03:52 IST · Close security and ops gaps: malware scan, off-server backups, restore drill, CI scans, staging
- 2026-12-07 03:46 IST · Approved prices: under-50 Starter, Basic rename, costing re-check, CI private mode (#34)
- 2026-12-07 03:43 IST · Docs: tick GitHub token and Dependabot owner steps done via Chrome
- 2026-12-07 03:35 IST · Docs: time-stamp every md, production-readiness audit, next features
- 2026-12-07 03:30 IST · Website: publish the approved prices with seat minimums; docs follow-up for PR 32
- 2026-12-07 03:28 IST · Point repo URLs at Hetav-spam/vaqard after the repo rename
- 2026-12-07 03:07 IST · Rename code identifiers to Vaqard (package, settings, workspace packages, image, service)
- 2026-12-07 02:48 IST · Recovery kit sealed with an admin passphrase; deterministic vault test
- 2026-12-07 02:36 IST · No secrets on screen or in logs
- 2026-12-07 02:10 IST · Control plane: nightly encrypted backups of company servers [skip ci]
- 2026-12-06 23:41 IST · Docs: sync with merged PRs 22-26, cross-links, Razorpay replaces BillDesk
- 2026-12-06 23:41 IST · Uptime: drop the hourly Action for a free outside monitor (Actions minutes)
- 2026-12-06 23:32 IST · Control plane: pay-first provisioning, scale-to-zero wake gate, renewal lifecycle, staff console
- 2026-12-06 22:52 IST · Admin pages for alerts, breach kit, leak tracer and split recovery; docs and checklists
- 2026-12-06 22:52 IST · Native apps with screenshot protection (feature #11)
- 2026-12-06 22:46 IST · Vaqard: accept VAQARD_* settings, domain vaqard.vaquah.in, docs renamed
- 2026-12-06 22:36 IST · Commercial features ported from Invaq, each behind a flag
- 2026-12-06 22:32 IST · Docs: native apps on every platform, best screenshot protection per platform
- 2026-12-06 21:46 IST · Email sender: no-reply-kavach@vaquah.in (Resend domain + Hostinger records added)
- 2026-12-06 21:31 IST · Drop the Recovery Kit copy: one implementation lives in PR 25
- 2026-12-06 21:30 IST · Recovery Kit: master key handed to the setup owner once; plan update (Oracle scale-to-zero, AI stack, lifecycle, prices)
- 2026-12-06 21:26 IST · Commercial hardening: one company and key per install, compulsory watermark, local Redis, guardrails
- 2026-12-06 21:25 IST · Company-defined roles and permissions, upload requests
- 2026-12-06 21:14 IST · Search: scope RAG cache per install and user, add relevance and out-of-scope guards
- 2026-12-05 13:10 IST · Final-round change: role-based access with a per-access audit log
- 2026-12-05 12:52 IST · Docs: server updates use a read-only deploy key (#16)
- 2026-12-05 12:48 IST · Load-aware search: Haystack RAG + Upstash cache under high load, LLM guard harness (#18)
- 2026-12-05 07:18 IST · Email sign-in codes, website polish, installable app (#15)
- 2026-12-05 05:52 IST · Deploy kit for kavach.vaquah.in; setup code; prices hidden; new README (#14)
- 2026-12-05 05:42 IST · Armour design, guide and public website (#12)
- 2026-12-05 04:14 IST · Pricing for one install per company at >= 50% profit after its own server
- 2026-12-05 03:39 IST · Production accounts, demo-only mode, Invaq CI safety nets
<!-- /doc-log:end -->
