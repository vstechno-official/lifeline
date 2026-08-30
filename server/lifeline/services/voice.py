"""Voice-to-Plan deterministic parser.

Converts natural text into a *candidate* commitment proposal. Never confirms
anything by itself (zero silent memory). No network, no LLM - pure rules.

Supported patterns (English + Hinglish amount words):
  "i might need 2000 rupees for practical files next friday"
  "coaching fee 10000 monthly from 1 sep"
  "salary 25000 credited on 1st of every month"
  "salary 45000 on 1st"
  " Rs 598 for subscriptions in 2 days"
  "netflix 199 every month"
  "stipend 8000 in 12 days"
  "pay 900 for books on friday"
"""
from __future__ import annotations

import calendar
import re
from dataclasses import dataclass, field
from datetime import date, timedelta

TODAY = date.today  # injected/clock-free override in tests


@dataclass
class Proposal:
    label: str = ""
    amount_paise: int = 0
    kind: str = "expense"  # expense | income
    category: str = "general"
    start_date: str = ""
    frequency: str = "once"
    end_date: str | None = None
    confidence: float = 0.0
    notes: str = ""
    raw_text: str = ""

    def to_dict(self) -> dict:
        return {
            "label": self.label,
            "amount_paise": self.amount_paise,
            "kind": self.kind,
            "category": self.category,
            "start_date": self.start_date,
            "frequency": self.frequency,
            "end_date": self.end_date,
            "confidence": self.confidence,
            "notes": self.notes,
            "raw_text": self.raw_text,
        }


# ---------------- amount ----------------

AMOUNT_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "fifteen": 15, "twenty": 20, "thirty": 30, "fifty": 50, "hundred": 100,
    "thousand": 1000, "k": 1000, "lakh": 100000, "lakhs": 100000,
    "crore": 10000000, "crores": 10000000,
}

RUPEE_SYMBOLS = r"(?:₹|rs\.?|inr)"
_NUM = r"(?:\d{1,9}(?:,\d{3})*|\d+(?:\.\d{1,2})?|\d+\s*(?:k|lakh|lakhs|crore|crores|thousand|hundred))"
_AMOUNT_RE = re.compile(
    rf"(?:{RUPEE_SYMBOLS}\s*({_NUM})|({_NUM})\s*(?:{RUPEE_SYMBOLS}|rupees?|rs))",
    re.IGNORECASE,
)


def _num_to_int(s: str) -> int | None:
    s = s.strip().replace(",", "").lower()
    mult = 1
    for word, m in (("crore", 10_000_000), ("crores", 10_000_000), ("lakh", 100_000),
                    ("lakhs", 100_000), ("thousand", 1000), ("k", 1000), ("hundred", 100)):
        if s.endswith(word):
            s = s[: -len(word)].strip()
            mult = m
            break
    try:
        val = float(s)
    except ValueError:
        return None
    return int(round(val * mult * 100))  # to paise


# Money verbs that license a bare number as an amount ("pay 500", "need 2000").
MONEY_VERB_RE = re.compile(
    r"\b(?:pay|paid|need|needs|spend|cost|costs|charging|charge|owe|save|set aside|budget|get|receive|earns?|bills?)\s+(?:for\s+|up\s+)?(?:₹|rs\.?|inr)?\s*(\d{1,9}(?:\.\d{1,2})?)\b",
    re.IGNORECASE,
)

# Amount-first phrasing: a bare >=3-digit number is treated as rupees
# ("45000 salary", "fee 26000"). 1-2 digit numbers stay reserved for dates.
_BARE_NUM_RE = re.compile(
    r"\b(\d{3,9}(?:,\d{3})*|\d+(?:\.\d{1,2})?\s*(?:k|lakh|lakhs|crore|crores|thousand|hundred))",
    re.IGNORECASE,
)


def extract_amount_paise(text: str) -> int | None:
    m = _AMOUNT_RE.search(text)
    if not m:
        # "two thousand rupees" word-numbers
        m2 = re.search(
            r"\b(\w+)\s*(?:thousand|lakh|crore|hundred)\s*(?:rupees?|rs|₹|inr)?\b",
            text,
            re.IGNORECASE,
        )
        if m2 and m2.group(1).lower() in AMOUNT_WORDS:
            base = AMOUNT_WORDS[m2.group(1).lower()]
            unit_word = m2.group(0).lower()
            for word, mult in (
                ("crore", 10_000_000), ("lakh", 100_000),
                ("thousand", 1000), ("hundred", 100),
            ):
                if word in unit_word:
                    return base * mult * 100
        # Money-verb context: "pay 500", "need 2000 by friday"
        m3 = MONEY_VERB_RE.search(text)
        if m3:
            return _num_to_int(m3.group(1))
        # Amount-first phrasing: "45000 salary", "fee 26000 on 5th"
        m4 = _BARE_NUM_RE.search(text)
        if m4:
            return _num_to_int(m4.group(1))
        return None
    raw = m.group(1) or m.group(2)
    return _num_to_int(raw)


# ---------------- dates ----------------

WEEKDAYS = {
    "monday": 0, "tuesday": 1, "wednesday": 2, "thursday": 3,
    "friday": 4, "saturday": 5, "sunday": 6,
}

MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7,
    "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}

REL_DAYS = {
    "tomorrow": 1, "day after tomorrow": 2,
    "next week": 7, "in a week": 7, "next friday-ish": 7,  # noisy guard
}

_IN_DAYS_RE = re.compile(r"\bin\s+(\d{1,3})\s*(day|days|d)\b", re.I)
_NEXT_WEEKDAY_RE = re.compile(r"\bnext\s+(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", re.I)
_THIS_WEEKDAY_RE = re.compile(r"\b(this|coming)?\s*(monday|tuesday|wednesday|thursday|friday|saturday|sunday)\b", re.I)
_ON_DATE_RE = re.compile(r"\bon\s+(\d{1,2})(?:st|nd|rd|th)?\s+(jan[a-z]*|feb[a-z]*|mar[a-z]*|apr[a-z]*|may|jun[a-z]*|jul[a-z]*|aug[a-z]*|sep[a-z]*|oct[a-z]*|nov[a-z]*|dec[a-z]*)(?:\s+(\d{4}))?", re.I)
_ON_DAY_RE = re.compile(r"\bon\s+(?:the\s+)?(\d{1,2})(?:st|nd|rd|th)?\b", re.I)
_MONTHLY_ON_RE = re.compile(r"\b(?:on\s+)?(\d{1,2})(?:st|nd|rd|th)?\s+of\s+every\s+month\b", re.I)
_EVERY_RE = re.compile(r"\bevery\s+(day|week|month|fortnight|quarter)\b", re.I)


def extract_date(text: str, today: date | None = None) -> tuple[date | None, str]:
    """Returns (date or None, frequency_hint) - deterministic scan order."""
    today = today or date.today()
    m = _IN_DAYS_RE.search(text)
    if m:
        return today + timedelta(days=int(m.group(1))), "once"

    m = _MONTHLY_ON_RE.search(text)
    if m:
        day = int(m.group(1))
        if 1 <= day <= 31:
            nxt = _next_month_day(today, day)
            return nxt, "monthly"

    m = _NEXT_WEEKDAY_RE.search(text)
    if m:
        target = WEEKDAYS[m.group(1).lower()]
        days = (target - today.weekday()) % 7
        days = days + 7 if days < 7 else days  # strictly next week's
        return today + timedelta(days=days), "once"

    m = _ON_DATE_RE.search(text)
    if m:
        day = int(m.group(1))
        mon = MONTHS[m.group(2).lower()[:3] if len(m.group(2)) > 3 else m.group(2).lower()]
        year = int(m.group(3)) if m.group(3) else today.year
        try:
            d = date(year, mon, day)
            if d < today and m.group(3) is None:
                d = date(year + 1, mon, day)
            return d, "once"
        except ValueError:
            return None, "once"

    # "on 1st" (day of month, no month) -> next occurrence of that day
    m = _ON_DAY_RE.search(text)
    if m:
        day = int(m.group(1))
        if 1 <= day <= 31:
            return _next_month_day(today, day), "once"

    m = _EVERY_RE.search(text)
    if m:
        unit = m.group(1).lower()
        freq = {"day": "daily", "week": "weekly", "fortnight": "fortnightly",
                "month": "monthly", "quarter": "quarterly"}[unit]
        d = None
        m2 = _THIS_WEEKDAY_RE.search(text)
        if m2:
            target = WEEKDAYS[m2.group(2).lower()]
            delta = (target - today.weekday()) % 7
            d = today + timedelta(days=delta or 7)
        if d is None:
            d = today + timedelta(days=1)
        return d, freq

    m = _THIS_WEEKDAY_RE.search(text)
    if m and m.group(1) in (None, "coming", "this"):
        target = WEEKDAYS[m.group(2).lower()]
        delta = (target - today.weekday()) % 7
        return today + timedelta(days=delta or 7), "once"

    return None, "once"


def _next_month_day(today: date, day: int) -> date:
    last = calendar.monthrange(today.year, today.month)[1]
    if today.day < day:
        return today.replace(day=min(day, last))
    # roll to next month
    y, m = (today.year + 1, 1) if today.month == 12 else (today.year, today.month + 1)
    return date(y, m, min(day, calendar.monthrange(y, m)[1]))


# ---------------- label / kind / category ----------------

INCOME_WORDS = (
    "salary", "stipend", "credited", "refund", "cashback", "received",
    "income", "pocket money", "allowance", "scholarship", "bonus",
)

CATEGORY_HINTS = (
    ("coaching", "education"), ("fees", "education"), ("tuition", "education"),
    ("exam", "education"), ("course", "education"), ("books", "education"),
    ("netflix", "subscription"), ("spotify", "subscription"),
    ("youtube", "subscription"), ("prime", "subscription"), ("hotstar", "subscription"),
    ("subscription", "subscription"),
    ("recharge", "recharge"), ("jio", "recharge"), ("airtel", "recharge"),
    ("vi ", "recharge"), ("mobile", "recharge"),
    ("rent", "rent"), ("hostel", "rent"), ("mess", "food"), ("food", "food"),
    ("groceries", "food"), ("grocery", "food"),
    ("travel", "travel"), ("metro", "travel"), ("bus", "travel"), ("train", "travel"),
    ("fuel", "travel"), ("petrol", "travel"), ("cab", "travel"), ("uber", "travel"),
    ("ola", "travel"),
    ("salary", "income"), ("stipend", "income"), ("scholarship", "income"),
    ("insurance", "insurance"), ("emi", "loan"), ("loan", "loan"),
    ("health", "health"), ("medicine", "health"), ("doctor", "health"),
    ("shopping", "shopping"), ("amazon", "shopping"), ("flipkart", "shopping"),
    ("myntra", "shopping"),
)


def extract_label(text: str, amounts: str, dates: str) -> str:
    """Label = the sentence with the amount and date expressions stripped."""
    t = text
    t = re.sub(r"\b(i|we|need|might|may|have to|must|pay|spend|will|going to|get|expect|receive|add)\b",
               " ", t, flags=re.I)
    # Remove date/amount phrases generically
    t = _AMOUNT_RE.sub(" ", t)
    for pat in (_IN_DAYS_RE, _NEXT_WEEKDAY_RE, _THIS_WEEKDAY_RE,
                _MONTHLY_ON_RE, _EVERY_RE, _ON_DATE_RE, _ON_DAY_RE):
        t = pat.sub(" ", t)
    t = re.sub(r"\b\d{1,9}(?:,\d{3})*(?:\.\d{1,2})?\s*(?:k|lakhs?|crores?|thousand|hundred)?\b(?!\s*(?:st|nd|rd|th)\b)", " ", t)
    t = re.sub(r"\b\d{1,2}(?:st|nd|rd|th)\b", " ", t)
    t = re.sub(r"\b(rupees?|rs\.?|₹|inr|for|on|in|of|every|next|this|coming|the|a|an)\b",
               " ", t, flags=re.I)
    words = [w for w in re.split(r"[\s,.;:!?]+", t) if w]
    # Drop leading connector words, dedupe, keep order
    seen = set()
    out = []
    for w in words:
        k = w.lower()
        if k not in seen:
            seen.add(k)
            out.append(w)
    label = " ".join(out).strip(" ,.-")
    return label[:120].strip() or "commitment"


def classify_kind(text: str) -> str:
    low = text.lower()
    for w in INCOME_WORDS:
        if w in low:
            return "income"
    return "expense"


def classify_category(text: str, kind: str) -> str:
    low = text.lower()
    for hint, cat in CATEGORY_HINTS:
        if hint in low:
            return cat
    return "income" if kind == "income" else "general"


def parse(text: str, today: date | None = None) -> Proposal | None:
    """Parse text -> Proposal (candidate). Returns None if nothing usable found."""
    today = today or date.today()
    if not text or len(text.strip()) < 2:
        return None

    amount = extract_amount_paise(text)
    if amount is None or amount <= 0:
        return None

    d, freq = extract_date(text, today)
    if d is None:
        d = today + timedelta(days=1)  # default: tomorrow; user confirms or edits anyway
        freq = "once"

    label = extract_label(text, "", "")
    kind = classify_kind(text)
    category = classify_category(text, kind)

    conf = 0.7
    notes = []
    if "might" in text.lower() or "maybe" in text.lower() or "probably" in text.lower():
        notes.append("tentative wording detected")
        conf = 0.6
    if freq != "once":
         conf = min(0.9, conf + 0.1)

    return Proposal(
        label=label,
        amount_paise=amount,
        kind=kind,
        category=category,
        start_date=d.isoformat(),
        frequency=freq,
        confidence=conf,
        notes="; ".join(notes),
        raw_text=text.strip(),
    )