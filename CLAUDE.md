# Working on this repo

<!-- doc-log:updated -->_Last updated 2026-12-13 14:52 IST. Dated history in the Log at the end._<!-- /doc-log:updated -->

**Read [docs/MASTER_PROMPT.md](docs/MASTER_PROMPT.md) and [docs/MASTER_PLAN.md](docs/MASTER_PLAN.md) first.**
Update MASTER_PLAN.md whenever a task is added, started, finished or a decision is made. Log every owner exchange
(one line) in [docs/chat-log.md](docs/chat-log.md). Keep [docs/FINALE_CHECKLIST.md](docs/FINALE_CHECKLIST.md) current:
tick items only when done and verified. **Keep [docs/LAUNCH_CHECKLIST.md](docs/LAUNCH_CHECKLIST.md) current** (owner rule, as Invaq):
every PR that creates something to do before production adds it there.
**Every md is time-stamped like a log** (owner, 6 Dec): after committing doc changes run `python scripts/doc_log.py`
and commit the result as "Docs: refresh doc logs" (it writes the Last updated line and the dated Log from git).

- **Production, not prototype** (owner, 4 Dec): no placeholders or demo-only paths outside `VAQARD_SEED_DEMO=1`.
  One install per company. Ponytail is enabled in `.claude/settings.json`.

- Smallest complete change, reuse first, no speculative code; never weaken encryption, the role gate or the audit log.
  Feature work must not touch `crypto.py` or `audit.py` unless that is the feature.
- New behaviour for the final round goes behind a `VAQARD_FEATURES` flag (off by default) with a test in `apps/api/tests/`.
- Before pushing: `pnpm turbo run lint typecheck test build` (needs the apps/api venv on PATH, see README).
- Open a pull request against `main` after pushing a branch.
- Never commit secrets: `secrets/`, `.env`, `apps/api/data/` are git-ignored. The master key never leaves `secrets/`.
- Sample documents are generated (`apps/api/vaqard/samples_gen.py`, deterministic) on first start or in the Docker build;
  they are not committed. Sample data stays fictional (company "Orion BPO Services (fictional)").
- Repo lives on the **Hetav-spam** GitHub account (private). Don't push to other accounts.

## graphify (repo knowledge graph)
`graphify-out/` holds a knowledge graph of this repo (code via AST + docs). Start there before broad grepping:
- Overview: [graphify-out/GRAPH_REPORT.md](graphify-out/GRAPH_REPORT.md).
- Scoped answers: `graphify query "<question>"`, `graphify path "<A>" "<B>"`, `graphify explain "<concept>"`.
  Install: `uv tool install graphifyy` (or `pip install graphifyy`).
- `graph.json` is not committed (size); run `graphify update .` after cloning and after changing code, and commit the
  refreshed `GRAPH_REPORT.md` with the change.

<!-- doc-log:start -->
## Log

- 2026-12-13 14:52 IST · Security headers from the ZAP scan: CORP, no Via (#62)
- 2026-12-13 14:15 IST · Docs: staging ZAP scan record, billing backup and link rotation (#61)
- 2026-12-13 04:17 IST · Billing server: nightly encrypted backup, crash reports fix, GlitchTip without Valkey (#60)
- 2026-12-13 03:19 IST · Price band by the buyer's real country, as Invaq (#59)
- 2026-12-13 02:31 IST · Search: permission check before the cache, bounded TTL, faster RAG under load (#58)
- 2026-12-07 03:35 IST · Docs: time-stamp every md, production-readiness audit, next features
- 2026-12-07 03:07 IST · Rename code identifiers to Vaqard (package, settings, workspace packages, image, service)
- 2026-12-05 03:39 IST · Production accounts, demo-only mode, Invaq CI safety nets
- 2026-12-05 02:18 IST · Kavach v1: encrypted document vault with OCR search (#1)
<!-- /doc-log:end -->
