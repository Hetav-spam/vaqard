#!/bin/bash
# Restore drill for the billing server's backup, on any machine with Docker and gpg; touches nothing live.
#   bash cp-restore-drill.sh 20261213T203000Z.dump.gpg backup_key
# Decrypts the dump, restores it into a throwaway PostgreSQL container and prints row counts and the time taken.
set -euo pipefail
[ $# -eq 2 ] || { echo "usage: $0 <file.dump.gpg> <backup_key file>" >&2; exit 2; }
START=$(date +%s)
DUMP=$(mktemp)
NAME=vaqard-cp-drill-$$
trap 'rm -f "$DUMP"; docker rm -f "$NAME" >/dev/null 2>&1 || true' EXIT
gpg --batch --yes --quiet --decrypt --passphrase-file "$2" -o "$DUMP" "$1"
docker run -d --name "$NAME" -e POSTGRES_USER=control -e POSTGRES_PASSWORD=drill -e POSTGRES_DB=control \
  mirror.gcr.io/library/postgres:18 >/dev/null
until docker exec "$NAME" pg_isready -U control -q 2>/dev/null; do sleep 1; done
sleep 2
docker exec -i "$NAME" pg_restore -U control -d control --no-owner < "$DUMP"
for t in companies subscriptions orders invoices staff; do
  printf '%-14s %s\n' "$t" "$(docker exec "$NAME" psql -U control -d control -tAc "SELECT count(*) FROM $t" 2>/dev/null || echo -)"
done
echo "restored in $(( $(date +%s) - START )) s"
