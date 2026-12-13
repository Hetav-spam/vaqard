# Master prompt (owner's brief)

<!-- doc-log:updated -->_Last updated 2026-12-13 14:52 IST. Dated history in the Log at the end._<!-- /doc-log:updated -->

**Update 6 Dec 2026 (owner):** Kavach is now a commercial product of **Harkeswanen**, no longer the 2AM Coders hackathon entry.

Source: team dashboard + submitted deck (`Kavach_NUC-09_2AM_Coders.pdf`) + IMS finale playbook, 4 Dec 2026.

- Problem **NUC-09 · Encrypted document vault with OCR search**, Nucleii & PMO track, IMS Hackathon 2026. Finale on
  **5 Dec 2026** at IMS, Ahmedabad: present, receive a change request, build it in 3 hours, present again.
- Playbook build list: pages Login, Upload, Search, Audit log; 3 roles (employee own / HR department / admin all);
  encrypt before saving with keys outside the code and prove the stored file is unreadable; type detected and editable;
  OCR + full-text search with highlights limited to allowed files; audit of every upload, view, download, search,
  read-only for users; 10 sample documents, 4 scanned; open source only, AI via Ollama, fictional data, README with
  Docker or one command; PPT security note, role matrix, search demo.
- Build a proper production-style project, **same monorepo approach and system design as Invaq**
  (pnpm + Turborepo, apps/ + packages/, MASTER_PLAN/chat-log/checklist docs, CLAUDE.md, graphify, CI, PR per change).
- New repo on the **second GitHub account (Hetav-spam), private**, created via Composio (main account's Actions minutes are used up).
- No Cloudflare-style services that could turn paid or interfere with Invaq. GitHub Actions is fine on the new account.
- Pre-build the deck's likely final-round changes (watermark, retention, two-person delete, new role, new type) but do
  **not** claim them in the deck.
- Owner wants "quantum" security → done honestly as post-quantum cryptography (ML-KEM-768 + X25519 key wrap,
  SHA3-256 chain, ML-DSA-65 signed checkpoints).
- Hosting: only Hostinger shared hosting → no server deploy; demo runs on a laptop with Docker.
- AI: owner's Mac can't run local models → **Ollama Cloud** via API key; rules-only fallback.
- Ask questions up front; keep docs updated; collect owner's manual steps for the end.

<!-- doc-log:start -->
## Log

- 2026-12-13 14:52 IST · Security headers from the ZAP scan: CORP, no Via (#62)
- 2026-12-13 14:15 IST · Docs: staging ZAP scan record, billing backup and link rotation (#61)
- 2026-12-13 04:17 IST · Billing server: nightly encrypted backup, crash reports fix, GlitchTip without Valkey (#60)
- 2026-12-13 03:19 IST · Price band by the buyer's real country, as Invaq (#59)
- 2026-12-13 02:31 IST · Search: permission check before the cache, bounded TTL, faster RAG under load (#58)
- 2026-12-07 03:35 IST · Docs: time-stamp every md, production-readiness audit, next features
- 2026-12-06 21:10 IST · Rebrand: Kavach is a product of Harkeswanen
- 2026-12-05 02:18 IST · Kavach v1: encrypted document vault with OCR search (#1)
<!-- /doc-log:end -->
