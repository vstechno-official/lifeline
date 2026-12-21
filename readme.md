# Lifeline

> **Your balance is not your future.**
> We believe, just like the Japanese, in finding balance like that of yin and yang.

<p align="center">
  <video src="docs/preview.mp4" width="880" controls muted loop playsinline>
    <img src="docs/preview.gif" alt="Lifeline walkthrough â€” create vault, commitments, voice capture, statement import, goal planner, shock test" width="880">
  </video>
</p>
<p align="center"><sub><b>this is just a demo!</b> Â· <a href="docs/preview.mp4">video (mp4)</a> Â· <a href="docs/preview-raw.webm">raw (webm)</a> Â· <a href="docs/preview.gif">gif</a></sub></p>

Lifeline answers one question bank-applications can't: *after everything you've already promised, what's actually yours to spend today?*

Your bank balance lies by omission â€” it doesn't subtract what you've committed to. Lifeline is a private, local-first financial reality engine that folds every commitment into a day-by-day cashflow model and gives you a single honest number: **Safe-to-Spend** â€” without the fre*king gp_t/ge_ini/claudi calls.

## Why this exists

I noticed my pocket money was never fully mine (bruh why the heck is it called pocket money even though it's on the bank app and no physical trace exists?). Every month felt like a reset button â€” until I realised a chunk of each month's money was already owed to overspending from previous months. The balance said one thing; reality said another.

## The model

```
Safe-to-Spend = (min projected balance over your horizon) âˆ’ (floor)
Committedâ‚‡d   = every expense due in the next 7 days âˆ’ income arriving
```

The engine is a **pure deterministic fold** over one sorted event list (balances + commitments + autopay mandates) â€” a design descended from Actual Budget's `forecast-projection.ts`. No randomness, no ML, no LLM APIs, no caching: given the same vault, the answer is always identical, and every event is an auditable state transition.

**Floor rule:** Safe-to-Spend can go negative. That negative number is the point â€” it's your real position, not a comfort.

## What's inside

| Page | What it does |
| --- | --- |
| **Reality** (`#/home`) | Safe-to-Spend, lowest-point date, cashflow timeline, voice-to-plan, shock test (income late by 7/15/30 days) |
| **Commitments** (`#/commitments`) | Add/edit/delete future expenses & income â€” once, daily, weekly, fortnightly, monthly, quarterly, or exact-interval autopay mandates |
| **Goals** (`#/goals`) | Set a target + deadline, get a goal-first trajectory that shows the balance on the day you need the money |
| **Import** (`#/import`) | Paste any bank CSV â†’ preview parsed rows â†’ confirm. Rows become *proposals* first; nothing enters the model silently |
| **Settings** (`#/settings`) | Daily buffer (floor) and projection horizon (7â€“365 days) |

**Voice-to-Plan** is a deterministic rule parser, not an LLM. It reads English + Hinglish money phrases â€” `"i might need 2000 rupees for practical files next friday"`, `"salary 25000 credited on 1st of every month"`, `"netflix 199 every month"` â€” and produces a *candidate* proposal with a confidence score. It never confirms anything by itself (zero silent memory). Speech capture uses the browser's built-in `webkitSpeechRecognition`; typed input produces identical results.

## Architecture

```
Lifeline/
â”œâ”€â”€ server/            Python Â· FastAPI Â· zero external services
â”‚   â””â”€â”€ lifeline/
â”‚       â”œâ”€â”€ core/engine.py         pure cashflow fold â†’ SimResult
â”‚       â”œâ”€â”€ services/vault.py      encrypted vault (AES-256-GCM), all state
â”‚       â”œâ”€â”€ services/voice.py      NL â†’ proposal parser (rupee-aware, confirm-first)
â”‚       â”œâ”€â”€ services/statements.py CSV/statement ingest
â”‚       â”œâ”€â”€ services/scenarios.py  shock tests & goal planner
â”‚       â””â”€â”€ main.py                REST API (stateless, vault-unaware)
â”œâ”€â”€ web/               React + TypeScript + Tailwind (Vite)
â”‚   â””â”€â”€ src/
â”‚       â”œâ”€â”€ lib/api.ts             typed API client, 423-aware
â”‚       â”œâ”€â”€ state/VaultContext.tsx vault lifecycle state machine
â”‚       â””â”€â”€ components/            reality, commitments, goals, import, settings
â”œâ”€â”€ scripts/record_preview.py      scripted Playwright walkthrough â†’ docs/preview
â””â”€â”€ research.md                    the full Stage-1 research dossier
```

**Security model** (full dossier in [research.md](research.md)):
- AES-256-GCM encryption (96-bit random IV, 128-bit auth tag, AAD-bound).
- scrypt N=2Â¹â· key derivation; passphrase policy: 10 chars server-side, 12 UI-recommended, with an entropy meter (no composition rules â€” ASVS 4.0.3 V2 style).
- 5-fail / 300 s lockout; in-memory session key; the server never persists keys.
- One file on disk (`~/.lifeline/vault.enc`, override with `LIFELINE_DATA_DIR`).
- Zero telemetry: the app cannot phone home.

## Run it

**Backend**
```powershell
cd server
pip install fastapi uvicorn cryptography pydantic
uvicorn lifeline.main:app --reload
```

**Frontend**
```powershell
cd web
npm install        # first run only, like there is only 1 first time (why the hell is your mind so dirty bruh!)
npm run dev
```

Open `http://localhost:5173`. Create a vault with a passphrase (12+ chars) and your current balance â€” that's the anchor. Everything else is commitments in, honest numbers out.

**Tests**
```powershell
cd server
pip install pytest httpx
python -m pytest tests/test_api.py -v
```

## Why not a bank feed? â€” some cutie pie might ask

Account Aggregator access requires a licensed NBFC-AA entity. Until Lifeline (or its embedding bank) holds that licence, Stage 1 ingests reality the safe way: manual anchor + CSV statement paste + voice/typed capture with explicit confirmation. This is a deliberate compliance decision, not a missing feature â€” see [research.md](research.md) for the regulatory path (UPI AutoPay, e-mandate Framework 2026, DEPA).

## If u star the above repo, and along with you 1000 others do. then i pinky-promise that i will add â†’

Licensed-AA bank feeds via DEPA Â· notification-led autopay confirmation Â· multi-profile & shared households Â· freelancer tax pockets Â· Android/iOS vault apps (the vault file format is platform-neutral and the engine is a library â€” no SaaS dependency).

---

*Built as an open framework that bank applications can embed: the engine is deliberately dependency-light and vault-format-stable so it can run inside bank-grade infrastructure â€” highly secure, without data ever leaving the customer's device.*

-----
PS- I built it for origins hackathon 2026, but they ghosted me as they felt it would be onesided so opensourcing it to benefit you, my love.

##
### Signing off,
#### Vedant
