"""Nightly encrypted backup of a company server's /data, and the restore that reads it back.

Run on the server by a systemd timer (01:30 every night; a server that was asleep backs up when it next starts):
    docker compose --profile tools run --rm backup                       -> python -m cellagent.backup run

1. Snapshots each SQLite database with SQLite's online backup API (consistent while the app runs) and tars it with
   the rest of /data (the vault's files are already encrypted with the master key). -wal/-shm/-journal files are
   left out: the snapshot already holds their contents.
2. Encrypts the tar with AES-256-GCM in 4 MiB chunks. The key is derived from this server's master key with
   HKDF-SHA256 (random salt per backup, company id in the info), so Harkeswanen, which stores the file, can't read
   it, and a backup can't be restored onto another company. The master key itself is never in the backup.
3. Uploads it to Object Storage through a write-only link that the control plane issues for this one object
   (valid two hours), then reports the size and SHA-256 so the control plane can track it.

Restore (on a new server, with the company's master key from its Recovery Kit):
    python -m cellagent.backup restore FILE.vbk --key master_key --company <company id> --to /opt/vaqard/data

File format: MAGIC | salt(16) | nonce prefix(7), then chunks of (plaintext <= 4 MiB) + 16-byte tag. Chunk n uses
nonce prefix | n (4 bytes) | 1 if last chunk else 0; the header is the associated data. Reordered, cut or edited
files fail to decrypt (the last-chunk flag catches truncation at a chunk boundary).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import logging
import os
import sqlite3
import sys
import tarfile
import time
from pathlib import Path
from typing import BinaryIO

import httpx
import jwt
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

log = logging.getLogger("cell-backup")
MAGIC = b"VQBK\x01"
CHUNK = 4 * 1024 * 1024
TAG = 16
SKIP_SUFFIXES = ("-wal", "-shm", "-journal")


class BackupError(Exception):
    pass


def derive_key(master: bytes, salt: bytes, company_id: str) -> bytes:
    if len(master) != 32:
        raise BackupError("master key must be 32 bytes")
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=salt,
                info=b"vaqard-backup-v1|" + company_id.encode()).derive(master)


def read_master(path: str | Path) -> bytes:
    raw = bytes.fromhex(Path(path).read_text().strip())
    if len(raw) != 32:
        raise BackupError("master key must be 64 hex characters")
    return raw


class _Encryptor(io.RawIOBase):
    """A write-only stream: plaintext in, encrypted chunks out to `out`."""

    def __init__(self, out: BinaryIO, master: bytes, company_id: str):
        salt, self.prefix = os.urandom(16), os.urandom(7)
        self.header = MAGIC + salt + self.prefix
        self.aead = AESGCM(derive_key(master, salt, company_id))
        self.out, self.buf, self.n = out, bytearray(), 0
        out.write(self.header)

    def writable(self) -> bool:
        return True

    def write(self, b) -> int:  # noqa: ANN001
        self.buf += b
        while len(self.buf) > CHUNK:  # keep one chunk back: only close() knows which chunk is last
            self._seal(bytes(self.buf[:CHUNK]), last=False)
            del self.buf[:CHUNK]
        return len(b)

    def _seal(self, data: bytes, last: bool) -> None:
        nonce = self.prefix + self.n.to_bytes(4, "big") + (b"\x01" if last else b"\x00")
        self.out.write(self.aead.encrypt(nonce, data, self.header))
        self.n += 1

    def close(self) -> None:
        if not self.closed:
            self._seal(bytes(self.buf), last=True)
            self.buf.clear()
        super().close()


def decrypt(src: BinaryIO, dst: BinaryIO, master: bytes, company_id: str) -> None:
    header = src.read(len(MAGIC) + 16 + 7)
    if len(header) != len(MAGIC) + 23 or not header.startswith(MAGIC):
        raise BackupError("not a Vaqard backup")
    salt, prefix = header[len(MAGIC):len(MAGIC) + 16], header[len(MAGIC) + 16:]
    aead = AESGCM(derive_key(master, salt, company_id))
    n, block = 0, src.read(CHUNK + TAG)
    while True:
        nxt = src.read(CHUNK + TAG) if len(block) == CHUNK + TAG else b""
        last = not nxt
        nonce = prefix + n.to_bytes(4, "big") + (b"\x01" if last else b"\x00")
        try:
            dst.write(aead.decrypt(nonce, block, header))
        except Exception as exc:  # noqa: BLE001 - InvalidTag, or a block shorter than the tag
            raise BackupError("backup is damaged, cut short, or for another company or key") from exc
        if last:
            return
        block, n = nxt, n + 1


def _files(data: Path):  # noqa: ANN202
    for p in sorted(data.rglob("*")):
        if p.is_file() and not p.is_symlink() and not p.name.endswith(SKIP_SUFFIXES):
            yield p


def _is_sqlite(p: Path) -> bool:
    with p.open("rb") as fh:
        return fh.read(16) == b"SQLite format 3\x00"


def write_backup(data: Path, work: Path, out: BinaryIO, master: bytes, company_id: str) -> None:
    """Snapshot + tar + encrypt /data into `out`."""
    snap = work / "snapshot"
    snap.mkdir(parents=True, exist_ok=True)
    enc = _Encryptor(out, master, company_id)
    with tarfile.open(fileobj=enc, mode="w|", format=tarfile.PAX_FORMAT) as tar:
        for p in _files(data):
            rel = p.relative_to(data).as_posix()
            if _is_sqlite(p):
                copy = snap / (hashlib.sha256(rel.encode()).hexdigest() + ".db")
                src, dst = sqlite3.connect(f"file:{p}?mode=ro", uri=True), sqlite3.connect(copy)
                try:
                    src.backup(dst)
                finally:
                    src.close()
                    dst.close()
                tar.add(copy, arcname=rel, recursive=False)
                copy.unlink()
            else:
                tar.add(p, arcname=rel, recursive=False)
    enc.close()


def restore(src: BinaryIO, target: Path, master: bytes, company_id: str, work: Path) -> int:
    """Decrypt fully (so a damaged file changes nothing), then unpack into an empty `target`."""
    target.mkdir(parents=True, exist_ok=True)
    if any(target.iterdir()):
        raise BackupError(f"{target} is not empty; restore into an empty folder")
    work.mkdir(parents=True, exist_ok=True)
    plain = work / "restore.tar"
    try:
        with plain.open("wb") as fh:
            decrypt(src, fh, master, company_id)
        with tarfile.open(plain, "r:") as tar:
            members = tar.getmembers()
            tar.extractall(target, filter="data")  # no absolute paths, links out or devices
        return len(members)
    finally:
        plain.unlink(missing_ok=True)


# -- run on the server -----------------------------------------------------------------------------------------

def _token(key: Ed25519PrivateKey, company_id: str, body: bytes) -> str:
    now = int(time.time())
    return jwt.encode({"sub": company_id, "iat": now, "exp": now + 120, "bh": hashlib.sha256(body).hexdigest()},
                      key, algorithm="EdDSA")


def _post(client: httpx.Client, base: str, key: Ed25519PrivateKey, cid: str, path: str, payload: dict) -> dict:
    body = json.dumps(payload).encode()
    r = client.post(f"{base}/api/cells/{cid}/{path}", content=body,
                    headers={"authorization": f"Bearer {_token(key, cid, body)}", "content-type": "application/json"})
    if r.status_code != 200:
        raise BackupError(f"control plane refused {path}: {r.status_code}")
    return r.json()


def run(env: dict[str, str] | None = None, client: httpx.Client | None = None) -> dict:
    e = os.environ if env is None else env
    cid, base = e["CELL_COMPANY_ID"], e["CELL_CONTROL_URL"].rstrip("/")
    state, data = Path(e.get("CELL_STATE_DIR", "/agent")), Path(e.get("CELL_DATA_DIR", "/data"))
    work = Path(e.get("CELL_WORK_DIR", "/work"))
    master = read_master(e.get("CELL_MASTER_KEY_FILE", "/run/master_key"))
    key = serialization.load_pem_private_key((state / "agent_key.pem").read_bytes(), password=None)
    assert isinstance(key, Ed25519PrivateKey)
    client = client or httpx.Client(timeout=httpx.Timeout(60, write=3600))
    target = _post(client, base, key, cid, "backup/start", {})
    work.mkdir(parents=True, exist_ok=True)
    file = work / "upload.vbk"
    try:
        with file.open("wb") as fh:
            write_backup(data, work, fh, master, cid)
        digest, size = hashlib.sha256(), file.stat().st_size
        with file.open("rb") as fh:
            for block in iter(lambda: fh.read(1 << 20), b""):
                digest.update(block)
        with file.open("rb") as fh:
            r = client.put(target["url"], content=fh, headers={"content-length": str(size),
                                                               "content-type": "application/octet-stream"})
        if r.status_code not in (200, 201):
            raise BackupError(f"upload failed: {r.status_code}")
        done = {"object": target["object"], "size": size, "sha256": digest.hexdigest()}
        _post(client, base, key, cid, "backup/done", done)
        log.info("backup %s uploaded (%d bytes)", target["object"], size)
        return done
    finally:
        file.unlink(missing_ok=True)


# -- standalone install (no control plane), e.g. the public server ------------------------------------------------

def checkpoints(data: Path) -> list[dict]:
    """The signed audit checkpoints (chain head hash + ML-DSA-65 signature), read-only. Public values, no content."""
    db = data / "kavach.db"
    if not db.exists():
        return []
    con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    try:
        con.row_factory = sqlite3.Row
        rows = con.execute("SELECT id, upto_id, chain_hash, ts, signature FROM audit_checkpoints ORDER BY id")
        return [{**dict(r), "signature": r["signature"].hex() if isinstance(r["signature"], bytes) else r["signature"]}
                for r in rows]
    except sqlite3.OperationalError:
        return []
    finally:
        con.close()


def push(env: dict[str, str] | None = None, client: httpx.Client | None = None) -> dict:
    """Encrypted backup + a copy of the signed audit checkpoints, PUT to a write-only Object Storage link.

    BACKUP_PAR_URL: an Oracle Object Storage pre-authenticated request for the backup bucket, "permit object writes",
    ending in "/o/" (or any S3-style URL prefix that accepts PUT). Objects get unique names, so with a retention rule
    on the bucket nothing already uploaded can be replaced or deleted from this server.
    BACKUP_ID: names the install (e.g. its domain); bound into the backup key, so a backup restores only as that id.
    """
    e = os.environ if env is None else env
    base, bid = e["BACKUP_PAR_URL"].rstrip("/") + "/", e["BACKUP_ID"]
    data, work = Path(e.get("CELL_DATA_DIR", "/data")), Path(e.get("CELL_WORK_DIR", "/work"))
    master = read_master(e.get("CELL_MASTER_KEY_FILE", "/run/master_key"))
    client = client or httpx.Client(timeout=httpx.Timeout(60, write=3600))
    stamp = time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    work.mkdir(parents=True, exist_ok=True)
    file = work / "upload.vbk"
    try:
        with file.open("wb") as fh:
            write_backup(data, work, fh, master, bid)
        digest, size = hashlib.sha256(), file.stat().st_size
        with file.open("rb") as fh:
            for block in iter(lambda: fh.read(1 << 20), b""):
                digest.update(block)
        name = f"{bid}/{stamp}.vbk"
        with file.open("rb") as fh:
            r = client.put(base + name, content=fh, headers={"content-length": str(size),
                                                             "content-type": "application/octet-stream"})
        if r.status_code not in (200, 201):
            raise BackupError(f"upload failed: {r.status_code}")
        cps = checkpoints(data)
        body = json.dumps({"install": bid, "taken": stamp, "backup": name, "backup_sha256": digest.hexdigest(),
                           "checkpoints": cps}, indent=1).encode()
        r = client.put(base + f"{bid}/checkpoints/{stamp}.json", content=body,
                       headers={"content-type": "application/json"})
        if r.status_code not in (200, 201):
            raise BackupError(f"checkpoint copy upload failed: {r.status_code}")
        log.info("backup %s uploaded (%d bytes), %d audit checkpoints copied", name, size, len(cps))
        return {"object": name, "size": size, "sha256": digest.hexdigest(), "checkpoints": len(cps)}
    finally:
        file.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO)
    logging.getLogger("httpx").setLevel(logging.WARNING)  # its INFO lines print whole URLs; upload links are secrets
    ap = argparse.ArgumentParser(prog="cellagent.backup")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("run", help="back up /data now (what the nightly timer runs)")
    sub.add_parser("push", help="standalone install: back up /data to BACKUP_PAR_URL with an audit checkpoint copy")
    r = sub.add_parser("restore", help="decrypt and unpack a backup into an empty folder")
    r.add_argument("file")
    r.add_argument("--key", required=True, help="the company's master key file (64 hex characters)")
    r.add_argument("--company", required=True, help="the company id the backup was made for")
    r.add_argument("--to", required=True, help="empty folder to restore into, e.g. /opt/vaqard/data")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "run":
            run()
        elif a.cmd == "push":
            push()
        else:
            with open(a.file, "rb") as fh:
                n = restore(fh, Path(a.to), read_master(a.key), a.company, Path(a.to).parent / ".restore-work")
            print(f"restored {n} entries into {a.to}")
    except BackupError as exc:
        log.error("%s", exc)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
