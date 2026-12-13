# Demo runbook (finale, 5 Dec 2026)

<!-- doc-log:updated -->_Last updated 2026-12-13 14:52 IST. Dated history in the Log at the end._<!-- /doc-log:updated -->

Pitch pack in the project folder (not in git): deck `kavach/Vaqard_NUC-09_2AM_Coders_v4.pptx`, pitch guide
`kavach/Vaqard_Pitch_Guide.docx` (full demo script and judge Q&A), backup video `kavach/demo/Vaqard_demo_narrated.mp4`.

## Demo mode (required for the finale)
`.env` must contain `VAQARD_SEED_DEMO=1`. Without it a fresh vault starts empty with the first-time setup screen
(that is the production behaviour). Changing it needs a fresh vault: `docker compose down -v && docker compose up -d`.

## Before you leave
- [ ] `git pull`, `docker compose up --build` once at home (images cached), log in, check 10 documents.
- [ ] `.env` has `OLLAMA_API_KEY` (or accept rules-only detection). Keep a copy of `secrets/master_key` on the pen drive.
- [x] Record the backup demo video (`kavach/demo/Vaqard_demo_narrated.mp4`). Copy repo zip + video to Google Drive and a pen drive.
- [ ] On an IMS machine without Docker: `apps/api` dev setup in README (needs Python 3.12 + Tesseract) is the fallback.

## Clean start right before presenting
```bash
docker compose down -v && docker compose up -d   # fresh vault, fresh audit log, same master key
```

## The four proofs (deck slide 4)
1. **Unreadable on disk**: admin → Documents → `offer_EMP0142.scan.pdf` → "Show vault bytes": random hex, entropy ≈ 8.
   Terminal alternative: `docker compose exec vaqard python -c "import glob;print(open(sorted(glob.glob('/data/vault/*.bin'))[0],'rb').read(96).hex(' '))"`.
2. **Search inside a scan**: Search `relocation bonus` → offer letter scan with the phrase highlighted → open it.
3. **Wrong role refused**: log in as `hr.ops` → search `masked` → 0 results (the Finance ID card exists, admin finds it).
   Show the 403 with the terminal call below (the UI never even lists the file for hr.ops).
4. **Every action on record**: admin → Audit log → the search, view and `denied` rows → "Verify chain" (SHA3-256 intact)
   → "Seal now" (ML-DSA-65 checkpoint). Then show the database refusing an edit:
   `docker compose exec vaqard python -c "import sqlite3;sqlite3.connect('/data/kavach.db').execute('UPDATE audit_log SET username=\"x\"')"`
   → `audit log is append-only: UPDATE blocked`.

403 from the terminal. Never type a password into a command line: it shows on screen and recordings, and stays in shell
history and `ps`. Read it without echo and send it on stdin:
```bash
read -rsp 'Password for hr.ops: ' PW; echo
T=$(printf '{"username":"hr.ops","password":"%s"}' "$PW" | curl -s localhost:8080/api/auth/login -H 'content-type: application/json' --data @- | python3 -c 'import sys,json;print(json.load(sys.stdin)["token"])'); unset PW
curl -i localhost:8080/api/documents/<finance-doc-id>/view -H "Authorization: Bearer $T"   # → 403
```

## Extras (switch on with `VAQARD_FEATURES=proofs_page,access_view,id_masking`, then `docker compose down -v && up -d`)
- **Security proofs**: admin → Security proofs → Run. Do the four proofs above first so audit coverage passes (8/8).
- **Who opened my files**: log in as `emp.riya` → Who opened my files → shows hr.ops opening her offer letter.
- **ID masking**: search `0124` as admin → the bank details file shows `XXXX XXXX 0124`, and `2345` finds nothing; the downloaded original is intact. Masking happens before AI type detection, so ID numbers never leave the machine.

## If asked "why Ollama Cloud, not a local model?"
Our laptops can't run a useful model at demo speed. The cloud tiers we use are paid and don't train on our data, and only
the first ~2,000 characters of OCR text leave the machine, only when the keyword rules can't decide (they decide all
samples). Switching to a local model is one setting: `OLLAMA_URL=http://host.docker.internal:11434` with the key empty.
`VAQARD_AI_PROVIDER=none` turns AI off entirely.

## If something breaks
- Port busy → set `VAQARD_PORT=8090` in `.env`.
- Ollama errors in logs → harmless; rules still classify. 
- "Master key not found" → the keygen service didn't run: `docker compose up keygen` then `up -d`.

<!-- doc-log:start -->
## Log

- 2026-12-13 14:52 IST · Security headers from the ZAP scan: CORP, no Via (#62)
- 2026-12-13 14:15 IST · Docs: staging ZAP scan record, billing backup and link rotation (#61)
- 2026-12-13 04:17 IST · Billing server: nightly encrypted backup, crash reports fix, GlitchTip without Valkey (#60)
- 2026-12-13 03:19 IST · Price band by the buyer's real country, as Invaq (#59)
- 2026-12-13 02:31 IST · Search: permission check before the cache, bounded TTL, faster RAG under load (#58)
- 2026-12-07 03:35 IST · Docs: time-stamp every md, production-readiness audit, next features
- 2026-12-07 03:07 IST · Rename code identifiers to Vaqard (package, settings, workspace packages, image, service)
- 2026-12-07 02:36 IST · No secrets on screen or in logs
- 2026-12-06 22:46 IST · Vaqard: accept VAQARD_* settings, domain vaqard.vaquah.in, docs renamed
- 2026-12-05 12:58 IST · Docs: finale pitch pack (deck v4, pitch guide, demo video) (#17)
- 2026-12-05 03:39 IST · Production accounts, demo-only mode, Invaq CI safety nets
- 2026-12-05 02:50 IST · Finale extras behind flags: live security proofs, who opened my file, Aadhaar/PAN masking
- 2026-12-05 02:18 IST · Kavach v1: encrypted document vault with OCR search (#1)
<!-- /doc-log:end -->
