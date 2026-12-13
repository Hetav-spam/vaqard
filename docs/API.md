# Vaqard HTTP API (v1)

<!-- doc-log:updated -->_Last updated 2026-12-13 14:52 IST. Dated history in the Log at the end._<!-- /doc-log:updated -->

All routes are under `/api`. Every route except `POST /api/auth/login`, `POST /api/auth/otp`, `POST /api/auth/otp/resend`, `POST /api/setup`, `GET /api/health` and
`GET /api/config` needs `Authorization: Bearer <jwt>`. Errors are JSON: `{"detail": "message"}` with
400/401/403/404/409/422/429. Role checks happen on **every** request (one gate: `require(permission)` in `main.py`).
An account with a temporary password gets 403 on every permission route until it changes the password.

## Auth
| Method | Path | Body | Returns |
|---|---|---|---|
| POST | `/api/setup` | `{company, name, username, password, employee_id, department, email?, device_id?, setup_code?}` | `{token, user}` (or the `email_otp` answer below); first run only, 409 once any user exists |
| POST | `/api/recovery-key` | `{passphrase}` (12+ chars) | text kit, master key sealed with the passphrase (Argon2id + AES-256-GCM); admin, until confirmed, then 410. `GET ?shares&threshold` = split kit (`split_recovery`) |
| POST | `/api/recovery-key/confirm` | `{last_chars}` | last 8 characters of the kit line (share 1 for a split kit) |
| POST | `/api/auth/login` | `{username, password, device_id?}` | `{token, user}`; 401 wrong/deactivated, 429 locked (5 failures → 15 min) |
| GET | `/api/me` | – | `user` |
| POST | `/api/me/password` | `{current_password, new_password}` | `{token, user}`; ends every other session |
| POST | `/api/me/sign-out-everywhere` | – | 204; ends every session including this one |

`user` = `{username, name, role, department, employee_id, permissions: string[], search_scope: "own"|"dept"|"all",
must_change_password: bool}`. Passwords: ≥ 10 characters, must not contain the username. Tokens carry a version that
password changes, resets, deactivation and role changes bump, so old tokens stop working at once.

**Email sign-in codes (`email_otp` flag).** Login and setup answer `{otp_required: true, challenge, email: "a•••@x.com"}`
instead of a token when the browser (`device_id`, a random id the web app keeps in localStorage) is not yet verified.
The server emails a 6-digit code (HMAC-SHA256 stored, never the code). Then:

| Method | Path | Body | Returns |
|---|---|---|---|
| POST | `/api/auth/otp` | `{challenge, code, device_id}` | `{token, user}`; 401 wrong code, 429 at the 5th wrong code (challenge deleted), 410 expired (10 min) or another browser |
| POST | `/api/auth/otp/resend` | `{challenge}` | 204; 429 within 60 s or after 5 sends, 410 expired |

The verified browser is remembered for 90 days or until the password changes (token version bump). Accounts without an
email get 403 at sign-in. More than 10 codes per user per hour → 429. Audit: `otp_sent`, `login` ("new browser verified
by email code"), `login_failed`. Needs `VAQARD_SMTP_HOST` and `VAQARD_SMTP_FROM`, or the server refuses to start.

Demo mode only (`VAQARD_SEED_DEMO=1`): users `emp.riya`, `emp.arjun`, `hr.ops`, `hr.fin`, `admin`, `admin2`, password
`kavach123` (`apps/api/vaqard/seed.py`, `VAQARD_DEMO_PASSWORD`). Production installs have no default accounts.
`POST /api/auth/demo {username, device_id?}` signs in a listed demo account server-side (404 outside demo mode), so the
password is never shown or sent to the browser.

## Roles and permissions (company-defined ladder)
Roles are ordered by `rank`, lowest (employee) to highest. There is no built-in admin: `POST /api/setup` takes
`role_label` (e.g. "Director") and creates that role at the top with every permission. A fresh install starts with
Employee < Clerk < HR < Head of department below it (`apps/api/config/roles.json`).

Permissions: `doc.read` (list + search), `doc.view`, `doc.download`, `doc.upload`, `doc.retype`, `doc.delete`,
`upload.request`, `audit.read`, `audit.export`, `people.manage`, `roles.manage`, `admin.manage` (company settings).
Rules (`vaqard/access.py`): audit/roles/settings need scope `all`; scope `own` only gets read/view/download;
view/download/retype/delete need `doc.read`; nobody grants a permission they lack or edits a role above their own;
at least one active account keeps `people.manage` and `roles.manage` (409 otherwise). Older installs are upgraded
once so every role keeps exactly what it could do before.

| Method | Path | Body | Notes |
|---|---|---|---|
| GET | `/api/permissions` | – | `[{name, group, description}]` (`roles.manage` or `people.manage`) |
| GET | `/api/roles` | – | ladder, lowest first: `[{name, label, rank, search_scope, description, permissions, members, assignable, editable}]` |
| POST | `/api/roles` | `{name, label?, search_scope, permissions[], description?, below?}` | `roles.manage`; placed just below `below` (default: your role); `role_create` |
| PATCH | `/api/roles/{name}` | any of `{label, search_scope, permissions, description}` | `role_update` detail lists `+perm`/`-perm`; applies on the next request |
| POST | `/api/roles/order` | `{names: [lowest … highest]}` | roles above yours must not move; `role_order` |
| DELETE | `/api/roles/{name}` | – | 204; 409 while any account has it; never your own role; `role_delete` |

## Approval rules and tickets
Fixed options per level (`roles.approvals`): any of `doc.upload`, `doc.view`, `doc.download`, `doc.retype` that the role
holds, and `doc.search` (one search per ticket, needs `doc.read`; off by default; the document list never needs
approval), can be set to need approval each time. A person can have their own rules instead of the role's
(`approvals` on `POST /api/users` and `PATCH /api/users/{u}`, `null` = back to the role's), set only by someone ranked
above that person's role, never by the person; `/api/users` rows show `approvals` and `approvals_own`. Only someone ranked above the role changes its rules (`role_update` detail
`+approval:doc.upload`). A fresh install sets Clerk uploads to need approval. Without an approved ticket the action is
refused (403) with an audit row (`denied` / `view_denied` / `download_denied`, detail `needs an approved request`).

| Method | Path | Body | Notes |
|---|---|---|---|
| GET | `/api/approvals` | – | `{mine, to_decide, rules}` |
| POST | `/api/approvals` | `{action, doc_id? \| employee_id?, reason}` (no target for `doc.search`) | target must be in your scope; 422 if nobody above you can approve; `approval_request` |
| POST | `/api/approvals/{id}/approve` · `/reject` | – | someone ranked above the requester who holds the action and covers the department; `approval_approve` / `approval_reject` |

An approved ticket allows that action on that document (or upload for that employee) once, within 7 days; the action's
audit row ends `; approved ticket #n`. `GET /api/me` adds `approvals`.

## Upload requests
| Method | Path | Body | Notes |
|---|---|---|---|
| GET | `/api/upload-requests` | – | `upload.request` holders: requests in scope; others: their own open ones |
| POST | `/api/upload-requests` | `{employee_id, doc_type?, note?, days 1-30}` | `upload.request`, employee in scope with an active account; `upload_request`. With `email_invites`, the employee is emailed in the background |
| POST | `/api/upload-requests/{id}/cancel` | – | `upload_request_cancel` |

Employees without `doc.upload` upload only with `request_id` (form field) of an open, unexpired request for their own
record. The request is used up by that upload; the document is `self_submitted` and filed as the requested type.
`GET /api/me` adds `open_upload_requests`.

## People (`people.manage`)
A manager gives out and changes only roles below their own level (holders of `roles.manage` also their own level),
and only in their own department unless their role sees all departments. Nobody changes their own role.

| Method | Path | Body | Notes |
|---|---|---|---|
| GET | `/api/users` | – | `[{username, name, role, role_label, rank, department, employee_id, email, active, must_change_password, locked_until, created_at, manageable}]` |
| POST | `/api/users` | `{username, name, role, department, employee_id?, email?, temporary_password}` | 201; must change at first sign-in; `email` required with `email_otp` |
| PATCH | `/api/users/{username}` | any of `{name, role, department, employee_id, email, active}` | ends the user's sessions; 409 if it would leave no active admin or deactivate yourself |
| POST | `/api/users/{username}/reset-password` | `{temporary_password}` | unlocks, ends sessions, must change |
| GET | `/api/role-names` | – | roles you may give out: `[{name, label}]` |
| POST | `/api/employees` | `{employee_id, name, department}` | 201 |
| PATCH | `/api/employees/{id}` | `{name?, department?}` | a department change moves the employee's documents to that department's HR scope |

## Config
`GET /api/config` → `{company, setup_needed, demo: {logins[]} | null, features: {watermark, retention, two_person_delete, roles_ui, types_ui, proofs_page, access_view, id_masking, guide, site, email_otp}, doc_types: string[],
departments: string[], key_wrap: string, file_cipher: string, version: string}`. Features are off by default and switched on with the
`VAQARD_FEATURES` env var (comma list; `all` leaves out `email_otp`, which needs SMTP settings). The UI hides anything whose flag is off.

## Documents
| Method | Path | Permission | Notes |
|---|---|---|---|
| GET | `/api/documents` | any signed-in | only documents the user may open |
| POST | `/api/documents` | `doc.upload` | multipart: `file`, `owner_employee_id`, optional `doc_type`, optional `expires_at` (ISO date, only if `retention` on) |
| PATCH | `/api/documents/{id}` | `doc.retype` | `{doc_type}` |
| GET | `/api/documents/{id}/view` | may open | inline bytes (audited `view`) |
| GET | `/api/documents/{id}/download` | may open | attachment (audited `download`; watermarked when flag on) |
| GET | `/api/documents/{id}/vault-proof` | `audit.read` | `{path, size, head_hex, entropy_bits_per_byte, key_wrap}`: proof the stored file is ciphertext |

`document` = `{id (32-char hex string), filename, mime, size, doc_type, type_source: "rules"|"ollama"|"manual"|"fallback", department,
owner_employee_id, owner_name, is_scan, ocr_chars, type_confidence, uploaded_by, created_at, expires_at|null, delete_pending: bool}`

Upload response = `document` plus `classification: {doc_type, source, confidence, matched?: string[]}`.

## Search
`GET /api/search?q=relocation%20bonus` → `{query, scope, total, results: [{document, score, snippet_html}]}`
`snippet_html` is safe HTML: only `<mark>` tags, all other text escaped. Role filter is applied in SQL before ranking.
Quotes in `q` make a phrase; otherwise all words must match (prefix match on the last word).

## Employees
`GET /api/employees` (`doc.upload`) → `[{employee_id, name, department}]` limited to the uploader's scope.

## Audit (admin)
| Method | Path | Returns |
|---|---|---|
| GET | `/api/audit?limit=100&offset=0&action=&outcome=allowed\|denied` | `{total, entries: [{id, ts, username, role, action, doc_id, doc_name, detail, prev_hash, hash}]}`. Every file view/download writes one row: `view`/`download` with detail `allowed`, or `view_denied`/`download_denied` with `denied: outside role scope` (403), `denied: no such document` (404) or `denied: ciphertext missing` (410). Search rows: `q="…" scope=own\|dept\|all results=N`. `outcome=allowed` → view+download, `denied` → every `*denied` action |
| GET | `/api/audit/export.xlsx?action=&outcome=allowed|denied` | Excel file (`audit.export`) with the same filters as `/api/audit`: sheet "Audit log" (#, When, Who, Role, Action, File, Outcome, Detail, Hash; denied rows highlighted; cells always text, never formulas) and "About this export" (filters, row count, chain status at export). Writes an `audit_export` row |
| POST | `/api/settings/protected-viewing` `{mode: "anywhere"\|"apps"\|"strong"}` | Admin, `screen_protect` flag (else 404). Where documents may be viewed or downloaded: anywhere (default), only in the Vaqard apps, or only in the apps with a real capture block (Android, iOS/iPadOS, Windows). Refused requests get 403 and a `view_denied`/`download_denied` row (`denied: protected viewing (apps), opened in a browser`). The app is recognised by its `Origin` (`https://app.vaqard.invalid`, `capacitor://app.vaqard.invalid`, `http://tauri.localhost`, `tauri://localhost` + `X-Vaqard-Client: macos\|linux`). `GET /api/config` shows `protected_viewing` (null when the flag is off). Writes `setting_change` |
| POST | `/api/capture-events` `{kind: "screenshot"\|"recording"\|"recorder"\|"print_key"\|"print", doc_id?, detail?}` | Any signed-in user, `screen_protect` flag. 204; writes a `capture_attempt` row (`screenshot taken (ios)`), with the document only if the user may open it. At most 20 per user per minute |
| GET | `/api/audit/verify` | `{ok, checked, broken_at|null, hash_alg: "SHA3-256", checkpoints: [{id, upto_id, ts, signature_alg: "ML-DSA-65", valid}]}` |
| POST | `/api/audit/seal` | new checkpoint (signs the latest chain hash with ML-DSA-65) |

Actions: `login`, `login_failed`, `upload`, `malware_blocked` (ClamAV refused the file; not stored), `view`, `download`, `search`, `retype`, `denied`, `delete_request`,
`delete_approve`, `delete_reject`, `purge`, `seal`, `role_create`, `type_create`, `tamper_detected`, `proofs_run`, `setup`, `user_create`, `user_update`, `password_reset`, `password_change`, `sign_out_all`,
`employee_create`, `employee_update`, `role_update`, `role_order`, `role_delete`, `upload_request`, `upload_request_cancel`, `approval_request`, `approval_approve`, `approval_reject`, `setting_change`, `capture_attempt`.
A role without `doc.view`/`doc.download` gets 403 and a `view_denied`/`download_denied` row (`denied: role lacks doc.view`);
its search results carry no snippets. `login_failed` details say why (wrong password, unknown user, locked, deactivated).

A download/view of a file whose ciphertext was modified returns **409** (GCM tag check failed) and logs `tamper_detected`.

## Feature-gated (404 when the flag is off)
| Flag | Routes |
|---|---|
| `two_person_delete` | `POST /api/documents/{id}/delete-request {reason}`, `GET /api/deletions`, `POST /api/deletions/{id}/approve`, `POST /api/deletions/{id}/reject` |
| `retention` | `POST /api/retention/purge` → `{purged: n}`; `expires_at` on upload |
| `types_ui` | `GET /api/doc-types`, `POST /api/doc-types {name, keywords[]}` |
| `watermark` | no new route: downloads get "user · time" stamped on every page |
| `proofs_page` | `POST /api/proofs/run` (needs `audit.read`) → `{passed, total, ran_at, results: [{name, criterion, passed, evidence}]}`; read-only, logs `proofs_run` |
| `access_view` | `GET /api/my-access` → `{documents, entries[]}`: audit rows on documents owned by the caller's employee id (upload, view, download, retype, denied, delete_*, tamper_detected) |
| `guide` | `GET /api/me/progress` → `{tasks[{id,label,done,at,hint,href}], done, total, health {score, passed, checks[]} \| null, milestones[{id,label,done,earned,progress}], streak {days[{date,on}], current} \| null}`. `GET /api/audit/verify?record=true` (the Verify button) and `GET /api/my-access` each add one audit entry per user per day (`verify`, `access_view`) |
| `site` | no API route: `/` and the site pages serve `dist/site/*.html`, the dashboard moves to `/app` and `/app/*` (with its app manifest and icons at `/app/site.webmanifest`, so it installs as an app scoped to `/app`), unknown paths get the site's 404 page |
| `email_otp` | `POST /api/auth/otp`, `POST /api/auth/otp/resend`; see Auth above |
| `id_masking` | no new route: Aadhaar (Verhoeff-checked) and PAN numbers are masked in the search index at upload; upload response gains `masked: {aadhaar, pan}`. The encrypted original is unchanged |

## Commercial features (ported from Invaq, 6 Dec 2026; `apps/api/vaqard/ops.py`)
Each flag is off by default; routes do not exist (404) while it is off. Flags that need settings refuse to start without them.

| Flag | Needs | Routes |
|---|---|---|
| `analytics` | - | `POST /api/events {events: [{name, screen}]}` (signed in; max 50; names `^[a-z][a-z0-9_.]{1,47}$`, invalid ones dropped; 3,000 per person per day). `GET /api/analytics/summary?days=30` (admin) → `{events, people, daily[], top_actions[], screens[], roles[]}`; logs `analytics_view`. Actor stored as an HMAC, never the username; rows kept 180 days |
| `experiments` | - | `POST /api/x/event {experiment, variant: a-d, visitor: hex, kind: view\|convert}` (public; unique per visitor; a conversion needs a view of the same variant; 300 per IP per day; max 20 experiments). `GET /api/experiments` (admin) → per variant views, conversions, rate, two-proportion p-value vs A, `winner` once ≥ 100 views each and p < 0.05 |
| `contact_sales` | SMTP, `VAQARD_SALES_EMAIL` | `POST /api/sales/contact {name, email, company, employees, phone?, plan, message?, website (honeypot), started_at}` → 204; 5 per IP per hour, 100 per day; no auto-reply. `GET /api/sales/leads` (admin) |
| `support` | SMTP, `VAQARD_SUPPORT_EMAIL` | `POST /api/support {kind: help\|bug\|idea, subject, message, page, client}` (signed in) → `{ref: "KV-XXXXXX", emailed}`; Aadhaar/PAN masked; copy to the account's own email; 10 per person per day; logs `support_ticket`. `GET /api/support/tickets` (admin, no message text) |
| `email_invites` | SMTP, `VAQARD_PUBLIC_URL` | `POST /api/users/{username}/invite` (admin; 72 h link; 5 per account per day; logs `invite_sent`). `POST /api/auth/forgot {login}` → always 204 (30 min link; 3 per account and 10 per IP per hour; logs `reset_requested`). `POST /api/auth/link {token}` → `{purpose, name, username}` or 410. `POST /api/auth/set-password {token, password}` → 204; single use, dies on any password change; logs `password_reset`. Dashboard route `#/set-password?t=` |
| `error_reports` | `VAQARD_SENTRY_DSN` | Server errors go to GlitchTip through sentry-sdk with user, headers, bodies, query strings, locals and breadcrumbs off and emails/tokens/IDs masked (`errors.scrub`). `POST /api/client-errors {message, stack, path, ua}` (public, 30 per IP per hour) for browser errors |
| `data_requests` | - | `GET/POST /api/me/data-requests {kind: export\|erase, note}` (employee). `GET /api/data-requests`, `POST /api/data-requests/{id}/reject {reason}` (admin). `GET /api/employees/{id}/export.zip` (admin; documents decrypted and stamped, records, audit entries; logs `data_export`). `POST /api/employees/{id}/erase {confirm: id}` (admin; crypto-shreds documents, closes and strips accounts; audit log kept; logs `data_erase`) |

Always on: `GET /api/health/ready` → 200 `{ok, version, checks: {database, vault, disk}}` or 503, for uptime monitors.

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
- 2026-12-06 22:52 IST · Native apps with screenshot protection (feature #11)
- 2026-12-06 22:46 IST · Vaqard: accept VAQARD_* settings, domain vaqard.vaquah.in, docs renamed
- 2026-12-06 22:39 IST · Approval rules: search (off by default) and per-person rules set from above
- 2026-12-06 22:36 IST · Commercial features ported from Invaq, each behind a flag
- 2026-12-06 21:44 IST · Approval rules per level: actions that need a higher-level approval each time
- 2026-12-06 21:31 IST · Drop the Recovery Kit copy: one implementation lives in PR 25
- 2026-12-06 21:30 IST · Recovery Kit: master key handed to the setup owner once; plan update (Oracle scale-to-zero, AI stack, lifecycle, prices)
- 2026-12-06 21:25 IST · Company-defined roles and permissions, upload requests
- 2026-12-05 15:41 IST · Admin switch: allow employees to upload to their own record
- 2026-12-05 15:22 IST · Audit page: Export to Excel
- 2026-12-05 13:10 IST · Final-round change: role-based access with a per-access audit log
- 2026-12-05 07:18 IST · Email sign-in codes, website polish, installable app (#15)
- 2026-12-05 05:42 IST · Armour design, guide and public website (#12)
- 2026-12-05 03:39 IST · Production accounts, demo-only mode, Invaq CI safety nets
- 2026-12-05 02:50 IST · Finale extras behind flags: live security proofs, who opened my file, Aadhaar/PAN masking
- 2026-12-05 02:18 IST · Kavach v1: encrypted document vault with OCR search (#1)
<!-- /doc-log:end -->
