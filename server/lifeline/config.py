from __future__ import annotations

import os
from pathlib import Path

def _data_dir() -> Path:
    configured = os.getenv("LIFELINE_DATA_DIR")
    base = Path(configured).expanduser() if configured else Path.home() / ".lifeline"
    try:
        base.mkdir(parents=True, exist_ok=True)
    except OSError:
        base = Path.cwd() / ".lifeline-data"
        base.mkdir(parents=True, exist_ok=True)
    return base


DATA_DIR = _data_dir()

# AES-256-GCM envelope; scrypt (RFC 7914) KEK derivation per OWASP 2024
# password-storage guidance (N=2^17, r=8, p=1 as the approved non-Argon2id KDF).
SCRYPT_N = 2**17
SCRYPT_R = 8
SCRYPT_P = 1
DKLEN = 32
SALT_LEN = 16
NONCE_LEN = 12

# Simulation horizon and defaults. All values user-visible and user-editable.
MAX_HORIZON_DAYS = 400
DEFAULT_HORIZON_DAYS = 120
DEFAULT_BUFFER = 0.0

MAX_TEXT_LEN = 4000
MAX_AMOUNT = 100_000_000_000  # sanity cap; the engine rejects absurd numbers, not users

CURRENCIES = {"INR": "₹"}
DEFAULT_CURRENCY = "INR"

# Vault file layout (single tenant, local-first).
VAULT_FILE = DATA_DIR / "vault.enc"


def allowed_origins() -> list[str]:
    """Permitted browser origins for CORS. Only the local dev app by default.

    Zero money movement means there is nothing valuable to steal over the wire,
    but we still lock CORS down. Override with LIFELINE_ALLOWED_ORIGINS (comma
    separated). An explicitly empty value disables CORS entirely.
    """
    env = os.getenv("LIFELINE_ALLOWED_ORIGINS")
    if env is None:
        return [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:5174",
            "http://127.0.0.1:5174",
        ]
    return [o.strip() for o in env.split(",") if o.strip()]