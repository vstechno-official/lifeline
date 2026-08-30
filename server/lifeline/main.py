"""Lifeline FastAPI application.

Privacy architecture (stage 1):
  - One encrypted vault file. The passphrase never leaves the browser except to
    unlock/create the local vault; there is no account, no telemetry, no third
    party, no money movement.
  - The API refuses to do anything useful while the vault is locked.
  - Every mutation is explicit and undoable by the user (edit/delete anything).
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timezone

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import schemas
from .config import DEFAULT_CURRENCY, DEFAULT_HORIZON_DAYS, allowed_origins
from .core.engine import EngineError, MAX_HORIZON_DAYS, simulate
from .core.engine import Commitment as EngineCommitment
from .services import scenarios, statements, voice
from .services.vault import Vault, VaultLockedError

app = FastAPI(
    title="Lifeline",
    description="A private financial reality engine. Deterministic. Local-first. Zero money movement.",
    version="0.1.0",
    docs_url="/docs",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins(),
    allow_credentials=False,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["*"],
)

vault = Vault()


@app.exception_handler(VaultLockedError)
async def locked_handler(request: Request, exc: VaultLockedError):
    return JSONResponse(status_code=423, content={"detail": str(exc)})


def _engine_commitments(state: dict) -> list[EngineCommitment]:
    return [
        EngineCommitment(
            id=c["id"],
            label=c["label"],
            amount_paise=c["amount_paise"],
            kind=c["kind"],
            category=c["category"],
            start_date=c["start_date"],
            frequency=c["frequency"],
            frequency_days=c.get("frequency_days"),
            end_date=c.get("end_date"),
            occurrences_left=c.get("occurrences_left"),
            source=c.get("source", "manual"),
            confirmed=c.get("confirmed", True),
            created_at=c.get("created_at", ""),
        )
        for c in state["commitments"]
    ]


def _run_simulation(state: dict) -> dict:
    try:
        return simulate(
            anchor_balance_paise=state["anchor_balance_paise"],
            anchor_date=state["anchor_date"],
            commitments=_engine_commitments(state),
            horizon_days=state.get("horizon_days", DEFAULT_HORIZON_DAYS),
            daily_buffer_paise=state.get("daily_buffer_paise", 0),
        )
    except EngineError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


# ---------------------------------------------------------------- vault routes


@app.get("/api/health")
def health():
    return {
        "ok": True,
        "service": "lifeline",
        "version": "0.1.0",
        "vault_exists": vault.exists(),
        "vault_unlocked": vault.is_unlocked(),
        "currency": DEFAULT_CURRENCY,
    }


class VaultBody(schemas.UnlockIn):
    pass


@app.post("/api/vault/create")
def vault_create(body: schemas.VaultCreateIn):
    """Create the encrypted vault. Passphrase never stored, never logged."""
    from datetime import date as _date

    anchor_date = body.anchor_date or _date.today().isoformat()
    try:
        vault.create(body.passphrase, body.anchor_balance_paise, anchor_date)
    except VaultLockedError as e:
        raise HTTPException(status_code=409, detail=str(e)) from e
    return vault.snapshot()


@app.post("/api/vault/unlock")
def vault_unlock(body: schemas.UnlockIn):
    try:
        out = vault.unlock(body.passphrase)
    except VaultLockedError as e:
        raise HTTPException(status_code=423, detail=str(e)) from e
    return out


@app.post("/api/vault/lock")
def vault_lock():
    vault.lock()
    return {"ok": True}


@app.get("/api/state")
def get_state():
    return vault.snapshot()


# ------------------------------------------------------------------ parameters


@app.put("/api/anchor")
def set_anchor(body: schemas.AnchorIn):
    """Update the visible balance (e.g., after checking your bank app)."""
    def fn(state: dict):
        state["anchor_balance_paise"] = body.anchor_balance_paise
        if body.anchor_date:
            state["anchor_date"] = body.anchor_date
    state = vault.mutate(fn)
    return {**state, "timeline": _run_simulation(state)["timeline"][:1]}


@app.put("/api/settings")
def set_settings(body: dict):
    """User-visible, user-editable settings: daily buffer and horizon."""
    allowed = {"daily_buffer_paise", "horizon_days"}
    unknown = set(body.keys()) - allowed
    if unknown:
        raise HTTPException(status_code=422, detail=f"unknown settings: {sorted(unknown)}")

    def fn(state: dict):
        if "daily_buffer_paise" in body:
            v = int(body["daily_buffer_paise"])
            if v < 0:
                raise HTTPException(status_code=422, detail="buffer must be >= 0")
            state["daily_buffer_paise"] = v
        if "horizon_days" in body:
            v = int(body["horizon_days"])
            if not 1 <= v <= MAX_HORIZON_DAYS:
                raise HTTPException(status_code=422, detail=f"horizon must be 1..{MAX_HORIZON_DAYS}")
            state["horizon_days"] = v
    if body.get("daily_buffer_paise", 0) < 0:
        raise HTTPException(status_code=422, detail="buffer must be >= 0")
    return vault.mutate(fn)


# ----------------------------------------------------------------- commitments


@app.post("/api/commitments")
def add_commitment(body: schemas.CommitmentIn):
    cid = uuid.uuid4().hex[:12]

    def fn(state: dict):
        state["commitments"].append(
            {
                "id": cid,
                "label": body.label,
                "amount_paise": body.amount_paise,
                "kind": body.kind,
                "category": body.category,
                "start_date": body.start_date,
                "frequency": body.frequency,
                "frequency_days": body.frequency_days,
                "end_date": body.end_date,
                "occurrences_left": body.occurrences_left,
                "source": body.source,
                "confirmed": body.confirmed,
                "created_at": _now_iso(),
            }
        )
    state = vault.mutate(fn)
    try:
        sim = _run_simulation(state)
    except HTTPException:
        raise
    return {"ok": True, "id": cid, "state": state, "summary": _summary(sim)}


@app.patch("/api/commitments/{cid}")
def update_commitment(cid: str, body: schemas.CommitmentUpdate):
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    found = None

    def fn(state: dict):
        nonlocal found
        for c in state["commitments"]:
            if c["id"] == cid:
                c.update(changes)
                found = c
                break
    state = vault.mutate(fn)
    if found is None:
        raise HTTPException(status_code=404, detail="commitment not found")
    return {"ok": True, "state": state}


@app.delete("/api/commitments/{cid}")
def delete_commitment(cid: str):
    found = None

    def fn(state: dict):
        nonlocal found
        before = len(state["commitments"])
        state["commitments"] = [c for c in state["commitments"] if c["id"] != cid]
        found = len(state["commitments"]) < before
    state = vault.mutate(fn)
    if not found:
        raise HTTPException(status_code=404, detail="commitment not found")
    return {"ok": True, "state": state}


# ------------------------------------------------------------------- proposals


@app.post("/api/speak")
def speak(body: schemas.SpeakIn):
    """Voice-to-Plan: text -> candidate proposal. NEVER auto-confirmed."""
    p = voice.parse(body.text)
    if p is None:
        raise HTTPException(
            status_code=422,
            detail="Could not find an amount (and optionally a date) in that text. Try: 'i might need 2000 rupees for practical files next friday'",
        )
    pid = uuid.uuid4().hex[:12]

    def fn(state: dict):
        state.setdefault("proposals", []).append(
            {
                "id": pid,
                **p.to_dict(),
                "status": "pending",
                "created_at": _now_iso(),
            }
        )
    state = vault.mutate(fn)
    try:
        sim = _run_simulation(state)
    except HTTPException:
        raise
    # What would happen if the user confirms? Deterministic preview:
    preview_commitment = {
        "id": pid,
        "label": p.label,
        "amount_paise": p.amount_paise,
        "kind": p.kind,
        "category": p.category,
        "start_date": p.start_date,
        "frequency": p.frequency,
        "frequency_days": None,
        "end_date": p.end_date,
        "occurrences_left": None,
        "source": "voice",
        "confirmed": True,
        "created_at": _now_iso(),
    }
    state2 = dict(state)
    state2["commitments"] = state["commitments"] + [preview_commitment]
    with_delta = _run_simulation(state2)
    return {
        "ok": True,
        "proposal_id": pid,
        "proposal": p.to_dict(),
        "recalc_delta": {
            "safe_to_spend_before_paise": sim["safe_to_spend_paise"],
            "safe_to_spend_after_paise": with_delta["safe_to_spend_paise"],
            "first_break_before": sim["first_break_date"],
            "first_break_after": with_delta["first_break_date"],
        },
    }


@app.post("/api/proposals/{pid}/confirm")
def confirm_proposal(pid: str):
    """The ONLY path from proposal to financial memory. Explicit user consent."""
    added = None

    def fn(state: dict):
        nonlocal added
        for p in state.get("proposals", []):
            if p["id"] == pid and p.get("status") == "pending":
                p["status"] = "confirmed"
                state["commitments"].append(
                    {
                        "id": pid,
                        "label": p["label"],
                        "amount_paise": p["amount_paise"],
                        "kind": p["kind"],
                        "category": p["category"],
                        "start_date": p["start_date"],
                        "frequency": p["frequency"],
                        "frequency_days": p.get("frequency_days"),
                        "end_date": p.get("end_date"),
                        "occurrences_left": None,
                        "source": p.get("source", "voice"),
                        "confirmed": True,
                        "created_at": _now_iso(),
                    }
                )
                added = pid
                break
    state = vault.mutate(fn)
    if added is None:
        raise HTTPException(status_code=404, detail="proposal not found or already handled")
    return {"ok": True, "state": state}


@app.post("/api/proposals/{pid}/ignore")
def ignore_proposal(pid: str):
    changed = None

    def fn(state: dict):
        nonlocal changed
        for p in state.get("proposals", []):
            if p["id"] == pid and p.get("status") == "pending":
                p["status"] = "ignored"
                changed = pid
                break
    vault.mutate(fn)
    if changed is None:
        raise HTTPException(status_code=404, detail="proposal not found or already handled")
    return {"ok": True}


@app.delete("/api/proposals/{pid}")
def delete_proposal(pid: str):
    found = None

    def fn(state: dict):
        nonlocal found
        before = len(state.get("proposals", []))
        state["proposals"] = [p for p in state.get("proposals", []) if p["id"] != pid]
        found = len(state.get("proposals", [])) < before
    vault.mutate(fn)
    if not found:
        raise HTTPException(status_code=404, detail="proposal not found")
    return {"ok": True}


@app.post("/api/preview/commitment")
def preview_commitment(body: schemas.CommitmentIn):
    """Deterministic what-if: how would this commitment change the projection?
    Nothing is saved."""
    state = vault.snapshot()
    preview = {
        "id": "__preview__",
        "label": body.label,
        "amount_paise": body.amount_paise,
        "kind": body.kind,
        "category": body.category,
        "start_date": body.start_date,
        "frequency": body.frequency,
        "frequency_days": body.frequency_days,
        "end_date": body.end_date,
        "occurrences_left": body.occurrences_left,
        "source": body.source,
        "confirmed": True,
        "created_at": _now_iso(),
    }
    state2 = dict(state)
    state2["commitments"] = state["commitments"] + [preview]
    before = _run_simulation(state)
    after = _run_simulation(state2)
    return {
        "before": _summary(before),
        "after": _summary(after),
        "delta": {
            "safe_to_spend_paise": after["safe_to_spend_paise"] - before["safe_to_spend_paise"],
        },
    }


# ----------------------------------------------------------------- autopay


@app.post("/api/autopay/mandates")
def create_mandate(body: schemas.MandateIn):
    """Simulated UPI AutoPay mandate. Models the debit schedule; moves nothing."""
    mid = uuid.uuid4().hex[:12]

    def fn(state: dict):
        state["commitments"].append(
            {
                "id": mid,
                "label": body.label,
                "amount_paise": body.amount_paise,
                "kind": "expense",
                "category": body.category,
                "start_date": body.start_date,
                "frequency": "autopay",
                "frequency_days": body.frequency_days,
                "end_date": body.end_date,
                "occurrences_left": body.occurrences_left,
                "source": "autopay",
                "confirmed": True,
                "created_at": _now_iso(),
            }
        )
    state = vault.mutate(fn)
    return {"ok": True, "id": mid, "state": state}


@app.get("/api/autopay/mandates")
def list_mandates():
    state = vault.snapshot()
    return {"mandates": [c for c in state["commitments"] if c.get("source") == "autopay"]}


# ------------------------------------------------------------------- timeline


@app.get("/api/timeline")
def timeline():
    state = vault.snapshot()
    sim = _run_simulation(state)
    return {**sim, "state": vault.snapshot()}


@app.get("/api/runway")
def runway():
    from .core.engine import runway_days

    state = vault.snapshot()
    sim = _run_simulation(state)
    return {
        "runway_days": runway_days(sim["timeline"], state.get("daily_buffer_paise", 0)),
        "min_balance_paise": sim["min_balance_paise"],
        "min_balance_date": sim["min_balance_date"],
        "first_break_date": sim["first_break_date"],
    }


# --------------------------------------------------------------------- goals


@app.post("/api/goals")
def add_goal(body: schemas.GoalIn):
    gid = uuid.uuid4().hex[:12]

    def fn(state: dict):
        state.setdefault("goals", []).append(
            {
                "id": gid,
                "label": body.label,
                "target_amount_paise": body.target_amount_paise,
                "due_date": body.due_date,
                "created_at": _now_iso(),
            }
        )
    state = vault.mutate(fn)
    return {"ok": True, "id": gid, "state": state}


@app.get("/api/goals")
def list_goals():
    return {"goals": vault.snapshot()["goals"]}


@app.delete("/api/goals/{gid}")
def delete_goal(gid: str):
    found = None

    def fn(state: dict):
        nonlocal found
        before = len(state.get("goals", []))
        state["goals"] = [g for g in state.get("goals", []) if g["id"] != gid]
        found = len(state.get("goals", [])) < before
    vault.mutate(fn)
    if not found:
        raise HTTPException(status_code=404, detail="goal not found")
    return {"ok": True}


@app.post("/api/goals/{gid}/plan")
def plan_goal(gid: str):
    """Goal-first path + 3 transparent trade-offs, all deterministic."""
    state = vault.snapshot()
    goal = next((g for g in state["goals"] if g["id"] == gid), None)
    if goal is None:
        raise HTTPException(status_code=404, detail="goal not found")
    try:
        path = scenarios.goal_first_path(
            anchor_balance_paise=state["anchor_balance_paise"],
            anchor_date=state["anchor_date"],
            commitments=_engine_commitments(state),
            horizon_days=state.get("horizon_days", DEFAULT_HORIZON_DAYS),
            goal_label=goal["label"],
            target_amount_paise=goal["target_amount_paise"],
            due_date=goal["due_date"],
            buffer_paise=state.get("daily_buffer_paise", 0),
        )
    except EngineError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    offs = scenarios.trade_offs(
        anchor_balance_paise=state["anchor_balance_paise"],
        anchor_date=state["anchor_date"],
        commitments=_engine_commitments(state),
        horizon_days=state.get("horizon_days", DEFAULT_HORIZON_DAYS),
        goal_label=goal["label"],
        target_amount_paise=goal["target_amount_paise"],
        due_date=goal["due_date"],
        buffer_paise=state.get("daily_buffer_paise", 0),
    )
    return {"ok": True, "path": path, "trade_offs": offs}


# ------------------------------------------------------------------- statements


@app.post("/api/statements/import")
def import_statement(body: schemas.ImportIn):
    """Parse pasted CSV. preview mode returns rows; confirm mode adds ALL
    future-dated rows as commitments. Nothing is ever silently remembered."""
    parsed = statements.parse_csv(body.csv_text)
    if body.mode == "preview":
        return parsed
    if not parsed["rows"]:
        return {"ok": True, "added": 0, "errors": parsed["errors"]}

    added_ids: list[str] = []

    def fn(state: dict):
        for r in parsed["rows"]:
            if r["suggest_as_commitment"]:
                cid = uuid.uuid4().hex[:12]
                added_ids.append(cid)
                state["commitments"].append(
                    {
                        "id": cid,
                        "label": r["description"],
                        "amount_paise": abs(r["amount_paise"]),
                        "kind": r["kind"],
                        "category": r["category"],
                        "start_date": r["date"],
                        "frequency": "once",
                        "frequency_days": None,
                        "end_date": None,
                        "occurrences_left": None,
                        "source": "statement",
                        "confirmed": True,
                        "created_at": _now_iso(),
                    }
                )
    vault.mutate(fn)
    return {"ok": True, "added": len(added_ids), "ids": added_ids}


# -------------------------------------------------------------------- scenarios


@app.get("/api/scenarios/shock")
def scenario_shock(delay_days: int = 15):
    if not 1 <= delay_days <= 120:
        raise HTTPException(status_code=422, detail="delay_days must be 1..120")
    state = vault.snapshot()
    return scenarios.shock_recovery(
        anchor_balance_paise=state["anchor_balance_paise"],
        anchor_date=state["anchor_date"],
        commitments=_engine_commitments(state),
        horizon_days=state.get("horizon_days", DEFAULT_HORIZON_DAYS),
        delay_days=delay_days,
        buffer_paise=state.get("daily_buffer_paise", 0),
    )


# ------------------------------------------------------------------ internals


def _summary(sim: dict) -> dict:
    return {
        "safe_to_spend_paise": sim["safe_to_spend_paise"],
        "min_balance_paise": sim["min_balance_paise"],
        "min_balance_date": sim["min_balance_date"],
        "first_break_date": sim["first_break_date"],
        "committed_next_7d_paise": sim["committed_next_7d_paise"],
        "income_next_30d_paise": sim["income_next_30d_paise"],
    }