from __future__ import annotations

import threading
from datetime import datetime, timedelta, timezone

from .. import crypto
from ..config import VAULT_FILE
from ..core.engine import MAX_HORIZON_DAYS


class VaultLockedError(RuntimeError):
    pass


class VaultMisconfiguredError(RuntimeError):
    pass


def _empty_state(anchor_balance_paise: int, anchor_date: str) -> dict:
    """No seed data. An empty vault is exactly that: empty."""
    return {
        "version": 1,
        "anchor_balance_paise": int(anchor_balance_paise),
        "anchor_date": anchor_date,
        "daily_buffer_paise": 0,
        "horizon_days": 120,
        "commitments": [],
        "goals": [],
        "proposals": [],
        "metrics": {},
    }


class Vault:
    """Single-tenant vault: one encrypted file, at most one open session.

    Thread-safe. Session state lives in process memory only and is re-locked on
    server restart by design (the client re-unlocks).
    """

    MAX_FAILED = 5
    LOCKOUT_SECONDS = 300
    IDLE_TTL_MIN = 30

    def __init__(self, path=VAULT_FILE):
        self.path = path
        self._mu = threading.RLock()
        self._state: dict | None = None
        self._key: bytes | None = None
        self._unlocked_at: datetime | None = None
        self._failed: int = 0
        self._lockout_until: datetime | None = None

    # ---------- lifecycle ----------

    def exists(self) -> bool:
        return crypto.vault_exists(self.path)

    def create(self, passphrase: str, anchor_balance_paise: int, anchor_date: str) -> dict:
        with self._mu:
            if self.exists():
                raise VaultLockedError("A vault already exists on this device. Unlock it.")
            state = _empty_state(anchor_balance_paise, anchor_date)
            self._key = crypto.create_vault(passphrase, state, self.path)
            self._state = state
            self._unlocked_at = datetime.now(timezone.utc)
            return self.snapshot()

    def unlock(self, passphrase: str) -> dict:
        with self._mu:
            if self._state is not None:
                return self._session_meta()
            if self._lockout_until and datetime.now(timezone.utc) < self._lockout_until:
                remaining = int((self._lockout_until - datetime.now(timezone.utc)).total_seconds())
                raise VaultLockedError(f"Locked out. Try again in {remaining}s.")
            try:
                state, key = crypto.unlock_vault(passphrase, self.path)
            except crypto.CryptError as e:
                self._failed += 1
                if self._failed >= self.MAX_FAILED:
                    self._lockout_until = datetime.now(timezone.utc) + timedelta(
                        seconds=self.LOCKOUT_SECONDS
                    )
                    self._failed = 0
                raise VaultLockedError(str(e)) from e
            self._failed = 0
            self._state, self._key = state, key
            self._unlocked_at = datetime.now(timezone.utc)
            return self._session_meta()

    def lock(self) -> None:
        with self._mu:
            self._state = None
            self._key = None
            self._unlocked_at = None

    def is_unlocked(self) -> bool:
        with self._mu:
            if self._state is None:
                return False
            if self._unlocked_at and datetime.now(timezone.utc) - self._unlocked_at > timedelta(
                minutes=self.IDLE_TTL_MIN
            ):
                # Idle session expiry: state was never persisted past unlock.
                self.lock()
                return False
            return True

    # ---------- read ----------

    def snapshot(self) -> dict:
        """Full user-visible state. Every parameter editable via its own endpoint."""
        with self._mu:
            self._ensure_open()
            return {
                "anchor_balance_paise": self._state["anchor_balance_paise"],
                "anchor_date": self._state["anchor_date"],
                "daily_buffer_paise": self._state["daily_buffer_paise"],
                "horizon_days": self._state["horizon_days"],
                "commitments": self._state["commitments"],
                "goals": self._state["goals"],
                "proposals": self._state["proposals"],
                "metrics": self._state.get("metrics", {}),
                "version": self._state["version"],
            }

    # ---------- write ----------

    def mutate(self, fn) -> dict:
        """fn(state) mutates state in place; we persist afterwards atomically."""
        with self._mu:
            self._ensure_open()
            fn(self._state)
            crypto.save_vault_with_key(self._key, self._state, self.path)
            return self.snapshot()

    # ---------- internal ----------

    def _ensure_open(self) -> None:
        if self._state is None or self._key is None:
            raise VaultLockedError("Vault is locked")
        if self._unlocked_at and datetime.now(timezone.utc) - self._unlocked_at > timedelta(
            minutes=self.IDLE_TTL_MIN
        ):
            self.lock()
            raise VaultLockedError("Vault locked after inactivity. Unlock again.")

    def _session_meta(self) -> dict:
        return {"ok": True, "unlocked_at": self._unlocked_at.isoformat()}

    def touch(self) -> None:
        with self._mu:
            if self._unlocked_at and self._state is not None:
                self._unlocked_at = datetime.now(timezone.utc)


assert MAX_HORIZON_DAYS == 400  # keep the horizon contract visible here too