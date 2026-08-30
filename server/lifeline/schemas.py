"""Shared Pydantic schemas. Amounts cross the wire as integer paise."""
from __future__ import annotations

from pydantic import BaseModel, Field, field_validator

FREQUENCIES = ("once", "daily", "weekly", "fortnightly", "monthly", "quarterly", "autopay")
KINDS = ("expense", "income")
SOURCES = ("manual", "statement", "voice", "autopay")


def _clean_str(v: str, field_name: str, max_len: int) -> str:
    v = (v or "").strip()
    if not v:
        raise ValueError(f"{field_name} must not be empty")
    if len(v) > max_len:
        raise ValueError(f"{field_name} too long (max {max_len} chars)")
    return v


class UnlockIn(BaseModel):
    # ASVS 4.0.3 V2.1.1 floor (12) honoured via UI guidance; hard floor here is
    # 10 to stay friendly to diceware-style short passphrases with high entropy.
    passphrase: str = Field(min_length=10, max_length=128)

    @field_validator("passphrase")
    @classmethod
    def _passphrase_strength(cls, v: str) -> str:
        if v.strip() != v:
            raise ValueError("passphrase must not start or end with spaces")
        kinds = sum(
            (
                any(c.islower() for c in v),
                any(c.isupper() for c in v),
                any(c.isdigit() for c in v),
                any(not c.isalnum() for c in v),
            )
        )
        if len(set(v)) < 4 or kinds < 2:
            raise ValueError(
                "passphrase too weak: use 8+ chars mixing letter cases, digits or symbols"
            )
        return v


class VaultCreateIn(UnlockIn):
    anchor_balance_paise: int = Field(ge=0, le=10**13)
    anchor_date: str | None = None  # ISO date; defaults to today (UTC) if omitted

    @field_validator("anchor_date")
    @classmethod
    def _anchor_date(cls, v: str | None) -> str | None:
        if v is None:
            return None
        from datetime import date

        try:
            date.fromisoformat(v)
        except ValueError as e:
            raise ValueError("anchor_date must be an ISO date like 2026-08-30") from e
        return v


class AnchorIn(BaseModel):
    """Current visible balance from your bank app. This is the engine's ground truth."""

    anchor_balance_paise: int = Field(ge=0, le=10**13)
    anchor_date: str | None = None

    @field_validator("anchor_date")
    @classmethod
    def _date(cls, v: str | None) -> str | None:
        if v is None:
            return None
        from datetime import date

        try:
            date.fromisoformat(v)
        except ValueError as e:
            raise ValueError("anchor_date must be an ISO date like 2026-08-30") from e
        return v


class BufferIn(BaseModel):
    daily_buffer_paise: int = Field(ge=0, le=10**10)


class CommitmentIn(BaseModel):
    label: str = Field(max_length=200)
    amount_paise: int = Field(gt=0, le=10**11)
    kind: str
    category: str = Field(default="general", max_length=60)
    start_date: str
    frequency: str = "once"
    frequency_days: int | None = Field(default=None, ge=1, le=3650)
    end_date: str | None = None
    occurrences_left: int | None = Field(default=None, ge=1, le=100000)
    confirmed: bool = True
    source: str = "manual"

    @field_validator("label")
    @classmethod
    def _label(cls, v: str) -> str:
        return _clean_str(v, "label", 200)

    @field_validator("category")
    @classmethod
    def _cat(cls, v: str) -> str:
        return _clean_str(v, "category", 60) or "general"

    @field_validator("kind")
    @classmethod
    def _kind(cls, v: str) -> str:
        if v not in KINDS:
            raise ValueError(f"kind must be one of {KINDS}")
        return v

    @field_validator("frequency")
    @classmethod
    def _freq(cls, v: str) -> str:
        if v not in FREQUENCIES:
            raise ValueError(f"frequency must be one of {FREQUENCIES}")
        return v

    @field_validator("start_date", "end_date")
    @classmethod
    def _dates(cls, v: str | None) -> str | None:
        if v is None:
            return None
        from datetime import date

        try:
            date.fromisoformat(v)
        except ValueError as e:
            raise ValueError("dates must be ISO format like 2026-08-30") from e
        return v

    @field_validator("source")
    @classmethod
    def _source(cls, v: str) -> str:
        if v not in SOURCES:
            raise ValueError(f"source must be one of {SOURCES}")
        return v


class CommitmentUpdate(BaseModel):
    label: str | None = Field(default=None, max_length=200)
    amount_paise: int | None = Field(default=None, gt=0, le=10**11)
    kind: str | None = None
    category: str | None = Field(default=None, max_length=60)
    start_date: str | None = None
    frequency: str | None = None
    frequency_days: int | None = Field(default=None, ge=1, le=3650)
    end_date: str | None = None
    occurrences_left: int | None = Field(default=None, ge=1, le=100000)
    confirmed: bool | None = None

    @field_validator("label")
    @classmethod
    def _label(cls, v: str | None) -> str | None:
        return None if v is None else _clean_str(v, "label", 200)

    @field_validator("kind")
    @classmethod
    def _kind(cls, v: str | None) -> str | None:
        if v is None or v in KINDS:
            return v
        raise ValueError(f"kind must be one of {KINDS}")

    @field_validator("frequency")
    @classmethod
    def _freq(cls, v: str | None) -> str | None:
        if v is None or v in FREQUENCIES:
            return v
        raise ValueError(f"frequency must be one of {FREQUENCIES}")

    @field_validator("start_date", "end_date")
    @classmethod
    def _dates(cls, v: str | None) -> str | None:
        if v is None:
            return None
        from datetime import date

        try:
            date.fromisoformat(v)
        except ValueError as e:
            raise ValueError("dates must be ISO format like 2026-08-30") from e
        return v


class SpeakIn(BaseModel):
    """Voice-to-Plan input. Parsed into a *candidate* - never auto-confirmed."""

    text: str = Field(min_length=2, max_length=4000)

    @field_validator("text")
    @classmethod
    def _text(cls, v: str) -> str:
        v = (v or "").strip()
        if len(v) < 2:
            raise ValueError("text is too short")
        return v


class MandateIn(BaseModel):
    """Simulated UPI AutoPay mandate. Simulated = you type the mandate you have;
    the engine models its impact. No bank is contacted, ever."""

    label: str = Field(max_length=200)
    amount_paise: int = Field(gt=0, le=10**11)
    frequency_days: int = Field(ge=1, le=3650)
    start_date: str
    end_date: str | None = None
    occurrences_left: int | None = Field(default=None, ge=1, le=100000)
    category: str = Field(default="autopay", max_length=60)

    @field_validator("label", "category")
    @classmethod
    def _str(cls, v: str, info) -> str:
        return _clean_str(v, info.field_name, 200 if info.field_name == "label" else 60)

    @field_validator("start_date", "end_date")
    @classmethod
    def _dates(cls, v: str | None) -> str | None:
        if v is None:
            return None
        from datetime import date

        try:
            date.fromisoformat(v)
        except ValueError as e:
            raise ValueError("dates must be ISO format like 2026-08-30") from e
        return v


class GoalIn(BaseModel):
    label: str = Field(max_length=200)
    target_amount_paise: int = Field(gt=0, le=10**12)
    due_date: str

    @field_validator("label")
    @classmethod
    def _label(cls, v: str) -> str:
        return _clean_str(v, "label", 200)

    @field_validator("due_date")
    @classmethod
    def _due(cls, v: str) -> str:
        from datetime import date

        try:
            date.fromisoformat(v)
        except ValueError as e:
            raise ValueError("due_date must be an ISO date like 2026-12-31") from e
        return v


class ImportIn(BaseModel):
    """Synthetic statement import: bank-agnostic rows you paste or upload as CSV.

    Columns expected: date,description,amount,type  (type: debit|credit)
    Amounts in rupees (decimals allowed) - converted to paise exactly.
    """

    csv_text: str = Field(min_length=1, max_length=2_000_000)
    mode: str = "preview"  # preview | confirm

    @field_validator("mode")
    @classmethod
    def _mode(cls, v: str) -> str:
        if v not in ("preview", "confirm"):
            raise ValueError("mode must be 'preview' or 'confirm'")
        return v


class HorizonIn(BaseModel):
    horizon_days: int = Field(ge=1, le=400)


class TradeoffChoiceIn(BaseModel):
    choice: str = Field(min_length=1, max_length=40)