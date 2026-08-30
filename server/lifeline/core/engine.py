"""Lifeline deterministic simulation core.

Invariants:
  1. Deterministic: same inputs => same outputs, always. No RNG, no ML, no clocks.
  2. Honest math: negative projected days are reported as break-points, never clipped.
  3. Exact money: all amounts are integer paise. Floats never touch currency math.
"""
from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from datetime import date, timedelta

MAX_HORIZON_DAYS = 400

FREQUENCIES = (
    "once",
    "daily",
    "weekly",
    "fortnightly",
    "monthly",
    "quarterly",
    "autopay",  # exact-interval mandate (UPI AutoPay style)
)

KINDS = ("expense", "income")


class EngineError(ValueError):
    """Invalid input to the simulation engine."""


@dataclass(frozen=True)
class Commitment:
    """A promised future money movement. Simulation input only - nothing moves."""

    id: str
    label: str
    amount_paise: int  # magnitude, always >= 0; sign comes from `kind`
    kind: str  # "expense" | "income"
    category: str = "general"
    start_date: str = ""  # ISO date of first occurrence
    frequency: str = "once"
    frequency_days: int | None = None  # exact interval for autopay mandates
    end_date: str | None = None  # inclusive
    occurrences_left: int | None = None
    source: str = "manual"  # manual | statement | voice | autopay
    confirmed: bool = True
    created_at: str = ""

    def occurrences(self, until: date) -> list[date]:
        """All occurrence dates in [start, min(end_date, until)], deterministic."""
        if self.kind not in KINDS:
            raise EngineError(f"kind must be one of {KINDS}")
        if self.amount_paise < 0:
            raise EngineError("amount_paise is a magnitude and must be >= 0")
        if self.frequency not in FREQUENCIES:
            raise EngineError(f"frequency must be one of {FREQUENCIES}")
        if not self.start_date:
            return []
        start = date.fromisoformat(self.start_date)
        if self.end_date:
            end = min(date.fromisoformat(self.end_date), until)
        else:
            end = until
        if end < start:
            return []
        limit = self.occurrences_left if self.occurrences_left is not None else -1
        if limit == 0:
            return []

        out: list[date] = []

        def push(d: date) -> bool:
            """Append date; return False once the recurrence must stop."""
            out.append(d)
            return limit < 0 or len(out) < limit

        cur = start
        if self.frequency == "once":
            if cur <= end:
                out.append(cur)
        elif self.frequency == "daily":
            while cur <= end and push(cur):
                cur += timedelta(days=1)
        elif self.frequency in ("weekly", "fortnightly"):
            step = 7 if self.frequency == "weekly" else 14
            while cur <= end and push(cur):
                cur += timedelta(days=step)
        elif self.frequency == "monthly":
            while cur <= end and push(cur):
                cur = _add_months(cur, 1)
        elif self.frequency == "quarterly":
            while cur <= end and push(cur):
                cur = _add_months(cur, 3)
        else:  # autopay: exact day cadence
            step = self.frequency_days
            if not step or step < 1:
                raise EngineError("autopay requires frequency_days >= 1")
            while cur <= end and push(cur):
                cur += timedelta(days=step)
        return out

    @property
    def signed_amount_paise(self) -> int:
        return abs(self.amount_paise) * (1 if self.kind == "income" else -1)


def _add_months(d: date, n: int) -> date:
    m = d.month - 1 + n
    y = d.year + m // 12
    m = m % 12 + 1
    return date(y, m, min(d.day, calendar.monthrange(y, m)[1]))


def simulate(
    anchor_balance_paise: int,
    anchor_date: str,
    commitments: list[Commitment],
    horizon_days: int,
    daily_buffer_paise: int = 0,
) -> dict:
    """Project balance day-by-day. Pure function of its inputs.

    Safe-to-spend = every rupee you can spend today without any projected day
    dipping below `daily_buffer_paise` within the horizon.
    """
    if horizon_days < 1 or horizon_days > MAX_HORIZON_DAYS:
        raise EngineError(f"horizon_days must be 1..{MAX_HORIZON_DAYS}")
    ad = date.fromisoformat(anchor_date)
    floor = int(daily_buffer_paise)
    if floor < 0:
        raise EngineError("daily_buffer_paise must be >= 0")

    events: dict[str, int] = {}
    for c in commitments:
        if not c.confirmed:
            continue  # unconfirmed proposals never touch the projection
        for occ in c.occurrences(ad + timedelta(days=horizon_days - 1)):
            events[occ.isoformat()] = events.get(occ.isoformat(), 0) + c.signed_amount_paise

    timeline: list[dict] = []
    bal = int(anchor_balance_paise)
    min_bal = bal
    min_bal_date = anchor_date
    first_break: str | None = None
    for day in range(horizon_days):
        d = ad + timedelta(days=day)
        delta = events.get(d.isoformat(), 0)
        bal += delta
        if bal < min_bal:
            min_bal = bal
            min_bal_date = d.isoformat()
        if bal < 0 and first_break is None:
            first_break = d.isoformat()
        timeline.append(
            {
                "date": d.isoformat(),
                "delta_paise": delta,
                "balance_paise": bal,
                "breakpoint": bal < 0,
            }
        )

    committed_7d = sum(
        v for k, v in events.items()
        if v < 0 and 0 <= (date.fromisoformat(k) - ad).days < 7
    )
    income_30d = sum(
        v for k, v in events.items()
        if v > 0 and 0 <= (date.fromisoformat(k) - ad).days < 30
    )
    upcoming = [
        {"date": k, "delta_paise": v} for k, v in sorted(events.items())
        if v != 0 and 0 <= (date.fromisoformat(k) - ad).days < horizon_days
    ]

    return {
        "anchor_date": anchor_date,
        "anchor_balance_paise": int(anchor_balance_paise),
        "horizon_days": horizon_days,
        "floor_paise": floor,
        "timeline": timeline,
        "min_balance_paise": min_bal,
        "min_balance_date": min_bal_date,
        "safe_to_spend_paise": max(0, min_bal - floor),
        "first_break_date": first_break,
        "committed_next_7d_paise": -committed_7d,
        "income_next_30d_paise": income_30d,
        "events": upcoming,
    }


def runway_days(timeline: list[dict], floor_paise: int = 0) -> int | None:
    """Days until the projected balance first drops below `floor_paise`; None = holds."""
    for i, point in enumerate(timeline):
        if point["balance_paise"] < floor_paise:
            return i
    return None