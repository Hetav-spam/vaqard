#!/bin/bash
# Nightly encrypted backup of the billing server's database (companies, orders, invoices, staff) to Object Storage.
# pg_dump -> gpg AES-256 (key: secrets/backup_key, back it up offline with the signing key) -> PUT through a
# write-only pre-authenticated link (secrets/backup_par_url). The bucket's retention rule keeps objects immutable.
# Installed by cp-setup.sh as vaqard-cp-backup.timer; run now: sudo systemctl start vaqard-cp-backup
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
[ -s secrets/backup_key ] || { echo "secrets/backup_key missing (run cp-setup.sh)" >&2; exit 1; }
[ -s secrets/backup_par_url ] || { echo "secrets/backup_par_url missing: see docs/runbooks/control-plane.md, Backups" >&2; exit 1; }
PAR=$(cat secrets/backup_par_url)
TS=$(date -u +%Y%m%dT%H%M%SZ)
OUT=$(mktemp)
trap 'rm -f "$OUT"' EXIT
docker compose -f docker-compose.yml exec -T postgres pg_dump -U control -Fc control \
  | gpg --batch --yes --quiet --symmetric --cipher-algo AES256 --passphrase-file secrets/backup_key -o "$OUT"
[ -s "$OUT" ] || { echo "empty backup" >&2; exit 1; }
curl -fsS --retry 3 -X PUT -T "$OUT" "${PAR%/}/cp/$TS.dump.gpg" >/dev/null
echo "billing backup cp/$TS.dump.gpg uploaded ($(stat -c %s "$OUT") bytes)"
