"""Synthetic statement import (stage 1 data layer).

"Synthetic" = bank-agnostic text rows the USER provides (paste or file). No
bank connections, no credentials, no scraping. Parsed rows become PROPOSALS
first; only user confirmation turns them into commitments (zero silent memory).
"""
from __future__ import annotations

import csv
import io
from datetime import date, datetime

# Column header synonyms, lowercase. Bank CSVs are wildly inconsistent.
DATE_COLS = ("date", "transaction date", "txn date", "value date", "posting date")
DESC_COLS = ("description", "narration", "particulars", "remarks", "details", "payee", "merchant")
AMOUNT_COLS = ("amount", "withdrawal/deposit", "amount (inr)", "txn amount", "value")
TYPE_COLS = ("type", "dr/cr", "debit/credit", "credit/debit", "transaction type")


def rupees_to_paise(s: str) -> int | None:
    s = (s or "").strip().replace("₹", "").replace("Rs.", "").replace("Rs", "").replace("INR", "").replace("inr", "")
    s = s.replace(",", "").strip()
    if not s:
        return None
    try:
        val = float(s)
    except ValueError:
        return None
    if abs(val) > 10**9:
        return None
    return int(round(val * 100))


def parse_date(s: str) -> str | None:
    s = (s or "").strip()
    fmts = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d %b %Y", "%d %B %Y", "%d/%m/%y", "%d %b %y")
    for f in fmts:
        try:
            return datetime.strptime(s, f).date().isoformat()
        except ValueError:
            continue
    return None


def _detect_cr_dr(row: dict, col: str | None, amount: int) -> int:
    """Resolve sign from a type column; fall back to the amount's own sign."""
    if col:
        v = (row.get(col) or "").strip().lower()
        if v in ("cr", "credit", "in", "income", "c"):
            return abs(amount)
        if v in ("dr", "debit", "out", "expense", "d"):
            return -abs(amount)
    return amount


def _category(label: str) -> str:
    low = (label or "").lower()
    rules = (
        ("netflix", "subscription"), ("spotify", "subscription"), ("prime video", "subscription"),
        ("youtube", "subscription"), ("hotstar", "subscription"),
        ("recharge", "recharge"), ("jio", "recharge"), ("airtel", "recharge"),
        ("salary", "income"), ("stipend", "income"), ("interest", "income"), ("refund", "income"),
        ("scholarship", "income"),
        ("rent", "rent"), ("hostel", "rent"),
        ("mess", "food"), ("swiggy", "food"), ("zomato", "food"), ("restaurant", "food"),
        ("uber", "travel"), ("ola", "travel"), ("metro", "travel"), ("petrol", "travel"),
        ("irctc", "travel"), ("redbus", "travel"),
        ("amazon", "shopping"), ("flipkart", "shopping"), ("myntra", "shopping"),
        ("coaching", "education"), ("exam", "education"), ("fees", "education"),
        ("emi", "loan"), ("insurance", "insurance"),
        ("pharmacy", "health"), ("hospital", "health"), ("apollo", "health"),
        ("book", "education"), ("udemy", "education"), ("coursera", "education"),
    )
    for hint, cat in rules:
        if hint in low:
            return cat
    return "general"


def parse_csv(csv_text: str, today: date | None = None) -> dict:
    """Parse statement text -> {'rows': [...], 'errors': [...], 'meta': {...}}."""
    today = today or date.today()
    errors: list[dict] = []
    rows: list[dict] = []

    reader = csv.DictReader(io.StringIO(csv_text))
    fieldnames = reader.fieldnames
    if not fieldnames:
        return {"rows": [], "errors": [{"line": 1, "error": "no header row found"}], "meta": {}}

    headers = [h.strip().lower() for h in fieldnames]

    def find(cands: tuple[str, ...]) -> str | None:
        for c in cands:
            for i, h in enumerate(headers):
                if h == c:
                    return fieldnames[i]
        for c in cands:
            for i, h in enumerate(headers):
                if c in h:
                    return fieldnames[i]
        return None

    date_col = find(DATE_COLS)
    desc_col = find(DESC_COLS)
    amt_col = find(AMOUNT_COLS)
    type_col = find(TYPE_COLS)

    if not date_col or not amt_col:
        return {
            "rows": [],
            "errors": [
                {
                    "line": 1,
                    "error": (
                        "could not detect 'date' and 'amount' columns. "
                        f"Found headers: {fieldnames}"
                    ),
                }
            ],
            "meta": {"headers": fieldnames},
        }

    for ln, raw in enumerate(reader, start=2):
        label = ((raw.get(desc_col) or "").strip() if desc_col else "") or "imported entry"
        amount = rupees_to_paise(raw.get(amt_col, ""))
        if amount is None:
            errors.append({"line": ln, "error": f"unparseable amount: {raw.get(amt_col)!r}"})
            continue
        signed = _detect_cr_dr(raw, type_col, amount)
        if signed == 0:
            errors.append({"line": ln, "error": "zero amount"})
            continue
        d = parse_date(raw.get(date_col, ""))
        if d is None:
            errors.append({"line": ln, "error": f"unparseable date: {raw.get(date_col)!r}"})
            continue
        rows.append(
            {
                "date": d,
                "description": label[:200],
                "amount_paise": signed,
                "kind": "income" if signed > 0 else "expense",
                "in_past": d < today.isoformat(),
                "suggest_as_commitment": d >= today.isoformat(),
                "category": _category(label),
            }
        )

    return {
        "rows": rows[:2000],
        "errors": errors[:100],
        "meta": {
            "headers": fieldnames,
            "detected": {"date": date_col, "description": desc_col, "amount": amt_col, "type": type_col},
            "total_rows": len(rows) + len(errors),
            "parse_note": (
                "future-dated rows can be confirmed as commitments; "
                "past rows are context only and are not added"
            ),
        },
    }