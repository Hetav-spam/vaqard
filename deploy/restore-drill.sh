#!/bin/sh
# Restore drill: prove last night's off-server backup restores with the company's key, without touching the live
# install. Run on any machine with Docker, in the install folder (it reads secrets/master_key unless --key is given):
#   sh deploy/restore-drill.sh BACKUP.vbk [CHECKPOINTS.json] [--key path/to/master_key]
# Download both files from the backup bucket first (Oracle console: Buckets -> vaqard-backups -> Objects).
# Restores into a scratch folder, decrypts every document, verifies the audit chain and its signed checkpoints,
# compares them with the off-server checkpoint copy, prints how long it took, then deletes the scratch copy.
set -eu
[ $# -ge 1 ] || { sed -n '2,8p' "$0"; exit 2; }
VBK=$(realpath "$1"); shift
CPS=""
KEY=$(realpath secrets/master_key 2>/dev/null || true)
while [ $# -gt 0 ]; do
  case "$1" in
    --key) KEY=$(realpath "$2"); shift 2 ;;
    *) CPS=$(realpath "$1"); shift ;;
  esac
done
[ -f "$KEY" ] || { echo "no master key: pass --key <file> (from the Recovery Kit: scripts/open_kit.py)" >&2; exit 2; }
BACKUP_ID=${BACKUP_ID:-$(grep -s '^BACKUP_ID=' .env | cut -d= -f2-)}
BACKUP_ID=${BACKUP_ID:-vaqard.vaquah.in}
APP_IMAGE=${VAQARD_IMAGE:-vaqard:local}
AGENT_IMAGE=${AGENT_IMAGE:-vaqard-cell-agent:local}
start=$(date +%s)
SCRATCH=$(mktemp -d)
# mktemp -d is root-only; the containers run as uid 10001 and write data/ and .restore-work/ in here.
chown 10001:10001 "$SCRATCH" 2>/dev/null || chmod 777 "$SCRATCH"
trap 'rm -rf "$SCRATCH"' EXIT
mkdir "$SCRATCH/data" && chmod 777 "$SCRATCH/data"

echo "1/2 decrypting and unpacking $(basename "$VBK") for $BACKUP_ID"
docker run --rm --network none --user 10001:10001 \
  -v "$VBK:/in/backup.vbk:ro" -v "$KEY:/run/master_key:ro" -v "$SCRATCH:/out" \
  "$AGENT_IMAGE" python -m cellagent.backup restore /in/backup.vbk --key /run/master_key \
  --company "$BACKUP_ID" --to /out/data

echo "2/2 checking documents, audit chain and checkpoints"
set -- --data /restore/data --key /run/master_key
[ -n "$CPS" ] && set -- "$@" --checkpoints /in/checkpoints.json
docker run --rm --network none --user 10001:10001 \
  -v "$SCRATCH:/restore" -v "$KEY:/run/master_key:ro" ${CPS:+-v "$CPS:/in/checkpoints.json:ro"} \
  "$APP_IMAGE" python scripts/verify_restore.py "$@"

echo "took $(( $(date +%s) - start ))s. Record the date and time taken in docs/LAUNCH_CHECKLIST.md (restore drill)."
