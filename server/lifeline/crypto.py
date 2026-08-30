"""Encrypted local vault - crypto envelope.

Format (vault.enc, JSON):
  v            format version
  kdf          "scrypt" (RFC 7914), OWASP 2024 parameters (N=2^15, r=8, p=1)
  salt         16 random bytes, hex
  wrap_nonce   12 random bytes, hex
  wrapped_key  vault data key (32 random bytes) encrypted under the KEK
  blob_nonce   12 random bytes, hex (fresh on every save)
  ciphertext   vault JSON encrypted under the vault data key

Security properties:
  - The passphrase is the ONLY path to the data. No recovery, no escrow.
    Forgetting it means the data is gone - that is the honest local-first deal.
  - The passphrase-derived KEK exists only during create/unlock; the raw data
    key stays in process memory for the session and never touches disk.
  - AAD binds the KDF header to the wrapped key and a format magic to the blob,
    so envelope fields cannot be swapped between vaults undetected.
  - Fresh random nonces per encryption; data key re-wraps only on rekey.
  - Atomic saves via temp-file + replace.
"""
from __future__ import annotations

import json
import secrets
from datetime import datetime, timezone
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .config import (
    DKLEN,
    NONCE_LEN,
    SCRYPT_N,
    SCRYPT_P,
    SCRYPT_R,
    SALT_LEN,
    VAULT_FILE,
)

MAGIC = b"LIFL"
FORMAT_VERSION = 1


class CryptError(RuntimeError):
    """Unlock failed or the vault file is corrupt / not ours."""


def _pack_header(salt: bytes) -> bytes:
    return MAGIC + FORMAT_VERSION.to_bytes(1, "big") + salt


def derive_kek(passphrase: str, salt: bytes) -> bytes:
    from cryptography.hazmat.primitives.kdf.scrypt import Scrypt

    kdf = Scrypt(salt=salt, length=DKLEN, n=SCRYPT_N, r=SCRYPT_R, p=SCRYPT_P)
    return kdf.derive(passphrase.encode("utf-8"))


def create_vault(passphrase: str, initial_state: dict, path: Path = VAULT_FILE) -> dict:
    """Create a new vault; returns the raw data key (kept in memory only)."""
    salt = secrets.token_bytes(SALT_LEN)
    header = _pack_header(salt)
    vault_key = secrets.token_bytes(32)
    wrap_nonce = secrets.token_bytes(NONCE_LEN)
    wrapped_key = AESGCM(derive_kek(passphrase, salt)).encrypt(wrap_nonce, vault_key, header)
    blob_nonce = secrets.token_bytes(NONCE_LEN)
    payload = json.dumps(initial_state, separators=(",", ":")).encode("utf-8")
    blob = AESGCM(vault_key).encrypt(blob_nonce, payload, MAGIC)
    doc = {
        "v": FORMAT_VERSION,
        "kdf": "scrypt",
        "salt": salt.hex(),
        "wrap_nonce": wrap_nonce.hex(),
        "wrapped_key": wrapped_key.hex(),
        "blob_nonce": blob_nonce.hex(),
        "ciphertext": blob.hex(),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, indent=1), encoding="utf-8")
    tmp.replace(path)
    return vault_key


def _read_envelope(path: Path) -> dict:
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise CryptError("vault file missing or unreadable") from e
    if raw.get("v") != FORMAT_VERSION or raw.get("kdf") != "scrypt":
        raise CryptError("unsupported vault format")
    for field in ("salt", "wrap_nonce", "wrapped_key", "blob_nonce", "ciphertext"):
        if not isinstance(raw.get(field), str):
            raise CryptError("vault file is corrupt")
    return raw


def unlock_vault(passphrase: str, path: Path = VAULT_FILE) -> tuple[dict, bytes]:
    """Return (state, vault_key). Raises CryptError on wrong passphrase."""
    raw = _read_envelope(path)
    salt = bytes.fromhex(raw["salt"])
    try:
        vault_key = AESGCM(derive_kek(passphrase, salt)).decrypt(
            bytes.fromhex(raw["wrap_nonce"]),
            bytes.fromhex(raw["wrapped_key"]),
            _pack_header(salt),
        )
        payload = AESGCM(vault_key).decrypt(
            bytes.fromhex(raw["blob_nonce"]),
            bytes.fromhex(raw["ciphertext"]),
            MAGIC,
        )
        return json.loads(payload.decode("utf-8")), vault_key
    except Exception as e:  # noqa: BLE001 - wrong key and corruption look identical
        raise CryptError("unlock failed: wrong passphrase or corrupted vault") from e


def save_vault_with_key(vault_key: bytes, state: dict, path: Path = VAULT_FILE) -> None:
    """Rewrite the data blob under the existing key envelope (fresh nonce)."""
    raw = _read_envelope(path)
    blob_nonce = secrets.token_bytes(NONCE_LEN)
    payload = json.dumps(state, separators=(",", ":")).encode("utf-8")
    blob = AESGCM(vault_key).encrypt(blob_nonce, payload, MAGIC)
    raw["blob_nonce"] = blob_nonce.hex()
    raw["ciphertext"] = blob.hex()
    raw["saved_at"] = datetime.now(timezone.utc).isoformat()
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(raw, indent=1), encoding="utf-8")
    tmp.replace(path)  # atomic on the same filesystem


def export_vault_state(vault_key: bytes, path: Path = VAULT_FILE) -> dict:
    """Read the current state without the passphrase (session already open)."""
    raw = _read_envelope(path)
    payload = AESGCM(vault_key).decrypt(
        bytes.fromhex(raw["blob_nonce"]), bytes.fromhex(raw["ciphertext"]), MAGIC
    )
    return json.loads(payload.decode("utf-8"))


def vault_exists(path: Path = VAULT_FILE) -> bool:
    return path.exists() and path.stat().st_size > 0