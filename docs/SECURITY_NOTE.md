# Security note

<!-- doc-log:updated -->_Last updated 2026-12-13 14:52 IST. Dated history in the Log at the end._<!-- /doc-log:updated -->

## What is encrypted
- **File contents**: AES-256-GCM, a fresh random 256-bit key (DEK) per file, 96-bit random nonce. The document id is
  bound as associated data. The GCM tag makes any edited file fail to open (API answers 409 and logs `tamper_detected`).
- **File keys**: each DEK is wrapped with a **hybrid KEM**: X25519 + **ML-KEM-768** (NIST FIPS 203). Both shared
  secrets go through HKDF-SHA3-256 into the key-encryption key, so the wrap holds as long as *either* algorithm holds.
  This protects stored files against "harvest now, decrypt later" by a future quantum computer.
  AES-256 itself is already considered quantum-resistant (Grover's algorithm only halves the effective strength to 128 bits).
- **Plaintext never reaches the disk**: OCR runs in memory (Tesseract via stdin/stdout, PDF pages rendered in memory by
  PyMuPDF). The container runs with a read-only root filesystem and `/tmp` on tmpfs.

## Where the keys are
- One 32-byte **master secret** in a Docker secret file (`/run/secrets/master_key`, created by the `keygen` one-shot,
  mode 400, git-ignored, not in the image). X25519, ML-KEM-768, ML-DSA-65 and JWT keys are derived from it with HKDF
  and separate labels. Nothing secret is in the code or the database.
- The database holds only wrapped keys.

## Access control
- One gate (`require(permission)`) on every route; the role is re-read from the database on every request, so a role
  change applies immediately. Roles are rows (`roles` table / `config/roles.json`).
- Search applies the role filter **inside the SQL query**, before bm25 ranking: out-of-scope files are never ranked,
  counted or listed. Opening an out-of-scope file returns 403 and is logged as `denied`.
- Passwords: Argon2id. Sessions: JWT HS256, 8 h. Unknown users take the same time as wrong passwords.

## Audit log
- Every login, upload, view, download, search, type change and denial is logged with user, role, time and document.
- Append-only: SQLite triggers abort any UPDATE or DELETE, for every user including admins.
- Tamper-evident: each entry stores SHA3-256(previous hash ‖ entry). "Verify chain" recomputes it.
- Signed checkpoints: "Seal" signs the chain head with **ML-DSA-65** (NIST FIPS 204). A rewritten log can't be re-signed
  without the master key.

## Commercial release guardrails (6 Dec 2026)
- One company, one master key per install: the first start records the key's fingerprint and any other key is refused at start-up. No public sign-up: setup needs `VAQARD_SETUP_CODE` (12+ characters), set when the server is provisioned.
- Recovery key: right after setup the first admin chooses a passphrase (12+ characters) and downloads the master key as a recovery kit sealed with it (Argon2id 64 MiB → AES-256-GCM, key ID as associated data; both quantum-resistant at 256 bits), then types back the last 8 characters of the kit line. The file alone is useless without the passphrase, and Vaqard knows neither. After confirmation Vaqard never serves the key again (admin-only, audited, rate limited). Restore offline with `scripts/open_kit.py` (hidden passphrase prompt, key ID check, refuses to print to a terminal).
- Rate limits (per IP: login, codes, setup, every API call; per user: upload, search, view/download), audited as `rate_limited`; requests above the upload cap are refused before they are read.
- RAG cache in the install's own Redis: private Docker network, password from `secrets/`, no published port, no disk writes, values sealed with AES-256-GCM (key derived from the master key). Upstash is no longer used.
- Two-factor sign-in: admins (company settings or the role ladder) must add an authenticator app (TOTP, RFC 6238) before they can do anything else; anyone else may opt in. The secret is sealed with AES-256-GCM under a key derived from the master key, codes cannot be reused, backup codes are stored only as keyed hashes, and a reset by a manager above is audited (`2fa_reset`) and ends the person's sessions.
- Content-Security-Policy on every app page: scripts and styles only from the install itself, no plugins, no framing by other sites.
- Signed releases: images on ghcr.io are signed with cosign by the release workflow (keyless, GitHub OIDC) and carry an SBOM and provenance; `deploy/update.sh` refuses an image whose signature is not from that workflow on main.
- Uptime: a free outside monitor checks each install's `/api/health` every 5 minutes and emails the owner on failure.

- Split recovery key (`split_recovery`): the recovery kit can be n Shamir shares over GF(256) (any k rebuild the key, k-1 reveal nothing; coefficients from the OS CSPRNG). Shares carry the key's public fingerprint and a checksum; `scripts/recover_key.py` rebuilds offline and checks the fingerprint before writing. Kavach keeps no share.
- Insider alerts (`insider_alerts`): rules run after the audit row is written, in a subclass of the audit log, so the table, triggers and hash chain are unchanged; alert emails carry no file names.
- Leak tracer (`leak_tracer`): each copy's trace code sits in its audit row, so the copy → person link is covered by the chain. Hidden marks survive metadata stripping and cropping the stamp band; they do not survive retyping the text or a re-encoded photo, which is why the visible `ref` code is printed too.
- Breach kit (`breach_kit`): reads the audit log only; the Word file is a draft for the company (the Data Fiduciary) to review and send.
- No secrets on screen or in logs: the demo password never reaches the browser (one-click demo sign-in is server-side); unknown names in failed sign-ins are masked in the audit log (a password typed in the username box is not kept); search terms are logged with Aadhaar/PAN masked; email changes are logged masked; access logs drop query strings; 422 errors never echo what was sent; `recover_key.py` refuses to print the master key to a terminal; runbooks read passwords with `read -s` and send them on stdin, never on the command line.

- Malware scan: with ClamAV running (`deploy/docker-compose.clamav.yml`), every upload is scanned by clamd before it is stored; an infected file is refused and logged as `malware_blocked`, and if the scanner is down the upload is refused (fail closed).
- Off-server backups (standalone installs): nightly, encrypted with a key derived from the master key and bound to the install's id, uploaded through a write-only link to Object Storage with a retention rule, together with a copy of the signed audit checkpoints. The master key is never in a backup. `deploy/restore-drill.sh` proves a backup opens and that its audit log still matches the off-server checkpoints.
- CI scans every change: Trivy (container vulnerabilities), OWASP ZAP baseline (web headers and cookies), CodeQL, dependency audits, gitleaks.
## What is not protected yet (honest gaps)
- OCR text in the search index is stored in plain form inside SQLite. File names, types and sizes are visible to anyone
  with the database file.
- A fully compromised running server can read files while they are open, and can read the master key.
- The master key sits on the same machine (as a file). Losing it means losing the vault: back it up offline.
- Watermarking is compulsory on every view and download (PDF, image, TXT, DOCX); a file that cannot be stamped is refused. A watermark traces leaks, it cannot stop a photo of a screen.
- Demo users share one password; two-factor is off by default in demo installs; HTTP on localhost (no TLS) in the demo setup.

## What we would add in production
Encrypted index (SQLCipher), master key in a KMS/HSM with rotation and re-wrapping, SSO, TLS everywhere,
an external VAPT on staging.

## Compliance pointer
DPDP Act 2023 s. 8(5) asks for reasonable security safeguards; DPDP Rules 2025 Rule 6 lists encryption, access
control, logging and log retention (1 year). Vaqard covers encryption, access control and logging; retention dates
and a purge job are available as a switchable feature.

<!-- doc-log:start -->
## Log

- 2026-12-13 14:52 IST · Security headers from the ZAP scan: CORP, no Via (#62)
- 2026-12-13 14:15 IST · Docs: staging ZAP scan record, billing backup and link rotation (#61)
- 2026-12-13 04:17 IST · Billing server: nightly encrypted backup, crash reports fix, GlitchTip without Valkey (#60)
- 2026-12-13 03:19 IST · Price band by the buyer's real country, as Invaq (#59)
- 2026-12-13 02:31 IST · Search: permission check before the cache, bounded TTL, faster RAG under load (#58)
- 2026-12-07 03:52 IST · Close security and ops gaps: malware scan, off-server backups, restore drill, CI scans, staging
- 2026-12-07 03:35 IST · Docs: time-stamp every md, production-readiness audit, next features
- 2026-12-07 03:07 IST · Rename code identifiers to Vaqard (package, settings, workspace packages, image, service)
- 2026-12-07 02:48 IST · Recovery kit sealed with an admin passphrase; deterministic vault test
- 2026-12-07 02:36 IST · No secrets on screen or in logs
- 2026-12-06 23:41 IST · Uptime: drop the hourly Action for a free outside monitor (Actions minutes)
- 2026-12-06 22:52 IST · Admin pages for alerts, breach kit, leak tracer and split recovery; docs and checklists
- 2026-12-06 22:46 IST · Vaqard: accept VAQARD_* settings, domain vaqard.vaquah.in, docs renamed
- 2026-12-06 21:26 IST · Commercial hardening: one company and key per install, compulsory watermark, local Redis, guardrails
- 2026-12-05 02:18 IST · Kavach v1: encrypted document vault with OCR search (#1)
<!-- /doc-log:end -->
