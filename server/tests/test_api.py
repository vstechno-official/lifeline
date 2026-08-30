import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="lifeline-test-")
os.environ["LIFELINE_DATA_DIR"] = _tmp

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from lifeline.main import app, vault  # noqa: E402


@pytest.fixture()
def client():
    with TestClient(app) as c:
        yield c


PASS = "correct-horse-7-Battery"


def _reset():
    import lifeline.crypto as crypto

    if crypto.vault_exists(vault.path):
        vault.path.unlink()
    vault.lock()


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["service"] == "lifeline"
    assert body["vault_exists"] in (True, False)


def test_create_unlock_lock_roundtrip(client):
    _reset()
    r = client.post(
        "/api/vault/create",
        json={"passphrase": PASS, "anchor_balance_paise": 1800000},
    )
    assert r.status_code == 200, r.text
    st = r.json()
    assert st["anchor_balance_paise"] == 1800000
    assert st["commitments"] == []
    assert st["proposals"] == []

    # double create must fail
    r2 = client.post(
        "/api/vault/create",
        json={"passphrase": PASS, "anchor_balance_paise": 12345},
    )
    assert r2.status_code == 409

    # state readable while unlocked
    r3 = client.get("/api/state")
    assert r3.status_code == 200

    # lock and confirm refusal
    r4 = client.post("/api/vault/lock")
    assert r4.status_code == 200
    r5 = client.get("/api/state")
    assert r5.status_code == 423

    # wrong passphrase (valid format, wrong secret)
    r6 = client.post("/api/vault/unlock", json={"passphrase": "Wrong-Passphrase-99!"})
    assert r6.status_code == 423

    # right passphrase
    r7 = client.post("/api/vault/unlock", json={"passphrase": PASS})
    assert r7.status_code == 200


def test_full_journey(client):
    _reset()
    from datetime import date, timedelta

    today = date.today()
    r = client.post(
        "/api/vault/create",
        json={"passphrase": PASS, "anchor_balance_paise": 1800000},
    )
    assert r.status_code == 200

    # add commitments: the pitch deck reality (18k vs 16,580 committed)
    items = [
        ("coaching fee", 10_000_00, 5, "education"),
        ("travel + recharge", 2_100_00, 12, "travel"),
        ("subscriptions", 598_00, 2, "subscription"),
        ("books", 900_00, 6, "education"),
    ]
    for label, paise, days, cat in items:
        d = (today + timedelta(days=days)).isoformat()
        resp = client.post(
            "/api/commitments",
            json={
                "label": label,
                "amount_paise": paise,
                "kind": "expense",
                "category": cat,
                "start_date": d,
                "frequency": "once",
            },
        )
        assert resp.status_code == 200, resp.text

    tl = client.get("/api/timeline").json()
    # deterministic: 18000 - (10000+2100+598+900) = 4402
    assert tl["safe_to_spend_paise"] == 4_402_00
    assert tl["first_break_date"] is None

    # speak -> proposal with delta preview (nothing committed yet)
    speaker = client.post(
        "/api/speak", json={"text": "i might need 2000 rupees for practical files next friday"}
    )
    assert speaker.status_code == 200, speaker.text
    sp = speaker.json()
    assert sp["proposal"]["amount_paise"] == 2_000_00
    assert sp["recalc_delta"]["safe_to_spend_after_paise"] < tl["safe_to_spend_paise"]

    state_before = client.get("/api/state").json()
    assert all(c["label"] != "practical files" for c in state_before["commitments"])

    # confirm proposal -> becomes commitment
    conf = client.post(f"/api/proposals/{sp['proposal_id']}/confirm")
    assert conf.status_code == 200
    state_after = client.get("/api/state").json()
    assert any(c["label"] == sp["proposal"]["label"] for c in state_after["commitments"])

    # safe-to-spend now matches the previewed delta
    tl2 = client.get("/api/timeline").json()
    assert tl2["safe_to_spend_paise"] == sp["recalc_delta"]["safe_to_spend_after_paise"]

    # ignore path for a second proposal
    sp2 = client.post("/api/speak", json={"text": "pay 500 for movie tickets in 12 days"}).json()
    ign = client.post(f"/api/proposals/{sp2['proposal_id']}/ignore")
    assert ign.status_code == 200

    # autopay mandate
    m = client.post(
        "/api/autopay/mandates",
        json={
            "label": "gym autopay",
            "amount_paise": 999_00,
            "frequency_days": 30,
            "start_date": today.isoformat(),
        },
    )
    assert m.status_code == 200, m.text

    # goal + trade-offs
    g = client.post(
        "/api/goals",
        json={
            "label": "laptop",
            "target_amount_paise": 60_000_00,
            "due_date": (today + timedelta(days=120)).isoformat(),
        },
    )
    assert g.status_code == 200, g.text
    gid = g.json()["id"]
    plan = client.post(f"/api/goals/{gid}/plan").json()
    assert plan["path"]["required_per_day_paise"] >= 0
    assert len(plan["trade_offs"]["options"]) == 3

    # shock scenario
    shock = client.get("/api/scenarios/shock?delay_days=45")
    assert shock.status_code == 200
    assert "verdict" in shock.json()

    # statement preview (no confirm) -> nothing added
    csv_text = "date,description,amount,type\n"
    csv_text += f"{(today + timedelta(days=3)).strftime('%d/%m/%Y')},netflix,199,dr\n"
    prev = client.post("/api/statements/import", json={"csv_text": csv_text, "mode": "preview"})
    assert prev.status_code == 200
    assert len(prev.json()["rows"]) == 1
    n_before = len(client.get("/api/state").json()["commitments"])

    # confirm import -> future-dated row becomes a commitment
    imp = client.post("/api/statements/import", json={"csv_text": csv_text, "mode": "confirm"})
    assert imp.status_code == 200
    assert imp.json()["added"] == 1
    n_after = len(client.get("/api/state").json()["commitments"])
    assert n_after == n_before + 1

    # delete a commitment works
    cid = client.get("/api/state").json()["commitments"][-1]["id"]
    d = client.delete(f"/api/commitments/{cid}")
    assert d.status_code == 200

    # settings update reflected in STS
    s = client.put("/api/settings", json={"daily_buffer_paise": 500_00, "horizon_days": 60})
    assert s.status_code == 200
    tl3 = client.get("/api/timeline").json()
    assert tl3["floor_paise"] == 500_00