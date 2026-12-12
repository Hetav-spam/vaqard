#!/bin/bash
# One-command setup of the Harkeswanen billing server (control plane) on a fresh Oracle Ubuntu 24.04 VM.
# Run from the Mac:  ssh -t vaqard-cp 'curl -fsSL <raw URL> -o cp-setup.sh && sudo bash cp-setup.sh'
# or, once the repo is on the VM:  sudo bash /opt/vaqard-cp/control-plane/deploy/cp-setup.sh
#
# Safe to run again: it keeps existing secrets and only asks for values that are still empty. Secrets are typed with
# the input hidden and written only to control.env / glitchtip.env (chmod 600) on this server. Nothing secret is printed.
# Stage 1 (this script): sign-up, Razorpay payments, invoices, staff console, leads. Company servers are created only
# after the Oracle Pay As You Go settings (CP_OCI_*) are filled in (OWNER_BABY_STEPS B5 steps 1-5).
set -euo pipefail

REPO=git@github.com:Hetav-spam/vaqard.git
DIR=/opt/vaqard-cp
DEPLOY="$DIR/control-plane/deploy"
OWNER=${SUDO_USER:-ubuntu}

[ "$(id -u)" -eq 0 ] || { echo "Run with sudo." >&2; exit 1; }

step() { printf '\n== %s\n' "$1"; }

step "1/7 Packages, Docker and the firewall"
if ! command -v docker >/dev/null; then
  apt-get update -qq
  apt-get install -y -qq git ca-certificates curl netfilter-persistent >/dev/null
  curl -fsSL https://get.docker.com | sh >/dev/null
  usermod -aG docker "$OWNER"
fi
# Oracle's Ubuntu image blocks everything but SSH in iptables: open HTTP and HTTPS for Caddy (once).
if ! iptables -C INPUT -p tcp --dport 443 -j ACCEPT 2>/dev/null; then
  iptables -I INPUT 6 -p tcp --dport 80 -j ACCEPT
  iptables -I INPUT 6 -p tcp --dport 443 -j ACCEPT
  iptables -I INPUT 6 -p udp --dport 443 -j ACCEPT
  netfilter-persistent save >/dev/null
fi

step "2/7 Read-only access to the private repo (deploy key)"
KEY=/root/.ssh/vaqard_repo
if [ ! -f "$KEY" ]; then
  mkdir -p /root/.ssh && chmod 700 /root/.ssh
  ssh-keygen -q -t ed25519 -N "" -C "vaqard-cp read-only" -f "$KEY"
  printf 'Host github.com\n  IdentityFile %s\n  IdentitiesOnly yes\n' "$KEY" >> /root/.ssh/config
fi
# GitHub host keys (retried: right after boot the network can still be coming up).
for _ in 1 2 3 4 5; do
  grep -q "^github.com " /root/.ssh/known_hosts 2>/dev/null && break
  ssh-keyscan -t ed25519,rsa,ecdsa github.com >> /root/.ssh/known_hosts 2>/dev/null || sleep 5
done
until git ls-remote "$REPO" HEAD >/dev/null 2>&1; do
  echo
  echo "Add this PUBLIC key to GitHub (it is safe to share, it can only read the repo):"
  echo
  cat "$KEY.pub"
  echo
  echo "  https://github.com/Hetav-spam/vaqard/settings/keys -> Add deploy key -> title vaqard-cp,"
  echo "  paste the line above, leave 'Allow write access' OFF -> Add key. (Or send the line to Claude.)"
  read -r -p "Press Enter once it is added... " _
done

step "3/7 Code"
if [ -d "$DIR/.git" ]; then git -C "$DIR" pull --ff-only -q; else git clone -q --depth 1 "$REPO" "$DIR"; fi
cd "$DEPLOY"
mkdir -p secrets && chmod 700 secrets

step "4/7 Generated secrets (kept if they already exist)"
[ -s secrets/pg_password ] || openssl rand -hex 24 > secrets/pg_password
chmod 600 secrets/pg_password
[ -s secrets/backup_key ] || openssl rand -hex 32 > secrets/backup_key   # encrypts the nightly database backup
chmod 600 secrets/backup_key
PG=$(cat secrets/pg_password)
[ -f control.env ] || cp control.env.example control.env
[ -f glitchtip.env ] || cp glitchtip.env.example glitchtip.env
chmod 600 control.env glitchtip.env

get() { grep -E "^$1=" "$2" | head -1 | cut -d= -f2-; }
put() {  # put KEY VALUE FILE: replace the line, or add it (keeps the file's permissions)
  local tmp; tmp=$(mktemp)
  K="$1" V="$2" awk 'BEGIN { k = ENVIRON["K"]; v = ENVIRON["V"] }
    index($0, k "=") == 1 { print k "=" v; done = 1; next } { print }
    END { if (!done) print k "=" v }' "$3" > "$tmp"
  cat "$tmp" > "$3"; rm -f "$tmp"
}
fill_random() { [ -n "$(get "$1" "$2")" ] || put "$1" "$(openssl rand -hex 32)" "$2"; }
ask() {  # ask KEY "question" FILE [hidden]
  local cur; cur=$(get "$1" "$3")
  [ -n "$cur" ] && return 0
  local v
  if [ "${4:-}" = hidden ]; then read -r -s -p "$2: " v; echo; else read -r -p "$2: " v; fi
  [ -n "$v" ] && put "$1" "$v" "$3"
  return 0
}

put CP_DATABASE_URL "postgresql+psycopg://control:$PG@postgres:5432/control" control.env
fill_random CP_SECRET_KEY control.env
fill_random CP_LEADS_SECRET control.env
put DATABASE_URL "postgres://control:$PG@postgres:5432/glitchtip" glitchtip.env
fill_random SECRET_KEY glitchtip.env

step "5/7 Your details (typing is hidden for keys; press Enter to skip one and fill it later)"
ask CP_ALERT_EMAIL "Email for alerts and staff sign-in (yours)" control.env
ask CP_SELLER_STATE "Your GST state code, two digits (e.g. 24 for Gujarat)" control.env
ask CP_RAZORPAY_KEY_ID "Razorpay Key ID (rzp_live_..., or rzp_test_... for a trial)" control.env
ask CP_RAZORPAY_KEY_SECRET "Razorpay Key secret" control.env hidden
ask CP_RAZORPAY_WEBHOOK_SECRET "Razorpay webhook secret (the line from openssl rand -hex 32)" control.env hidden
ask CP_SMTP_PASSWORD "Resend API key named vaqard-control (sending access)" control.env hidden
[ "$(get CP_SMTP_FROM control.env)" = "Vaqard <billing@vaqard.vaquah.in>" ] && \
  put CP_SMTP_FROM "Vaqard Billing <billing-vaqard@vaquah.in>" control.env
SMTP=$(get CP_SMTP_PASSWORD control.env)
[ -n "$SMTP" ] && put EMAIL_URL "smtp://resend:$SMTP@smtp.resend.com:587" glitchtip.env
put DEFAULT_FROM_EMAIL "errors-vaqard@vaquah.in" glitchtip.env
if [ ! -s secrets/backup_par_url ]; then
  read -r -s -p "Backup upload link (Object Storage pre-authenticated request, ends in /o/; Enter to skip): " v; echo
  [ -n "$v" ] && printf '%s\n' "$v" > secrets/backup_par_url && chmod 600 secrets/backup_par_url
fi
# The control-plane containers run as uid 10001 and read (and once write) secrets/.
chown -R 10001:10001 secrets

step "6/7 Start (first build takes a few minutes)"
docker compose build -q
[ -s secrets/signing_key.pem ] || docker compose run --rm --no-deps web python -m control.cli signing-key
docker compose up -d
if [ -s secrets/backup_par_url ]; then  # nightly encrypted database backup (cp-backup.sh)
  cp systemd/vaqard-cp-backup.* /etc/systemd/system/ && systemctl daemon-reload
  systemctl enable --now vaqard-cp-backup.timer >/dev/null
fi

step "7/7 Your staff console account"
STAFF=$(get CP_ALERT_EMAIL control.env)
if [ -n "$STAFF" ] && [ -n "$SMTP" ] && [ ! -f secrets/.staff_invited ]; then
  if docker compose run --rm web python -m control.cli create-staff "$STAFF" "Owner" owner; then
    touch secrets/.staff_invited
  fi
fi

echo
echo "Done. Check: https://$(get CP_DOMAIN control.env)/healthz should say {\"ok\":true}."
[ -f secrets/.staff_invited ] && echo "A one-time setup link for the staff console went to $STAFF (valid 24 hours)."
[ -z "$SMTP" ] && echo "No Resend key yet: run this script again after adding it, to get your staff console link."
echo "Back up $DEPLOY/secrets/signing_key.pem and secrets/backup_key to the encrypted USB with the Recovery Kit."
[ -s secrets/backup_par_url ] || echo "No backup upload link yet: run this script again after creating it (runbook control-plane.md, Backups)."
