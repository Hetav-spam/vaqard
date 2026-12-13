# Finale checklist

<!-- doc-log:updated -->_Last updated 2026-12-13 14:52 IST. Dated history in the Log at the end._<!-- /doc-log:updated -->

Owner rule (from Invaq): every change that creates something to do before the event adds it here; tick only when done and verified.

## Build
- [x] Login + 3 roles, role gate on every request
- [x] Upload: encrypt before saving (AES-256-GCM, per-file key, ML-KEM-768 + X25519 wrap), key in Docker secret
- [x] Type detection (rules → Ollama Cloud → Other), editable by HR/Admin
- [x] OCR (Tesseract, in memory) + FTS5 search, highlighted, scope-filtered
- [x] Audit log: append-only triggers, SHA3-256 chain, ML-DSA-65 checkpoints
- [x] 10 fictional samples, 4 scans; 6 demo users
- [x] Deck test sheet automated (23 backend tests) + browser walk-through
- [x] Final-round changes behind flags (see FINAL_ROUND_CHANGES.md)
- [x] CI green on GitHub Actions (Hetav-spam/kavach, PR #1): API tests, web checks, Docker build + login smoke test
- [x] `docker compose up --build` verified on the team laptop (Docker 29.1.5, healthy)
- [x] Extras behind flags: live security proofs page, "who opened my file", Aadhaar/PAN masking (28 API tests pass)
- [x] Load-aware search (`rag_search`): FTS5 → Haystack RAG + Upstash TTL cache under high load; LLM guard harness (68 API tests pass)
- [ ] Merge the AI-provider and extras pull requests, then `git pull` + rebuild on the laptop

- [x] Finale change, API: list/search scoped, direct links refused (403/404), one audit row per view/download, allowed or denied (8 tests)
- [x] Finale change, web: Audit Allowed/Denied column, file link + refusal screen, `docs/CHANGE_NOTE.md` (vitest 32/32, build OK)
- [ ] Live demo of the change: needs harsh_branch pushed + deployed to kavach.vaquah.in (SSH to the Oracle VM) or the teammate's Mac with Docker; Harsh is getting the access
- [ ] Browser check of the change against a running server (not yet done)
- [ ] Finale demo run-through: same search ("Orion": emp.riya 2, hr.ops 6) as emp.riya then hr.ops; Riya opens a copied link to someone else's file (refused); admin opens Audit → filter Denied and point to both search rows and the denied row

## Owner (manual)
- [ ] For the RAG demo: `GEMINI_API_KEY` (and optionally `UPSTASH_REDIS_REST_URL` + `UPSTASH_REDIS_REST_TOKEN` from the Upstash console) in the server `.env`, add `rag_search` to `VAQARD_FEATURES`, restart. Never paste keys in chat or code.
- [ ] Ollama Cloud API key → `.env` (`OLLAMA_API_KEY=`)
- [x] Docker Desktop installed + image built once at home: running at /Volumes/IMP-DATA/Desktop/kavach, 10 docs, search OK
- [x] Master key backed up to /Volumes/IMP-DATA/Kavach-backup/master_key (copy to pen drive too)
- [ ] Decide whether to show the extras: if yes, `VAQARD_FEATURES=proofs_page,access_view,id_masking,guide` in `.env`, then `docker compose down -v && docker compose up -d --build`
- [x] Record backup demo video: `kavach/demo/Kavach_demo_narrated.mp4` in the project folder (4:32, captions)
- [ ] Copy repo zip + deck v4 + demo video to Google Drive and a pen drive
- [x] Deck v2 (`Kavach_NUC-09_2AM_Coders_v2.pdf`): slide 5 results ticked from the test run, PQC on slides 2, 3, 5
- [x] Slide 4 "git clone <repo>": replaced in deck v4 by the live site, the demo-vault command and the video
- [x] Post-quantum crypto: in deck v2 (owner asked, 5 Dec)
- [x] Deck v4 (`kavach/Kavach_NUC-09_2AM_Coders_v4.pptx` + `.pdf`): editable source, matches what is built (51 API tests, live site, extras, email codes behind a switch)
- [x] Deck v5 (`kavach/Kavach_NUC-09_2AM_Coders_v5.pptx` + `.pdf`): slide 6 filled with the change card (role-based access, already built) and the high-load follow-up (PR 18, 68 API tests)
- [x] One-page change note (`kavach/Kavach_Final_Round_Change_Note.docx` + `.pdf`), as the change card requires
- [x] Pitch guide (`kavach/Kavach_Pitch_Guide.docx`): talk track, demo script, final-round plan, judge Q&A
- [ ] Rehearse the demo script twice (guide section 3) and agree who speaks on which slide

<!-- doc-log:start -->
## Log

- 2026-12-13 14:52 IST · Security headers from the ZAP scan: CORP, no Via (#62)
- 2026-12-13 14:15 IST · Docs: staging ZAP scan record, billing backup and link rotation (#61)
- 2026-12-13 04:17 IST · Billing server: nightly encrypted backup, crash reports fix, GlitchTip without Valkey (#60)
- 2026-12-13 03:19 IST · Price band by the buyer's real country, as Invaq (#59)
- 2026-12-13 02:31 IST · Search: permission check before the cache, bounded TTL, faster RAG under load (#58)
- 2026-12-07 03:35 IST · Docs: time-stamp every md, production-readiness audit, next features
- 2026-12-07 03:07 IST · Rename code identifiers to Vaqard (package, settings, workspace packages, image, service)
- 2026-12-05 13:10 IST · Final-round change: role-based access with a per-access audit log
- 2026-12-05 12:58 IST · Docs: finale pitch pack (deck v4, pitch guide, demo video) (#17)
- 2026-12-05 12:48 IST · Load-aware search: Haystack RAG + Upstash cache under high load, LLM guard harness (#18)
- 2026-12-05 05:42 IST · Armour design, guide and public website (#12)
- 2026-12-05 02:50 IST · Finale extras behind flags: live security proofs, who opened my file, Aadhaar/PAN masking
- 2026-12-05 02:30 IST · docs: deck v2 with post-quantum notes, owner answers
- 2026-12-05 02:28 IST · AI provider switch: Gemini for the product, Ollama kept for the finale
- 2026-12-05 02:18 IST · Kavach v1: encrypted document vault with OCR search (#1)
<!-- /doc-log:end -->
