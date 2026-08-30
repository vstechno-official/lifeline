# Lifeline ? Research Dossier

*Consolidated findings from the UPI/AutoPay/regulatory research pass, the competitor-and-engine research pass, and the prompts.md product brief. This document is the design-of-record that `prompts.md` + this file build Stage 1 from.*

---

## 1. Vision: the paradigm shift

> "Your balance is not your future."

Banking apps show a balance. That number is a **lie by omission** ? unassigned money pretending to be free. A balance of ?18,000 with ?14,500 of obligations scheduled before the next income is not ?18,000 of freedom; it is ?3,500 plus risk.

Lifeline's answer: **money is not a scalar, it is a temporal vector.** Model every obligation as a dated event, simulate the account forward day by day, and collapse the uncertainty of future insolvency into a single deterministic number:

**Safe-to-Spend (STS)** = the minimum balance the account will ever touch inside the chosen horizon, minus a protective floor.

The engine must **simulate, never predict**:
- No ML forecasting of "typical spend".
- No probabilistic balances.
- Every rupee that appears in the future timeline is there because the user said so (typed, spoken, or confirmed from a statement import).

### Non-negotiables ? what they mean in implementation

| Non-negotiable | Implementation in the Stage-1 engine |
|---|---|
| Zero Silent Memory | Every foreign input (voice parse, statement row) lands as an unconfirmed **proposal**; nothing enters the timeline until the user confirms. Manual adds are explicit by definition. |
| No Probabilistic Hallucination | One pure function: `simulate(state) -> timeline`. Same inputs, same timeline, to the paisa. No randomness, no history guessing. |
| Local-first / Zero-trust | Vault file encrypted client-side of any cloud (AES-256-GCM envelope, scrypt KEK). No bank credentials, no OTPs, no aggregation logins. |
| Zero money movement | No payment APIs. The app only *models* impact ? pause, pay, delay are re-simulations, never actions. |
| Consent & control | Anchor balance, buffer, horizon, every commitment: user-visible, user-editable. |
| No fake data | The vault starts **empty**: one anchor balance and nothing else. Every number on screen traces to a user-entered fact. |

---

## 2. The deterministic engine

### 2.1 The canonical fold (validated against open source)

The strongest open reference is **Actual Budget's Balance Forecast** (`actualbudget/actual`, `forecast-projection.ts`): resolve a starting balance from posted history ? expand schedules into dated occurrences ? **pure daily fold** `runningBalance += dayDelta` ? post-process a `lowestBalance`. Actual ships this alongside deterministic reports and keeps Monte Carlo as a separate experimental tool ? the deterministic spine stays pure.

Lifeline implements the same architecture, deliberately minimal:

```
anchor  = (as_of_date, balance_paise)            # the one number the user vouches for
buffer  = daily_buffer_paise                      # the floor STS protects
horizon = simulation window in days

for each commitment: expand to dated signed occurrences through horizon
balance = anchor.balance
for day in [anchor_date, anchor_date + horizon]:
    balance += sum(occurrences[day])
    record (day, delta, balance, breakpoint?)
min_balance_date = argmin(balance)
safe_to_spend    = max(0, min_balance - floor)  # floor = buffer
first_break_date = first day balance < floor     # the break-point
runway           = days until floor is exhausted
```

Design decisions sourced from the field:
- **Do not clamp negative balances to zero** (Actual does not clamp). Hiding insolvency hides the truth; the product's whole job is showing it. The timeline carries negatives; the break marker flags them.
- **Approximate obligations are flagged, not guessed** (Actual's `~` marker ? our `confidence` / confirmed-flag pattern).
- **One wallet in Stage 1**: no account graph, no transfer legs. Transfers are the second account's problem (Stage 2+).
- **Shocks are parametric re-runs**, not a second engine: mutate the event list (e.g. delay all income N days) ? call the same `simulate()`.

### 2.2 The paise discipline

All money is **integer paise everywhere** ? in the vault, in the engine, on the wire, in the UI state. Rupees exist only at the presentation edge (`fmtINR`). This kills float drift: a deterministic engine that accumulates 0.1+0.2 style errors is not deterministic. Golden test: STS must reproduce exactly (`tests/test_api.py` asserts the paise-exact value).

### 2.3 Primitives the API returns

| Primitive | Meaning |
|---|---|
| `timeline[]` | `{date, delta_paise, balance_paise, breakpoint}` per day ? the reality line |
| `safe_to_spend_paise` | `max(0, min_balance ? floor)` ? the headline number |
| `min_balance_paise` / `min_balance_date` | the single worst day in horizon |
| `first_break_date` | first day the balance crosses the floor ? the action trigger |
| `committed_next_7d_paise` | obligations leaving the balance in the next 7 days (the "reality split") |
| `income_next_30d_paise` | forward income ? the counterweight |
| `runway_days` | days of survival if nothing changes |

---

## 3. Competitor landscape ? where the gap is

### India

| App | Model | Status 2025 | Why it is not Lifeline |
|---|---|---|---|
| Walnut ? **Axio** | Bank-SMS auto-ledger ? BNPL lender | SMS tracking dead (Play policy + distrust); lives as a lender | Privacy-dead automation; no forward sim |
| ET Money | MF-led advisory | Alive | Advice/sales-led, no obligations-first STS |
| INDmoney | Investments, net worth "OS" | Alive | Wealth-led, not cash-timeline-led |
| Fi Money | Salaried neobank | Alive | Account-first, no deterministic obligations model |
| Jupiter | PPI + savings (Federal/CSB) | Alive | Account-first; no per-day runway |
| Manual trackers (Money Manager et al.) | Monthly budgets | Alive, commoditised | Backward-looking categories only |

**Verdict:** nothing in India ships a deterministic per-day, obligation-anchored forward cashflow with safe-to-spend as the primary metric. The niche is open.

### Global "forward-looking" apps

| App | Forward model | Gap Lifeline exploits |
|---|---|---|
| **PocketSmith** | Calendar forecast, ~14k bank feeds | SaaS + aggregation; no "safe-to-spend given commitments" decision number |
| **Actual Budget** (OSS) | Daily fold over schedules; `lowestBalance` | The algorithmic blueprint (?2.1), but budget-file-centric, no buffer/STS/runway framing, no voice entry |
| **YNAB** | Zero-based envelopes; **backward** "Age of Money" metric | Monthly cadence; answers "what is each rupee for", never "when do I hit zero" |
| **Monarch** | Forecast + Flex budgeting; "directional accuracy, not false precision" | Monthly bucketing; annual-scale life planner, not a daily vector |
| **Copilot** | Daily spending line + upcoming bills | US-bank aggregation, Apple-first, no runway/break-point |

**Sources:** Actual `packages/loot-core/src/server/forecast/forecast-projection.ts` (pinned `881959f`); `actualbudget.org/docs/schedules/`; `help.monarch.com` Forecasting + Flex articles; `ynab.com/ynab-method`; `pocketsmith.com` plans page; `copilot.money` pricing.

**Differentiators that survive research scrutiny:** (1) per-day, obligation-anchored timeline with first-break date; (2) "3 transparent trade-offs" for goals ? no mainstream app presents defer/spread/cut as parallel deterministic simulations; (3) voice-to-plan as a first-class entry point, disclosed and typed-first; (4) zero-trust local vault ? PocketSmith says "encrypted", Lifeline is *client-side* encrypted with no server copy at all.

---

## 4. Voice-to-plan: NLP reality check

- **Meta Duckling** parses `AmountOfMoney` / `Time` / `Duration` but ships **no `EN_IN` locale** (verified by listing `Duckling/Dimensions` ? `BN` exists, Indian-English does not). Lakh/crore/`?` shorthand ("1.5k", "90k", "2.3L") need a custom pre/post-processor regardless. Running a Haskell microservice for what a ~200-line regex+calendar parser handles is not worth the ops cost at Stage 1 ? **in-repo rule-based parser** with confidence scores and mandatory human confirmation (which the Zero-Silent-Memory rule requires anyway).
- **Web Speech API** (`webkitSpeechRecognition`, `en-IN`): Chrome 33+ (un-prefixed from 139), Safari 14.1+, Firefox flag-only ? effectively Chrome/Edge/Safari. **Chrome sends audio to Google's servers** ? therefore: feature-detect, disclose on screen ("audio is processed by your browser's speech engine, not stored by Lifeline"), and keep typed input as an always-available equal path. Future option for true on-device ASR: `vosk-browser` / `whisper.cpp-wasm` (explicitly out of Stage-1 scope).

---

## 5. UPI AutoPay, e-mandates, and the road to real data

### 5.1 UPI AutoPay mechanics (for the mandate model)

- Regulatory anchor: RBI e-mandate circular **Jan 10, 2020**, now consolidated by the **Digital Payments E-mandate Framework, 2026** (Apr 21, 2026 ? repeals 8 circulars, effective immediately). Pre-2026 fintech docs are superseded.
- Lifecycle: create (UPI PIN = AFA) ? `ACTIVE` ? pause/resume/modify (AFA) ? terminal `COMPLETED | EXPIRED | REVOKED`. Model all five states + pending.
- Amount rules: fixed and variable mandates; **no-AFA caps ?15,000/txn (?1,00,000 for insurance, MF subscriptions, credit-card bills)**.
- PSP frequency enum: `DAILY / WEEKLY / FORTNIGHTLY / MONTHLY / QUARTERLY / SEMI-ANNUALLY / ANNUALLY / ONE_TIME / AS_PRESENTED` ? mirrored (subset) by Lifeline's `frequency` enum.
- Mandates carry: VPA, payee, amount rule (FIXED/MAXIMUM/VARIABLE + max), frequency, start + expiry dates (NPCI allows up to 10 years), **UMN**, pre-debit notification channel.
- **24-hour pre-debit notification** and per-transaction opt-out are customer rights (e-mandate framework 2026; FASTag/NCMC exempt).
- **Stage-1 stance:** mandates are *simulated* ? the user enters what AutoPay debits they know about; the engine treats them exactly like any recurring commitment (`frequency='autopay'`). No NPCI integration is implied or faked.

### 5.2 Account Aggregator ? the honest compliance picture

AA flow = **FIU ? AA ? FIP** under signed customer consent artefacts (RBI-licensed NBFC-AAs only; Sahamati spec: JWS on every body, mTLS, ECDH key material, `x-request-id`). **An unlicensed third-party app cannot be an FIU.** The paved path for a PWA like Lifeline is to either obtain an NBFC-AA licence or embed a **licensed AA's SDK** (Setu et al.) ? no evidenced third path as of the research date. ? Stage 1 does not fake AA connectivity: statements are user-pasted CSVs, full stop. The AA section of this document is the *integration map for a licensed future*, not a Stage-1 dependency.

### 5.3 Regulatory timeline that affects the roadmap

| Date | Instrument | Consequence for Lifeline |
|---|---|---|
| Sep 25, 2025 | RBI Authentication Directions (RBI/2025-26/79) | 2-factor minimum, dynamic factor for CNP; compliance Apr 1, 2026 ? relevant only when/if Lifeline ever touches rails |
| Apr 21, 2026 | Digital Payments E-mandate Framework 2026 | One framework supersedes 8 circulars; caps ?15k / ?1L; AFA on modify/revoke |
| Aug 30, 2026 | COF tokenisation deadline for recurring mandates *(secondary source ? re-verify on rbi.org.in)* | Card-mandate data model reference |
| Jun 2026 | Sahamati recognised as AA SRO *(reported; verify before citing)* | AA ecosystem consolidation |

---

## 6. Security architecture (why the vault is built the way it is)

### 6.1 Key derivation

- **scrypt N=2^17, r=8, p=1** (implemented in `config.py`) ? OWASP Password Storage Cheat Sheet current minimum for scrypt; salt 16 bytes. (Argon2id 19 MiB/t=2 is the sibling recommendation; scrypt chosen for stdlib availability in Python's `hashlib.scrypt`.)
- PBKDF2 would need 600k+ iterations (FIPS path) and was rejected; bcrypt truncated at 72 bytes and rejected for long passphrases.
- Practical target: < 1 s derivation per unlock on a laptop.

### 6.2 Envelope encryption

- **AES-256-GCM** per NIST SP 800-38D: **96-bit IV, fresh per encryption** (uniqueness requirement ?8: P(collision) ? 2^-32 ? catastrophic if violated), **128-bit tag**, metadata in **AAD** (authenticated, not encrypted), key material never persisted alongside ciphertext.
- Vault envelope on disk: `salt ? nonce ? ciphertext ? tag`, one file (`~/.lifeline/vault.enc`, overridable via `LIFELINE_DATA_DIR`). `data_key` rotation = re-encryption pass on passphrase change (roadmap).
- Web parity notes (for the eventual PWA): SubtleCrypto exposes only PBKDF2/ECDH/HKDF for derivation ? the Python engine keeps real scrypt; browser builds would need a WASM Argon2id/scrypt and `crypto.getRandomValues()` for all salt/IVs. Encrypted-before-storage discipline for IndexedDB; treat browser storage as evictable, not durable.

### 6.3 Passphrase policy (ASVS 4.0.3 L2-informed)

| ASVS requirement | Lifeline implementation |
|---|---|
| V2.1.1 min 12 chars | UI meter enforces **12+**; server floor is a defensive 10 (`schemas.py`) |
| V2.1.2 allow ?64 | maximum 128 enforced |
| V2.1.4 all printable characters allowed | no charset restrictions |
| V2.1.7 breached-word check | local common-word blocklist (`util-passphrase.ts`) ? no network call, stays local-first |
| V2.1.8 strength meter | entropy estimate + verdict shown at create |
| V2.1.9?.11 no composition rules, no rotation, paste allowed | enforced by policy |
| EFF dice guidance | 6-word passphrase ? **77 bits** recommended in the create hint |

### 6.4 Lockout & API hardening

- **5 failed unlocks ? 300 s lockout** (ASVS V2.2.1 cap: ?100 failed attempts/hour ? we are far stricter).
- Vault-locked = HTTP **423**; double-create = **409**; wrong state surfaced through typed `ApiError`.
- No cookies, no sessions beyond process memory: the unlocked key lives only in the server process, `POST /api/vault/lock` wipes it.
- OWASP API Top-10 posture (2023): single-tenant local API; CORS locked to the dev origin; no financial data leaves the machine ? the strongest control is that the backend is bound to localhost and holds ciphertext at rest.

### 6.5 What we deliberately do not do

- No OTP/PIN capture, no card-on-file, no banking credentials (Zero-Trust non-negotiable).
- No telemetry. Nothing to leak.
- Passphrase loss = permanent data loss. The UI states it at create and at unlock (`No recovery` note).

---

## 7. India reference data (context bands, not user data)

Typical commitment shapes the engine is designed around (crowd/sector norms for students & early-career India ? **explicitly not seeded anywhere**):

| Category | Cadence | Typical band |
|---|---|---|
| Hostel/mess | semester or monthly | ?35k?1.2L/sem ? ?3?6k/mo mess |
| Coaching (JEE/NEET/UPSC/CA) | monthly/instalments | ?8?35k/mo |
| PG rent / co-living | monthly (1st?5th) | ?6?18k/mo |
| Mobile recharge | 28?84 days | ?239?299 |
| Streaming | monthly | Netflix ?149/199/499/649 ? Spotify ?139/299/69 (verified) |
| Exam fees | per attempt | ?1,000?3,500 |
| UPI AutoPay subs | monthly | ?50?500 per mandate |
| Emergency buffer target | lump sum | 1?3 months of fixed obligations |

These bands inform defaults (e.g. example text in the voice placeholder) ? never prefilled rows.

---

## 8. Stage-1 scope: what exists right now

**Backend** (FastAPI, `server/lifeline/`):
- `crypto.py` ? scrypt KEK + AES-256-GCM envelope, 423/lockout-aware vault lifecycle.
- `services/vault.py` ? encrypted state, in-memory unlocked session, create/unlock/lock/mutate.
- `services/voice.py` ? rule-based en-IN parser (amounts incl. k/L shorthand, dates incl. "5th", "next friday", frequencies via keywords) ? proposals with confidence.
- `services/statements.py` ? CSV column auto-detection, paise-exact parsing, past/future classification, `suggest_as_commitment`.
- `services/scenarios.py` ? income-delay shock (1?120 days) re-running the same fold; verdicts `resilient | at_risk | already_broken`.
- `core/engine.py` ? the pure fold (?2.1); `main.py` ? the REST contract the frontend was aligned to route-by-route.

**Frontend** (React + Tailwind, `web/src/`):
- UnlockGate (create with anchor balance + strength meter, or unlock), Header, Dashboard composed of: RealitySplit (balance ? committed?d = STS hero), CashflowTimeline (inline SVG daily bars, break marker), VoiceToPlan (mic + typed, recalc delta on proposal), Commitments (add/pause/delete, income vs expense, source badges), Goals (goal-first path + trade-off options), ShockTest (delay selector + verdict), StatementImport (preview ? confirm), Settings (buffer + horizon).
- All money integer paise; all state fetched from `/api/state` + `/api/timeline`; single deterministic number drives every panel.

**Non-goals in Stage 1** (deliberate): AA/bank connectivity, multi-account, money movement of any kind, cloud sync, PWA/service worker.

## 9. Stage-2+ roadmap (evidence-backed)

1. **PWA shell** ? installable, service worker with immutable asset caching, `navigator.storage.persist()`, encrypted snapshot in IndexedDB.
2. **WebCrypto parity for browsers** ? PBKDF2-600k (or WASM Argon2id) with per-device tuning; keep the Python engine as the canonical simulator.
3. **Mandate registry import** ? user pastes UPI AutoPay mandate details (frequency enum + UMN) ? obligations; align with the 24h pre-debit notification duty in UX (show "debiting tomorrow").
4. **Duckling (optional) behind the existing parser interface** ? swap-in improvement, not a rewrite; keep the EN_IN pre-processor.
5. **AA path** ? only via an RBI-licensed AA SDK partnership; consent artefacts signed; FIP data encrypted end-to-end (Sahamati spec).
6. **Trade-off simulator UX** ? reuse `scenarios.shock` shape for defer/spread/extend options per goal (the backend already returns three options; richer side-by-side timelines come next).
7. **vosk-browser / whisper.cpp-wasm** for on-device ASR if voice becomes primary.

## 10. Verbatim source index

**Regulatory / security**
- OWASP Password Storage Cheat Sheet (scrypt N=2^17, Argon2id 19 MiB/t=2/p=1) ? cheatsheets.owasp.org
- OWASP ASVS 4.0.3 V2 (V2.1.1?.12) & V3 Session Management; ?100 failed logins/hour (V2.2.1) ? github.com/OWASP/ASVS v4.0.3
- NIST SP 800-38D (AES-GCM: 96-bit IV, uniqueness ?8, AAD ?7.1, 128-bit tag) ? nvlpubs.nist.gov
- EFF Dice passphrase guidance (~77 bits @ 6 words) ? eff.org/dice
- OWASP Cryptographic Storage & Secrets Management cheat sheets (salt?nonce?ct?tag layout)
- MDN SubtleCrypto.deriveBits; MDN IndexedDB storage limits/eviction; MDN SpeechRecognition + browser-compat-data (Chrome 33+/139, Safari 14.1+, Firefox flag-only)
- OWASP API Security Top 10 2023 (BOLA/Broken Auth/Resource consumption for any future public API)

**E-mandates / UPI AutoPay / AA**
- indialaw.in ? *Digital Payments E-mandate Framework, 2026* (Apr 21, 2026; repeal list of 8 circulars; ?15k/?1L caps; 24h pre-debit notice; AFA for registration/modification/revocation)
- RBI/2025-26/79 Authentication Directions (Sep 25, 2025, full-text PDF via medianama.com) ? compliance Apr 1, 2026
- Sahamati/account-aggregator-standards `specs/aa.yaml` ? Consent API surface, ConsentDetail fields, JWS+mTLS
- MediaNama ? PA Master Direction (Sep 15, 2025); AA TSP explainer (2024); CAMSfinserv role
- Mint ? Sahamati SRO recognition (Jun 2026, reported); "AA 2.0" (Feb 2026)
- ABCD app help ? UPI AutoPay pause/resume/delete + ?15,000 per-instruction cap

**Engine blueprint / competitors**
- github.com/actualbudget/actual @ `881959f` ? `forecast-projection.ts` (pure daily fold, `lowestBalance`), `forecast.ts`, `balance-forecast-report.md`; actualbudget.org/docs/schedules/
- help.monarch.com ? Forecasting ("directional accuracy, not false precision"), Flex Budgeting (Fixed/Non-Monthly/Flex)
- ynab.com/ynab-method ? zero-based method; Age-of-Money mechanics via community sources
- copilot.money ? spending line + upcoming bills framing; $95/yr
- pocketsmith.com ? calendar forecast positioning; "makes money from your subscription, not your data"
- github.com/firefly-iii/docs + firefly-iii ? piggy banks, rules engine, NetWorth helpers
- github.com/facebook/duckling ? dimension list, no `EN_IN`; HTTP microservice pattern
- help.netflix.com/en/node/24926 (?149/199/499/649); spotify.com/in-en/premium (?139/299/69); Brave-cache Jio ?239 / Airtel archetypes (community-verified, re-confirm before publishing)

**Research verification status:** claims flagged in the source passes as secondary-only (NPCI circular wording, `AS_PRESENTED` enum member, COF Aug-2026 date, Monarch/Jio exact prices) carry that flag into ?5.3 and ?7 ? re-verify against rbi.org.in / jio.com first-party before external publication.
