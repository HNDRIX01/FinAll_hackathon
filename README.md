# Inclusion

**Financial inclusion built on the economic activity people already have.**

Inclusion is a FinALL hackathon prototype for Tunisia. It recovers a person's existing financial history, rewards healthy digital habits, and removes language and literacy barriers.

> **Prototype.** Everything runs on synthetic data. The wallet, payments, partners, sponsors and rewards are simulated: no real money moves, Inclusion is not a bank, wallet provider or lender, and no partnership is signed. The score and confidence levels have not been validated against real repayment outcomes. Tunisian speech recognition has not yet been evaluated with native speakers. [PROGRESS.md](PROGRESS.md) records what was actually verified.

## Why

In Tunisia, 37.8% of adults have an account at a financial institution or with a mobile-money provider (World Bank, Global Findex 2025, 2024 survey). More than 80% of online transactions are paid cash on delivery (U.S. International Trade Administration, citing Tunisia's Ministry of Communication Technologies). Many merchants, artisans and farmers are economically active but financially invisible.

Their activity still leaves evidence: supplier invoices, courier settlement statements, cash notebooks. That evidence is scattered, unstructured and outside conventional assessment. Inclusion starts from it, instead of asking people to build a financial history from zero.

## What it does

### Recover: rebuild a financial history
- Upload a photo or PDF of an invoice, a receipt or a handwritten cash notebook, or a courier or supplier export (CSV/XLSX). Partner connectors also exist, simulated, and need the user's scoped, time-limited consent.
- Gemini reads each document into a strict schema. The backend then re-checks every amount (in integer millimes), total, date and duplicate. The merchant reviews the result before anything is saved.
- Every record keeps its source and an evidence-confidence level, from 100 (a settled in-app payment) down to 30 (self-reported). Copies never add records, and conflicting amounts are quarantined for review.
- Authorized analysts see a complementary score built on financial capacity, payment reliability, income sustainability and business continuity. A partner institution sees the detailed report only after the user grants consent.

### Grow: everyday finance with incentives (simulated)
- A deliberately simple wallet: pay, receive and save, with a plain-language history.
- Missions reward healthy habits, such as paying for groceries digitally on 5 different days or receiving a first digital sale.
- Savings journeys add milestone bonuses at 1, 3, 6 and 12 months (2 + 5 + 8 + 15 DT). Saving 100 DT a month for a year gives 1,200 DT saved plus 30 DT in bonuses, paid from sponsor campaigns with capped budgets.
- Rewards are paid once, through an idempotent ledger, and never change the financial score.

### Empower: tools that adapt to the user
- **Voice accounting in Tunisian Arabic or French.** Saying «اليوم بعت بثلاثمية دينار وشريت سلعة بمية وعشرين» ("today I sold for 300 dinars and bought stock for 120") becomes two records to confirm: a 300 DT sale and a 120 DT purchase. Unclear amounts, dates or payment status must be answered before saving. Voice entries count as self-reported (30%) and never move money.
- **A 30-day money challenge.** One short bilingual lesson and question a day, 10 points per day, badges at 7, 14 and 21 days, and a one-time 5 DT simulated reward after 30 distinct days. Learning never affects the score.

## How it is built

- **AI reads, deterministic code decides.** Gemini extracts structured data from documents and voice notes. Tested backend code computes money, classifies and reconciles records, calculates the score and decides reward eligibility. No model approves financing or moves money.
- **Nothing is saved without the user's confirmation.**
- **Four separate things.** The financial score, evidence confidence, points and cash rewards never feed each other.
- **Simple by default, detailed on purpose.** The everyday app has five destinations: Home, Pay, Save, Missions and History. The full analytical dashboard is reserved for authorized analysts, with purpose-bound, audited access. The backend checks role, ownership, purpose and consent on every endpoint.

| Layer | Technology |
|---|---|
| Frontend | Next.js 16, React, Tailwind CSS 4. The voice and learning pages are in French and Tunisian Arabic (right to left) |
| Backend | FastAPI, Pydantic, SQLAlchemy 2, Alembic |
| Data | SQLite for the demo (a PostgreSQL configuration is documented but untested) |
| AI | Gemini 3.5 Flash-Lite through `google-genai`, with JSON-schema structured output |
| Quality | 142 automated backend tests (pytest), ruff, TypeScript and ESLint checks |

## Try it

Follow [Run locally](#run-locally-phase-1--phase-2--phase-3-synthetic-demo) below. All demo accounts use the password `demo1234`. Sign in as `merchant.a@demo.inclusion.test` to see Boutique Yasmine, a synthetic online merchant. Without a Gemini API key the app still runs: an offline mock reader replays recorded answers for the bundled test documents.

## Learn more

- [Pitch deck (PDF)](docs/pitch/Inclusion_Pitch.pdf) and its [spoken script](docs/pitch/Inclusion_Pitch_Script.md)
- [How documents are read](docs/Inclusion_Document_Reading_Explained.pdf): the import pipeline, step by step
- [How the score and evidence confidence work](docs/Inclusion_Scoring_Explained.pdf), with a worked example
- [PROGRESS.md](PROGRESS.md): what was verified, known gaps and the decision log
- [DESIGN.md](DESIGN.md): the visual system

---

## Project details (for contributors)

**Recover the past. Recognize the present. Build the future.** Inclusion is a working name; the product was first called BASMA (بصمة), and internal identifiers keep the old names.

Inclusion is an independent, institution-agnostic, general financial inclusion app for Tunisia, built on three pillars:
- **Recover** (Phase 1): rebuild a person's economic history from documents, partners and their own records.
- **Grow** (Phase 2): a simple simulated wallet, savings and healthy-habit missions.
- **Empower** (Phase 3): remove language and financial-literacy barriers with voice accounting in Tunisian Arabic and French, and a 30-day learning challenge.

The financial passport (assessment, evidence confidence, consent-based sharing) is supporting infrastructure, not the everyday experience.

> FinALL hackathon — finance for all. "Inclusion" is a working name (the product was first called BASMA). Everything runs as a **synthetic demo**: partners, wallet accounts, payments, sponsors, rewards, merchants and institutions are simulated. Inclusion is **not** a bank, wallet provider or lender, no real money moves, and no partnership is confirmed. No score or confidence value has been validated against real outcomes. See [PROGRESS.md](PROGRESS.md) for what was actually verified and the known gaps.
>
> **Phase 1 (Recover & Recognize) and Phase 2 (Grow) are implemented and preserved. Phase 3 (Empower) is active and built:** [PHASE_3.md](PHASE_3.md) is the specification, [PHASE_3_PROMPT.md](PHASE_3_PROMPT.md) the directive, [PHASE_3_DOC_UPDATE.md](PHASE_3_DOC_UPDATE.md) the documentation rules and [LEARNING_SEED.json](LEARNING_SEED.json) the lesson content. [PHASE_2.md](PHASE_2.md) remains the reference for the wallet, missions and access separation. Phase 1 financial formulas, evidence policy and APIs below remain binding. Tunisian speech accuracy is **not yet validated**: see PROGRESS.md "Phase 3 voice evaluation".

### Module map

| Module | What it does | Status |
|---|---|---|
| **Pay** | Deliberately simple *simulated* wallet: registered recipients with server-managed categories, send, receive, balance, receipts and history | Phase 2: built (simulated) |
| **Save** | Savings goals and journeys (monthly target, milestones, optional sponsor match), always-allowed withdrawals | Phase 2: built (simulated) |
| **Rewards** | Missions, points/levels/badges, sponsor campaigns with capped budgets and an idempotent reward ledger | Phase 2: built (simulated) |
| **Learn** | 30-day challenge: one bilingual micro-lesson and question a day, 10 points per day, badges at 7/14/21 days, a one-time 5 DT simulated sponsor reward after 30 distinct days; practice mode; the 3 earlier lessons | Phase 3: built (simulated reward) |
| **Voice** | "احكي على نهارك / Enregistrer mon activité": record a short clip in Tunisian Arabic or French, review the extracted activities, confirm them into History as self-reported records (30%, never moves money) | Phase 3: built; dialect accuracy not yet validated |
| **Financial Passport** | Existing history recovery, evidence confidence, complementary score, immutable snapshots and consent-based sharing | Phase 1 (preserved) |

**Documents:** [docs/Inclusion_Scoring_Explained.pdf](docs/Inclusion_Scoring_Explained.pdf) explains how the score, evidence confidence and verified coverage work, with a worked example (current; rebuild with `python docs/build_scoring_explained_pdf.py`). [docs/Inclusion_Document_Reading_Explained.pdf](docs/Inclusion_Document_Reading_Explained.pdf) walks through how uploaded documents are checked, read by Gemini, validated, reviewed, posted and given a confidence level (rebuild with `python docs/build_document_pipeline_pdf.py`). The FinALL pitch deck, its PDF and the spoken script are in [docs/pitch/](docs/pitch/). [docs/Inclusion_Platform_Guide.pdf](docs/Inclusion_Platform_Guide.pdf) is the earlier Phase 1 platform guide (outdated figures, no Phase 2). New sessions start with [AGENTS.md](AGENTS.md) and the "Start here" section of [PROGRESS.md](PROGRESS.md). The visual system (colour tokens, type, components, rules) is in [DESIGN.md](DESIGN.md), and the product context for design work is in [PRODUCT.md](PRODUCT.md).

### Mandatory UX and access principle (Phase 2)

Inclusion targets financially underserved people, including people with limited financial literacy. **Simplicity for individuals; analytical depth for authorized professionals.**

- **Everyday user:** Home shows the simulated wallet, Send/Receive, savings, missions and rewards, plus a compact **Financial Progress** card with at most three plain-language indicators (for example months of documented history, accepted records, and a status such as "Building your financial history") and one actionable next step. No confidence percentages, score-factor weights, fraud flags, ratios or dense charts by default. Missing data is never presented as poor performance, and mission points are visibly separate from any financial assessment.
- **Self-access is preserved:** through a deliberate secondary flow (History, Financial progress, My account) the user can open all their own records, add and correct evidence, see the original documents, ask for a correction, answer review notices, and open or download their own detailed report.
- **Financial analyst/admin:** the complete Phase 1 analytical dashboard (score, dimensions, evidence confidence, verified coverage, cash-flow history, obligations, provenance, flags, audit) lives in a separate role-gated area, available only through a purpose-bound, time-limited, audited access case.
- **Partner institutions:** no browse-all directory. A verified partner requests a named applicant's assessment for a stated purpose, scope and duration, or the user shares on their own initiative. Only after the user's explicit approval is a dated, versioned, scope-filtered report available; pending, declined, expired and revoked requests expose nothing. Revocation stops future access but cannot recall copies already downloaded. Nothing is transmitted automatically after a payment, mission, import or score change.
- **Sponsors/campaign managers** see their campaigns and aggregate metrics only; a sponsor role never grants access to financial assessments.
- Every rule above is enforced in the backend (role, ownership, purpose, grant scope/expiry/revocation) for each endpoint, export and direct URL; hiding UI is not relied upon.

### Everyday information architecture (UX simplification, 2026-12-06)

One objective per page, one clear primary action, details on request. Decisions D35–D40 (and D42–D47 for Phase 3) in [PROGRESS.md](PROGRESS.md).

- **Five everyday destinations** (bottom tabs on phones, sidebar on desktop):
  - **Home** `/merchant`: balance, Send/Receive/Save, one next step, recent activity, at most two missions, a compact Financial progress card.
  - **Pay** `/merchant/pay`: Send, Receive, Recent.
  - **Save** `/merchant/save`.
  - **Missions** `/merchant/missions`: what to do, why it helps, progress, reward. Rewards and badges are on `/merchant/rewards`.
  - **History** `/merchant/records`: everything recorded, by month. Filters: All, Money in, Money out, Bills and documents, Savings. Search and dates on request.
- **Add activity** (`/merchant/records/new`, History's primary action and a Home link) offers two choices: **speak about your activity** (`/merchant/voice`, then review `/merchant/voice/review#<draft>`) or **scan or upload a document**. Typing it and partner connections are secondary links.
- **Learn** (`/merchant/learn`, the Home learning tile) is the daily lesson. Practice is at `/merchant/learn/practice`. Voice and Learn have a Français / تونسي switch (RTL for Arabic); the rest of the app is English.
- **Adding a document** is a guided flow:
  1. `/merchant/records/add` is the whole upload: choose a file or take a photo. The type is detected automatically.
  2. Staged reading messages follow, with cancel and retry.
  3. `/merchant/records/review#<id>` asks plain questions for the detected type, such as "Has it been paid?" with paid, partly paid or not paid.
  4. **Confirm and save** opens History with the new records marked "New".
- **Record detail** `/merchant/records/item#<id>` shows:
  - what the record was, its payment state or payout breakdown, and where it comes from
  - a verification status in words, never a percentage
  - the original document, and "Something wrong?" to ask for a correction
- **Secondary pages**, reached from Home, History and **My account** (`/merchant/profile`):
  - Financial progress `/merchant/progress`
  - Records to check
  - Partner connections and missing months `/merchant/sources`
  - Detailed records `/merchant/transactions`, the technical view
  - My detailed report
  - Snapshots and sharing

## Run locally (Phase 1 + Phase 2 + Phase 3 synthetic demo)

Tested on Windows with Python 3.12.10, Node.js 24.21 and npm 11.19, using SQLite. PostgreSQL is optional and untested (see below).

**Backend** (from `backend/`):

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -r requirements.lock.txt        # exact tested versions, incl. pytest/ruff/httpx
# create backend/.env from ../.env.example if you do not have one; set JWT_SECRET so logins survive --reload
alembic upgrade head                        # creates/upgrades backend/inclusion_demo.db (head = 0003: Phase 3 voice + learning tables)
python scripts/seed_demo.py                 # Phase 1 accounts + Phase 2 wallets, sponsor, campaigns + Phase 3 learning campaign and 30 lessons
#   python scripts/seed_demo.py --golden    # alternative: also runs the whole Phase 1 golden path for Merchant A
uvicorn app.main:app --reload --port 8000   # API http://localhost:8000/api/v1 · OpenAPI docs http://localhost:8000/docs
```

Seeding is idempotent and non-destructive: running it again on an existing database only adds what is missing (prints `already_seeded` for Phase 2). To reset, stop the server, delete `backend/inclusion_demo.db` and `backend/storage/`, then run `alembic upgrade head` and the seed again. The synthetic fixtures are committed; `python scripts/generate_fixtures.py` regenerates them deterministically.

**Upgrading an existing Phase 2 database to Phase 3** (keeps all data):
1. Stop the backend and back up the file: `copy inclusion_demo.db inclusion_demo.pre_phase3.db` on Windows, `cp` elsewhere.
2. Run `alembic upgrade head` (additive migration `0003`).
3. Run `python scripts/seed_demo.py`, which adds campaign `DEMO-LEARN30`, template `LEARN_30_DAY` and the 30 lessons.
4. Restart the backend.

**Phase 3 settings (`backend/.env`):**
- Voice reading needs `EXTRACTION_PROVIDER=gemini` with `GEMINI_API_KEY` and `GEMINI_MODEL`. `VOICE_MODEL` can override the model for audio only. With `mock`, the voice page reports that voice reading is unavailable; nothing is faked.
- `VOICE_SOURCE_CONFIDENCE` defaults to 30 and can only be lowered. `VOICE_MAX_SECONDS` defaults to 60 and `VOICE_MAX_BYTES` to 10 MB. `VOICE_RATE_LIMIT_PER_HOUR` defaults to 20.
- Recording needs a secure context: `http://localhost` or HTTPS. Supported recording formats are WebM/Opus, Ogg/Opus, M4A/AAC, MP3 and WAV.
- Use synthetic or consenting, non-sensitive recordings only. Audio is sent inline to the configured AI provider and never stored. The transcript stays in the draft until the user deletes it.
- Locale: the Français / تونسي switch on the Voice and Learn pages is stored in the browser (`localStorage`).

**Upgrading an existing Phase 1 database** (keeps all Phase 1 data): stop the backend, back up the file (`copy inclusion_demo.db inclusion_demo.phase1.bak.db` on Windows, `cp` elsewhere), then `alembic upgrade head` and `python scripts/seed_demo.py`. The migration adds the Phase 2 tables, `institutions.verified` (existing institutions become verified) and `users.sponsor_id`; the new roles are plain `users.role` values and the existing `share_grants.scope` column now stores the approved scope items; Phase 1 scores are unchanged (verified on the local demo DB, see PROGRESS.md).

**Resetting to a clean Phase 2 demo** (keeps Merchant A's Phase 1 history, discards wallet/mission/savings activity; needs the pre-migration backup): stop the backend, keep a copy of the current file if wanted, copy `inclusion_demo.pre_phase2.db` over `inclusion_demo.db`, then `alembic upgrade head` and `python scripts/seed_demo.py`. Merchant A then starts at 300 DT with no payments, as the demo below expects.

**Frontend** (from `frontend/`): `npm install`, then `npm run dev` and open http://localhost:3000. Set `NEXT_PUBLIC_API_URL` if the API is not at `http://localhost:8000/api/v1`.

**Demo accounts** (password `demo1234` for all, synthetic, all `@demo.inclusion.test`; each role lands on its own home page):

| Account | Role (internal) | Home | Use it to show |
|---|---|---|---|
| `merchant.a@` | ordinary user (`merchant`) | `/merchant` | Boutique Yasmine: 300 DT demo wallet, Phase 1 golden path (starts empty on a fresh DB) |
| `merchant.b@` | ordinary user | `/merchant` | Atelier Nour: 150 DT wallet; second user for isolation checks |
| `merchant.c@` | ordinary user | `/merchant` | Epicerie Salem: self-reported records only |
| `farmer.d@` | ordinary user | `/merchant` | Ferme Zitouna: seasonal olive farmer |
| `analyst@` | financial analyst (`analyst`) | `/analyst` | Full Phase 1 dashboard, only through a purpose-bound, ≤ 8 h, audited access case |
| `institution.a@` | partner (`institution`, verified bank) | `/institution` | Request an applicant's report; read it only after the user approves |
| `institution.b@` | partner (verified microfinance) | `/institution` | Cross-partner isolation |
| `institution.c@` | partner (unverified fintech) | `/institution` | Requests and shares are refused (`partner_not_verified`) |
| `sponsor@` | campaign manager (`sponsor`) | `/sponsor` | Own campaigns, budget and aggregate metrics only; no assessments |
| `demo.admin@` | demo operator (`demo_admin`) | `/demo` | Monotonic demo clock, incoming customer payment, refund, top-up |
| `reviewer@` | operator reviewer (`reviewer`) | `/reviewer` | Phase 1 evidence review queue |

**Phase 2 demo (jury sequence, PHASE_2.md section 11)**. Use a database where Merchant A already has the golden-path history (`seed_demo.py --golden`, or the UI golden path below), so the analyst and partner views have content.
1. Sign in as **Merchant A**. Home shows the wallet (300 DT), Send / Receive / Save, missions, rewards and a compact *Financial progress* card (three plain indicators, one next step; no score or percentages).
2. Sign in as **analyst@**: open a case for applicant `MRC-A-1001` (Boutique Yasmine) with a purpose, justification and duration, then open the detailed dashboard: the unchanged Phase 1 score, evidence confidence, coverage, monthly chart, flags, snapshots and audit trail. Close the case; access then stops.
3. Back as Merchant A: in **Missions**, join *Grocery habit* (First Payment is already active). Then **Pay**: send 25 DT to *Épicerie El Amal* (grocery), confirm, and see the receipt, the new balance (276 DT after the 1 DT First Payment reward), 50 points and Grocery habit 1/5. Pressing confirm again after a network error reuses the idempotency key and never pays twice. Send 20 DT to *Leila M.* (friend): no reward.
4. As **demo.admin@**: *Incoming payment* of 40 DT from the registered customer (Sami B.) with reference `ORDER-1001` to Boutique Yasmine. Merchant A's history shows it as a customer sale (First digital sale: 50 points); it is posted to the Phase 1 history as a simulated app payment (evidence, not a guaranteed score change).
5. As Merchant A, **Save**: create a 100 DT/month goal (tick the affordability confirmation; optionally enable the 5% sponsor match), deposit 100 DT. As demo.admin@, *+1 month*. Merchant A's goal shows month 1 qualified, the 2 DT milestone and, if the match was enabled, a 5 DT match (5% of savings kept through the last 7 days). Advancing again without new savings earns nothing extra.
6. **Missions**: the personalised suggestions are deterministic by default (AI suggestions are validated server-side). **Learn**: pass a lesson quiz once for points; the lesson says it never changes the assessment.
7. As **sponsor@**: campaigns with budget, reserved/issued amounts and aggregate adoption metrics; no user-level data.
8. As **institution.a@**: request Merchant A's report (applicant reference `MRC-A-1001`, shown on the user's *My account* page; purpose, scope, duration). Nothing is visible while pending. As Merchant A, *Financial progress* → approve (optionally narrowing the scope). Institution A now opens only the permitted sections; Institution B sees nothing. Merchant A revokes: further reads and exports fail.

Everything above is labelled simulated: accounts, money, time, partners, sponsors and the prototype score.

**Phase 3 demo (PHASE_3.md section 4).**
- *Voice* (requires `EXTRACTION_PROVIDER=gemini`): sign in as **Merchant A** (Boutique Yasmine).
  1. Open History → **Add activity** → **Speak about your activity**. Press the microphone and say, for example, "اليوم بعت بثلاثمية دينار، شريت سلعة بمية وعشرين وخلصت عشرين دينار ترانسبور". Stop, listen again if you like, then send.
  2. On the review page, check the three cards (300 / 120 / 20 DT), answer any question (unclear "alf/million" wording, date), then **Confirmer et enregistrer**.
  3. History shows the new records marked "New". Their detail says "Your voice recording, confirmed by you".
  4. As **analyst@**, open a case for `MRC-A-1001`: the same entries appear in the case's transactions with confidence 30, source `voice_entry`, not verified.
  5. The wallet balance does not change.
- *Learn*: as Merchant A, use the Home **Daily lesson** tile → **Commencer le défi**.
  1. Choose a wrong answer to see the hint, retry correctly, and see "+10 points" and "Jour 1".
  2. As **demo.admin@** (demo mode only), on Demo controls use **Learning challenge → Set to 29 of 30 days** for `merchant.a@…`.
  3. If day 1 was answered today, also press **+1 day**: one credited lesson per day.
  4. Back as Merchant A, answer day 30. The one-time **5 DT simulated sponsor reward** is paid to the wallet, and the badges for 7/14/21/30 days appear on Rewards.
  5. Answering again or refreshing pays nothing more. If the campaign budget is exhausted, the reward shows as earned and waiting for funding, and is paid once when funding returns.
- **Simulated reward disclosure:** the 5 DT, the sponsor and its budget are synthetic demo values. There is no real sponsor funding, banking service or partner. Learning points never change any financial assessment.

**Phase 3 limitations:**
- No validated Tunisian speech-recognition accuracy: tests so far used synthetic French audio and Tunisian text fixtures.
- The Arabic strings need a native-speaker review.
- Credit sales and deposits are not linked to later collections.
- No reminders.
- Details are in PROGRESS.md "Phase 3 gaps".

**Phase 2 API (all under `/api/v1`, OpenAPI at `/docs`).** Ordinary user: `GET /wallet/me`, `GET /wallet/recipients`, `POST /wallet/transfers` (header `Idempotency-Key` required), `GET /wallet/transfers[/{id}]`, `GET /wallet/receive-info`, `POST /wallet/transfers/{id}/refund`; `GET|POST /savings/goals`, `POST /savings/goals/{id}/deposit|withdraw` (Idempotency-Key), `/pause`, `/resume`, `/match`; `GET /missions`, `POST /missions/{code}/enroll`, `GET /missions/recommendations`, `GET /rewards/summary|history`, `GET /learn/lessons`, `POST /learn/lessons/{code}/complete`; `GET /progress/summary`; `GET /consent/requests`, `POST /consent/requests/{id}/approve|decline|revoke`. Partner: `POST|GET /institution/access-requests`, `GET /institution/access-requests/{id}/report[.html]`. Analyst: `GET /analyst/purposes`, `POST|GET /analyst/cases`, `POST /analyst/cases/{id}/close`, `GET /analyst/cases/{id}/dashboard|transactions`. Sponsor: `GET|POST /admin/campaigns`, `PATCH /admin/campaigns/{id}`, `GET /admin/campaigns/{id}/metrics`. Demo operator: `GET /admin/demo/state`, `POST /admin/demo/advance-clock`, `POST /admin/demo/scenario/customer-payment|refund|top-up`. Phase 1 endpoints are unchanged; the owner-only `/analytics`, `/assessments` and records endpoints now back the user's secondary "My detailed report" flow.

**Everyday records API (merchant only, owner-checked; D37–D40):**
- `GET /history`: plain, chronological items. Parameters: `view=all|in|out|documents|savings`, `q`, `from`, `to`, `batch`, `offset`, `limit`.
- `GET /history/{event_id}`: payment state, payout breakdown, sources and documents, and the verification status in words.
- `POST /history/{event_id}/correction`: opens a low-severity review item and changes no amount.
- `GET /documents/{id}/file`: the original upload.
- `PUT /imports/{id}/payment`: paid, partial or unpaid, for an uploaded invoice before confirmation.
- `POST /imports/files` also accepts `source_kind=auto`.

**Phase 3 API (merchant only unless stated, owner-checked):**
- `POST /voice/extract`: multipart `audio`; returns a validated draft.
- `GET /voice/drafts`, `GET /voice/drafts/{id}`.
- `POST /voice/drafts/{id}/confirm`: `idempotency_key`, `selected`, `removed`, `edits`; refuses entries that still have blocking questions.
- `DELETE /voice/drafts/{id}`.
- `GET /learn/today`: question without answer key, progress, terms. `POST /learn/enroll`.
- `POST /learn/answer`: `lesson_code`, `option_id`, optional `idempotency_key`; the server grades.
- `GET /learn/progress`, `GET /learn/practice`, `GET /learn/practice/{code}`, `POST /learn/practice/{code}/answer`.
- Demo operator only: `POST /admin/demo/learning-progress` (`email`, `days` ≤ 29).

**Phase 1 golden path in the UI** (Merchant A's records live under *History* and *My account*; demo files are in `backend/fixtures/uploads/`):
1. Sign in as Merchant A. Home's *Financial progress* card says the history is just getting started; *My account → My detailed report* shows the score as *unavailable*, not zero.
2. *History → Partner connections and missing months*: *Give permission*, then *Get records and check them* for the simulated courier and the FST supplier. Each retrieval opens the review page; press *Confirm and save*.
3. *History → Add a document*: choose `supplier_export_ges_….csv`, `stamped_invoice_….png`, `handwritten_ledger_2026-10.png` and `delivery_export_sdx_overlap_….csv` one at a time. The type is detected automatically. Check what was read and press *Confirm and save* each time.
   - The courier export is corroborated, so nothing is created twice.
   - Then add `invoice_copy_mismatch_….pdf`, which creates a conflict.
   - Add it again: "You already added this document".
   - Save the missing-months form on the partner connections page.
4. *My account → Detailed records → Demo tools*: simulate a settled app payment (100% source confidence) and a pending one (excluded until its callback).
5. *Reviews*: the conflict is shown side by side. A merchant cannot accept its own higher figure. Sign in as the reviewer and resolve it with *Keep existing* and a reason.
6. *My detailed report*: the score becomes complete. Evidence reliability and verified coverage are shown in a separate panel. (The analyst sees the same values; Home only shows the plain status.)
7. *Financial progress → Snapshots and sharing* (the passport page): generate a snapshot and share it with Institution A, choosing which sections to include. Sign in as Institution A to view the scope-filtered report (same snapshot SHA-256). Revoke it as the user: the institution's access is now denied. Institution B never sees it; unverified Institution C cannot be chosen.

The synthetic history covers **2024-12-01 → 2026-11-30**. The default assessment window is the last 12 complete calendar months before today. If you run the demo after November 2027, set the period to 2025-12-01 → 2026-11-30 on the detailed report and passport pages. Phase 2 wallet activity uses the demo clock; Phase 1 assessments keep the real date, so wallet events dated in the demo future fall outside the default assessment window until real time catches up.

**Voice evaluation.** `python scripts/voice_eval.py --text` runs the 12 Tunisian transcript fixtures. `python scripts/voice_eval.py --audio clip1.webm clip2.wav` runs real clips. Both call the live model and print a JSON report; record the results in PROGRESS.md.

**Document extraction.** The default `EXTRACTION_PROVIDER=mock` is offline and deterministic, works only for the bundled synthetic fixtures, and is labelled "Demo reading of a sample document" on the review page. For live Gemini, set `EXTRACTION_PROVIDER=gemini`, `GEMINI_API_KEY` and `GEMINI_MODEL` in `backend/.env` (never commit it), then restart. Upload synthetic documents only. Live check: `RUN_GEMINI_LIVE=1 python -m pytest -m live_gemini -q` (validated with `gemini-3.5-flash-lite`; re-validate any other model).

**Tests and checks:** in `backend/`, run `python -m pytest -q` and `python -m ruff check .`. In `frontend/`, run `npm run build` and `npm run lint`.

**PostgreSQL (untested):** run `docker compose up -d db` at the repo root and `pip install "psycopg[binary]>=3.2"`, set `DATABASE_URL=postgresql+psycopg://inclusion:inclusion@localhost:5432/inclusion`, then run `alembic upgrade head` and the seed. Record the outcome in PROGRESS.md.

## 1. Why Inclusion exists

Many economically active Tunisians lack a conventional financial history. Cash payments, informal economic activity, weak financial literacy, limited digital adoption and fragmented records make it difficult for financing providers to understand their activity. A lack of documentation is not the same as a lack of repayment capacity. A merchant with years of cash-on-delivery sales, a farmer with seasonal harvest sales, or an artisan with paper records may have substantial evidence outside the banking system.

Inclusion converts authorized existing evidence into a portable financial passport and helps users build their future financial history. It serves online merchants, small shops, artisans, farmers and eventually other underserved individuals. The initial vertical is a small online merchant with cash-on-delivery and supplier activity; architecture is extensible to other sectors.

Inclusion is not a lender, bank, wallet provider or replacement for a lender's underwriting. It provides supplementary financial indicators, a transparent support score, evidence quality measures and source-backed reports. Institutions make their own decisions using their existing processes. No approval or repayment guarantee. BIAT, Kashy, Finlogik and other institutions are potential partners, not exclusive dependencies or confirmed integrations. No sponsor-specific architecture. The user controls authorized sharing with a chosen institution.

## 2. Product roadmap and scope

| Pillar | Development priority | Scope |
|---|---:|---|
| Recover & Recognize | 60% | Historical data ingestion, in-app financial activity, normalization, evidence verification, anomaly detection, financial analytics, complementary score, portable passport and institution interface — **implemented (Phase 1)** |
| Grow | 25% | Simulated wallet, savings journeys, digital-payment and merchant missions, sponsor campaigns, basic literacy — **built (Phase 2, see [PHASE_2.md](PHASE_2.md); automated acceptance passing, manual browser walkthrough pending, see PROGRESS.md)** |
| Empower | 15% | Richer financial literacy, Tunisian-language/voice assistance, accessible accounting, relevant financial opportunities — future (Phase 3) |

The percentages are product effort priorities, not score weights, and may evolve. Phase 2 adds only simulated money (integer millimes, synthetic accounts, visibly labelled); lending, real payment rails, cards, KYC, external transfers and real commercial integrations remain out of scope. Mission completions, points, streaks, badges, lessons and sponsor rewards never change the financial score or evidence confidence; genuine settled activity they encourage is evaluated independently by the unchanged Phase 1 engine.

Grow (original design notes, now specified in PHASE_2.md): personalized goals adapted to income and seasonality, e.g. save 20 TND if affordable, pay an existing utility bill digitally, maintain records, complete a savings plan, accept genuine merchant payments. Rewards could include capped sponsor-funded cashback, fee reductions, vouchers or education. Never reward spending for its own sake, artificial transfers, debt acquisition or repeated split transactions. Prevent collusion, duplicates and abuse; use budgets, eligibility and settled event ids. Mission participation or literacy quizzes are not creditworthiness features. Genuine resulting financial activity can be evaluated independently.

Future Empower (Phase 3): Arabic/Tunisian dialect and French financial education at the point of need; explain cash flow, saving, fees, borrowing and repayment; voice-to-ledger entry (self-reported until verified); merchant budgeting; financial-health improvement suggestions. Inclusive onboarding and low-complexity UX. Avoid shaming users or equating literacy with creditworthiness.

## 3. Stakeholders and business model

- Individuals/merchants: import and correct evidence, see history and gaps, request an assessment, authorize sharing, revoke future access.
- Commercial partners: delivery firms, suppliers, cooperatives and mills. Provide exports, attestations or authenticated records where available and authorized. Participation is voluntary and creates potential value through merchant growth, more sales and better recordkeeping.
- Financing institutions: banks, microfinance institutions, fintechs, leasing firms. Receive an authorized snapshot, inspect sources and limitations, request clarification, decide independently.
- Inclusion operator: maintains adapters, evidence policies, score versions, security and review workflow. Possible B2B2C revenue: institutional subscriptions, assessment/API fees and integration services; basic individual features intended to be free. Never imply committed partnerships.

## 4. End-to-end workflow

```mermaid
flowchart TD
    U[Merchant onboarding and consent] --> A[Select data sources]
    A --> P[Partner data via Python adapter]
    A --> D[Upload PDF / images / CSV / XLSX]
    A --> T[Native app transaction events]
    A --> M[Manual ledger entries]
    P --> N[Normalize and validate]
    D --> X[Deterministic parser or Gemini structured extraction]
    X --> R[User review and correction]
    R --> N
    T --> N
    M --> N
    N --> V[Evidence and reconciliation engine]
    V --> F{Duplicate, conflict or suspicious evidence?}
    F -->|Yes| Q[Quarantine or request review]
    Q --> V
    F -->|No unresolved blocking issue| C[Canonical financial history]
    C --> E[Evidence confidence and verified coverage]
    C --> S[Deterministic financial indicators and support score]
    E --> B[Versioned financial passport]
    S --> B
    B --> G[Merchant authorizes specific institution]
    G --> I[Institution dashboard and report]
    C -. future eligible settled events .-> W[Rewards and education modules]
```

Key principle: AI extraction does not establish authenticity. The score engine does not call an LLM. No direct provider or document input bypasses validation and reconciliation.

Phase 2 workflow (wallet events feed canonical history and mission eligibility in parallel; every screen and report carries a "simulated" label):

```mermaid
flowchart TD
  U[Inclusion home: wallet, savings, missions, Financial Progress card] --> P[Send or receive simulated payment]
  U --> S[Save or withdraw own funds]
  U --> I[Import existing evidence - Phase 1]
  U --> L[Learn and join missions]
  P --> V[Server settles atomically and classifies by server-managed category]
  V --> H[Canonical history and reconciliation - Phase 1 Poster]
  I --> H
  V --> E[Mission eligibility and anti-abuse - settled events only]
  S --> E
  L --> E
  H --> A[Phase 1 indicators, evidence confidence, complementary score]
  A --> Q[Simple user progress summary]
  A --> F[Detailed dashboard - authorized analyst with access case]
  A --> C[Explicit scoped user consent]
  C --> T[Partner report on demand - scope filtered]
  E --> B[Campaign budget and idempotent reward ledger]
  B --> W[Points or simulated cash reward - not operating revenue, never eligible for further rewards]
  W --> U
  H --> R[Recommendations - Gemini suggests, deterministic rules validate]
  R --> L
```

## 5. Source strategy and ingestion modes

| Source | What is useful | What it does NOT prove |
|---|---|---|
| Native app settled transaction | Server-recorded amount, date, status, merchant, trusted event/reference, refunds | Whether the transfer was genuine business revenue, actual financial health, ability to repay |
| Delivery/COD company | Parcel ids, delivered/paid/returned status, COD collected, fees, settlement/payout reference, dates | Complete sales or profit; a pending shipment is not income |
| Supplier/distributor | Invoice id, invoice date, amount, payment due date, payment status/date, outstanding balance, credits | Retail sales; an unpaid invoice is not cash expense |
| Stamped invoice/attestation | Issuer, customer business id, documented activity, amounts/dates, payment status if explicitly recorded | A stamp alone is not authentication; invoice alone is not proof of payment |
| Agricultural cooperative/mill | Harvest dates, sale quantity/value, documented payouts, advances, input costs | All annual income, yield forecasts or monthly wage equivalent |
| Bank/wallet/postal statement (future adapter or upload) | Posted transactions, amounts, balances, counterparty category if authorized | Complete economic life or unrestricted right to third-party data |
| Handwritten ledger | User-reported sales, costs and dates | Independent proof of authenticity |
| Manual entry/voice entry | User-confirmed reported activity | Independent proof; voice is future scope |

Three integration levels:
1. **Import now:** merchant exports existing PDF/CSV/XLSX or photographs paper evidence; no formal partner API required for a demo. Preserve originals, parse and review.
2. **Attestations:** issuer supplies a signed/verified summary or statement. Request merchant activity only, not customer names, phone numbers, addresses or conversations. Verify signature/issuer via trusted channel if available. A summary is not a set of individual transactions; store separately and use for reconciliation or summary-level reporting only.
3. **Connected partners:** permissioned Python adapters, with ordinary REST integrations when available, with consent and defined date range. Implement local synthetic mock delivery and supplier partners first. Do not claim access to real INTIGO/Navex/supplier APIs. No scraping or collection of credentials. Use merchant-owned commercial records and approved sources; Facebook/Messenger credit scoring is explicitly out of scope.

Delivery import columns (example): provider_id, merchant_ref, parcel_id, order_date, delivered_date, status, cod_millimes, fee_millimes, settlement_ref, settlement_date, settlement_millimes, refund_millimes. A settlement total may cover many parcels. Supplier columns: provider_id, merchant_ref, invoice_id, invoice_date, due_date, total_millimes, paid_millimes, paid_date, payment_ref, status. Model partial payments separately. All dates ISO 8601 where possible. Map provider columns into a stable canonical schema, preserve original references. Reject or review unknown currency/units, invalid dates, invalid money, missing mandatory fields. Preview and confirmation required before posting. Use dry-run, idempotent imports and per-row errors.

## 6. Native app financial activity

Phase 1 has a clearly marked **simulated in-app transaction service**, not a real wallet. It creates server-owned events and a mock balance ledger if needed for a demonstrable transfer. Real deployment would integrate an authorized payment provider with authenticated settlement events. For the hackathon allow only synthetic test accounts and funds; no real deposits, payouts or bank credentials.

Events: initiated -> pending -> settled or failed; refunds/reversals link to original settlement and adjust balances/history. An authorized backend event is the only route to `APP_SETTLED`; user-entered or user-uploaded records can never claim that classification. Verify ownership, unique provider event id, reference and idempotency key; in production authenticate provider callbacks. 100% source confidence means the system has a trusted record of a settled event, **not** that it is a legitimate sale or that the customer is financially trustworthy. Pending/failed events do not enter realized cash flow. Transfers between owned accounts, circular payments, cashback, financing proceeds and loan principal repayments are classified separately; transfers must not inflate sales. Refunds/fees are accounted for once. Demo UI labels simulated app transactions and simulated partners throughout.

## 7. Evidence model and confidence policy v1

Track a confidence percentage on **each piece of evidence and each canonical transaction**. These are transparent heuristic source-quality values, not empirically measured accuracy, probabilities of truth or fraud, or loan repayment probabilities. An extraction quality indicator is separate and never upgrades source trust.

| Evidence type | Base confidence / cap (MVP policy) |
|---|---:|
| Trusted native settled event | 100 |
| Authenticated partner transaction / verified digital statement | 95 |
| Stamped/signed commercial document, passed issuer/structure checks, reviewed, no unresolved issues | 90 |
| Uploaded digital partner CSV/PDF with plausible records, not independently authenticated | 75 |
| Ordinary invoice/receipt with identifiable issuer but limited verification | 70 |
| Handwritten ledger reviewed by user | 45 |
| Manual self-reported entry | 30 |
| Unknown, unreadable or unresolved material conflict | Exclude from scoring; pending review |

All values are proposed configurable demo policy. A visible stamp alone does not earn 90; require documented checks and review. If independent issuer verification is absent, use the appropriate lower tier and disclose the limitation. A verified transaction amount may still have an uncertain economic classification. Store provenance separately from category certainty. Confidence can be downgraded for missing relevant fields, inconsistencies or unresolved low-severity anomalies; severe anomalies quarantine evidence, not the person. No arbitrary LLM-generated confidence boosts. Reconciliation may strengthen a record if it establishes authenticity through genuinely independent sources. Do not average duplicates or inflate confidence by repeatedly uploading the same file.

Suggested deterministic rule: base by verified source classification, apply configured nonnegative penalties (e.g. 10 points for a noncritical missing field, 15 for unclear classification) with reasons and floor 0; do not penalize the same problem twice. Native settlement provenance stays 100 when valid, but classification uncertainty and abuse flags can exclude that transaction from eligible indicators. For non-native corrected amounts not verified against the original, downgrade to the supported evidence tier. If key amount/date missing, review instead of imputing. Quarantined, pending and rejected evidence is not treated as valid zero-value activity.

Portfolio metrics (use deduplicated, eligible, accepted canonical events; count income and expenses separately, show overall as optional):

```
weighted_evidence_confidence = sum(abs(amount_i) * confidence_i) / sum(abs(amount_i))
verified_coverage = sum(abs(amount_i) for independently_verified_i) / sum(abs(amount_i)) * 100
```

Return null if denominator is zero. Verified coverage measures recorded amounts independently confirmed or trusted app settled, not total lifetime activity; report relevant period, coverage gaps and number of verified records. Include simulated labels for fixture records. Report count-weighted confidence and source breakdown optionally to expose concentration. Example: 1,000 DT app (100), 2,000 partner (95), 1,500 stamped (90), 500 ledger (45) = 89.5% weighted confidence on recorded amounts. If only first two were independently verified, verified coverage = 60%. No claim that 89.5% of amounts are factually correct. Avoid double counting settlements plus original sales or summaries. Revenue/expense-specific quality is useful to the institution.

## 8. Canonical history and reconciliation

Use integer TND millimes (1 TND = 1,000 millimes) or a fixed decimal implementation throughout; API monetary amounts explicitly named `amount_millimes`; never binary float for money. Normalize dates and preserve original timezone/date precision. Store nonnegative amounts and explicit flow types; adjustments/reversals have references. A transaction is a normalized event, not necessarily cash revenue or cash expense. Maintain distinct economic events (sale, purchase invoice, payment, refund, fee, transfer, liability, financing, adjustment) and their settlement status. Maintain cash/accrual views separately; use settled cash events for cash-flow indicators. Invoice records can support obligations without falsely claiming payment.

Example: delivered COD sale of 100 DT, 8 DT fee, net payout 92 DT. Show gross sale 100, fee 8, net receipt 92; count only 92 net cash receipt (or 100 gross minus 8 fee once). Do not add 92 to the 100 revenue. If timing differs, show gross documented sales separately from cash received on payout date. Returns/failed deliveries excluded or reversed. Supplier invoice 300 DT due in 30 days is a documented payable; cash paid 200 DT = expense settlement of 200 and remaining payable 100. Do not count invoice and payment as two expenses.

Reconcile using provider + merchant + external reference, invoice/payment references, settlement batch membership, exact document hash, amount/date/counterparty hints (fuzzy match only as review suggestion). Preserve many-to-one evidence links and many-to-many settlement links if needed. A shared canonical event may link multiple evidence records. Independent sources must be truly independent. Store aggregates/attestations separately; don't invent transaction lines from totals. Conflicting evidence -> review; never silently choose larger amounts. Corrections are audit logged and passport snapshots versioned.

## 9. Anomaly detection and review

Implement deterministic flags with severity, evidence references, explanation, state (open, resolved, dismissed), resolution actor/time. Rules: duplicate document hash or external reference; invalid/future dates (where past event expected); line sum mismatch; suspicious reused invoice identifiers; inconsistent merchant identity; COD collected/fee/payout mismatch; impossible status transition; suspicious revenue spikes relative to available baseline; circular/split native transactions; conflicting independent amounts; repeated uploaded copies. Duplicate flags should not double-penalize a person; quarantine the duplicate/conflict as appropriate. Revenue spikes, uncommon transaction patterns and document appearance are review signals, not proof of fraud. Detecting manipulated stamps/images is not guaranteed. LLM may describe visible anomalies but cannot certify authenticity. Manual review may accept, correct, reject or request evidence with reason. All actions audit logged. Provide review queue with evidence, conflict details and side-by-side parsed values. Excluded records remain visible to their owner and summarized in report limitations.

## 10. Complementary financial scoring policy v1

Primary purpose: summarize economic capacity/activity as supplementary support for an institution; not a calibrated default score, automatic decision, formal eligibility model or lending offer. Separate evidence confidence from financial indicators: do not multiply final score by confidence or treat missing documentation as low financial capacity. Use accepted, relevant financial records and expose confidence and missingness next to each indicator. Score generation is deterministic, explainable, versioned and tested. No use of names, gender, ethnicity, religion, social popularity, location proxies or financial-literacy participation as risk inputs. Don't penalize sector-specific seasonality or low transaction count without context. No score based only on self-reported data without prominent limitation; if critical required evidence is missing or unresolved, withhold overall score.

| Dimension | Weight | Inputs |
|---|---:|---|
| Financial capacity | 35% | Documented available cash, operating expenses, known recurring obligations and completeness of costs |
| Commercial payment reliability | 25% | Verified/recorded due dates, actual payments, amounts past due, obligations met |
| Income sustainability | 20% | Continuity and variation of revenue relative to sector/season and time window |
| Business continuity | 20% | Documented duration and coverage of activity, including evidence of ongoing business |

Score = 0.35*C + 0.25*R + 0.20*S + 0.20*B, each 0..100. Example inputs 80, 92, 75, 80 -> 82/100. Show subscores, source references, policy version, period, missing inputs, material open flags and a plain-language rationale. Weights are provisional, not validated. Do not use a single threshold to approve/reject or automatically recommend a loan amount.

Initial deterministic **demo-only** definitions; put these in a config/pure functions, not the UI. Evaluate a complete 12-month merchant window for the golden fixture; if no adequate denominator or missing critical coverage, dimension = null. A month without data is unknown unless source coverage establishes no activity. All thresholds and caps are uncalibrated. The agent should implement these exactly or document approved changes.

- **Capacity C:** require documented revenue, operating cash outflows and declared/confirmed known obligations (incl. applicable household outflows for individual borrowers) with a completeness review. Calculate `free_cash = cash receipts - operating cash outflows - known recurring obligations` (avoid overlapping costs). `C = clamp(100 * free_cash / cash_receipts / 0.25, 0, 100)`, if positive receipts and complete inputs. 25% margin maps to 100 in this demonstration, not a universal affordability standard. Display margin, obligations and missing items; no affordability claim for requested financing without loan-specific terms and independent review. Negative available cash maps to zero only when genuinely documented; missing expenses/obligations -> null.
- **Reliability R:** for obligations due inside the selected window, `R = 100 * sum(amount paid on or before due date, capped per obligation) / sum(amount due)`. Exclude obligations not yet due; overdue unpaid portions contribute zero; late payments not counted as on-time. Partial payments use event dates. Require a complete relevant obligations set and at least 3 due obligations for demo; no supplier credit or due-date data -> null, not zero. Show amount and count.
- **Sustainability S:** nonseasonal merchant with adequate verified coverage across 12 months: mean monthly gross business revenue > 0; `cv = population_stddev(monthly revenue) / mean`; `S = clamp(100 * (1 - cv), 0, 100)`. Complete months with zero revenue are included; unknown months not imputed and insufficient coverage -> null. Seasonal profiles require appropriate harvest cycles and sector policy, initially report raw yearly patterns without applying the merchant formula.
- **Continuity B:** `B = min(100, 100 * documented_activity_span_months / 24)` using calendar months inclusive, with at least two distinct dated activity months and a demonstrated active/covered business period. Show covered months and gaps; don't infer continuous operation from two distant records alone. If documented continuity cannot be supported, null. Duration is a supporting indicator, not inherently a measure of repayment; validate for bias before deployment.

If any subscore null, overall score null ("insufficient information for full assessment"); still show all available subscores and indicators, and request missing information. Don't renormalize weights to hide gaps. If only low-quality evidence, material unresolved fraud/reconciliation flags or incomplete obligations, show partial report rather than a definitive score; implement explicit score status and reasons (demo minimum evidence: >=50% amount-weighted independently verified coverage of relevant assessed records, no blocking flags, reviewed completeness). This is a report sufficiency rule, not a borrower eligibility threshold. For seasonal businesses, show nonseasonal score unavailable until a sector policy exists; never force merchant formula. Long-term train/calibrate with lawful real repayment outcomes and evaluate fairness, stability and predictive validity. Do not claim a validated accuracy rate now.

## 11. Financial passport and institution experience

*Phase 2 change (see "Mandatory UX and access principle" above):* by default the user sees only the compact Financial Progress summary; source connections, upload preview/review, transactions, disputed records and their own detailed report stay available through the secondary flow, and the full dashboard is shown to authorized analysts. Institutions receive scope-filtered partner reports (no internal review-flag details or raw documents). Passport snapshot includes user/merchant identifier, sector, time period, generated timestamp, score version, score/status, subscores, confidence, verified coverage, revenue/expenses/cash flow, existing known obligations, period/source coverage, exclusions, review status and explainable recommendation limited to further assessment, missing data or potential concerns. Example: "Documented commercial activity is available for institutional review. Confirm outstanding obligations and affordability." Never generate approval/denial or false verification claims. Provide downloadable JSON/printable HTML report initially; PDF export optional. Keep access to originals controlled; don't embed private customer data.

Sharing: merchant creates a grant for a named institution, purpose and expiry; institution authenticates, sees only granted passport snapshots and permitted evidence; merchant can revoke future access, existing copies may persist; audit access. Never expose raw evidence publicly. Show UI states for no grant, expired, revoked, active. Demo use two institution identities and merchant A/B to test isolation. Reports immutable snapshots; new imports generate new snapshots, not modify old ones.

## 12. Technical architecture

- Frontend: Next.js / React / TypeScript / Tailwind, Recharts. Responsive, clear dashboards. Support French terminology and Arabic/Tunisian-ready labels; initial English/French acceptable. No unnecessary design-heavy dependencies.
- Backend: Python 3.11+, FastAPI, Pydantic v2, SQLAlchemy 2 + Alembic. PostgreSQL preferred (Docker Compose); SQLite local/demo fallback only if tested. pytest. *As built:* SQLite is the tested default and PostgreSQL is configured but untested. pandas was not needed and was dropped (see PROGRESS.md decisions).
- Extraction: official `google-genai` SDK, multimodal PDF/images, JSON-schema structured output validated with Pydantic. `GEMINI_MODEL` configurable (verify selected model supports structured document extraction), no hardcoded credentials. For CSV/XLSX use deterministic parsing (`csv`/`openpyxl`). Mock extraction provider for reproducible demo/test without key; clearly label results. *As built:* the model receives a constraint-free "wire" JSON schema (`response_json_schema`), and the full strict Pydantic model validates the response afterwards.
- Partner ingestion: ordinary Python service interfaces and read-only mock delivery/supplier adapters backed by synthetic JSON/CSV fixtures. FastAPI calls these adapters directly. Real provider REST clients can later implement the same interface after authorization and partnership; no external orchestration layer is needed. See SKILLS.md for contracts.
- Storage: private document directory/object-store interface, metadata + SHA-256 in DB. No public file directory, no secrets in git. `.env.example` and synthetic seed data. Docker Compose optional for full app and Postgres; simple local run path. Keep monetary units consistent.

```mermaid
flowchart LR
    UI[Next.js merchant and institution UI] --> API[FastAPI REST]
    API --> AUTH[Auth / consent / access]
    API --> ING[Ingestion service]
    ING --> PARSE[CSV / XLSX parser]
    ING --> LLM[Gemini extraction adapter]
    ING --> PARTNER[Python partner adapter]
    PARTNER --> MOCK[Synthetic delivery / supplier fixtures]
    ING --> DB[(PostgreSQL)]
    API --> PAY[Simulated app settlement service]
    PAY --> DB
    DB --> VER[Reconciliation / evidence / flags]
    VER --> SCORE[Deterministic analytics and score]
    SCORE --> PASS[Passport snapshot / sharing]
    PASS --> API
```

## 13. Implementation milestones and acceptance

**Phase 2 acceptance** (PHASE_2.md section 10, tests 1–7) is automated in `backend/tests/test_phase2_*.py`; status and the remaining manual browser walkthrough are tracked in PROGRESS.md. The Phase 1 acceptance below is unchanged.

See SKILLS.md for exact build order, schemas, APIs, tests and coding conventions. Begin with the backend golden path plus minimal UI; don't spend hours designing unrelated pages. Phase 1 demo:
1. Merchant with no conventional credit history opens an empty passport; score unavailable (not zero).
2. Connect simulated delivery partner via the Python adapter, import past 12 months of COD orders and payouts. Preview results; confirm import.
3. Import supplier CSV and a synthetic stamped invoice image/PDF; Gemini extracts structured fields, merchant reviews. Import ledger entry with lower confidence.
4. Simulate a settled native app payment; demonstrate 100% record-source confidence and no real payment. Repeat callback/import; no duplicate. Show pending transaction excluded.
5. Detect a duplicate or mismatched invoice; quarantine and explain. Resolve via authorized review or exclude explicitly; no double-counted amounts.
6. Show monthly revenue, expenses, cash-flow indicators, source breakdown, individual confidence, weighted confidence and verified coverage; compute full score only when required inputs supplied.
7. Generate passport, grant institution access, view the same snapshot from institution account, revoke and demonstrate access denial.
8. Explain how future rewards and financial education use genuine settled events but do not boost score simply for participation.

Definition of done: end-to-end run locally, seed reproducible fixtures, tests passing, no invented partner data presented as live, no fake score/accuracy guarantees, README actual run commands and PROGRESS updated. If no key/network, mock path must run and live extraction must be clearly marked untested. See AGENT_PROMPT.md.

## 14. Technical references

- Gemini document processing: https://ai.google.dev/gemini-api/docs/document-processing
- Gemini structured outputs: https://ai.google.dev/gemini-api/docs/structured-output
- FastAPI file uploads: https://fastapi.tiangolo.com/tutorial/request-files/

Use version-matched docs. Real deployment requirements, partner agreements and compliance review are deliberately out of Phase 1 implementation scope; handle only synthetic data for demo. User-provided real data, real financial transactions, and live lending decisions are not authorized by this spec.
