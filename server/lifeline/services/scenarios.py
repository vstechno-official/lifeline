"""Scenario analysis: goal-first paths, shock recovery, and three transparent
trade-offs. Every number comes from re-running the same deterministic engine -
nothing is "AI advice"; it is arithmetic you can audit.

Goal plans tell the whole income story explicitly: when ur trajectory crosses
the target, what balance the due date actually lands on, and what remains
after ur income has done its part. A per-day number printed without that
context is meaningless, so we never print one alone.
"""
from __future__ import annotations

import math
from datetime import date, timedelta

from ..core.engine import Commitment, EngineError, simulate, runway_days

__all__ = ["shock_recovery", "goal_first_path", "trade_offs"]


# ---------------------------------------------------------------- shock


def shock_recovery(
    anchor_balance_paise: int,
    anchor_date: str,
    commitments: list[Commitment],
    horizon_days: int,
    delay_days: int = 15,
    buffer_paise: int = 0,
) -> dict:
    """Income-delay shock: shift all income events by N days, re-run engine."""
    base = simulate(anchor_balance_paise, anchor_date, commitments, horizon_days, buffer_paise)

    shocked: list[Commitment] = []
    for c in commitments:
        if not c.confirmed:
            continue
        if c.kind == "income":
            d = date.fromisoformat(c.start_date) + timedelta(days=delay_days)
            shocked.append(
                Commitment(
                    id=c.id, label=c.label, amount_paise=c.amount_paise, kind=c.kind,
                    category=c.category, start_date=d.isoformat(), frequency=c.frequency,
                    frequency_days=c.frequency_days, end_date=c.end_date,
                    occurrences_left=c.occurrences_left, source=c.source,
                    confirmed=True, created_at=c.created_at,
                )
            )
        else:
            shocked.append(c)
    stressed = simulate(anchor_balance_paise, anchor_date, shocked, horizon_days, buffer_paise)

    return {
        "scenario": "income_delay",
        "delay_days": delay_days,
        "baseline": {
            "safe_to_spend_paise": base["safe_to_spend_paise"],
            "first_break_date": base["first_break_date"],
            "runway_days": runway_days(base["timeline"], buffer_paise),
        },
        "stressed": {
            "safe_to_spend_paise": stressed["safe_to_spend_paise"],
            "first_break_date": stressed["first_break_date"],
            "runway_days": runway_days(stressed["timeline"], buffer_paise),
        },
        "verdict": _verdict(base, stressed),
    }


def _verdict(base: dict, stressed: dict) -> str:
    if stressed["first_break_date"] is None:
        return "resilient"
    if base["first_break_date"] is None:
        return "at_risk"
    return "already_broken"


def _commitment_total_paise(commitments: list[Commitment], kind: str) -> int:
    """Total absolute paise for a kind across ALL confirmed occurrences in the
    next 365 days (display-only context: shows income's size vs the goal)."""
    today = date.today()
    total = 0
    for c in commitments:
        if not c.confirmed or c.kind != kind or not c.start_date:
            continue
        occs = c.occurrences(today + timedelta(days=365))
        total += abs(c.amount_paise) * len(occs)
    return total


# ---------------------------------------------------------------- helpers


def _balance_on_or_before(timeline: list[dict], date_iso: str) -> int:
    """Balance (paise) at the last timeline point on or before date_iso."""
    target = date.fromisoformat(date_iso)
    best = int(timeline[0]["balance_paise"]) if timeline else 0
    for point in timeline:
        if date.fromisoformat(point["date"]) <= target:
            best = int(point["balance_paise"])
        else:
            break
    return best


def _first_cross_date(
    anchor_balance_paise: int,
    events: list[dict],
    target: int,
    fallback: str,
) -> str:
    """First date the running balance reaches `target` (fold over events)."""
    running = int(anchor_balance_paise)
    for e in events:
        running += int(e["delta_paise"])
        if running >= target:
            return e["date"]
    return fallback


def _make_alloc_commitment(goal_label: str, start: date, end: date, per_day: int) -> Commitment:
    """The invisible daily hold used to verify a plan never trips the vault."""
    return Commitment(
        id="__alloc__",
        label=f"goal: {goal_label}",
        amount_paise=per_day,
        kind="expense",
        category="goal",
        start_date=start.isoformat(),
        frequency="daily",
        end_date=end.isoformat(),
        confirmed=True,
    )


def _money(x_paise: int) -> str:
    return f"\u20b9{x_paise / 100:,.2f}".rstrip("0").rstrip(".")


# ---------------------------------------------------------------- goal plan


def goal_first_path(
    anchor_balance_paise: int,
    anchor_date: str,
    commitments: list[Commitment],
    horizon_days: int,
    goal_label: str,
    target_amount_paise: int,
    due_date: str,
    buffer_paise: int = 0,
) -> dict:
    """Income-aware goal-first path.

    1. Fold every confirmed commitment across [anchor, due] - expenses AND
       income each land on their real date.
    2. Read the trajectory's balance ON the due date. If that already covers
       the target, the goal needs no set-aside - and we name the exact date
       the line first crosses the target.
    3. Otherwise the gap is target minus the due-date balance. The per-day
       ask is exactly that gap over the days left - never the price of the
       item. Re-simulate with that invisible daily hold to prove the plan
       never trips the vault.
    """
    ad = date.fromisoformat(anchor_date)
    due = date.fromisoformat(due_date)
    days_to_due = (due - ad).days
    if days_to_due <= 0:
        raise EngineError("goal due_date must be in the future")

    horizon = min(horizon_days, days_to_due + 1)
    base = simulate(anchor_balance_paise, anchor_date, commitments, horizon, buffer_paise)

    # the trajectory as it stands, every commitment kept as promised
    bal_at_due = _balance_on_or_before(base["timeline"], due_date)
    gap = max(0, target_amount_paise - bal_at_due)

    committed_in_total = _commitment_total_paise(commitments, "income")
    committed_out_total = _commitment_total_paise(commitments, "expense")

    if gap <= 0:
        reach_date = _first_cross_date(
            anchor_balance_paise, base["events"], target_amount_paise, due_date
        )
        surplus = bal_at_due - target_amount_paise
        return {
            "scenario": "goal_first",
            "goal": {
                "label": goal_label,
                "target_amount_paise": target_amount_paise,
                "due_date": due_date,
                "days_left": days_to_due,
            },
            "required_per_day_paise": 0,
            "required_per_month_approx_paise": 0,
            "feasible": True,
            "already_reachable": True,
            "reach_date": reach_date,
            "trajectory_cross_date": reach_date,
            "balance_at_due_paise": bal_at_due,
            "gap_paise": 0,
            "income_committed_paise": committed_in_total,
            "expense_committed_paise": committed_out_total,
            "baseline_safe_to_spend_paise": base["safe_to_spend_paise"],
            "goal_first_safe_to_spend_paise": base["safe_to_spend_paise"],
            "first_break_date": base["first_break_date"],
            "message": (
                f"Ur income carries u to \u20b9{bal_at_due / 100:,.0f} by "
                f"{due_date} - the goal is covered with \u20b9{surplus / 100:,.0f} "
                f"to spare. The line crosses \u20b9{target_amount_paise / 100:,.0f} "
                f"on {reach_date}. no set-aside needed - keep every commitment "
                "exactly as promised and it lands."
            ),
        }

    # need a per-day hold: the remaining gap split evenly to the due date
    daily_alloc = math.ceil(gap / days_to_due)

    alloc_commitment = _make_alloc_commitment(goal_label, ad, due, daily_alloc)
    with_alloc = simulate(
        anchor_balance_paise,
        anchor_date,
        list(commitments) + [alloc_commitment],
        horizon,
        buffer_paise,
    )
    feasible = with_alloc["safe_to_spend_paise"] > 0 and with_alloc["first_break_date"] is None

    cross_date = _first_cross_date(
        anchor_balance_paise, base["events"], target_amount_paise, due_date
    )

    if feasible:
        message = (
            f"keeping ur income and every commitment as promised, u land at "
            f"\u20b9{bal_at_due / 100:,.0f} on {due_date} - "
            f"{_money(gap)} short of the goal. set aside "
            f"\u20b9{daily_alloc / 100:,.2f}/day for {days_to_due} days and "
            "the gap closes without breaking anything."
        )
    else:
        message = (
            f"ur income lifts u to \u20b9{bal_at_due / 100:,.0f} by {due_date} "
            f"but u are {_money(gap)} short of the goal, and holding "
            f"\u20b9{daily_alloc / 100:,.2f}/day would push the balance negative "
            f"({with_alloc['first_break_date']}). see trade-offs for three honest ways out."
        )

    return {
        "scenario": "goal_first",
        "goal": {
            "label": goal_label,
            "target_amount_paise": target_amount_paise,
            "due_date": due_date,
            "days_left": days_to_due,
        },
        "required_per_day_paise": daily_alloc,
        "required_per_month_approx_paise": daily_alloc * 30,
        "feasible": feasible,
        "already_reachable": False,
        "reach_date": cross_date,
        "trajectory_cross_date": cross_date,
        "balance_at_due_paise": bal_at_due,
        "gap_paise": gap,
        "income_committed_paise": committed_in_total,
        "expense_committed_paise": committed_out_total,
        "baseline_safe_to_spend_paise": base["safe_to_spend_paise"],
        "goal_first_safe_to_spend_paise": (
            base["safe_to_spend_paise"] - daily_alloc if feasible else 0
        ),
        "first_break_date": with_alloc["first_break_date"],
        "message": message,
    }


def trade_offs(
    anchor_balance_paise: int,
    anchor_date: str,
    commitments: list[Commitment],
    horizon_days: int,
    goal_label: str,
    target_amount_paise: int,
    due_date: str,
    buffer_paise: int = 0,
) -> dict:
    """Exactly three transparent options for an infeasible goal. Deterministic.

    A: extend the deadline until the natural trajectory itself covers the
       target (income included, nothing added on top).
    B: report the extra daily cut to keep the deadline. the user decides
       which spending goes - we never decide.
    C: defer start by 30 days, then a (larger) daily hold for fewer days.
    """
    ad = date.fromisoformat(anchor_date)
    due = date.fromisoformat(due_date)
    days_to_due = max(1, (due - ad).days)

    horizon = min(horizon_days, days_to_due + 1)
    base = simulate(anchor_balance_paise, anchor_date, commitments, horizon, buffer_paise)
    bal_at_due = _balance_on_or_before(base["timeline"], due_date)
    gap = max(0, target_amount_paise - bal_at_due)

    # --- A: first date the natural trajectory covers the target
    opt_a_date: str | None = None
    scan_days = min(horizon_days, 400)
    scan = simulate(anchor_balance_paise, anchor_date, commitments, scan_days, buffer_paise)
    for i, point in enumerate(scan["timeline"]):
        if int(point["balance_paise"]) >= target_amount_paise:
            opt_a_date = point["date"]
            break

    # --- B: extra daily cut needed to keep the deadline (on top of income)
    req_per_day = math.ceil(gap / days_to_due)
    per_day_base = max(0, base["safe_to_spend_paise"])
    cut_needed_paise = max(0, req_per_day - per_day_base)

    # --- C: defer 30 days, then a daily hold for the remaining stretch
    defer_start = ad + timedelta(days=30)
    defer_days = max(1, (due - defer_start).days)
    opt_c = math.ceil(gap / defer_days) if gap > 0 else 0

    if gap <= 0:
        surplus = bal_at_due - target_amount_paise
        return {
            "scenario": "trade_offs",
            "goal": {"label": goal_label, "target_amount_paise": target_amount_paise, "due_date": due_date},
            "options": [
                {
                    "id": "keep_trajectory",
                    "title": "u don't need any of these",
                    "detail": (
                        f"keeping every commitment as promised covers the goal by "
                        f"{due_date} with {_money(surplus)} to spare. these options "
                        "only appear when a plan is short."
                    ),
                },
            ],
            "requirement_paise": 0,
        }

    return {
        "scenario": "trade_offs",
        "goal": {"label": goal_label, "target_amount_paise": target_amount_paise, "due_date": due_date},
        "options": [
            {
                "id": "extend_deadline",
                "title": "extend the deadline",
                "detail": (
                    f"ur income and commitments carry u past "
                    f"\u20b9{target_amount_paise / 100:,.0f} on {opt_a_date} on "
                    "their own - push the due date there and u need "
                    "\u20b90/day."
                    if opt_a_date
                    else "ur trajectory never reaches the target within the "
                    "visible horizon. extend the due date or add income."
                ),
            },
            {
                "id": "cut_variable_spend",
                "title": "keep the deadline; cut spending",
                "detail": (
                    f"free up \u20b9{cut_needed_paise / 100:,.0f}/day more until "
                    f"{due_date}. ur income is already counted - this is on top "
                    "of it. u choose which spending goes; we never decide."
                ),
            },
            {
                "id": "defer_start",
                "title": "deferred start",
                "detail": (
                    f"pause the set-aside for 30 days (u keep ur headroom), then "
                    f"hold \u20b9{opt_c / 100:,.0f}/day from {defer_start.isoformat()} "
                    f"to {due_date}."
                ),
            },
        ],
        "requirement_paise": gap,
    }