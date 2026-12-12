# Graph Report - vaqard  (2026-12-10)

## Corpus Check
- 327 files · ~223,298 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 46 file(s) not represented in the graph (top: (none) 14, .xml 10, .example 4)

## Summary
- 3804 nodes · 9534 edges · 208 communities (181 shown, 27 thin omitted)
- Extraction: 96% EXTRACTED · 4% INFERRED · 0% AMBIGUOUS · INFERRED: 424 edges (avg confidence: 0.91)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `1fd58d93`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- utcnow
- Settings
- pytest
- formatDate
- react
- create_app
- User
- useAuth
- crypto.py
- lifecycle.py
- api.ts
- json
- test_proofs.py
- backup.py
- ops.py
- gate.py
- with
- mount
- console.py
- portal.py
- adr/README.md
- web/package.json
- test
- ApiError
- Part 2. Account and KYC
- Database
- test_rag.py
- docs/README.md
- Toast.tsx
- with
- now_iso
- pages.ts
- test_commercial.py
- backups.py
- test_billing.py
- live_company
- vaqard/config.py
- Alerts
- RagSearch
- account_links.py
- analyze
- test_ops.py
- errors.py
- layout.ts
- environment
- control/auth.py
- otp.py
- Insights.tsx
- Settings
- vaqard/main.py
- leaktrace.py
- cells.py
- README.md
- Kavach pricing research (4 Dec 2026)
- LlmGuard
- mobile/package.json
- site.test.ts
- A. Today
- oracle_per_install.py
- hmac
- clamav
- deploy
- secrets
- BreachKit
- Audit.tsx
- api
- backup
- tauri.conf.json
- steps
- test_llm_guard.py
- write_master_secret
- audit_export.py
- _serve
- Layout.tsx
- test_console.py
- package.json
- test_leak_tracer.py
- compilerOptions
- hours.py
- caddy
- updates
- ScopedStore
- fastapi_testclient
- Native apps and screenshot protection
- test_accounts.py
- TTLCache
- test_screen_protect.py
- test_split_recovery.py
- test_signup_verify.py
- kit.py
- fitz
- .__init__
- io
- ProtectedHostViewController
- OracleCloud
- credits.py
- redis
- vaqard
- test_approvals.py
- test_breach_kit.py
- test_employee_upload.py
- desktop/package.json
- .application
- postgres
- worker
- Vaqard HTTP API (v1)
- steps
- scripts
- ocr.py
- glitchtip
- FakeCloud
- audit
- test_audit_export.py
- test_progress.py
- lib.rs
- 2026-12-07 04:00 IST: audit after PRs 21–35
- Runbook: control plane (deploy, operate, recover)
- Demo runbook (finale, 5 Dec 2026)
- Deploy the public install (vaqard.vaquah.in), ₹0/month
- How it works, in diagrams
- tasks
- CapacitorView
- Release and roll back an install
- Architecture
- ScreenGuardPlugin
- Roles
- People
- Changelog
- web
- x-control
- FakeRazorpayAPI
- Launch checklist: everything before Kavach goes to a paying company
- with
- main
- malware.py
- services
- oracle-cloud-init.yaml
- Data map (DPDP Act 2023, DPDP Rules 2025)
- Future updates (roadmap)
- Owner setup guide
- Finale checklist
- Contributing to Vaqard
- crash.py
- cp-setup.sh
- services
- caddy
- Harkeswanen control plane
- services
- keygen
- Vaqard documentation
- Standout features for commercial Kavach (6 Dec 2026)
- Kavach vs Invaq: production gap review (4 Dec 2026)
- Back up and restore an install
- Incident response
- api
- default.json
- CapacitorView.swift
- startTracking
- ADR-0001: Python (FastAPI) API inside a pnpm + Turborepo monorepo
- ADR-0002: SQLite + FTS5 as the only database
- ADR-0003: AES-256-GCM per file, keys wrapped with hybrid ML-KEM-768 + X25519
- ADR-0005: One install, one server and one master key per company
- ADR-0006: The company owner holds the only copy of the key (Recovery Kit); Harkeswanen holds none
- ADR-0007: Optional behaviour behind `KAVACH_FEATURES`, off by default
- ADR-0009: Load-aware search (FTS5 / Haystack RAG), local Redis cache, one guarded exit to the LLM
- ADR-0010: AI local first; cloud answers opt-in, Gemini 3.5 Flash-Lite primary, Ollama Cloud fallback
- ADR-0011: Hosting on Oracle Cloud, one Arm server per company, scale-to-zero
- ADR-0012: Compulsory watermark on every copy; optional per-copy leak tracer
- ADR-0013: Native app shells (Capacitor, Tauri) with screenshot protection
- ADR-0015: Email over plain SMTP per install (Resend for Harkeswanen's own installs)
- 0016. Control plane is a separate package
- 0018. PostgreSQL records database with append-only ledgers
- 0019. Scale-to-zero with office hours, a wake gate and a cell agent
- 0022. UPI AutoPay renewals and nightly encrypted backups
- Change note: role-based access with a per-access audit log
- Master key: Recovery Kit, split shares and wrong-key starts
- VaqardBridgeViewController
- postgres
- Onboarding plan: test company now, paying companies provisioned on sign-up
- on
- SceneDelegate
- articles.ts
- gate.js
- Staging install
- docker
- web
- pnpm-workspace.yaml
- verhoeff_ok
- concurrency
- Package.swift
- CapApp-SPM/README.md
- 10-glitchtip.sh
- restore-drill.sh
- update.sh
- vaqard-desktop

## God Nodes (most connected - your core abstractions)
1. `create_app()` - 208 edges
2. `Settings` - 74 edges
3. `Database` - 73 edges
4. `utcnow()` - 72 edges
5. `useAuth()` - 65 edges
6. `Settings` - 51 edges
7. `react` - 50 edges
8. `write_master_secret()` - 49 edges
9. `User` - 47 edges
10. `now_iso()` - 45 edges

## Surprising Connections (you probably didn't know these)
- `Feature-gated (404 when the flag is off)` --references--> `proofs_run()`  [INFERRED]
  docs/API.md → apps/api/vaqard/main.py
- `Decision` --references--> `audit_log()`  [INFERRED]
  docs/adr/0004-append-only-hash-chained-audit-log.md → control-plane/control/console.py
- `Request flows` --references--> `audit_log()`  [INFERRED]
  docs/ARCHITECTURE.md → control-plane/control/console.py
- `Decision` --references--> `migrate()`  [INFERRED]
  docs/adr/0018-postgres-records-database.md → control-plane/control/db.py
- `Final-round changes: ready to switch on` --references--> `test_mask_ids()`  [INFERRED]
  docs/FINAL_ROUND_CHANGES.md → apps/api/tests/test_units.py

## Import Cycles
- 2-file cycle: `control-plane/control/autopay.py -> control-plane/control/billing.py -> control-plane/control/autopay.py`

## Communities (208 total, 27 thin omitted)

### Community 0 - "utcnow"
Cohesion: 0.07
Nodes (44): authenticated(), cancel(), charged(), current(), describe(), on_event(), renewal_terms(), _set() (+36 more)

### Community 1 - "Settings"
Cohesion: 0.05
Nodes (23): invite_staff(), build(), LazyCloud, main(), app_env(), _env(), render(), load() (+15 more)

### Community 2 - "pytest"
Cohesion: 0.06
Nodes (37): audit(), docs(), login(), test_allowed_access_writes_one_row_each(), test_direct_link_to_another_persons_file_is_refused_and_audited(), test_forged_link_to_missing_document_is_audited(), test_hr_link_outside_department_is_refused(), test_lists_are_filtered_by_logged_in_user() (+29 more)

### Community 3 - "formatDate"
Cohesion: 0.07
Nodes (58): Milestone, Progress, PROGRESS_EVENT, ProgressTask, tierOf(), findAnchor(), focusGuideButton(), Place (+50 more)

### Community 4 - "react"
Cohesion: 0.07
Nodes (44): asList(), KDocument, qs(), SearchResponse, UploadRequest, UploadResult, ACTION_GROUP, ScanBadge() (+36 more)

### Community 5 - "create_app"
Cohesion: 0.06
Nodes (48): create_app(), approve(), can_upload(), _check_approvals(), _check_dept(), _check_role(), client_ip(), _company() (+40 more)

### Community 6 - "User"
Cohesion: 0.07
Nodes (21): authenticate(), can_open(), issue_token(), load_user(), LoginRefused, User, user_from_token(), visible_clause() (+13 more)

### Community 7 - "useAuth"
Cohesion: 0.08
Nodes (39): ApprovalTicket, Decoy, InsiderAlert, App(), PAGES, useAuth(), MyDataCard(), HelpDialog() (+31 more)

### Community 8 - "crypto.py"
Cohesion: 0.08
Nodes (31): test_fts_query_is_safe(), test_other_master_cannot_unwrap(), test_provider_switch(), test_rules_pick_best_and_tie_defers(), test_snippet_escapes_html(), test_wrap_roundtrip_and_binding(), by_gemini(), by_ollama() (+23 more)

### Community 9 - "lifecycle.py"
Cohesion: 0.10
Nodes (25): ServerSpec, emails(), log_event(), aware(), close_session(), Fleet, minutes_left(), _open() (+17 more)

### Community 10 - "api.ts"
Cohesion: 0.06
Nodes (45): Account, AppConfig, APPROVABLE, AuditEntry, Checkpoint, Classification, COUNTS_FOR_PROGRESS(), DeletionRequest (+37 more)

### Community 11 - "json"
Cohesion: 0.07
Nodes (14): effective_approvals(), AckBody, DecoyBody, WatchedAuditLog, AuditLog, _entry_hash(), summary(), load_samples() (+6 more)

### Community 12 - "test_proofs.py"
Cohesion: 0.08
Nodes (32): _audit(), _demo(), test_access_log_drops_query_strings(), test_audit_details_mask_typed_secrets_ids_and_emails(), test_demo_password_never_reaches_the_browser(), test_demo_sign_in_is_off_outside_demo_mode(), test_validation_errors_do_not_echo_what_was_sent(), docs() (+24 more)

### Community 13 - "backup.py"
Cohesion: 0.09
Nodes (25): BackupError, checkpoints(), decrypt(), derive_key(), _Encryptor, _files(), _is_sqlite(), main() (+17 more)

### Community 14 - "ops.py"
Cohesion: 0.06
Nodes (17): Event, EventBatch, register(), ExpEvent, register(), list_results(), record(), results() (+9 more)

### Community 15 - "gate.py"
Cohesion: 0.12
Nodes (25): _company(), gate_code(), gate_page(), gate_status(), _gate_user(), gate_verify(), status(), wake() (+17 more)

### Community 16 - "with"
Cohesion: 0.05
Nodes (46): name, runs-on, steps, timeout-minutes, concurrency, cancel-in-progress, group, name (+38 more)

### Community 17 - "mount"
Cohesion: 0.09
Nodes (32): all_roles(), approval_problems(), can_assign(), lockout_problem(), problems(), rank_of(), role_json(), role_row() (+24 more)

### Community 18 - "console.py"
Cohesion: 0.18
Nodes (28): leads(), adjust_credits(), audit(), audit_log(), _cell(), _csrf(), customer(), customers() (+20 more)

### Community 19 - "portal.py"
Cohesion: 0.21
Nodes (33): csrf_ok(), csrf_token(), company(), after_hours_people(), always_on(), autopay_return(), autopay_switch(), _back() (+25 more)

### Community 20 - "adr/README.md"
Cohesion: 0.05
Nodes (36): ADR-0004: Append-only, hash-chained audit log with post-quantum signed checkpoints, Consequences, Context, Decision, Log, ADR-0008: Company-defined role ladder and permission matrix, no built-in admin, Consequences, Context (+28 more)

### Community 21 - "web/package.json"
Cohesion: 0.06
Nodes (41): dependencies, @capacitor/core@^9.1.0, @fontsource/ibm-plex-mono@^5.3.0, @fontsource/public-sans@^5.3.0, lucide-react@^1.87.0, pdfjs-dist@^6.5.438, react@^19.3.1, react-dom@^19.3.1 (+33 more)

### Community 22 - "test"
Cohesion: 0.05
Nodes (41): run, CP_TEST_DATABASE_URL, POSTGRES_DB, POSTGRES_PASSWORD, name, runs-on, steps, timeout-minutes (+33 more)

### Community 23 - "ApiError"
Cohesion: 0.09
Nodes (22): ApiError, AuditVerify, OtpPending, BrandCard(), Fact, useChainCheck(), useProtectionFacts(), StackedLogo() (+14 more)

### Community 24 - "Part 2. Account and KYC"
Cohesion: 0.05
Nodes (40): 10. Create the demo reviewer account (only if Razorpay insists on a login), 11. Upload the papers, 12. Video KYC, 13. Submit and wait, 14. Make the test keys, 15. Put the test keys in the checkout server, 16. Turn on Subscriptions (for UPI AutoPay renewals), 17. Add the webhook (test mode) (+32 more)

### Community 25 - "Database"
Cohesion: 0.13
Nodes (23): Database, lookup(), _bind_master_key(), audit_verify(), my_access(), my_progress(), open_request_count(), _all_passed() (+15 more)

### Community 26 - "test_rag.py"
Cohesion: 0.15
Nodes (28): test_answer_repeating_another_departments_document_is_blocked(), _client(), _h(), _mode(), _owners(), _payslips(), _setup(), test_authorisation_is_checked_before_the_cache_is_touched() (+20 more)

### Community 27 - "docs/README.md"
Cohesion: 0.13
Nodes (9): vaqard-deploy.sh script, Chat log, Log, Master prompt (owner's brief), Log, Monorepo layout, Log, Other checks (+1 more)

### Community 28 - "Toast.tsx"
Cohesion: 0.10
Nodes (26): Shield, SHIELD_TEXT, startNativeCaptureAudit(), useScreenGuard(), Ctx, Kind, ToastApi, ToastItem (+18 more)

### Community 29 - "with"
Cohesion: 0.06
Nodes (36): concurrency, cancel-in-progress, group, DIGEST, IMAGE, env, name, permissions (+28 more)

### Community 30 - "now_iso"
Cohesion: 0.10
Nodes (25): set_password(), now_iso(), hash_password(), password_problem(), EraseBody, register(), ask(), close_requests() (+17 more)

### Community 31 - "pages.ts"
Cohesion: 0.20
Nodes (34): icon(), esc(), about(), btn(), contact(), ctaBand(), disclosure(), download() (+26 more)

### Community 32 - "test_commercial.py"
Cohesion: 0.12
Nodes (23): _admin(), _docx(), _png(), _settings(), test_a_different_master_key_cannot_start_an_existing_vault(), test_admin_can_send_a_test_email(), test_every_type_is_watermarked_on_view_and_download_even_with_the_flag_off(), test_fresh_install_without_a_proper_setup_code_is_locked() (+15 more)

### Community 33 - "backups.py"
Cohesion: 0.11
Nodes (11): done(), _due_after(), housekeeping(), last_done(), _one(), purge(), _remove(), start() (+3 more)

### Community 34 - "test_billing.py"
Cohesion: 0.18
Nodes (27): company_id(), pay(), row(), signup(), verify_email(), _approve(), _charged(), _setup() (+19 more)

### Community 35 - "live_company"
Cohesion: 0.15
Nodes (27): grant(), unb64(), verify(), live_company(), mon(), set_period_end(), _asleep(), _state() (+19 more)

### Community 36 - "vaqard/config.py"
Cohesion: 0.09
Nodes (5): main(), check(), main(), read_master_secret(), RateLimiter

### Community 37 - "Alerts"
Cohesion: 0.10
Nodes (6): Alerts, _env_int(), _iso(), _now(), routes(), Rules

### Community 38 - "RagSearch"
Cohesion: 0.10
Nodes (10): test_cache_keys_are_per_install(), _key(), mask(), RagSearch, Decisions, Decisions, Log, Master plan (+2 more)

### Community 39 - "account_links.py"
Cohesion: 0.10
Nodes (17): ForgotBody, _now(), register(), check(), digest(), forgot(), invite(), issue() (+9 more)

### Community 40 - "analyze"
Cohesion: 0.06
Nodes (31): if, name, runs-on, steps, strategy, timeout-minutes, jobs, analyze (+23 more)

### Community 41 - "test_ops.py"
Cohesion: 0.14
Nodes (26): audit(), client(), _exp(), login(), outbox(), reports(), set_email(), _settings() (+18 more)

### Community 42 - "errors.py"
Cohesion: 0.09
Nodes (15): test_scrub_removes_people_and_secrets(), test_mask_ids(), capture(), clean(), ClientError, register(), client_error(), scrub() (+7 more)

### Community 43 - "layout.ts"
Cohesion: 0.10
Nodes (19): EVENT_NAME, SITE_JS, CSS_PATH, current(), ESC, JS_PATH, JSON_LD, megaMenu() (+11 more)

### Community 44 - "environment"
Cohesion: 0.06
Nodes (31): GEMINI_API_KEY, GEMINI_EMBED_MODEL, GEMINI_MODEL, OLLAMA_API_KEY, OLLAMA_MODEL, OLLAMA_URL, VAQARD_AI_PROVIDER, VAQARD_EMAIL_OTP (+23 more)

### Community 45 - "control/auth.py"
Cohesion: 0.11
Nodes (15): accept_invite(), check_code(), create_session(), end_session(), invited(), issue_code(), otpauth_uri(), RateLimit (+7 more)

### Community 46 - "otp.py"
Cohesion: 0.12
Nodes (20): demo_login(), finish_sign_in(), login(), otp_resend(), email_for(), otp_verify(), session_or_code(), test_email() (+12 more)

### Community 47 - "Insights.tsx"
Cohesion: 0.14
Nodes (26): post(), LABEL, DataRequest, ExperimentResult, ExperimentVariant, ops, SalesLead, startErrorReports() (+18 more)

### Community 48 - "Settings"
Cohesion: 0.11
Nodes (15): client(), test_email_codes_turn_on_when_mail_is_configured(), test_legacy_watermark_flag_is_still_accepted(), client(), outbox(), _settings(), test_account_without_email_is_refused_and_logged(), test_all_features_leaves_email_otp_out_unless_named() (+7 more)

### Community 49 - "vaqard/main.py"
Cohesion: 0.13
Nodes (22): CaptureEventBody, DeleteRequestBody, DemoLoginBody, EmployeeBody, EmployeePatch, LoginBody, NewUserBody, OtpBody (+14 more)

### Community 50 - "leaktrace.py"
Cohesion: 0.14
Nodes (18): test_codes_are_unambiguous_and_unique(), _codes_in(), _docx(), embed(), extract(), _from_lsb(), _from_zw(), _lsb_payload() (+10 more)

### Community 51 - "cells.py"
Cohesion: 0.16
Nodes (13): period_end_text(), backup_done(), backup_start(), BackupDone, get_licence(), heartbeat(), Heartbeat, register() (+5 more)

### Community 52 - "README.md"
Cohesion: 0.08
Nodes (24): Access control, Audit log, Commercial release guardrails (6 Dec 2026), Compliance pointer, Log, Security note, What is encrypted, What is not protected yet (honest gaps) (+16 more)

### Community 53 - "Kavach pricing research (4 Dec 2026)"
Cohesion: 0.08
Nodes (25): 0. Per-install pricing (current), 10. Open questions for the owner, 1. The answer in short, 2. What we are pricing, 3.1 AI (Gemini, paid tier), 3.2 Hosting, 3.3 Payments and app stores, 3.4 Other fixed costs (per month, ex-GST) (+17 more)

### Community 54 - "LlmGuard"
Cohesion: 0.14
Nodes (8): _guard(), test_out_of_scope_chunks_dropped_and_context_capped(), _int(), LlmGuard, Report, _shingles(), _transport(), GeminiQueryEmbedder

### Community 55 - "mobile/package.json"
Cohesion: 0.10
Nodes (21): config, dependencies, @capacitor/android@^9.1.0, @capacitor/core@^9.1.0, @capacitor/ios@^9.1.0, description, devDependencies, @capacitor/cli@^9.1.0 (+13 more)

### Community 56 - "site.test.ts"
Cohesion: 0.14
Nodes (20): buyHref(), CHECKOUT, FAQ, Feature, featureBySlug(), FEATURES, maxYearlyOff(), minYearlyOff() (+12 more)

### Community 57 - "A. Today"
Cohesion: 0.08
Nodes (24): A1. Make the repo private, A2. Move CI to your own runner (the CI_MODE switch), A3. Move the SSH key out of Downloads and make a shortcut, A4. Redeploy vaqard.vaquah.in (turns the site from Kavach into Vaqard), A4b. Turn on auto-deploy (every merge to main goes live by itself), A5. First admin sign-in: Recovery Kit, A6. Remove the demo accounts and turn on two-factor, A7. Email sign-in codes (Resend key) (+16 more)

### Community 58 - "oracle_per_install.py"
Cohesion: 0.10
Nodes (13): How the numbers are built, Log, Pricing (current proposal), business(), customer(), fixed(), margin(), margin() (+5 more)

### Community 59 - "hmac"
Cohesion: 0.19
Nodes (16): test_rfc6238_reference_vector(), check_second_factor(), throttle(), totp_enable(), totp_start(), _backup_hash(), code_at(), _keys() (+8 more)

### Community 60 - "clamav"
Cohesion: 0.09
Nodes (22): condition, environment, healthcheck, image, restart, security_opt, volumes, clamav (+14 more)

### Community 61 - "deploy"
Cohesion: 0.09
Nodes (22): concurrency, cancel-in-progress, group, env, if, runs-on, steps, timeout-minutes (+14 more)

### Community 62 - "secrets"
Cohesion: 0.19
Nodes (14): key_id(), main(), test_bad_shares_are_caught(), test_every_k_subset_rebuilds_and_fewer_do_not(), split_recovery_kit(), _checksum(), combine(), decode() (+6 more)

### Community 63 - "BreachKit"
Cohesion: 0.13
Nodes (5): BreachKit, IncidentBody, IncidentPatch, routes(), _utc()

### Community 64 - "Audit.tsx"
Cohesion: 0.15
Nodes (18): AUDIT_ACTIONS, AuditOutcome, auditOutcome(), AuditPage, OutcomeBadge(), shortHash(), Audit(), exportExcel() (+10 more)

### Community 65 - "api"
Cohesion: 0.16
Nodes (15): api, Incident, TotpEnrolment, download(), downloadDocument(), saveBlob(), Incidents(), fail() (+7 more)

### Community 66 - "backup"
Cohesion: 0.10
Nodes (20): build, command, environment, image, profiles, read_only, restart, security_opt (+12 more)

### Community 67 - "tauri.conf.json"
Cohesion: 0.10
Nodes (19): app, security, windows, build, beforeBuildCommand, beforeDevCommand, devUrl, frontendDist (+11 more)

### Community 68 - "steps"
Cohesion: 0.10
Nodes (19): GH_TOKEN, REF, jobs, push, name, on, push, workflow_dispatch (+11 more)

### Community 69 - "test_llm_guard.py"
Cohesion: 0.15
Nodes (12): _generate_bodies(), _llm_rows(), test_answer_echoing_injection_is_blocked(), test_every_llm_call_is_audited_without_raw_content(), test_ids_and_links_in_the_answer_are_scrubbed(), test_injection_cut_is_linear_and_matches_the_sentence_regex(), test_injection_text_in_documents_is_cut(), test_pii_is_masked_and_masking_is_stable() (+4 more)

### Community 70 - "write_master_secret"
Cohesion: 0.23
Nodes (14): _client(), test_off_by_default_dashboard_at_root(), test_site_at_root_dashboard_at_app(), _client(), _enrol(), _h(), test_admin_must_enrol_before_anything_else(), test_another_admin_resets_a_lost_phone() (+6 more)

### Community 71 - "audit_export.py"
Cohesion: 0.13
Nodes (13): build_xlsx(), outcome_of(), _text(), audit_export(), delete_request(), list_documents(), proofs_run(), retype() (+5 more)

### Community 72 - "_serve"
Cohesion: 0.15
Nodes (14): test_capture_events_are_rate_limited(), test_platform_comes_from_the_origin_a_browser_cannot_send(), allow_event(), client_platform(), event_detail(), get_mode(), refusal(), set_mode() (+6 more)

### Community 73 - "Layout.tsx"
Cohesion: 0.19
Nodes (14): AccessEntry, ActionBadge(), RoleBadge(), openHelp(), AccountMenu(), ANCHOR, GuideButton(), initials() (+6 more)

### Community 74 - "test_console.py"
Cohesion: 0.24
Nodes (14): new_totp_secret(), totp_at(), add_staff(), login(), test_cli_emails_the_link_and_prints_no_secret(), test_lockout_after_five_failures(), test_roles_and_export(), test_staff_actions_need_csrf() (+6 more)

### Community 75 - "package.json"
Cohesion: 0.12
Nodes (17): devDependencies, turbo@^2.11.13, engines, node, name, packageManager, private, scripts (+9 more)

### Community 76 - "test_leak_tracer.py"
Cohesion: 0.29
Nodes (13): c(), _client(), _docx(), last_access(), login(), _png(), test_each_copy_traces_back_to_its_download(), test_off_by_default_no_ref_in_stamp() (+5 more)

### Community 77 - "compilerOptions"
Cohesion: 0.12
Nodes (16): compilerOptions, allowImportingTsExtensions, isolatedModules, jsx, lib, module, moduleResolution, noEmit (+8 more)

### Community 78 - "hours.py"
Cohesion: 0.22
Nodes (10): can_change(), describe(), in_hours(), next_open(), _t(), validate(), _window(), test_change_lock() (+2 more)

### Community 79 - "caddy"
Cohesion: 0.12
Nodes (16): depends_on, environment, image, ports, restart, volumes, VAQARD_DOMAIN, VAQARD_TRUST_PROXY (+8 more)

### Community 80 - "updates"
Cohesion: 0.12
Nodes (16): patterns, actions, minor-and-patch, dependency-name, versions, update-types, day, interval (+8 more)

### Community 81 - "ScopedStore"
Cohesion: 0.14
Nodes (6): fake_gemini(), fake_transport(), test_scoped_store_ranks_exactly_like_haystacks_filter(), _vec(), _scope_ids(), ScopedStore

### Community 82 - "fastapi_testclient"
Cohesion: 0.20
Nodes (10): client(), last(), person(), _settings(), test_company_cannot_lock_itself_out(), test_ladder_order_create_below_and_delete(), test_list_without_open_hides_text_in_search(), test_matrix_change_takes_effect_at_once_and_is_audited() (+2 more)

### Community 83 - "Native apps and screenshot protection"
Cohesion: 0.15
Nodes (8): MainActivity, Build locally, Identity (rename here), Log, Native apps and screenshot protection, Screenshot protection by platform, Server side (`VAQARD_FEATURES=screen_protect`), Test on real devices before a release

### Community 84 - "test_accounts.py"
Cohesion: 0.25
Nodes (12): client(), login(), setup(), test_admin_adds_people_and_temporary_password_must_change(), test_deactivate_ends_sessions_and_last_admin_is_protected(), test_employee_transfer_moves_documents_scope(), test_fresh_install_has_no_users_and_no_demo(), test_hr_manages_only_lower_levels_in_their_department() (+4 more)

### Community 85 - "TTLCache"
Cohesion: 0.22
Nodes (3): test_every_cache_entry_has_a_bounded_ttl(), test_unreachable_redis_is_skipped_not_waited_on(), TTLCache

### Community 86 - "test_screen_protect.py"
Cohesion: 0.31
Nodes (11): client(), first_doc(), last(), login(), make(), set_mode(), test_apps_mode_refuses_the_browser_with_audit(), test_capture_attempts_are_audited_with_the_document_only_if_visible() (+3 more)

### Community 87 - "test_split_recovery.py"
Cohesion: 0.22
Nodes (7): _client(), test_split_kit_download_confirm_and_offline_rebuild(), test_split_kit_off_by_default(), git(), history(), main(), render()

### Community 88 - "test_signup_verify.py"
Cohesion: 0.17
Nodes (8): _google(), _start(), test_google_off_without_a_client(), test_google_rejects_bad_state_and_unverified_email(), test_google_sign_in_confirms_the_email(), test_only_the_confirmed_address_is_used(), test_tampered_cookie_is_ignored(), test_wrong_code_then_right_code()

### Community 89 - "kit.py"
Cohesion: 0.26
Nodes (7): main(), key_id_in(), KitError, seal(), _stretch(), unseal(), master_key_id()

### Community 90 - "fitz"
Cohesion: 0.26
Nodes (5): font(), main(), save_scan_pdf(), scan_image(), text_pdf()

### Community 91 - ".__init__"
Cohesion: 0.19
Nodes (4): _float(), _int(), LoadMeter, RagConfig

### Community 92 - "io"
Cohesion: 0.26
Nodes (7): apply(), stamp_text(), watermark_docx(), watermark_image(), watermark_pdf(), watermark_text(), WatermarkError

### Community 95 - "credits.py"
Cohesion: 0.31
Nodes (6): balance(), chargeable(), debit_session(), expire(), month_start(), used_this_month()

### Community 96 - "redis"
Cohesion: 0.15
Nodes (13): keygen, condition, command, depends_on, image, networks, read_only, restart (+5 more)

### Community 97 - "vaqard"
Cohesion: 0.15
Nodes (13): redis, condition, vaqard, depends_on, extra_hosts, image, networks, ports (+5 more)

### Community 98 - "test_approvals.py"
Cohesion: 0.35
Nodes (9): client(), last(), person(), test_clerk_upload_needs_one_approval_per_upload(), test_per_person_rules_set_at_registration_and_only_from_above(), test_rules_are_set_from_above_and_need_the_permission(), test_search_can_need_approval_off_by_default(), test_view_rule_and_rejection() (+1 more)

### Community 99 - "test_breach_kit.py"
Cohesion: 0.30
Nodes (8): c(), _client(), iso(), login(), test_incident_pulls_timeline_documents_and_people_for_the_suspect(), test_off_by_default(), test_only_admins_and_bad_windows_refused(), test_report_has_board_cert_in_notices_and_chain_evidence()

### Community 100 - "test_employee_upload.py"
Cohesion: 0.38
Nodes (9): ask(), client(), last(), login(), test_cancelled_request_cannot_be_used_and_hr_uploads_unchanged(), test_only_requesters_in_scope_can_open_requests(), test_request_lets_one_upload_to_own_record_then_closes(), test_without_a_request_employees_cannot_upload() (+1 more)

### Community 101 - "desktop/package.json"
Cohesion: 0.18
Nodes (11): description, devDependencies, @tauri-apps/cli@^2.13.0, name, private, scripts, app, dev (+3 more)

### Community 103 - "postgres"
Cohesion: 0.17
Nodes (12): POSTGRES_DB, POSTGRES_PASSWORD_FILE, POSTGRES_USER, interval, retries, test, environment, healthcheck (+4 more)

### Community 104 - "worker"
Cohesion: 0.17
Nodes (12): disable, worker, build, command, env_file, healthcheck, image, read_only (+4 more)

### Community 105 - "Vaqard HTTP API (v1)"
Cohesion: 0.17
Nodes (11): Approval rules and tickets, Auth, Config, Documents, Employees, Feature-gated (404 when the flag is off), Log, People (`people.manage`) (+3 more)

### Community 106 - "steps"
Cohesion: 0.26
Nodes (12): steps, steps, steps, GITHUB_TOKEN, TURBO_TELEMETRY_DISABLED, VAQARD_OLLAMA_DISABLED, env, if (+4 more)

### Community 107 - "scripts"
Cohesion: 0.18
Nodes (10): description, name, private, scripts, dev, keys, lint, samples (+2 more)

### Community 108 - "ocr.py"
Cohesion: 0.35
Nodes (8): health(), _docx(), extract(), Extracted, ocr_image_bytes(), OcrUnavailable, _pdf(), tesseract_available()

### Community 109 - "glitchtip"
Cohesion: 0.18
Nodes (11): ENABLE_ADMIN, ENABLE_OPENAPI, ENABLE_USER_REGISTRATION, SERVER_ROLE, depends_on, env_file, environment, image (+3 more)

### Community 111 - "audit"
Cohesion: 0.20
Nodes (10): name, permissions, runs-on, timeout-minutes, jobs, audit, name, permissions (+2 more)

### Community 112 - "test_audit_export.py"
Cohesion: 0.38
Nodes (7): client(), export(), login(), test_admin_exports_every_row_with_outcome(), test_cells_can_never_run_as_formulas(), test_only_audit_readers_can_export_and_export_is_audited(), test_outcome_filter_matches_the_page()

### Community 113 - "test_progress.py"
Cohesion: 0.31
Nodes (7): client(), _client(), _setup(), test_admin_checklist_ticks_from_the_server(), test_employee_gets_their_own_tasks_and_no_health(), test_longest_run(), test_off_by_default()

### Community 114 - "lib.rs"
Cohesion: 0.22
Nodes (3): client_info(), ClientInfo, RECORDERS

### Community 115 - "2026-12-07 04:00 IST: audit after PRs 21–35"
Cohesion: 0.20
Nodes (10): 2026-12-07 04:00 IST: audit after PRs 21–35, 2026-12-07 04:45 IST: re-check after PRs 33–38, Built and verified, Gaps closed since the last audit, Log, Owner steps before the first paying company, Production readiness audit, Security and operations gaps left (not features) (+2 more)

### Community 116 - "Runbook: control plane (deploy, operate, recover)"
Cohesion: 0.20
Nodes (10): 1. One-time Oracle setup (Harkeswanen tenancy, Pay As You Go), 2. Deploy the control plane, 3. First real company (test mode end to end), 4. Everyday operations, 5. Backups and recovery, Company servers (nightly, ADR 0022), Control plane, Log (+2 more)

### Community 117 - "Demo runbook (finale, 5 Dec 2026)"
Cohesion: 0.20
Nodes (9): Before you leave, Clean start right before presenting, Demo mode (required for the finale), Demo runbook (finale, 5 Dec 2026), Extras (switch on with `VAQARD_FEATURES=proofs_page,access_view,id_masking`, then `docker compose down -v && up -d`), If asked "why Ollama Cloud, not a local model?", If something breaks, Log (+1 more)

### Community 118 - "Deploy the public install (vaqard.vaquah.in), ₹0/month"
Cohesion: 0.20
Nodes (10): 1. Server (Oracle Cloud, Always Free), 2. DNS (Hostinger), 3. Finish, Auto-deploy on every merge (`.github/workflows/deploy.yml`), Deploy the public install (vaqard.vaquah.in), ₹0/month, Email sign-in codes, Log, Signed image updates (once `release.yml` has run on main) (+2 more)

### Community 119 - "How it works, in diagrams"
Cohesion: 0.20
Nodes (10): Class diagram, Data model (ER), How it works, in diagrams, Object diagram, Opening a file: allowed or denied, Searching: full-text or RAG, always role-filtered, Tamper-evident audit log, Two-person deletion (+2 more)

### Community 120 - "tasks"
Cohesion: 0.20
Nodes (9): dependsOn, outputs, $schema, tasks, build, lint, test, typecheck (+1 more)

### Community 121 - "CapacitorView"
Cohesion: 0.25
Nodes (3): CapacitorApp, .body, CapacitorView

### Community 122 - "Release and roll back an install"
Cohesion: 0.22
Nodes (6): Before you release, Log, Never, Release, Release and roll back an install, Roll back

### Community 123 - "Architecture"
Cohesion: 0.22
Nodes (9): employees(), Architecture, Control plane (6 Dec 2026), Data model (SQLite, one file), Log, Module map (`apps/api/vaqard`), Module map (apps/api/vaqard), One install (+1 more)

### Community 125 - "Roles"
Cohesion: 0.44
Nodes (8): approvalNeeds(), Roles(), add(), label(), move(), run(), toggle(), toggleRule()

### Community 126 - "People"
Cohesion: 0.33
Nodes (6): People(), addEmployee(), addUser(), run(), setEmail(), transfer()

### Community 127 - "Changelog"
Cohesion: 0.22
Nodes (9): 2026-12-04: v1, 2026-12-05 / 06: finale and first production install, 2026-12-06: commercial release (merged 6 Dec 23:03 IST to 7 Dec 02:22 IST), 2026-12-07: approved prices and repo rename, 2026-12-07: control plane, passphrase kit, docs, 2026-12-07: security and ops gaps closed, docs as logs, 2026-12-07: security follow-ups, Changelog (+1 more)

### Community 128 - "web"
Cohesion: 0.22
Nodes (9): web, build, env_file, image, read_only, restart, security_opt, tmpfs (+1 more)

### Community 129 - "x-control"
Cohesion: 0.22
Nodes (9): x-control, build, env_file, image, read_only, restart, security_opt, tmpfs (+1 more)

### Community 131 - "Launch checklist: everything before Kavach goes to a paying company"
Cohesion: 0.22
Nodes (9): 1. Accounts and access, 2. Data protection and compliance (DPDP Act 2023), 3. Per-company server, 4. Billing, 5. CI/CD and security, 6. Apps, Finale change (5 Dec), Launch checklist: everything before Kavach goes to a paying company (+1 more)

### Community 132 - "with"
Cohesion: 0.22
Nodes (9): with, cache, cache-dependency-path, fetch-depth, if-no-files-found, name, node-version, path (+1 more)

### Community 133 - "main"
Cohesion: 0.29
Nodes (7): build(), fake_gemini(), transport(), vec(), free_port(), main(), run()

### Community 134 - "malware.py"
Cohesion: 0.36
Nodes (3): Infected, scan(), ScannerDown

### Community 135 - "services"
Cohesion: 0.25
Nodes (7): image, pull_policy, services, keygen, vaqard, image, pull_policy

### Community 136 - "oracle-cloud-init.yaml"
Cohesion: 0.25
Nodes (7): package_update, packages, runcmd, write_files, content, path, permissions

### Community 137 - "Data map (DPDP Act 2023, DPDP Rules 2025)"
Cohesion: 0.25
Nodes (8): Data map (DPDP Act 2023, DPDP Rules 2025), Harkeswanen's control plane (PR 30), Inside each company install (one server per company), Leaves the install only when switched on, Log, Rights and duties covered in the product, Roles under the Act, Sub-processors (for the DPA)

### Community 138 - "Future updates (roadmap)"
Cohesion: 0.25
Nodes (8): Control plane follow-ups (after PR 30), Future updates (roadmap), Log, Not planned, Phase 1: product fixes on the same server (done, PRs 21–29), Phase 2: sell and run many companies, Phase 3: larger and regulated customers, Suggested next features (added 6 Dec 2026)

### Community 139 - "Owner setup guide"
Cohesion: 0.25
Nodes (8): 1. The public install (vaqard.vaquah.in), 2. Before the first paying company, 3. Apps (only when wanted), Control plane accounts (PR 30), Done, Log, Owner setup guide, Resend key for email sign-in codes on kavach/vaqard (asked 6 Dec)

### Community 140 - "Finale checklist"
Cohesion: 0.24
Nodes (7): graphify (repo knowledge graph), Log, Working on this repo, Build, Finale checklist, Log, Owner (manual)

### Community 141 - "Contributing to Vaqard"
Cohesion: 0.29
Nodes (7): Contributing to Vaqard, Docs (owner rule, as in Invaq), Log, Rules that protect customers, Secrets, Style, Workflow

### Community 142 - "crash.py"
Cohesion: 0.48
Nodes (4): clean(), init(), scrub(), _walk()

### Community 143 - "cp-setup.sh"
Cohesion: 0.71
Nodes (6): ask(), fill_random(), get(), put(), cp-setup.sh script, step()

### Community 144 - "services"
Cohesion: 0.29
Nodes (6): services, volumes, caddy-config, caddy-data, glitchtip-uploads, pg-data

### Community 145 - "caddy"
Cohesion: 0.29
Nodes (7): depends_on, env_file, image, ports, restart, volumes, caddy

### Community 146 - "Harkeswanen control plane"
Cohesion: 0.29
Nodes (7): Harkeswanen control plane, How the pieces talk, Limits to know, Log, Run it locally, Run the tests, Settings

### Community 147 - "services"
Cohesion: 0.29
Nodes (6): internal, networks, cache, services, volumes, kavach-data

### Community 148 - "keygen"
Cohesion: 0.29
Nodes (7): build, command, image, restart, user, volumes, keygen

### Community 149 - "Vaqard documentation"
Cohesion: 0.29
Nodes (7): History (5 Dec finale), Log, Operations, Product and design, Security and compliance, Start here, Vaqard documentation

### Community 150 - "Standout features for commercial Kavach (6 Dec 2026)"
Cohesion: 0.29
Nodes (6): Log, Ranked shortlist, Recommendation, Sources, Standout features for commercial Kavach (6 Dec 2026), What the market tells us

### Community 151 - "Kavach vs Invaq: production gap review (4 Dec 2026)"
Cohesion: 0.29
Nodes (6): Gap table, Kavach vs Invaq: production gap review (4 Dec 2026), Log, Order of work (recommended), What Invaq is, in one paragraph, What Kavach already does better (keep)

### Community 152 - "Back up and restore an install"
Cohesion: 0.29
Nodes (7): Back up and restore an install, Data backup (manual), Key, Log, Nightly off-server backup (standalone install), Restore drill, Restore (same or new server)

### Community 153 - "Incident response"
Cohesion: 0.29
Nodes (7): 1. Triage (first hour), 2. Contain, 3. Notify, 4. Recover and learn, Deadlines (India), Incident response, Log

### Community 154 - "api"
Cohesion: 0.29
Nodes (7): defaults, name, runs-on, timeout-minutes, run, api, working-directory

### Community 155 - "default.json"
Cohesion: 0.33
Nodes (5): description, identifier, permissions, $schema, windows

### Community 156 - "CapacitorView.swift"
Cohesion: 0.47
Nodes (3): Capacitor, SwiftUI, UIKit

### Community 157 - "startTracking"
Cohesion: 0.53
Nodes (6): startTracking(), add(), flush(), onClick(), onHide(), onRoute()

### Community 158 - "ADR-0001: Python (FastAPI) API inside a pnpm + Turborepo monorepo"
Cohesion: 0.33
Nodes (5): ADR-0001: Python (FastAPI) API inside a pnpm + Turborepo monorepo, Consequences, Context, Decision, Log

### Community 159 - "ADR-0002: SQLite + FTS5 as the only database"
Cohesion: 0.33
Nodes (5): ADR-0002: SQLite + FTS5 as the only database, Consequences, Context, Decision, Log

### Community 160 - "ADR-0003: AES-256-GCM per file, keys wrapped with hybrid ML-KEM-768 + X25519"
Cohesion: 0.33
Nodes (5): ADR-0003: AES-256-GCM per file, keys wrapped with hybrid ML-KEM-768 + X25519, Consequences, Context, Decision, Log

### Community 161 - "ADR-0005: One install, one server and one master key per company"
Cohesion: 0.33
Nodes (5): ADR-0005: One install, one server and one master key per company, Consequences, Context, Decision, Log

### Community 162 - "ADR-0006: The company owner holds the only copy of the key (Recovery Kit); Harkeswanen holds none"
Cohesion: 0.33
Nodes (5): ADR-0006: The company owner holds the only copy of the key (Recovery Kit); Harkeswanen holds none, Consequences, Context, Decision, Log

### Community 163 - "ADR-0007: Optional behaviour behind `KAVACH_FEATURES`, off by default"
Cohesion: 0.33
Nodes (5): ADR-0007: Optional behaviour behind `KAVACH_FEATURES`, off by default, Consequences, Context, Decision, Log

### Community 164 - "ADR-0009: Load-aware search (FTS5 / Haystack RAG), local Redis cache, one guarded exit to the LLM"
Cohesion: 0.33
Nodes (5): ADR-0009: Load-aware search (FTS5 / Haystack RAG), local Redis cache, one guarded exit to the LLM, Consequences, Context, Decision, Log

### Community 165 - "ADR-0010: AI local first; cloud answers opt-in, Gemini 3.5 Flash-Lite primary, Ollama Cloud fallback"
Cohesion: 0.33
Nodes (5): ADR-0010: AI local first; cloud answers opt-in, Gemini 3.5 Flash-Lite primary, Ollama Cloud fallback, Consequences, Context, Decision, Log

### Community 166 - "ADR-0011: Hosting on Oracle Cloud, one Arm server per company, scale-to-zero"
Cohesion: 0.33
Nodes (5): ADR-0011: Hosting on Oracle Cloud, one Arm server per company, scale-to-zero, Consequences, Context, Decision, Log

### Community 167 - "ADR-0012: Compulsory watermark on every copy; optional per-copy leak tracer"
Cohesion: 0.33
Nodes (5): ADR-0012: Compulsory watermark on every copy; optional per-copy leak tracer, Consequences, Context, Decision, Log

### Community 168 - "ADR-0013: Native app shells (Capacitor, Tauri) with screenshot protection"
Cohesion: 0.33
Nodes (5): ADR-0013: Native app shells (Capacitor, Tauri) with screenshot protection, Consequences, Context, Decision, Log

### Community 169 - "ADR-0015: Email over plain SMTP per install (Resend for Harkeswanen's own installs)"
Cohesion: 0.33
Nodes (5): ADR-0015: Email over plain SMTP per install (Resend for Harkeswanen's own installs), Consequences, Context, Decision, Log

### Community 170 - "0016. Control plane is a separate package"
Cohesion: 0.33
Nodes (5): 0016. Control plane is a separate package, Consequences, Context, Decision, Log

### Community 171 - "0018. PostgreSQL records database with append-only ledgers"
Cohesion: 0.33
Nodes (5): 0018. PostgreSQL records database with append-only ledgers, Consequences, Context, Decision, Log

### Community 172 - "0019. Scale-to-zero with office hours, a wake gate and a cell agent"
Cohesion: 0.33
Nodes (5): 0019. Scale-to-zero with office hours, a wake gate and a cell agent, Consequences, Context, Decision, Log

### Community 173 - "0022. UPI AutoPay renewals and nightly encrypted backups"
Cohesion: 0.33
Nodes (5): 0022. UPI AutoPay renewals and nightly encrypted backups, AutoPay, Backups, Log, Rejected

### Community 174 - "Change note: role-based access with a per-access audit log"
Cohesion: 0.33
Nodes (5): Change note: role-based access with a per-access audit log, Log, Show it live (about 3 minutes), Tests that prove it, The change we were given

### Community 175 - "Master key: Recovery Kit, split shares and wrong-key starts"
Cohesion: 0.33
Nodes (6): At setup (company owner), Log, Master key: Recovery Kit, split shares and wrong-key starts, Restore the key on a new server, Suspected key exposure, "This vault was created with a different master key"

### Community 177 - "postgres"
Cohesion: 0.40
Nodes (5): postgres, condition, depends_on, depends_on, depends_on

### Community 178 - "Onboarding plan: test company now, paying companies provisioned on sign-up"
Cohesion: 0.40
Nodes (5): Log, Onboarding plan: test company now, paying companies provisioned on sign-up, Phase 1: testing (now, ₹0 a month), Phase 2: first paying company (sign-up = server, automatically), Website hosting (owner question, 7 Dec: Vercel for the site, Oracle for the app?)

### Community 179 - "on"
Cohesion: 0.40
Nodes (5): on, pull_request, push, workflow_dispatch, branches

### Community 182 - "articles.ts"
Cohesion: 0.50
Nodes (3): Article, ARTICLES, runs()

### Community 183 - "gate.js"
Cohesion: 1.00
Nodes (3): poll(), say(), wake()

### Community 184 - "Staging install"
Cohesion: 0.50
Nodes (4): Log, Set up (once), Staging install, Use

### Community 185 - "docker"
Cohesion: 0.50
Nodes (4): name, runs-on, timeout-minutes, docker

### Community 186 - "web"
Cohesion: 0.50
Nodes (4): web, name, runs-on, timeout-minutes

### Community 187 - "pnpm-workspace.yaml"
Cohesion: 0.50
Nodes (3): overrides, tar, packages

### Community 188 - "verhoeff_ok"
Cohesion: 0.67
Nodes (3): _aadhaar(), aadhaar(), verhoeff_ok()

### Community 189 - "concurrency"
Cohesion: 0.67
Nodes (3): concurrency, cancel-in-progress, group

## Knowledge Gaps
- **4 isolated node(s):** `vaqard-desktop`, `.isCaptured`, `PackageDescription`, `ADR-0017`
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 1441 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **27 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `create_app()` connect `create_app` to `pytest`, `main`, `User`, `crypto.py`, `json`, `test_proofs.py`, `ops.py`, `mount`, `Database`, `test_rag.py`, `now_iso`, `test_commercial.py`, `vaqard/config.py`, `Alerts`, `RagSearch`, `test_ops.py`, `errors.py`, `otp.py`, `Settings`, `vaqard/main.py`, `leaktrace.py`, `hmac`, `secrets`, `BreachKit`, `write_master_secret`, `audit_export.py`, `_serve`, `test_leak_tracer.py`, `fastapi_testclient`, `test_accounts.py`, `test_screen_protect.py`, `test_split_recovery.py`, `test_approvals.py`, `test_breach_kit.py`, `test_employee_upload.py`, `ocr.py`, `test_audit_export.py`, `test_progress.py`, `Architecture`?**
  _High betweenness centrality (0.098) - this node is a cross-community bridge._
- **Are the 10 inferred relationships involving `create_app()` (e.g. with `AuditLog` and `LoginRefused`) actually correct?**
  _`create_app()` has 10 INFERRED edges - model-reasoned connections that need verification._
- **What connects `vaqard-desktop`, `.isCaptured`, `PackageDescription` to the rest of the system?**
  _4 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `utcnow` be split into smaller, more focused modules?**
  _Cohesion score 0.06655974338412189 - nodes in this community are weakly interconnected._
- **Why does `Final-round changes: ready to switch on` connect `test_proofs.py` to `create_app`, `User`, `_serve`, `crypto.py`, `errors.py`, `otp.py`, `Database`?**
  _High betweenness centrality (0.070) - this node is a cross-community bridge._
- **Are the 16 inferred relationships involving `Settings` (e.g. with `app_link()` and `deliver()`) actually correct?**
  _`Settings` has 16 INFERRED edges - model-reasoned connections that need verification._
- **Should `Settings` be split into smaller, more focused modules?**
  _Cohesion score 0.04908160192713038 - nodes in this community are weakly interconnected._