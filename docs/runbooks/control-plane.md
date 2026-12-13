# Runbook: control plane (deploy, operate, recover)

<!-- doc-log:updated -->_Last updated 2026-12-13 14:52 IST. Dated history in the Log at the end._<!-- /doc-log:updated -->

Code: [control-plane/](../../control-plane/README.md). Decisions: [ADR 0016–0022](../adr/README.md).

## 1. One-time Oracle setup (Harkeswanen tenancy, Pay As You Go)
1. Upgrade the tenancy to Pay As You Go; home region **Mumbai** (ap-mumbai-1). Set a budget alert.
2. Identity → Compartments: create `vaqard-companies` (each company gets a child compartment automatically).
3. Networking: one VCN `vaqard` in `vaqard-companies` with a public subnet; security list ingress only TCP 80, 443 and
   UDP 443 from 0.0.0.0/0 (no SSH from the internet). Note the subnet OCID.
4. Compute → Images: note the OCID of the latest Canonical Ubuntu 24.04 **aarch64** image in Mumbai, and an
   availability domain name (e.g. `xyz:AP-MUMBAI-1-AD-1`).
5. DNS: create a public zone `vault.vaqard.vaquah.in` in OCI DNS. At Hostinger add **NS records** for
   `vault.vaqard` pointing to the four Oracle name servers shown (nothing else in vaquah.in changes).
6. Identity: a user `vaqard-provisioner` in a group with this policy (and nothing more):
   ```
   Allow group vaqard-provisioners to manage compartments in compartment vaqard-companies
   Allow group vaqard-provisioners to manage instance-family in compartment vaqard-companies
   Allow group vaqard-provisioners to manage public-ips in compartment vaqard-companies
   Allow group vaqard-provisioners to use virtual-network-family in compartment vaqard-companies
   Allow group vaqard-provisioners to manage dns in compartment vaqard-companies
   ```
   Add an API key for that user; save `config` and the private key as `deploy/secrets/oci/` on the control-plane
   server (`key_file=/srv/secrets/oci/oci_api_key.pem` inside `config`).

## 2. Deploy the control plane
Quick path: `control-plane/deploy/cp-setup.sh` does everything in this section on a fresh Ubuntu 24.04 VM (Docker,
firewall, read-only deploy key, generated secrets, hidden prompts for the provider keys, signing key, first staff
owner). Owner steps: [OWNER_BABY_STEPS.md](../OWNER_BABY_STEPS.md) B5 "Quick path". By hand:
On a small server (Oracle Always Free Arm is enough to start), with DNS `cp.vaqard.vaquah.in` and
`errors.vaqard.vaquah.in` pointing to it:
```bash
git clone <repo> && cd <repo>/control-plane/deploy
mkdir -p secrets && openssl rand -hex 24 > secrets/pg_password && chmod 600 secrets/pg_password
cp control.env.example control.env && cp glitchtip.env.example glitchtip.env && chmod 600 *.env
# fill in both files (database URLs use the pg_password), then:
docker compose up -d --build
docker compose run --rm web python -m control.cli signing-key      # back up secrets/signing_key.pem offline
docker compose run --rm web python -m control.cli create-staff you@harkeswanen.in "Your Name" owner
# -> emails a one-time setup link (24 h): QR code for the authenticator + password, in the browser. Nothing secret
#    is printed. Lost phone or password: `python -m control.cli reset-staff EMAIL` (signs them out, new link).
```
Open `https://errors.vaqard.vaquah.in`, create the first GlitchTip user (registration is then closed), an
organisation and two projects (`control-plane`, `company-servers`); put their DSNs in `control.env` and
`docker compose up -d` again.

Razorpay: Dashboard → Webhooks → `https://cp.vaqard.vaquah.in/webhooks/razorpay`, events `payment.captured`,
`order.paid`, `payment.failed`, a long random secret (= `CP_RAZORPAY_WEBHOOK_SECRET`). Test mode keys first.

Images: tag a release (`git tag v1.0.0 && git push --tags`); the Release images workflow pushes
`vaqard`, `vaqard-cell-agent` and `vaqard-control` to GHCR. Create a fine-grained token with **packages:read** only
for `CP_REGISTRY_TOKEN`.

## 3. First real company (test mode end to end)
1. Sign up at `/signup` with Razorpay test keys; pay with a test UPI id.
2. Staff console → the company shows `provisioning`; the worker log shows compartment → instance → IP → DNS.
3. About 10 minutes later the owner gets "Your vault is ready" with the one-time setup code.
4. Measure the wake time: stop the VM from the console's company page (or wait for evening), open `/w/<workspace>`.

## 4. Everyday operations
| Task | How |
|---|---|
| Customer disputes a charge / bank delay | Staff → company → **Hold lifecycle** (support/owner). Release when settled |
| Goodwill after an outage | Staff → company → **Extend paid period** (owner role, 1–90 days, note required) |
| Add or correct credits | Staff → company → **Adjust credits** (finance/owner, note required; ledger keeps both rows) |
| Customer asks to delete now | Owner does it on the billing page (types the company name) |
| Provisioning errors | Dashboard → Provisioning errors (error text from Oracle); "out of host capacity" retries every minute; after 30 tries an email goes to `CP_ALERT_EMAIL` |
| Run the lifecycle job now | `docker compose run --rm web python -m control.cli lifecycle` |
| Remove a staff member | `python -m control.cli deactivate-staff email` (ends their sessions) |
| Verify a deletion certificate | Public key at `https://cp.vaqard.vaquah.in/.well-known/vaqard-signing-key.pem`; `control.signing.verify(token, pem)` |

## 5. Backups and recovery

### Company servers (nightly, ADR 0022)
- Setup once: in Hyderabad (`ap-hyderabad-1`) create a private bucket `vaqard-backups` (Standard tier, no public
  access, versioning off) in the `vaqard-companies` compartment. Give the provisioner group:
  `Allow group vaqard-provisioner to manage objects in compartment vaqard-companies where target.bucket.name='vaqard-backups'`
  and `Allow group vaqard-provisioner to manage preauthenticated-requests in compartment vaqard-companies where target.bucket.name='vaqard-backups'`.
  Set `CP_OCI_BACKUP_BUCKET` and `CP_OCI_BACKUP_NAMESPACE` (Tenancy details → Object storage namespace).
  As a backstop, add a bucket lifecycle rule deleting objects older than 40 days.
- Each server runs `vaqard-backup.timer` (20:00 UTC; at next boot if it was asleep). Check on a server:
  `systemctl list-timers vaqard-backup.timer`, `journalctl -u vaqard-backup`, run now:
  `systemctl start vaqard-backup`. The staff console shows the last backup per company.
- "Company server backup overdue" email: the server was up 2 hours after a run was due with no backup. Look at the
  journal; common causes are a full disk (`/opt/vaqard/backup-tmp` needs free space about the size of `/data`) or the
  bucket settings above.
- Restore (disk lost): provision a new server for the company as usual and stop the `app` and `agent` services; get
  the newest object for the company from the bucket (`oci os object get`); put the owner's master key (from their
  Recovery Kit) at `/opt/vaqard/secrets/master_key` (chown 10001, chmod 400); then
  `docker compose --env-file images.env --profile tools run --rm -v /root/backup.vbk:/in.vbk:ro backup python -m cellagent.backup restore /in.vbk --key /run/master_key --company <company id> --to /data`
  (`/data` must be empty) and start the services. A damaged, cut or foreign file is refused before anything is
  written. Do a restore drill on a test company before launch.

### Control plane
- Nightly at 02:00 IST, `vaqard-cp-backup.timer` runs `deploy/cp-backup.sh`: `pg_dump -Fc` of the control database,
  encrypted with gpg AES-256 under `secrets/backup_key`, PUT to `vaqard-backups/cp/<time>.dump.gpg` through a
  write-only pre-authenticated request stored in `secrets/backup_par_url`. Setup once: bucket `vaqard-backups`
  (private, Standard), retention rule 35 days, lifecycle delete after 90 days, a pre-authenticated request on the
  bucket with *Permit object writes* only, listing off, one-year expiry (calendar reminder). Run `cp-setup.sh` again:
  it asks for the link (hidden) and installs the timer. Check: `systemctl list-timers vaqard-cp-backup.timer`,
  `journalctl -u vaqard-cp-backup -n 5` ("billing backup cp/... uploaded"), run now: `systemctl start vaqard-cp-backup`.
- Restore drill once a quarter, on any machine with Docker and gpg (nothing live is touched): download the newest
  `cp/*.dump.gpg`, then `bash control-plane/deploy/cp-restore-drill.sh <file> <backup_key file>`; it prints row counts
  and the time taken. Real restore: stop web and worker, `gpg -d` the file, `pg_restore --clean -d control`, start.
- Keep offline copies of `secrets/signing_key.pem`, `secrets/backup_key`, `secrets/oci/` and `control.env`.
- If the control plane is down: running company servers keep working; sleeping ones can't be woken until it is back;
  licences stay valid 14 days.

## Looking up customers

The everyday view is the staff console, `https://cp.vaqard.vaquah.in/staff` (password + authenticator code):
- **Customers**: every company that signed up, with plan, employees, stage (pending = signed up but not paid) and the
  server. Search by name, workspace, GSTIN or any contact email. Click a company for payments, invoices, renewals,
  AutoPay, credits and its lifecycle log.
- **Leads**: "Get started" enquiries from the website, each marked **paid**, **signed up, not paid** or **enquiry
  only** by matching its email to a company's contacts. Needs `CP_LEADS_SECRET` here and the same value as
  `VAQARD_LEADS_SECRET` (with `VAQARD_LEADS_URL=https://cp.vaqard.vaquah.in/hooks/lead`) on vaqard.vaquah.in.
- **Revenue** and **Export to Excel** (owner and finance roles): everything in one workbook.

Raw tables, read-only, only when the console can't answer something. The database (PostgreSQL) has no open port, so
go through SSH:
```
ssh vaqard-cp
cd ~/vaqard/control-plane/deploy    # wherever you cloned the repo in §2
docker compose exec postgres psql -U control control -c "SET default_transaction_read_only = on;" -c "\dt"
```
Useful tables: `companies`, `contacts`, `subscriptions`, `orders`, `invoices`, `leads`, `servers`. Example:
`SELECT c.name, s.plan, s.stage, s.period_end FROM companies c JOIN subscriptions s ON s.company_id = c.id;`
Never edit rows by hand: the ledgers are append-only and the console logs every staff action.

<!-- doc-log:start -->
## Log

- 2026-12-13 14:52 IST · Security headers from the ZAP scan: CORP, no Via (#62)
- 2026-12-13 14:15 IST · Docs: staging ZAP scan record, billing backup and link rotation (#61)
- 2026-12-13 04:17 IST · Billing server: nightly encrypted backup, crash reports fix, GlitchTip without Valkey (#60)
- 2026-12-09 00:19 IST · Billing server: one-command stage-1 setup (cp-setup.sh) and owner quick path
- 2026-12-08 22:55 IST · Staff console Leads: website enquiries matched to payments
- 2026-12-07 03:35 IST · Docs: time-stamp every md, production-readiness audit, next features
- 2026-12-07 02:35 IST · Control plane: staff set up their authenticator in the browser from an emailed link
- 2026-12-07 02:10 IST · Control plane: nightly encrypted backups of company servers [skip ci]
- 2026-12-06 23:32 IST · Control plane: pay-first provisioning, scale-to-zero wake gate, renewal lifecycle, staff console
<!-- /doc-log:end -->
