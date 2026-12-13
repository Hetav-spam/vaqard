# Staging install

<!-- doc-log:updated -->_Last updated 2026-12-13 14:52 IST. Dated history in the Log at the end._<!-- /doc-log:updated -->

A second, throwaway server that runs exactly what production runs, with fictional data, so a release, a restore
drill or a security scan (ZAP full scan, the outside VAPT firm) never touches a real company.

## Set up (once)
1. Create a second Oracle Always Free VM the same way as production ([deploy.md](deploy.md) §1). Its own SSH key.
2. Hostinger DNS: add an A record `staging.vaqard` → the staging VM's public IP.
3. On the VM: clone the repo to `/opt/kavach`, copy `deploy/staging.env.example` to `.env`, then
   `sudo docker compose -f docker-compose.yml -f deploy/docker-compose.prod.yml -f deploy/docker-compose.clamav.yml up -d --build`.
   Keygen makes a new master key: staging never shares production's key, data or backups.
4. Open https://staging.vaqard.vaquah.in/app and sign in with a demo account.

## Use
- **Every release:** deploy to staging first (`sudo sh deploy/update.sh` with the signed image), click through
  sign-in, upload (ClamAV on), search, view with watermark, audit verify. Then production.
- **Restore drill:** copy a production backup's *checkpoint copy* only if needed; the drill itself runs on staging with
  staging's own backup (`deploy/restore-drill.sh`), or on a laptop for production with the company's Recovery Kit.
- **Scans:** `zap-full-scan.py -t https://staging.vaqard.vaquah.in/app/` and the VAPT firm point here, never at production.

Staging data is fictional, so it can be reset at any time: `docker compose down -v` and start again.

## Temporary staging for a scan (no DNS record)
Used 13 Dec 2026. A one-hour Oracle A1 VM (1 OCPU, 6 GB), same subnet as production, deleted after the scan.
1. Copy the code (`git archive HEAD` from production) and the image (`docker save vaqard:local | gzip`) over SSH;
   never production's `.env`, `secrets/` or data.
2. `.env`: `deploy/staging.env.example` with `VAQARD_DOMAIN=vaqard.localhost` (Caddy issues a local certificate; the
   dotted name makes Java send SNI, plain `localhost` fails the TLS handshake in ZAP).
3. Website: `zap-full-scan.py -t https://vaqard.localhost/ -j` with `--network host --add-host vaqard.localhost:127.0.0.1`.
4. API: export the OpenAPI spec from the container (`app.openapi()`), then `zap-api-scan.py -f openapi`. For the
   signed-in run, sign in with `/api/auth/demo` and pass `ZAP_AUTH_HEADER_VALUE="Bearer <token>"`; set
   `VAQARD_RATE_LIMITS=0` on staging only, or the rate limiter answers 429 to most of the scan.
5. Delete the VM: `oci compute instance terminate --instance-id <id> --preserve-boot-volume false --force`.

<!-- doc-log:start -->
## Log

- 2026-12-13 14:52 IST · Security headers from the ZAP scan: CORP, no Via (#62)
- 2026-12-13 14:15 IST · Docs: staging ZAP scan record, billing backup and link rotation (#61)
- 2026-12-07 03:52 IST · Close security and ops gaps: malware scan, off-server backups, restore drill, CI scans, staging
<!-- /doc-log:end -->
