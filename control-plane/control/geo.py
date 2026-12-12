"""Country of a buyer's IP address, read from a local MMDB file (Invaq reads Cloudflare's CF-IPCountry; the billing
server has no Cloudflare in front). The file is sapics/ip-location-db's user-country (PDDL, no attribution needed),
fetched in the Docker build, so a deploy refreshes it."""
from __future__ import annotations

import logging
import os

import maxminddb

from .pricing import COUNTRY

log = logging.getLogger("control.geo")


class Geo:
    def __init__(self, path: str):
        self._db = maxminddb.open_database(path) if path and os.path.exists(path) else None
        if self._db is None:
            log.error("IP country database missing at %r: every buyer is priced at band A", path)

    def __call__(self, ip: str) -> str | None:
        """ISO country code, or None when unknown (private address, not in the file, no file)."""
        if self._db is None:
            return None
        try:
            rec = self._db.get(ip)
        except ValueError:  # not an IP address
            return None
        code = str((rec or {}).get("country_code", "")) if isinstance(rec, dict) else ""
        return code if COUNTRY.match(code) else None
