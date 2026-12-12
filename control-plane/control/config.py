"""Control-plane settings, read once from the environment (CP_* names). See control-plane/README.md for each one.

Nothing here has a production default that could leak: secrets are required, and the app refuses to start without
them unless CP_ENV=test.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field

VERSION = "1.0.0"


@dataclass(frozen=True)
class Settings:
    database_url: str
    public_url: str                 # where the control plane is served, e.g. https://cp.vaqard.vaquah.in
    secret_key: str                 # HMAC for CSRF tokens; 32+ random bytes
    signing_key_file: str           # Ed25519 private key (PEM) for licences and deletion certificates
    cell_domain: str                # company servers live at <slug>.<cell_domain>
    env: str = "production"         # production | test
    product: str = "Vaqard"
    seller_name: str = "Harkeswanen"
    seller_gstin: str = ""
    seller_state: str = ""          # two-digit GST state code of the seller, e.g. 27 (Maharashtra)
    seller_address: str = ""
    invoice_prefix: str = "HK"
    # Payment gateway (Razorpay): checkout key, API secret, webhook secret
    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_webhook_secret: str = ""
    # Shared with the website (VAQARD_LEADS_SECRET): signs the "Get started" enquiries it sends to /hooks/lead
    leads_secret: str = ""
    # Google sign-in on the sign-up page (OAuth "Web application" client); empty = email code only
    google_client_id: str = ""
    google_client_secret: str = ""
    # Oracle Cloud
    oci_config_file: str = ""       # ~/.oci/config style file with an API key for the provisioning user
    oci_profile: str = "DEFAULT"
    oci_parent_compartment: str = ""
    oci_availability_domain: str = ""
    oci_subnet_id: str = ""
    oci_image_id: str = ""          # Ubuntu 24.04 aarch64 image in the region
    oci_dns_zone: str = ""          # OCI DNS zone that holds cell_domain (delegated from Hostinger with NS records)
    # Nightly backups of company servers: an Object Storage bucket in another region (Hyderabad), private, versioning off
    oci_backup_region: str = "ap-hyderabad-1"
    oci_backup_bucket: str = ""
    oci_backup_namespace: str = ""  # tenancy's Object Storage namespace (Tenancy details page)
    # What each company server runs
    install_image: str = ""         # e.g. ghcr.io/hetav-spam/vaqard:1.0.0
    agent_image: str = ""           # e.g. ghcr.io/hetav-spam/vaqard-cell-agent:1.0.0
    registry_user: str = ""
    registry_token: str = ""        # read-only (packages:read) pull token; lives only in the server's cloud-init
    # Outgoing mail (Resend SMTP or any SMTP server)
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    smtp_tls: str = "starttls"
    # Mail for company servers (sign-in codes, invites): a separate sending-only key, so a leaked server key can't
    # read Harkeswanen's mail account. Empty = email features stay off on company servers.
    cell_smtp_host: str = ""
    cell_smtp_user: str = ""
    cell_smtp_password: str = ""
    cell_smtp_from: str = ""
    # Crash reports (self-hosted GlitchTip). Company servers get their own DSN (cell project).
    sentry_dsn: str = ""
    cell_sentry_dsn: str = ""
    # AI for company servers: off by default per company; when a company turns it on these are written to its server
    ai_primary_model: str = "gemini-3.5-flash-lite"
    ai_fallback_model: str = "gemma4"
    gemini_api_key: str = ""
    ollama_url: str = "https://ollama.com"
    ollama_api_key: str = ""
    # Features every company server gets (VAQARD_FEATURES / VAQARD_FEATURES)
    cell_features: str = "site,guide,proofs_page,access_view,id_masking,watermark,two_person_delete,error_reports"
    # USD checkout for companies outside India (country price bands). Off until Razorpay international payments are
    # enabled on the account; until then those companies see "payments open soon".
    international: bool = False
    geoip_db: str = "/srv/geo/user-country.mmdb"  # buyer country from IP (geo.py), filled in the Docker build
    alert_email: str = ""           # Harkeswanen ops inbox: stuck provisioning, failed deletions
    staff_ip_allow: tuple[str, ...] = field(default_factory=tuple)  # optional allow-list for /staff

    @property
    def testing(self) -> bool:
        return self.env == "test"


REQUIRED = ("CP_DATABASE_URL", "CP_PUBLIC_URL", "CP_SECRET_KEY", "CP_SIGNING_KEY_FILE", "CP_CELL_DOMAIN")


def load(env: dict[str, str] | None = None) -> Settings:
    e = os.environ if env is None else env
    missing = [k for k in REQUIRED if not e.get(k, "").strip()]
    if missing:
        raise RuntimeError(f"Missing settings: {', '.join(missing)} (see control-plane/README.md)")
    if len(e["CP_SECRET_KEY"]) < 32:
        raise RuntimeError("CP_SECRET_KEY must be at least 32 characters")

    def g(name: str, default: str = "") -> str:
        return e.get(name, default).strip()

    return Settings(
        database_url=g("CP_DATABASE_URL"),
        public_url=g("CP_PUBLIC_URL").rstrip("/"),
        secret_key=e["CP_SECRET_KEY"],
        signing_key_file=g("CP_SIGNING_KEY_FILE"),
        cell_domain=g("CP_CELL_DOMAIN").strip("."),
        env=g("CP_ENV", "production"),
        product=g("CP_PRODUCT", "Vaqard"),
        seller_name=g("CP_SELLER_NAME", "Harkeswanen"),
        seller_gstin=g("CP_SELLER_GSTIN"),
        seller_state=g("CP_SELLER_STATE"),
        seller_address=g("CP_SELLER_ADDRESS"),
        invoice_prefix=g("CP_INVOICE_PREFIX", "HK"),
        razorpay_key_id=g("CP_RAZORPAY_KEY_ID"),
        razorpay_key_secret=e.get("CP_RAZORPAY_KEY_SECRET", ""),
        razorpay_webhook_secret=e.get("CP_RAZORPAY_WEBHOOK_SECRET", ""),
        leads_secret=e.get("CP_LEADS_SECRET", ""),
        google_client_id=g("CP_GOOGLE_CLIENT_ID"),
        google_client_secret=e.get("CP_GOOGLE_CLIENT_SECRET", ""),
        oci_config_file=g("CP_OCI_CONFIG_FILE"),
        oci_profile=g("CP_OCI_PROFILE", "DEFAULT"),
        oci_parent_compartment=g("CP_OCI_PARENT_COMPARTMENT"),
        oci_availability_domain=g("CP_OCI_AVAILABILITY_DOMAIN"),
        oci_subnet_id=g("CP_OCI_SUBNET_ID"),
        oci_image_id=g("CP_OCI_IMAGE_ID"),
        oci_dns_zone=g("CP_OCI_DNS_ZONE"),
        oci_backup_region=g("CP_OCI_BACKUP_REGION", "ap-hyderabad-1"),
        oci_backup_bucket=g("CP_OCI_BACKUP_BUCKET"),
        oci_backup_namespace=g("CP_OCI_BACKUP_NAMESPACE"),
        install_image=g("CP_INSTALL_IMAGE"),
        agent_image=g("CP_AGENT_IMAGE"),
        registry_user=g("CP_REGISTRY_USER"),
        registry_token=e.get("CP_REGISTRY_TOKEN", ""),
        smtp_host=g("CP_SMTP_HOST"),
        smtp_port=int(g("CP_SMTP_PORT", "587")),
        smtp_user=g("CP_SMTP_USER"),
        smtp_password=e.get("CP_SMTP_PASSWORD", ""),
        smtp_from=g("CP_SMTP_FROM"),
        smtp_tls=g("CP_SMTP_TLS", "starttls").lower(),
        cell_smtp_host=g("CP_CELL_SMTP_HOST"),
        cell_smtp_user=g("CP_CELL_SMTP_USER"),
        cell_smtp_password=e.get("CP_CELL_SMTP_PASSWORD", ""),
        cell_smtp_from=g("CP_CELL_SMTP_FROM"),
        sentry_dsn=g("CP_SENTRY_DSN"),
        cell_sentry_dsn=g("CP_CELL_SENTRY_DSN"),
        ai_primary_model=g("CP_AI_PRIMARY_MODEL", "gemini-3.5-flash-lite"),
        ai_fallback_model=g("CP_AI_FALLBACK_MODEL", "gemma4"),
        gemini_api_key=e.get("CP_GEMINI_API_KEY", ""),
        ollama_url=g("CP_OLLAMA_URL", "https://ollama.com"),
        ollama_api_key=e.get("CP_OLLAMA_API_KEY", ""),
        cell_features=g("CP_CELL_FEATURES", Settings.cell_features),
        international=g("CP_INTERNATIONAL") == "1",
        geoip_db=g("CP_GEOIP_DB", Settings.geoip_db),
        alert_email=g("CP_ALERT_EMAIL"),
        staff_ip_allow=tuple(x.strip() for x in g("CP_STAFF_IP_ALLOW").split(",") if x.strip()),
    )
