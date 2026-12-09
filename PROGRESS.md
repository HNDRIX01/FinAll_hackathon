# Inclusion (working name, formerly BASMA) — Project state

Last updated: 2026-12-06 (Phase 3: voice accounting and the 30-day learning challenge built and verified; see "Phase 3").

## Start here (handoff snapshot for a new session)

- **Where we are:** Phase 1 is done. Phase 2 is built: backend, UI, and automated acceptance tests 1–7 all pass. On 2026-12-06 (after D41) the backend gave 120 passed and 2 skipped, ruff was clean, and the frontend type check, lint and build (26 static pages) were clean. The only open Phase 2 item is a **manual browser walkthrough** of the README "Phase 2 demo" (P2-5, Next actions 1). The UI redesign (D31–D34) is built and checked with Playwright, but nobody has looked at it yet. Do that during the same walkthrough.
- **Git state (checked 2026-12-06):** two commits, `ce0894c` (Phase 1) and `ff7d5b9` (Phase 2, committed by the user). The UI redesign (D31–D34), the UX simplification (D35–D40), the partly paid fix (D41) and Phase 3 (D42–D47) are uncommitted local changes, as are `DESIGN.md`, `PRODUCT.md`, `.impeccable/`, `.claude/` and `frontend/public/`; see `git status`. Never reset, checkout or clean the tree. Commit only when the user asks.
- **Read in this order:** AGENTS.md, then this file (decisions D16–D47, gaps, next actions), then SKILLS.md sections 11–12 (as built, conventions, gotchas), then README "Run locally" and "Phase 2 demo". PHASE_2.md holds the full contracts.
- **Demo database:** `backend/inclusion_demo.db` holds Merchant A's Phase 1 golden path plus ad-hoc Phase 2 clicks made in the UI. Its numbers no longer match the README demo, so reset it first for a clean demo (see "Current local environment state").
- **Phase 3 (2026-12-06): voice accounting and the 30-day learning challenge are built and verified** (decisions D42–D47; milestones P3-0–P3-5; real results under "Phase 3 voice evaluation").
  - **Not verified:** Tunisian speech accuracy (no real Tunisian clips), human visual review, native review of the Arabic strings.
  - Demo DB migrated to `0003` with backup `inclusion_demo.pre_phase3.db`.
  - **Restart the backend** so it loads the new routes. Voice needs `EXTRACTION_PROVIDER=gemini`.
- **UX simplification (2026-12-06):** decisions D35–D41 (D41: partly paid invoices now record the stated deposit and show the remaining balance; found by the user's live test), as built and verified with Playwright (see "Verified commands"). New everyday routes:
  - Navigation is Home, Pay, Save, Missions and **History**. Progress is now a secondary page.
  - Upload flow: `/merchant/records/add` → `/merchant/records/review#<id>` → `/merchant/records#added-<id>`.
  - Record detail: `/merchant/records/item#<id>`. Rewards moved to `/merchant/rewards`.
  - Backend: `/history`, `/history/{id}`, `/history/{id}/correction`, `/documents/{id}/file`, `PUT /imports/{id}/payment`, `source_kind=auto`, and a duplicate rule that counts only confirmed uploads. Tests: `backend/tests/test_ux_records.py`.
  - The architecture is summarised in README "Everyday information architecture" and in SKILLS 11.6 and 12.3.
  - Nobody has looked at it in a browser yet.
  - **Before trying it:** restart the backend if it was started without `--reload` (new routes). `backend/.env` sets `EXTRACTION_PROVIDER=gemini`, so the new upload page calls Gemini for real. Set it to `mock` for an offline demo with the bundled fixtures.
  - The Playwright scripts used for verification lived in the session scratchpad and are **not in the repo**. A new session must write its own (see the SKILLS 11.7 gotchas).
- **UI redesign (2026-12-05 night):** new visual identity and simpler everyday screens. See D31–D34, [DESIGN.md](DESIGN.md) (tokens, components, rules), [PRODUCT.md](PRODUCT.md) (users, principles) and `.impeccable/surfaces/` (direction contract). Routes, API calls and calculations are unchanged.
- **Scoring explained for humans:** `docs/Inclusion_Scoring_Explained.pdf`, which is current. **Document pipeline explained:** `docs/Inclusion_Document_Reading_Explained.pdf` (9 pages, 2026-12-06, generator `docs/build_document_pipeline_pdf.py`; hand-written from `routes_ingest.py`, `ingestion/*`, `extraction/*`, `evidence/{policy,posting}.py` and `core/money.py`, so update it if those change). **Pitch:** `docs/pitch/` holds the 8-slide FinALL deck (.pptx and .pdf, built from real app captures of the synthetic demo) and its 344-word script. `docs/Inclusion_Platform_Guide.pdf` is Phase 1 only and outdated.
- **Standing rules:** synthetic data only; never print `backend/.env`; the user-visible name is "Inclusion" (internal identifiers unchanged); record any design change with its reason in this file before proceeding; never claim a test passed unless it was run.

## Current state in one paragraph

Phase 1 (Recover & Recognize) is implemented end to end on synthetic data. The FastAPI backend, the deterministic evidence, reconciliation and score engines, the simulated partner adapters, the mock and Gemini extraction paths, the passport snapshots with sharing, and a Next.js UI for merchant, institution and reviewer all work locally on SQLite. The verifications are listed below with their actual results. PostgreSQL has not been run. Browser checks were run with Playwright from throwaway scripts that are not in the repo, and no human click-through has been done (see gaps). **Phase 2 (Grow) is active and its backend, UI and automated acceptance tests are built** (spec: [PHASE_2.md](PHASE_2.md), directive: [PHASE_2_PROMPT.md](PHASE_2_PROMPT.md)). The simulated wallet, missions and rewards with sponsor budgets, savings journeys with matching, recommendations with deterministic fallback, lessons, the sponsor and demo-operator consoles, and the three-tier access separation are in place: a simple user home, a purpose-bound analyst dashboard, and consent-gated partner reports. Phase 1 scores are unchanged. What remains is a manual browser walkthrough (see the "Phase 2" section and gaps). Phase 3 (Empower: richer literacy, voice, opportunities) remains future. The folder is a git repository (branch `master`; commits `ce0894c` Phase 1 and `ff7d5b9` Phase 2); the UI redesign and UX simplification are uncommitted until the user asks for a commit.

## Phase 3 — Empower (active, started 2026-12-06)

Spec: [PHASE_3.md](PHASE_3.md), directive: [PHASE_3_PROMPT.md](PHASE_3_PROMPT.md), docs: [PHASE_3_DOC_UPDATE.md](PHASE_3_DOC_UPDATE.md), content: [LEARNING_SEED.json](LEARNING_SEED.json) (30 bilingual lessons, server-only answer keys). Two features: Tunisian voice accounting and a 30-day learning challenge. Milestone status is kept below and only ticked when verified.

- [x] **P3-0 — Audit and baseline.** Repo, routes, schemas, the reward/campaign/ledger engine, the old lessons, the demo clock, the evidence policy and the Gemini adapter were inspected. Baseline: `pytest -q` **120 passed, 2 skipped**.
- [x] **P3-1 — Audio recording and direct Gemini/Pydantic extraction.** Built and verified with the configured model (`gemini-3.5-flash-lite`, google-genai 3.7.0); see "Phase 3 voice evaluation" below.
  - **Not verified: Tunisian dialect accuracy.** No real Tunisian clips from consenting speakers were available, and no Arabic TTS voice is installed. The ≥10 real clips required by PHASE_3.md are still open (Next actions 1).
- [x] **P3-2 — Voice draft review, reconciliation, confirmation, history.** Covered by `tests/test_phase3_voice.py` (13 tests) and a browser journey with a real MediaRecorder recording.
- [x] **P3-3 — Learning seed, daily quiz, grading, completion and XP.** Covered by `tests/test_phase3_learning.py` (9 tests) and a browser journey.
- [x] **P3-4 — Milestones, 30-day payout, budget/idempotency, demo clock.** Covered by the same tests: day 29 pays no cash; day 30 pays once; no budget means unfunded, then paid once; replay; the clock cannot be manipulated.
- [x] **P3-5 — Accessibility/RTL, errors, regression, demo, docs.** Automated checks are clean (see "Verified commands"). Docs updated per PHASE_3_DOC_UPDATE.md.
  - Still open: a human visual walkthrough, and a native-speaker review of the Tunisian Arabic strings and seed content.

### Phase 3 as built (2026-12-06)

- **Backend**
  - New models `app/models/empower.py` (`VoiceDraft`, `LearningLesson`, `LearningEnrollment`, `LearningAttempt`, `LearningCompletion`) and migration `0003_phase_3_voice_and_learning.py`, additive only.
  - Voice: `app/services/voice/` (`schema.py` contract and prompt, `audio.py` sniffing and duration, `extractor.py` Gemini adapter, `validate.py` deterministic checks, `service.py` drafts, confirmation and posting) and `app/api/routes_voice.py`.
  - Learning: `app/services/learn/challenge.py` with seed, grading, day rules, XP, payout and demo shortcut; `app/api/routes_learn.py`; `app/services/seed_phase3.py`.
  - The seed copy `app/data/learning_seed_v1.json` is guarded by a test against the root `LEARNING_SEED.json`.
  - Evidence policy: tier `VOICE_SELF_REPORTED`, at most 30. Catalog: campaign `DEMO-LEARN30` (500 DT cash budget, 300,000 points) and template `LEARN_30_DAY`.
  - History: titles for the voice categories, a "receivable" type for credit sales, and the voice source label. Rewards summary: badges at 7/14/21/30 days.
  - Evaluation script: `scripts/voice_eval.py` with `fixtures/voice/transcripts.json`.
- **Routes**
  - Voice: `POST /voice/extract`, `GET /voice/drafts`, `GET /voice/drafts/{id}`, `POST /voice/drafts/{id}/confirm`, `DELETE /voice/drafts/{id}`.
  - Learning: `GET /learn/today`, `POST /learn/enroll`, `POST /learn/answer`, `GET /learn/progress`, `GET /learn/practice`, `GET /learn/practice/{code}`, `POST /learn/practice/{code}/answer`.
  - Demo operator: `POST /admin/demo/learning-progress`.
  - The old `/learn/lessons` routes are unchanged.
- **Frontend**
  - New pages: `/merchant/records/new` (Add activity: speak or scan), `/merchant/voice` (record), `/merchant/voice/review#<draft>`, `/merchant/learn` (rewritten around the daily challenge; old lessons under "Other lessons") and `/merchant/learn/practice`.
  - Home gains a learning tile and an "Add activity" link. History's primary action is now "Add activity". The demo page gains the learning shortcut.
  - Locale switch: `lib/i18n.ts` and `components/Locale.tsx`.
  - Shared components: `components/LearnQuestion.tsx`, `components/VoiceReview.tsx`.
- **Migration and seed status:** `backend/inclusion_demo.db` was upgraded to `0003` and seeded on 2026-12-06: campaign, template and 30 lessons; existing data unchanged (2,092 events, Merchant A at 181 DT). It was backed up first as `backend/inclusion_demo.pre_phase3.db` (git-ignored); copy it back to undo.
- **Supported recording formats:** WebM/Opus (Chrome, Edge, Firefox MediaRecorder), Ogg/Opus, MP4/AAC (`.m4a`, Safari) and MP3/WAV uploads.
  - The server sniffs the bytes and ignores the browser's MIME claim.
  - Limits: 10 MB, 60 s (+5 s tolerance), 2 KB minimum.
  - When the container has no duration header, the bound is 2 MB. Chrome's MediaRecorder WebM has no Duration element.
- **Learning reward terms (demo values)**
  - 10 points (XP) per credited day, at most one per Africa/Tunis date. Retries are allowed, and missed days extend the cycle.
  - Badges at 7, 14 and 21 days.
  - One 5 DT simulated sponsor reward after 30 distinct days, from campaign `DEMO-LEARN30`, if its budget is funded; otherwise it is "unfunded" and paid once when funding returns.
  - No spending, deposit or loan is required, and there is no effect on any financial assessment.

### Phase 3 voice evaluation (actual results, 2026-12-06, `gemini-3.5-flash-lite`)

**Transcript fixtures:** the 12 spec utterances, as text through the same prompt and schema (`python scripts/voice_eval.py --text`). This tests extraction and money conventions, **not speech recognition**. Result: **12/12** matched the expected count, amounts, kinds and statuses, and every ambiguous case was blocked:
- "خمسين ألف" → 50 DT, unit confirmation required
- "بمليون" → 1,000 DT, unit confirmation required
- "ميتين ولا ثلاثمية" → no amount, blocked
- "خلصت الفاتورة" → no amount, blocked
- the planned purchase → no activity

Observation: for "بعت بمليون" the model assumed `paid` without it being said. The entry was still blocked on the unit.

**Audio clips:** synthetic French TTS (Windows fr-FR "Hortense"). These are **not Tunisian speakers and not Tunisian Arabic**. All went through `POST /voice/extract`'s checks and direct audio input. Latency was 1.2–4.2 s per clip.

| Clip | Format(s) | Expected | Extracted | Result |
|---|---|---|---|---|
| A01 sale 300, goods 120, transport 20 | WAV, WebM/Opus, Ogg/Opus, M4A, MP3 | 3 paid events | 300 / 120 / 20 DT, kinds sale / purchase / expense, paid | correct in all 5 formats |
| A02 bought 100, paid 40, rest later | WAV | partial 100 / 40 / 60 | partial 100 / 40 / 60 | correct |
| A03 "demain je vais acheter…" | WAV | no activity | none, plus a warning | correct |
| A04 customer advance 50 | WAV | deposit 50 | deposit 50 | correct |
| A05 "cinquante alf, payé cash" | WAV | 50 DT, confirm unit | 50 DT, blocked on `amount_unit` | correct |
| A06 "deux cents ou trois cents, pas sûr" | WAV | blocked | amount null, blocked | correct |
| Browser: Chrome MediaRecorder WebM/Opus (Chromium fake mic playing A01), full UI journey | WebM/Opus without a duration header | 3 events | 300 / 120 / 20, saved after review, wallet unchanged | correct, 3.8 s |

- Corrections needed on these synthetic clips: 0. That says nothing about real dialect accuracy.
- A burst of six calls hit Gemini HTTP 429 (quota). The user now sees "busy, try again in a minute" instead of a timeout message.
- No optional speech-to-text fallback was implemented: direct audio worked for every format, and there is no dialect evidence either way to justify one (per spec).



### Phase 3 design decisions (recorded before implementation, with reasons)

42. **Voice is a self-reported source kind on the existing posting path.**
    - Confirmed voice entries post through `Poster` with `source_kind="voice_entry"` and a new tier `VOICE_SELF_REPORTED`. Its base confidence is 30, set by the `VOICE_SOURCE_CONFIDENCE` setting and clamped to at most 30, so configuration can lower it but never raise it above manual entries.
    - Voice is never in `VERIFIED_SOURCE_KINDS`. User confirmation is recorded as review, not verification.
    - Each confirmation creates an `ImportBatch` (`source_kind="voice"`) with one `ImportRow` per entry. History highlighting (`#added-<batch>`), provenance and audit therefore work unchanged.
    - Voice never touches wallet or savings balances, mission events or rewards.

    *Reason:* the spec asks to reuse existing ingestion and reconciliation, and to treat voice as 30% self-reported evidence.
43. **Voice entries map to existing semantics so the analytics need no change.** The analytics category sets in `analytics/policy.py` are unchanged.
    - Sale paid: `cash_sale`. Sale unpaid: `credit_sale`, non-cash, not revenue until collected. Partial: both.
    - Customer payment (collection): `cash_sale`, so revenue is counted once, at collection.
    - Purchase or expense paid: `operating_expense`. Unpaid or partial: a supplier obligation through `post_supplier_invoice`, with its payment allocated.
    - Supplier payment: `supplier_payment`, allocated to an open obligation only when the user picks one.
    - Customer deposit: `customer_advance`, not revenue.
    - Money borrowed: `financing_proceeds`. Loan repayment: `loan_repayment`.
    - Self-reported savings: `external_savings`. Transfers: `p2p_transfer_in`/`p2p_transfer_out`. Other: `other_inflow`/`other_outflow`, not counted.

    *Reason:* no changes to scoring weights or classification. Invoices and receivables stay obligations, not cash.
44. **Voice extraction contract and validation.**
    - The audio goes inline to the existing Gemini SDK: no Files API, so no provider objects to delete, and no audio stored on disk.
    - `VoiceExtraction`/`VoiceActivityDraft` follow the spec contract. The Gemini wire schema strips value constraints, and Pydantic validates the response afterwards.
    - The Africa/Tunis capture date is passed explicitly.
    - A deterministic validator then sets a per-entry `blocking` list (amount, kind, direction, payment status, date to confirm, unclear money wording, future/planned date, paid + outstanding mismatch) and plain-language questions.
    - Confirm re-validates on the server and refuses entries with blocking issues. Duplicate candidates (same amount, ±2 days, same direction) and open obligations are proposed for the user to decide; nothing is merged automatically.
    - Accepted audio: WebM/Opus, Ogg/Opus, MP4/AAC (m4a), MP3 and WAV, at most 10 MB and 60 s. Duration is read from WAV, Ogg, MP4 and WebM headers when present. When the header lacks it (Chrome WebM often does), size is the bound.
    - Rate limit: 20 extractions per user per hour.
45. **Learning challenge on the Phase 2 reward engine.**
    - New tables: `learning_lessons` (seeded idempotently from `backend/app/data/learning_seed_v1.json`, an exact copy of the root `LEARNING_SEED.json` guarded by a test), `learning_enrollments`, `learning_attempts` and `learning_completions`. Completions are unique per (enrollment, local date) and per (enrollment, lesson).
    - New campaign `DEMO-LEARN30` and mission template `LEARN_30_DAY`. The enrollment creates a `UserMission`.
    - Daily XP uses the existing points ledger, so XP = points, shown as "pts": 10 per credited day, key `learn30:<enrollment>:day:<n>`.
    - Milestones at 7, 14 and 21 days are non-cash badges. At 30 distinct days, `missions.complete` grants 5 DT through `grant_cash`, using the existing budget reservation, pool payout and unique key.
    - The day comes from `wallet.clock` (Africa/Tunis; demo offset only in demo mode, only by the demo operator). The question is fixed by `completed_days + 1`, and the answer key never leaves the server.
    - Practice grades without crediting anything.
    - The three Phase 2 lessons stay available, unchanged, under "Other lessons".
46. **Demo shortcut for the 30-day payout.** `POST /admin/demo/learning-progress` (demo operator, demo mode only, audited) fills missing earlier days for a named user up to 29 completions, labelled demo-seeded. It never touches non-learning data and cannot exceed 29, so the 30th must be answered in the app.
47. **Locales for the new flows.**
    - Voice and Learn pages offer Français and Tunisian Arabic (`ar-TN`, `dir="rtl"`), remembered in `localStorage`. The rest of the app stays English.
    - Lesson content comes from the seed in both languages.
    - Arabic text falls back to the system Arabic fonts, because Atkinson Hyperlegible has no Arabic glyphs.

## Phase 2 — Grow (active)

Phase 1 reported complete by the user; verification on 2026-12-05 before any Phase 2 change: `python -m pytest -q` (backend) → **80 passed, 2 skipped** (the 2 skips are the opt-in live Gemini tests).

- [x] **P2-0 — Audit, positioning, access separation.** Docs updated for the architectural decision (D16–D21 below). Simple user summary (`/progress/summary`) vs. purpose-bound analyst dashboard vs. consent-gated, scope-filtered partner reports, with backend enforcement. Verified by `tests/test_phase2_access.py` (6 tests: summary minimisation and identical Phase 1 values for owner and analyst, self-access, analyst cases, partner consent/scope/revoke/expiry/decline/unverified/audit, scoped user-initiated share without raw payload, cross-role denial).
- [x] **P2-1 — Simulated wallet.** Recipient directory with server-managed categories, send/receive, balance and history, receipts, refunds, canonical-history bridge, demo seed (Boutique Yasmine, 300 DT). Verified by `tests/test_phase2_wallet_missions.py` (acceptance 1–3, concurrency, reversal) and the live HTTP smoke test below.
- [x] **P2-2 — Missions, points, campaigns.** FIRST_PAYMENT, GROCERY_HABIT, CASHLESS_START, FIRST_MERCHANT_RECEIPT; sponsor budget accounting; idempotent reward ledger; 24 h holds; reversals (`reversal_due` when cash cannot be recovered). Verified by `tests/test_phase2_wallet_missions.py` (budget exhaustion, concurrent issuance, paused campaign, roles).
- [x] **P2-3 — Savings.** Savings journeys (1/3/6/12 milestones, 30 DT total), matched savings with high-water mark and 7-day retention (60 DT cap), period evaluator with end-of-month clamping, pause, restricted demo clock. Verified by `tests/test_phase2_savings.py` (8 tests).
- [x] **P2-4 — Recommendations, learning, sponsor dashboard.** `MissionRecommendation` (Pydantic, `template_code`) with deterministic default and server-side validation/fallback; 3 local lessons with quiz (points once, no score effect); sponsor campaign dashboard with aggregate metrics. Verified by `tests/test_phase2_recommendations_learning.py` (3 tests) and the sponsor tests. The live Gemini recommendation path has **not** been exercised (only a stubbed LLM in tests).
- [ ] **P2-5 — End-to-end acceptance.** Done: PHASE_2.md section 10 acceptance tests 1–7 automated and passing, demo walkthrough written (README "Phase 2 demo"), docs and known gaps updated, demo DB migrated. **Not done:** a manual browser walkthrough of the README Phase 2 demo, which is the only remaining item before this can be ticked. (The demo DB shows the Phase 2 UI was used on 2026-12-05 between 19:39 and 19:47 UTC: 3 payments, a First Payment reward and a savings goal. No walkthrough outcome was reported, so this stays unticked.)

### Phase 2 design decisions (recorded before implementation, with reasons)

16. **Three presentation tiers over one unchanged Phase 1 engine.** (a) Ordinary user: `GET /progress/summary`, an allowlisted Pydantic response with a plain-language status, at most two further short indicators and exactly one next step; no score, confidence, ratios or flag codes. (b) User self-access: the existing owner-only `/analytics`, `/assessments` and transactions/reviews/imports endpoints stay available, reached only through a deliberate secondary flow (Profile / Financial Progress → "My detailed report"); they are no longer shown by default. (c) Financial analyst/admin: new `/analyst/*` endpoints that reuse the Phase 1 analytics. (d) Partner institution: scope-filtered partner reports built from immutable snapshots. *Reason:* PHASE_2.md mandates a simple individual UX without denying users their own data; reusing the engine keeps scores and confidence values identical.
17. **New roles** (internal `users.role` values): `analyst` (financial analyst/admin), `sponsor` (campaign manager bound to one sponsor), `demo_admin` (demo clock and scenario actions, demo mode only). Existing `merchant` (the ordinary user; internal name kept for compatibility), `institution` and `reviewer` are unchanged. *Reason:* sponsors must not inherit analyst access; scenario actions (incoming customer payment, refund, authorized top-up) must not be available to ordinary users.
18. **Analyst access is purpose-bound.** An analyst must open an access case (merchant, purpose code from an allowlist, justification, ≤ 8 h expiry). Every applicant-level analyst endpoint checks for an active case and is audited; analysts have no write access to scores or evidence. *Reason:* "no unrestricted access simply because a user has an admin UI".
19. **Partner reports on demand.** New `AccessRequest` (pending → approved / declined / revoked / expired): a verified institution requests a named applicant (by the pseudonymous reference the applicant gives it) for a stated purpose, scope and duration; only the applicant can approve. Approval generates a snapshot and a `ShareGrant` carrying the approved scope items (`score`, `evidence_confidence`, `history_summary`, `obligations`). All institution reads and exports (including Phase 1 user-initiated shares) now return a scope-filtered partner report without internal review-flag details, invoice references or raw documents; the snapshot SHA-256 is still returned for integrity. *Reason:* consent must be explicit, scoped, time-limited and audited; Phase 1 sent the full snapshot payload, which included internal flag details.
20. **Wallet simulation is a thin separate ledger** (`wallet_accounts`, `wallet_transfers`), not an extension of Phase 1 `app_payments`, because transfers need paired atomic debit/credit between accounts. Settled transfers involving a merchant-linked account are posted to the Phase 1 canonical history through the existing `Poster` as trusted simulated app events (source confidence 100 *within the simulation*). Demo funding (opening balance, authorized top-ups) and internal savings movements are wallet-ledger only and are **not** canonical economic events. *Reason:* posting synthetic funding would make an empty passport look non-empty and is not user economic activity.
21. **Phase 2 services use a restricted, monotonic demo clock** (`demo_clock` offset, `demo_admin` only, demo mode only) for wallet timestamps, mission windows, reward holds and savings periods (Africa/Tunis calendar dates). Phase 1 services keep the real clock. *Reason:* savings periods need month boundaries in a live demo; production dates are never user-set.

### Phase 2 decisions made during implementation (with reasons)

22. **SQLite migrations run with foreign keys off** (`alembic/env.py`: `PRAGMA foreign_keys=OFF`, then commit before Alembic opens its transaction). *Reason:* upgrading the real demo DB failed at `DROP TABLE institutions` during the batch rebuild that adds `institutions.verified`, because the app enforces FKs and the table is referenced. Without the commit the pragma was ignored inside SQLAlchemy's autobegun transaction. The app connection keeps FKs on. Covered by `test_alembic_phase2_upgrade_preserves_existing_phase1_data`, which checks data preserved, no FK violations and no leftover tmp tables.
23. **`MissionRecommendation.template_code`** instead of the spec's `template_id`. *Reason:* codes (`GROCERY_HABIT`, …) are stable across databases and are what the LLM can be told; numeric ids differ per seed. The validator drops any code not in the catalog.
24. **Institution passport reads now return `report` (scope-filtered) and never the raw snapshot `payload`.** This includes Phase 1 user-initiated shares, which default to the legacy full scope, and the institution HTML export, which is now audited. *Reason:* D19 (no internal flag details or invoice references to partners). The snapshot SHA-256 is still returned, so Phase 1's "same snapshot" check holds.
25. **`institutions.verified`** (server default true for existing rows) plus a seeded unverified **Institution C**. Unverified partners can neither request access nor receive a share (`partner_not_verified`). *Reason:* PHASE_2.md requires that only verified partners can request reports, and the demo needs a refusal case.
26. **Summary next steps link only to existing pages** (`/merchant/sources`, `/merchant/reviews`, `/merchant/progress`, `/merchant/pay`); the detailed report is `/merchant/report`. *Reason:* each next step must be actionable in one click, with no dead links.
27. **Phase 2 seed is additive and runs from the same `scripts/seed_demo.py`.** A system funding account mints demo money, and a sponsor pool (10,000 DT) funds campaigns through `opening_funds` transfers. *Reason:* every DT has a traceable source in the ledger, and re-running the seed on an existing Phase 1 DB never overwrites data.
28. **Demo clock vs real clock (known consequence).** Wallet events carry demo-clock timestamps, while Phase 1 assessments use the real date, so after advancing the demo clock a new wallet sale can fall outside the default assessment window. *Reason:* D21 deliberately keeps Phase 1 on the real clock; tests use explicit windows. Documented in README.
29. **"Existing invoice remains 952 DT" (PHASE_2.md acceptance 6) refers to a local demo-DB upload, not a committed fixture** (corrected later on 2026-12-05; the earlier note here said no such invoice existed). Merchant A's demo DB holds a synthetic Atlas Textile supplier invoice of 952 DT, uploaded through extraction on 2026-12-05 at 17:31 (batch 18, document 6). It is posted as one `purchase_invoice` (documented purchases, accrual view) plus one `supplier_payment` (operating outflow, cash view), tier ORDINARY_DOCUMENT 70, because the issuer is not in the synthetic registry, and it is never revenue. It is unchanged after the Phase 2 migration: same score, coverage and event count. The committed-fixture equivalent, the 762.60 DT stamped invoice, is asserted counted once and not revenue by the Phase 1 golden-path test, which still passes.
30. **Persona spelling** stays "Boutique Yasmine" (the existing seed) rather than the spec's "Yassmine". *Reason:* renaming seeded data adds no value and would break Phase 1 references.
31. **Visual identity redesign.** The four colour tokens are fixed by the user's brief: navy `#384B70`, slate-teal `#507687`, ivory `#FCFAEE`, crimson `#B8001F` (one primary action per screen). The typeface is Atkinson Hyperlegible Next, self-hosted in `frontend/public/fonts`; it is offline-friendly, so D13's "no Google Fonts CDN" still holds. Tailwind's stock scales are remapped onto the brand in `frontend/app/globals.css` `@theme`, so every page inherits the identity without per-file rewrites, including the analyst, partner, sponsor, operator and reviewer areas and the Phase 1 detail pages. The remaps are slate→navy neutrals, emerald→slate-teal, blue→navy, amber→ochre, red→brick, violet→plum. *Reason:* the user asked for a warm, confident identity and a simpler app; remapping preserves every existing page and feature.
32. **Money display: English separators and one currency label.** Amounts now read `1,234.500 DT`, or `25 DT` on everyday screens, through `tnd()` / `money()` in `lib/format.ts`. Before, they read `181,000 TND`. Formatting only; no calculation changed. *Reason:* in an English UI, "181,000" reads as one hundred eighty-one thousand.
33. **Navigation and page structure.**
    - Phones: a top bar (wordmark, "Simulated money" tag, account) and a bottom tab bar (Home, Pay, Save, Missions, Progress).
    - Desktop: a sidebar.
    - Learn is reached from Home and Missions; Account and records is reached from the top bar or sidebar.
    - `Shell` gains `title` and `intro` props, so every page has an h1.
    - All routes and `active` mappings are unchanged.

    *Reason:* the old header took 173 px at 390 px, and most pages had no page heading.
34. **Pay as a three-step flow.**
    - Steps: who → how much → review.
    - The review shows recipient, amount, currency, "No fee (0 DT)", the total and the balance afterwards, with the simulation notice next to Confirm. The backend charges no fee.
    - One idempotency key per reviewed payment.
    - Receive and History are tabs synced with `#receive` / `#history`.
    - Stopping a partner share asks for inline confirmation.
    - Home shows one next step in this priority: pending partner request > first payment > closest active mission > progress summary step.

    *Reason:* the brief asked for amount, currency and fees together before confirmation, and one clear next action.

35. **Everyday navigation is Home, Pay, Save, Missions, History (2026-12-06).** "History" (`/merchant/records`) replaces "Progress" as the fifth primary destination. Financial progress (`/merchant/progress`) stays one tap away from the Home card, the History page and Account, but it is no longer a primary tab. Pay's third tab is renamed "Recent" (wallet payments only, with refunds).

    *Reason:* the UX simplification brief says the everyday experience must not revolve around the financial passport, and it asks for a dedicated money history. Five primary destinations is the limit for a phone tab bar.
36. **The upload workflow is four separate pages (2026-12-06):**
    - `/merchant/records/add` is only the upload area: choose a file or take a photo, with typing a cash sale or expense as a secondary option.
    - Extraction starts as soon as a file is chosen, with staged messages, cancel and retry.
    - `/merchant/records/review#<batch>` shows plain-language fields for the detected type.
    - "Confirm and save" leads to `/merchant/records#added-<batch>`, where the new records are highlighted.

    The old Sources page keeps only partner connections and the "missing months" declaration. Partner retrievals now open the same review page. The technical import table (`ImportReview`) is no longer used by the everyday flow.

    *Reason:* the brief makes the upload a guided, single-purpose workflow.
37. **The user does not choose a source kind (2026-12-06).** `POST /imports/files` accepts `source_kind=auto`: PDF, PNG and JPEG are treated as documents; for CSV and XLSX, the required column set decides between courier and supplier export. If neither matches, the upload is refused with a plain message. Explicit source kinds still work, so the API stays compatible.
38. **Duplicate detection counts only confirmed uploads (2026-12-06; fixes the known gap).**
    - Re-uploading a file whose earlier import was never confirmed (still parsed, or cancelled, failed or abandoned) cancels the stale import and extracts the stored document again. There is no new storage and no flag.
    - A file whose earlier import was confirmed is still a `duplicate` with the `DUPLICATE_DOCUMENT` flag, as before.
    - `confirm` refuses a document whose file was already confirmed in another import.

    *Reason:* cancel and retry must work. Only confirmed imports post records, so a file still can never count twice.
39. **Invoice payment status and supplier name on review (2026-12-06).**
    - New route `PUT /imports/{id}/payment`, for a document invoice still being reviewed, sets paid / partly paid / not paid.
      - Paid and partly paid edit the extracted payment row, or create a payment row marked `merchant_declared`.
      - Not paid leaves the payment row out.
      - A declared or changed payment date or amount counts as a correction. It is self-reported, never verified, and follows the same downgrade rule as other corrections.
      - Partly paid requires an amount below the total. The rest stays an open obligation.
    - The extracted supplier or shop name (`issuer_name`) becomes editable. A changed name is recorded as a correction and drops the issuer-registry match for that document.
    - Correcting the date or amount also clears the extractor's `document_date` / `total_millimes` errors (they were left behind before, so a missing date could not be fixed).

    *Reason:* the brief asks "Has it been paid? When? How much is left?". User confirmation must never make evidence verified.
40. **Plain money history and record detail (2026-12-06).** New merchant-only routes:
    - `GET /history`: chronological items with a plain title, counterparty, signed amount, type (money in, money out, savings, invoice, waiting, other) and plain status. Filters: all, in, out, documents, savings.
    - `GET /history/{event_id}`: detail with payment state, payout breakdown, sources, linked documents and a verification status in words: Information recorded / Awaiting verification / Verified by a partner / Verified: paid in Inclusion / Additional information needed / Not counted.
    - `GET /documents/{id}/file`: owner only, the original file.
    - `POST /history/{event_id}/correction`: raises a low-severity `MERCHANT_CORRECTION_REQUEST` review flag. It is not blocking and changes no amount.

    How items are built:
    - Courier parcel rows that belong to a payout are folded into that payout, so the list shows one "Courier payout · N parcels" item. Parcels still waiting for a payout show as "Waiting".
    - Invoices are never shown as money out. Their payments are separate money-out items.
    - Savings deposits and withdrawals come from the savings ledger.
    - Canonical events already merge records with several supporting documents into one event, so nothing is listed twice.

    The backend computes every label and status; the UI does not derive verification. Extraction quality is never shown as authenticity.
41. **A partly paid invoice records the payment it states (2026-12-06).**

    *Found:* the user's live Gemini test with a synthetic invoice: total 856.800 DT, a deposit of 300.000 DT received on 2026-12-03 (ref TEST-AC-042), 556.800 DT still to pay. Gemini returned `payment_status=partial`, the date, the reference, and the deposit as a `payment` line. The schema had no field for the amount paid, and the planner created no payment for `partial`, so review showed "Partly paid" with empty fields and no remaining balance.

    *Change:*
    - `ExtractionResult` gains `amount_paid_text`/`amount_paid_millimes` and `balance_due_text`, and the prompt asks for them on partly paid invoices.
    - `plan_document` derives the paid amount deterministically from the first available of:
      1. the stated paid amount
      2. `payment` lines on the document
      3. total minus the stated balance

      It cross-checks paid + balance = total. When 0 < paid < total and a payment date is readable, it creates a `document_payment` row with that amount, exactly as the existing `paid` branch does with the full total. Otherwise it leaves an obligation only, with a plain warning to enter the amount during review.
    - Review pre-fills "Partly paid" with the amount and date.

    *Reason:* the payment is stated on the document, so it is document evidence, like a "PAYE" stamp today, not a user correction. If the user changes the amount or date, it becomes a correction as before. An invoice without a stated payment still posts no payment.

## Phase 1 milestones

- [x] **M0 — Bootstrap and health check.** `backend/` (FastAPI, Pydantic v2, SQLAlchemy 2 sync, Alembic) and `frontend/` (Next.js 16.5, TypeScript, Tailwind 4, Recharts). Pinned deps (`backend/pyproject.toml`, `backend/requirements.lock.txt`, `frontend/package-lock.json`), `.env.example`, `.gitignore`, `GET /api/v1/health`, Alembic migration `0001`.
- [x] **M1 — Models, auth, consent, simulated native payments.** Demo users with PBKDF2 hashes, JWT, roles merchant/institution/reviewer, owner checks, audit log, consents, partner registry, canonical events. Payment simulator: idempotency keys (same key + different payload → 409), pending/settled/failed, idempotent callbacks, refunds ≤ original, own-account transfers not counted as sales, split-transaction flag.
- [x] **M2 — Imports and AI extraction.** Private storage with magic-byte sniffing, size/page limits and SHA-256; CSV/XLSX deterministic parsers with per-row errors; mock extractor plus Gemini adapter (strict Pydantic); preview → correct/exclude → confirm (documents need `reviewed=true`); cancel; duplicate file detection; self-reported ledger entries.
- [x] **M3 — Partner adapters, reconciliation, evidence engine.** Read-only mock courier (`mock-delivery-sdx`) and supplier (`mock-supplier-fst`) adapters with consent checks (owner, partner, scope, range, expiry, revocation), pagination, rejected-record reporting and unavailability. `mock-supplier-ges` is export-only (CSV upload). Evidence policy v1 tiers and penalties; cross-source corroboration without double counting; conflicts quarantined with side-by-side values; 12 deterministic anomaly rules; review actions with reasons and audit.
- [x] **M4 — Analytics and complementary score.** Pure functions (`app/services/analytics/engine.py`) for monthly cash/accrual views, obligations, evidence metrics and the 35/25/20/20 score, with explicit statuses and null-not-zero handling. Seasonal profile shows a descriptive pattern only.
- [x] **M5 — Passport, sharing, institution UI, golden path.** Immutable versioned snapshots (SHA-256), grants (≤180 days), revocation, institution portal, printable HTML report and JSON export, full UI.
- Phase 2 — Grow: active, see the "Phase 2" section above.
- [ ] Phase 3 — Empower (richer literacy, voice/dialect accounting, opportunities): future, not started.

## Verified commands and outcomes

All runs used synthetic data only.

| Command (working dir) | Result |
|---|---|
| `python -m pytest -q` (backend), Phase 2 | **108 passed, 2 skipped** in 55 s (2026-12-05, after the last backend change). The 2 skips are the opt-in live Gemini tests. This is the 80 Phase 1 tests (unchanged, all passing) plus 28 Phase 2 tests: wallet/missions 10, savings 8, access 6, recommendations/learning 3, migration upgrade 1. |
| `python -m ruff check .` (backend), Phase 2 | All checks passed (2026-12-05, after fixing import order in migration 0002) |
| `npm run lint` and `npm run build` (frontend), Phase 2 | Lint: no problems. Build: compiled, TypeScript passed, 21 static pages generated, including the new routes `/merchant/pay`, `/merchant/save`, `/merchant/missions`, `/merchant/learn`, `/merchant/progress`, `/merchant/profile`, `/merchant/report`, `/analyst`, `/sponsor` and `/demo` (2026-12-05) |
| Demo DB upgrade: backup `backend/inclusion_demo.pre_phase2.db`, then `alembic upgrade head` and `python scripts/seed_demo.py` (backend) | First attempt failed mid-migration (FK on `DROP TABLE institutions`, see D22); the DB was restored from the backup. After the fix: upgrade to `0002` OK, `PRAGMA foreign_key_check` clean, seed OK, second seed run → `already_seeded`. Merchant A's Phase 1 values were identical before and after (window 2025-12-01 → 2026-11-30: status complete, score **85.3**, coverage 93.65%, 2,078 events). Wallets: A 300 DT, B 150 DT. |
| Live HTTP smoke (uvicorn on a scratch copy of the migrated demo DB, scratch script not in repo) | Health OK. Merchant A `/progress/summary` → status "ready", 3 plain indicators, no score. 25 DT grocery payment → spendable 276 DT, FIRST_PAYMENT issued. Recommendations → deterministic, medium cash-flow band, 20 DT suggestion. |
| UI redesign (frontend), 2026-12-05 night | `npx tsc --noEmit` clean; `npm run lint` clean; `npm run build`: 21 static pages, TypeScript passed. `impeccable detect --json` on all redesigned files gave 0 findings. Backend unchanged (no backend file edited). |
| UX simplification, 2026-12-06: backend | `python -m pytest -q` → **117 passed, 2 skipped**. These include the 9 new tests in `tests/test_ux_records.py`: auto kind; retry after an unconfirmed upload, confirmed duplicate and the confirm-once guard; partial and unpaid invoices; name correction dropping the registry match; date-error alias; payout folding and detail; correction request, original file, ownership 404s and summary unaffected; role 403. `python -m ruff check .` → all checks passed. |
| Phase 3, 2026-12-06: backend | `pytest -q` → **142 passed, 2 skipped**: 120 before, plus 13 voice and 9 learning tests. `ruff check .` → clean. `alembic upgrade head` + `seed_demo.py` on a scratch copy of the demo DB, then on the demo DB itself (backup first): `0003`, 30 lessons, campaign and template created, existing data unchanged. The migration-matches-models check (golden path test) passes. |
| Phase 3, 2026-12-06: live model | `scripts/voice_eval.py --text`: **12/12**. Audio: 10 synthetic French clips across WAV / WebM / Ogg / M4A / MP3, all correct (table in "Phase 3 voice evaluation"). |
| Phase 3, 2026-12-06: frontend + browser | `tsc` and `lint` clean; `build`: 30 static pages; `impeccable detect` on the new files: 0 findings. Playwright, scratch DB, live Gemini:<ul><li>**Voice at 390:** Add activity → speak; FR/AR switch with `dir=rtl`; cancel while recording; real recording (fake mic) → replay → send → review with 3 cards (300/120/20) → confirm → History "New" → detail "Your voice recording, confirmed by you", "Information recorded"; wallet unchanged; audio-file upload fallback (deposit); delete recording; simulated microphone refusal shows "Le micro est bloqué…" with focus.</li><li>**Learn at 390:** home tile → terms → start → no-choice message → wrong answer with hint → retry → correct + 10 points → reload shows done for today; Arabic RTL; demo shortcut to 29 days → day 30 → +5 DT once; refresh and repeat answer (409) pay nothing more; Rewards shows one entry and 4 badges; practice says no points.</li><li>**Analyst** (API): voice entries visible at confidence 30, source `voice_entry`, not verified. Sponsor and institution get 403 on voice and learning.</li><li>**All roles:** 50/50 page checks OK at 390/1440.</li><li>**Accessibility:** 0 contrast, naming or labelling failures on the new pages. 200% text fits everywhere after two fixes (wrapping section headers and buttons). Reduced motion holds.</li><li>**Regression:** Pay journey 390/1440, states, and Boutique Yasmine's history all pass.</li></ul> |
| D41 partly paid invoices, 2026-12-06 | `pytest -q` → **120 passed, 2 skipped** (3 new tests: paid amount from a payment line / stated amount / balance, mismatch flagged, no row when unreadable or not below the total, upload → confirm → History "Partly paid", 556.800 DT left, payment not self-reported). Replaying the stored Gemini output of the user's import #20 (read-only) through the new planner gave a 300.000 DT payment on 2026-12-03, ref TEST-AC-042. **Live Gemini (`gemini-3.5-flash-lite`), one call with the user's synthetic test invoice:** the schema with the new fields was accepted; it returned `amount_paid_text` "300,000 DT" and `balance_due_text` "556,800 DT"; the planner produced the 300.000 DT payment with no mismatch. Frontend lint, type check and build clean. |
| UX simplification, 2026-12-06: frontend | `npx tsc --noEmit` clean; `npm run lint` clean; `npm run build`: 26 static pages. `impeccable detect --json` on the new and changed UI files: 0 findings. |
| UX simplification, 2026-12-06: Playwright (user's dev server on :3000; an init script pointed the page's API calls at a scratch copy of the demo DB and storage on :8765, mock extraction; scripts in the session scratchpad, not in the repo) | **Upload journey at 390 and at 1440** (merchants B and C; all of the following passed):<ul><li>History heading, Add a document and filters in view.</li><li>Unsupported file refused with a plain message.</li><li>Injected 503: plain message, no technical text, and Try again works.</li><li>Staged processing messages and Cancel ("Nothing was saved"); retrying the same file reaches review, not a duplicate.</li><li>Receipt with a cleared amount is blocked, with the message by the field and focus on the error summary.</li><li>Invoice: unpaid preselected; a partial payment over the total is refused; Still to pay 1,051 DT; the draft is restored after leaving the page.</li><li>Confirm leads to History "Saved to your history", with the invoice "Partly paid · 1,051 DT left" and the payment −500 DT marked New, and focus on the banner.</li><li>Record detail: payment block, "Information recorded", Open original, no percentages; correction request validated and sent.</li><li>Filters work. Uploading the same file again: "You already added this document". Notebook page with one line left out: 3 records added.</li><li>No overflow or off-screen controls.</li></ul>**Boutique Yasmine at 390:**<ul><li>The tabs are Home, Pay, Save, Missions, History; Missions for you shows 2.</li><li>History has 207 items with no delivery-fee lines; Show more and search work.</li><li>Courier payout detail: 8 of 10 parcels, fees, 636 DT received, "Verified by a partner".</li><li>The technical link preselects the record; a paid invoice shows its payment block.</li><li>Records to check, the report, snapshots and the partner page open; old `#history` opens Recent.</li><li>Save deposit "Added 5 DT"; Missions has no reward history, and Rewards shows 6 entries.</li><li>The Progress explanation opens, and the `#saving_safely` lesson opens.</li></ul>**Pay journey at 390 and at 1440** still passes. **All roles** (16 user pages plus analyst, institution, sponsor, demo and reviewer) at 390 and 1440: an h1 on each page, no overflow.<br>**Accessibility:** 0 contrast failures and 0 unnamed or unlabelled controls on the everyday pages and both review forms. 200% text shows no overflow on Home, History, Add, Rewards, Progress and Review. Reduced motion holds. Inputs now show a 2 px focus outline. **States:** wallet error with retry, loading, empty and Save CTA all pass. |
| Playwright checks: dev server on :3000, API rerouted to a scratch copy of the demo DB on :8765; scratch scripts not in repo | **Main journey** (Home → Send money → recipient → invalid amounts → review → confirm → "Sent 10 DT") passes at 390 and 1440 px. Send money, the next step, Review payment and Confirm are all in the first viewport, focus moves to each step and the result, and no horizontal overflow at either width. **All roles**: every page of the 6 account types renders an h1 with no overflow, no off-screen controls and no console errors at 390 and 1440 px, after fixing overflow on Uploads/Transactions and small Phase 1 targets. **Accessibility** on the everyday pages: 0 contrast failures, all controls named and inputs labelled, a visible focus style on each tab stop, no overflow at 200% text size at 390 px, transitions near 0 with reduced motion. **Journeys and states**: save (over-limit error, then success), join a mission, partner request → Home next step → approve ("Shared with Institution A."), quiz (incomplete → result focused), sign-in with a wrong password then success; server error → "Problem: …" + Try again recovers; slow data shows a loading status; empty states with actions (no-activity user); Stop sharing asks for confirmation. |
| `python -m pytest -q` (backend), Phase 1 baseline | **80 passed, 2 skipped** before any Phase 2 change (2026-12-05). |
| `RUN_GEMINI_LIVE=1 python -m pytest -m live_gemini -q` (backend) | **2 passed** with `GEMINI_MODEL=gemini-3.5-flash-lite`, run earlier in this session with the user's key in `backend/.env` |
| `python -m ruff check .` (backend) | All checks passed (2026-12-05, after fixing alembic import classification) |
| `alembic check` (inside `test_alembic_migration_matches_models`) | No new upgrade operations: the migration matches the models |
| `npm run build` (frontend), Phase 1 (historical) | Compiled; TypeScript passed; 9 static routes (`/`, `/merchant`, `/merchant/sources`, `/merchant/transactions`, `/merchant/reviews`, `/merchant/passport`, `/institution`, `/reviewer`, `/_not-found`) |
| `npm run lint` (frontend), Phase 1 (historical) | No problems |
| UI contract smoke test: `uvicorn` on a fresh migrated and seeded SQLite DB + `next start`, then a script replaying the exact request bodies the pages send (scratch script, not in repo) | All checks passed. All 8 pages return 200; CORS preflight OK; connectors consent → import → confirm (courier 1 041 preview rows / 1 986 events; supplier 24 rows / 54 events); stamped invoice requires review then confirms; overlap export 274 corroborated, 0 created; mismatch invoice → 1 conflict; re-upload → duplicate; completeness form saved; demo payment pending → callback settled (balance 57,500 TND); filters/detail show primary + conflicting evidence; merchant `accept_incoming` → 403; reviewer `keep_existing` → score complete; snapshot shared with Institution A (same hash), Institution B 404, revoke → 403 and the list hides the snapshot; institution blocked from merchant analytics (403). |

Golden path (`tests/test_golden_path_e2e.py`, same flow as `python scripts/seed_demo.py --golden`): mock and live Gemini gave identical results. Empty passport `no_data` with score null; courier import 1 041 preview rows → 1 986 events, 104 COD settlements reconciled, 0 mismatches; stamped invoice tier 90 (invoice and payment); manual entry 30; app payment 100, repeated callback creates nothing, pending excluded; overlapping export 274 corroborated / 0 created; mismatched invoice copy → 1 `CONFLICTING_AMOUNTS` conflict; repeated upload flagged duplicate. Before review the status is `insufficient_information` (reliability null, open high flag). After reviewer `keep_existing` it is `complete`, score **88.6** (C 85.8, R 87.2, S 83.8, B 100), weighted evidence confidence 94.02%, verified coverage 95.03%. Full-period totals reconcile exactly to `fixtures/expected_totals.json` (no double counting). The UI smoke flow gives a different score (93.6, complete) because it skips the GES supplier export and the handwritten ledger. With fewer recorded outflows, capacity reaches 100. Declared recurring obligations (5,640 TND) were confirmed to be deducted.

## Design decisions and changes (with reasons)

1. **Name: "Inclusion"** (working name, formerly BASMA | بصمة), at the user's request. Product vision unchanged.
2. **SQLite is the tested default**; `docker-compose.yml` (Postgres 16) and the `postgres` extra are provided but **untested**, because Docker was unavailable. The SQL is kept portable (Alembic `render_as_batch` for SQLite).
3. **pandas removed.** It was unused: `csv` and `openpyxl` cover deterministic parsing with fewer dependencies.
4. **Gemini structured output uses `response_json_schema` with a "wire" schema** that strips value constraints (min/max, patterns, enums of formats). The full schema made Gemini return HTTP 400 "schema produces a constraint that has too many states for serving". Strict Pydantic validation (`extra="forbid"`, constraints) still runs on the response. Temperature 0, system instruction, bounded retries; 4xx (except 429) are not retried and surface the API message.
5. **Extraction schema additions:** `issuer_identifier` (issuer-registry match for the 90 tier), `due_date`, `payment_status` / `payment_date` / `payment_reference` (obligations and payment evidence), `stated_total_text` (deterministic amount parsing). There is no LLM confidence field.
6. **TND amount convention:** Tunisian documents write 3 decimals ("250,000" = 250 TND). Ambiguous text is parsed with the TND convention only when the document currency is TND. It is then cross-checked against the model's millimes value and carries a review warning.
7. **Coverage "known" rule:** a month counts as known only when the merchant completeness review covers it **and** there is activity or a source-level complete-coverage record. Missing months stay unknown, never zero.
8. **Continuity B** counts the continuous run of months ending at the last documented activity month (inside the window). Each month needs activity, or both merchant-review and source-level coverage. A distant isolated record does not imply continuous operation.
9. **Review action split:** merchants may `keep_existing`, `exclude`, `dismiss` (informational rules only). `accept_incoming` and `accept` require the reviewer role, so a merchant cannot raise their own figures. Every decision needs a reason and is audited.
10. **Ledger lines use content-based references** (`date:kind:amount:occurrence`), so re-photographing the same ledger page deduplicates instead of double counting.
11. **Status transitions:** an allowed transition (e.g. in_transit → delivered) updates the event even if the date changes, as long as the amount agrees. Amount disagreement → quarantine.
12. **Default assessment window:** the last 12 complete calendar months relative to today. The synthetic data ends 2026-11-30, so after 2027-11 the default window will be mostly empty; pick the period explicitly (the detailed report, analyst and passport pages have period inputs).
13. **Frontend:** static client routes with client-side fetching (Next 16.5 `cacheComponents` rejects request-time APIs outside Suspense); demo token in `sessionStorage`; light theme only (chart palette validated for the light surface); no Google fonts (offline-friendly).
14. **Passwords:** stdlib PBKDF2-SHA256 (240k iterations), with no extra dependency.
15. **Ruff:** `alembic` declared `known-third-party`, because the local `backend/alembic/` folder otherwise makes import sorting unstable.

Policy values are unchanged from README: tiers 100/95/90/75/70/45/30, penalties 10/15/10, score weights 35/25/20/20, 25% margin → C = 100, 24 months → B = 100, minimum 3 due obligations, ≥ 50% verified coverage for a complete status.

## Current local environment state (checked 2026-12-05 evening, re-checked read-only 2026-12-06; not in git, may differ on your machine)

- **Re-check 2026-12-06 (latest, after the user's live upload test):** the facts below still hold.
  - Merchant A has 181 DT, B 150 DT, C 20 DT and D 0 DT.
  - Migration `0002`; 2,092 canonical events.
  - Imports: 13 confirmed, 2 duplicate, and 6 **parsed but never confirmed**: 5 partner retrievals, plus the user's partly paid test invoice, import #20, read before the D41 fix. Upload that file again to read it with D41.
  - Open flags: 2 `DUPLICATE_DOCUMENT`.
  - Because of the unconfirmed imports, Merchant A's progress next step is "Check the amounts we read". It opens `/merchant/records/review`, which lists them.
  - The UX tests ran on scratch copies; this DB was not modified by them.
  - The user is testing in the app, so these numbers may have moved.
- `backend/inclusion_demo.db` is at migration `0002` and seeded for Phase 2. It holds Merchant A's full Phase 1 golden-path history: 2,078 events; score 85.3 for the window 2025-12-01 → 2026-11-30, while 88.6 was recorded earlier for an older default window. Snapshots: Merchant A v1 and v2 (88.6) and v3 (85.3, the one used in the scoring PDF); Farmer D v1 (seasonal, no score). One Phase 1 grant to Institution A was later revoked.
- **Phase 2 activity made in the UI** on 2026-12-05 between 19:39 and 19:47 UTC:
  - Merchant A paid 20 DT to Epicerie Salem (Merchant C), 25 DT to Café Jasmine and 25 DT to Épicerie El Amal.
  - First Payment (50 points + 1 DT) was issued.
  - An "Emergency Fund" savings goal (50 DT/month, 12 months, match enabled) holds 50 DT.
  - Result: Merchant A's wallet is 181 DT and Merchant C's is 20 DT.
  - There are no access requests, analyst cases or lesson completions, and the demo clock is not advanced.

  The README "Phase 2 demo" figures (300 → 276 DT, First Payment) will therefore **not** reproduce on this DB.
- **Clean demo state:** this recipe was verified on a scratch copy on 2026-12-05. It gave A 300 DT, no payments, goals or rewards, score 85.3, and a clean FK check.
  1. Stop the backend.
  2. Run `copy inclusion_demo.db inclusion_demo.used.bak.db`, which keeps the current state.
  3. Run `copy /Y inclusion_demo.pre_phase2.db inclusion_demo.db`.
  4. Run `alembic upgrade head`.
  5. Run `python scripts/seed_demo.py`.

  `backend/inclusion_demo.pre_phase2.db` is the pre-migration copy, taken before any Phase 2 activity; it is git-ignored, so keep it while it is useful. For an empty Merchant A instead, delete `backend/inclusion_demo.db` and `backend/storage/`, then run `alembic upgrade head` and `python scripts/seed_demo.py`.
- `backend/.env` (git-ignored, never print it) holds a Gemini key with `GEMINI_MODEL=gemini-3.5-flash-lite` and **`EXTRACTION_PROVIDER=gemini`**: live extraction is on, so uploads call Gemini. `RECOMMENDATION_PROVIDER` is not set, so it defaults to deterministic. `JWT_SECRET` is not set, so `--reload` logs users out.
- An experimental upload of `invoice.png` (imports #18 and #19) was deleted at the user's request. A later upload (2026-12-05 17:31, a 952 DT synthetic Atlas Textile invoice) reused batch id 18 (SQLite id reuse) and is still in the DB as an accepted ORDINARY_DOCUMENT; see D29. `docs/invoice.png` is a committed sample image.

## Known gaps and limitations

- **No browser test in the repo.** The UI is verified by build, typecheck, lint and the HTTP contract tests. Playwright journeys were run on 2026-12-05 and 2026-12-06 from scratchpad scripts that were not committed (results under "Verified commands"). A manual click-through in a browser is still needed before a demo.
- PostgreSQL path untested (see decision 2).
- Live Gemini validated only with `gemini-3.5-flash-lite` on the synthetic fixtures. Other or paid models are planned later by the user and must be re-validated (`RUN_GEMINI_LIVE=1`).
- Partner attestations: the adapter method `get_partner_attestation` and the `AggregateAttestation` model exist, and document attestations are stored. There is no API route or UI for partner attestations yet.
- No PDF export (printable HTML + JSON only). No Arabic UI; only minimal French terminology.
- If `JWT_SECRET` is unset, a random secret is generated per process, so `uvicorn --reload` logs users out on each reload. Set it in `backend/.env` for development.
- ~~Duplicate detection ignores import status~~ **Fixed 2026-12-06 (D38):** only a confirmed import makes a file a duplicate. An unconfirmed earlier import is cancelled and the stored file is read again; confirm refuses a second confirmed import of the same file. Tested in `tests/test_ux_records.py`.
- The mock extractor only recognises the 6 bundled fixture files (by SHA-256). Any other document returns an empty "unknown" result; use `EXTRACTION_PROVIDER=gemini` for real scans.
- No merchant settings page; the completeness review lives on the Sources page.
- Fraud and document-forgery detection is rule-based review signalling only; stamp authenticity is never claimed.

**Phase 3 gaps (2026-12-06):**
- **Tunisian speech recognition accuracy is unverified.** All audio tests used synthetic French TTS; the 12 Tunisian utterances were tested as text only. The ≥10 real clips from consenting speakers (mixed French, accents, background noise, money conventions) are still to be recorded and evaluated with `python scripts/voice_eval.py --audio <files>`. Record expected vs extracted amount, status, category, count and correction rate here.
- The Tunisian Arabic UI strings (`lib/i18n.ts`) and the seed content are machine-authored. They need a native-speaker review (the seed's own note asks for one).
- **No human visual review** of the voice and learning screens (no screenshots, by instruction).
- **Voice limitations**
  - No server-side silence detection: a silent clip goes to the model, which returns no activity, and the user is told so.
  - The duration of Chrome WebM is bounded by size, not read.
  - Credit sales (`credit_sale`) are not linked to a later customer collection, and a customer deposit is not converted to revenue later. Both stay self-reported records with plain labels.
  - Voice uses the real clock for the capture date (financial history keeps real dates); the demo clock does not move it.
- **Learning limitations**
  - The Rewards page lists every daily points entry (30 rows over a cycle); grouping is a possible polish.
  - No reminders (optional in the spec).
  - One paid cycle per user per campaign; a new cycle needs a new funded campaign (by design).
- **Analytics window:** voice entries dated in the current month fall outside the default 12-complete-months window until the month ends. The same applies to wallet events (see D28 and the existing gap).
- **Reward payouts in history:** a reward payout posts a non-revenue `incentive_reward` record (Phase 2 behaviour). For an account with no records at all, this changes the status text from "no evidence" to "insufficient information". The score itself stays unavailable and unchanged.

**UX simplification gaps (2026-12-06):**
- **No human visual review** of the new pages (screenshots were ruled out by the user). Verified by Playwright DOM, layout and accessibility checks only.
- The new flows were exercised with **mock extraction only**. With `EXTRACTION_PROVIDER=gemini`, a real photo can take longer: the staged messages are time-based, not real progress.
- If the user cancels while reading, the request still finishes on the server and leaves an unconfirmed import. Nothing is posted, and uploading the same file again supersedes it (D38). Unconfirmed imports also appear on `/merchant/records/review` (no id) until confirmed or removed.
- History is built in Python per request from all of a merchant's events (fine for the demo, about 2,000 events). Add SQL-level paging if the data grows.
- Export and partner reviews show a summary plus a line list. Editing individual export lines is possible only in the embedded "Technical view" (the old `ImportReview`).
- Correction requests reach the existing reviewer queue as `MERCHANT_CORRECTION_REQUEST`. There is no reviewer-specific workflow for applying the user's suggested value; the reviewer uses the existing actions.
- The "Take a photo" button shows only on touch (coarse-pointer) devices and was not tested on a real phone.

**UI redesign gaps (2026-12-05 night):**
- **No screenshot-based visual review**, by the user's instruction to skip screenshots. Verification was Playwright DOM, layout and accessibility checks (listed under "Verified commands") plus the impeccable detector. The impeccable finish reviewer, which needs screenshots, was not run. Look at the app in a browser before presenting.
- Superseded in part on 2026-12-06: uploads, history and partner connections were redesigned (D35–D40), and Detailed records was simplified. Still themed only: the reviews, passport and detailed report pages, the analyst, partner, sponsor and operator areas, and the reviewer queue got the new identity through the palette remap, shared components and page headings. They were not redesigned screen by screen. The Recharts palette (`components/Charts.tsx`) is unchanged.
- Arabic is still not implemented; the UI is English.
- The impeccable design hook is not installed (`/impeccable doctor` explains). `.mcp.json` (Playwright MCP) was provided by the user in chat but not written to the repo; this session drove Playwright as a library from scratch scripts.

**Phase 2 gaps (2026-12-05):**
- **No browser walkthrough of the Phase 2 UI yet.** Pages are verified by build, TypeScript and lint, and their API contracts by the backend tests and a partial HTTP smoke test. Run the README "Phase 2 demo" in a browser before presenting.
- Live Gemini mission recommendations have not been exercised (`RECOMMENDATION_PROVIDER=gemini`); only the deterministic path and a stubbed LLM (failing, invalid, hallucinated and greedy outputs) are tested.
- Concurrency is tested on SQLite only (serialised writes). Conditional updates and unique keys are portable, but the row-locking order (`_lock`) only matters on PostgreSQL, which is untested.
- Only the four onboarding missions, the savings journey, the savings match and the lessons mission exist. There is no mission authoring UI: sponsors can create campaigns, but templates come from `catalog.py`.
- Reward recovery: when a reversed purchase's cash reward cannot be recovered from spendable balance, a `reversal_due` entry is recorded but nothing collects it later.
- Savings periods are evaluated on read and when the demo clock advances; there is no background scheduler, so a period that ends while nobody looks is closed at the next read.
- Demo clock and real clock differ (D28): after advancing the demo clock, new wallet sales may fall outside the default Phase 1 window.
- The ordinary-user summary can show status "ready" alongside a next step such as "check your upload" when non-blocking flags or an unconfirmed batch remain (seen on the golden-path DB). This is not wrong, but the wording could be smoother.
- Partner reports are HTML/JSON only (no PDF). Consent screens are in English only (no Arabic/French UI).
- `docs/Inclusion_Platform_Guide.pdf` predates Phase 2 (Phase 1 only, score 88.6 for an older window); regenerate before reuse.
- `docs/Inclusion_Scoring_Explained.pdf` (10 pages, 2026-12-05) explains the scoring logic with Merchant A's snapshot v3 (score 85.3) as a worked example. Rebuild it with `python docs/build_scoring_explained_pdf.py` (needs `reportlab` and the Windows Segoe UI fonts; not in the backend lock file). The script asserts the example arithmetic, but its policy text is hand-written: update it if `analytics/policy.py`, `analytics/engine.py` or `evidence/policy.py` change.

## Next actions

1. **Phase 3 voice: record and evaluate at least 10 real short Tunisian clips** from consenting speakers, including mixed French, regional accents, background noise and money conventions. Run `python scripts/voice_eval.py --audio …`, record the results in "Phase 3 voice evaluation", and only then consider an optional speech-to-text adapter (for example Azure ar-TN), if the evidence justifies it.
2. Native-speaker review of the Tunisian Arabic strings in `frontend/lib/i18n.ts` and of `LEARNING_SEED.json`.
3. **Manual browser walkthrough of the README "Phase 2 demo"** (then the Phase 1 golden path, now through History → Add a document) on the migrated demo DB; look at the redesigned and simplified screens, fix any UX issues found, then tick P2-5.
2. Optional: try `RECOMMENDATION_PROVIDER=gemini` with the configured key and record whether suggestions validate or fall back.
3. If a paid Gemini model is chosen: set `GEMINI_MODEL`, run `RUN_GEMINI_LIVE=1 python -m pytest -m live_gemini -q` and the golden path with `EXTRACTION_PROVIDER=gemini`.
4. Optional polish: smoother summary wording when status is "ready" but a non-blocking check remains; collect `reversal_due` on the next incoming credit.
5. Optional: run against Postgres (`docker compose up -d db`, `pip install "psycopg[binary]>=3.2"`, set `DATABASE_URL`, `alembic upgrade head`, run the tests) and record the outcome here.
6. Optional: expose partner attestations (route + UI) as summary-level evidence only.
7. Commit the UI redesign and UX simplification when the user asks (Phase 2 is committed as `ff7d5b9`; the later work is not). Phase 3 remains backlog.

## Decisions to preserve (from the handoff)

- Independent and institution-agnostic (no sponsor dependency).
- Phase 1 = 60% of product priorities; Grow and Empower are deferred, not abandoned.
- Separate transaction evidence confidence, independently verified coverage and the complementary financial score.
- 100% source confidence only for trusted settled app records; stamped reviewed documentation may reach 90 under the evidence policy; ledgers have lower trust.
- Gemini multimodal structured outputs validated by Pydantic handle document extraction; ordinary Python adapters handle structured partner records. The LLM extracts and never scores. No real partner access or financial transactions in the demo.
- Scores and confidence percentages are unvalidated heuristics, not prediction or accuracy metrics.

## Session log

### 2026-12-05 — Phase 1 implementation (M0–M5)
- Goal: implement Phase 1 per AGENT_PROMPT.md using Gemini + Pydantic for documents and plain Python adapters for partners.
- Built: everything under `backend/` (app, alembic, scripts, fixtures, tests) and `frontend/` (lib, components, app routes), plus root `.env.example`, `.gitignore`, `docker-compose.yml`. Docs updated: README.md (run instructions, status), SKILLS.md (as-built notes), this file, `frontend/README.md`.
- The user added `backend/.env` with a Gemini key and model (git-ignored, never printed). The live extraction was validated.
- Commands and outcomes: see "Verified commands and outcomes".
- Blockers: Docker unavailable (Postgres untested); no browser automation available in this environment.
- UI fix: Tailwind 4 had removed pointer cursors and the file-picker button look, so Sources looked unclickable. Restored in `frontend/app/globals.css`; the upload form now hints "Choose a file first" and auto-selects the "document" kind for PDF/image files. Build and lint pass (not browser-tested).
- Added `docs/Inclusion_Platform_Guide.pdf` (17 pages: business case, platform logic, usage, technical design). Its figures are read from the golden-path snapshot in `backend/inclusion_demo.db` (score 88.6). It was generated with reportlab by a script outside the repo; regenerate it if the policy or results change.
- Next: see "Next actions".

### 2026-12-05 — Phase 2 implementation (P2-0 to P2-5) and the access-separation decision
- Goal: on the user's product/UX update, keep the ordinary user UI simple (wallet, savings, missions, rewards, compact Financial Progress card). Move the full Phase 1 dashboard behind a purpose-bound analyst role; release detailed partner reports only after explicit, scoped, time-limited user consent; keep the user's access to and correction of their own records; then build Phase 2 per PHASE_2.md without rebuilding Phase 1.
- Docs first: README (UX/access principle, module map), AGENTS.md (active phase, mandatory separation), SKILLS section 12, this file (D16–D21). The new docs PHASE_2.md, PHASE_2_PROMPT.md and PHASE_2_DOC_UPDATE.md were provided by the user.
- Built in the backend: migration `0002`, models, the wallet/missions/savings/access services, the dispatcher, the Phase 2 seed, and five routers. Phase 1 changes are limited to: extracting `query_transactions`/`coverage_for` for reuse, scoped `create_grant`, the scope-filtered institution view, the seed hook and `alembic/env.py` (D22).
- Built in the frontend: role homes and navigation, the simplified Home with the Financial Progress card, Pay, Save, Missions, Learn, Financial progress (consent decisions), Profile, My detailed report (the former dashboard, reused), the analyst, sponsor, demo-operator and institution request/report pages, and the scoped sharing on the passport page.
- Tests: 28 new (see "Verified commands"). Existing Phase 1 tests were not modified (only `conftest` seeds Phase 2 and the migration test was appended).
- Issues found and fixed: the demo DB migration aborted on FK enforcement (D22, DB restored from backup, regression test added); the lesson result claimed points even when the budget was exhausted (it now reads the ledger); summary next-step links pointed to non-existent pages (D26); import order in migration 0002 (ruff).
- Still stale: `docs/Inclusion_Platform_Guide.pdf` describes Phase 1 only (score 88.6, old window). Regenerate it if it is used for the jury.
- Not done: browser walkthrough; live Gemini recommendations; commit (not requested).
- Next: see "Next actions".

### 2026-12-05 (evening) — scoring PDF, D29 correction, handoff audit
- Added `docs/Inclusion_Scoring_Explained.pdf` (10 pages) and its generator `docs/build_scoring_explained_pdf.py`. The rules were checked against `analytics/engine.py`, `analytics/policy.py` and `evidence/policy.py`. The worked example is Merchant A's snapshot v3 (85.3), and the script asserts the arithmetic. The PDF renders were reviewed page by page.
- Corrected D29: the "952 DT invoice" is a real upload in the local demo DB (Atlas Textile, tier 70), not a missing fixture.
- Handoff audit, prompted by the user asking that a fresh session can resume:
  - Added "Start here" above.
  - Refreshed the environment section: snapshots, the Phase 2 UI activity, `EXTRACTION_PROVIDER=gemini`, unset `JWT_SECRET`.
  - Verified a clean-demo reset recipe on a scratch DB copy.
  - Added it to README; pointed SKILLS section 8 at section 12.3; updated the README roadmap status.
  - Checked that every PHASE_2_DOC_UPDATE.md instruction is applied.
- Not done: browser walkthrough; commit (not requested).

### 2026-12-05 (night) — UI redesign (Inclusion identity, simpler everyday screens)
- Brief (user): redesign so a first-time user understands what to do and a returning user reaches everyday tasks fast. Fixed colour tokens; no screenshots; verify with Playwright; preserve routes, data, functionality, language and calculations.
- Diagnosis (critique), the three biggest obstacles:
  1. At 390 px, the shared header (banner plus six wrapping nav links) took 173 px and buried navigation.
  2. Home: the balance read "181,000 TND" (looks like 181 thousand), there were three equal amounts and equal buttons, and the next step started 1,359 px down.
  3. Pay: the amount field and Continue sat below a long list of recipient buttons, and the review showed no fee or currency line.
- Built:
  - `globals.css` tokens and remap, and `Icon.tsx` (authored SVG set).
  - The rebuilt `ui.tsx` kit with the same exports.
  - `Shell.tsx` (bottom tabs, sidebar, titles).
  - The Home passbook slab and stub.
  - The Pay three-step flow with tabs.
  - Save, Missions, Learn, Financial progress, Account and sign-in.
  - `Records.tsx`; page headings everywhere; small fixes on the Phase 1 detail pages.
  - `PRODUCT.md`, `DESIGN.md`, `.impeccable/design.json`, the surface brief.
- Verified: see "Verified commands" (UI redesign rows).
- Not done: screenshot review; a screen-by-screen redesign of the professional areas and Phase 1 detail pages; commit (not requested).

### 2026-12-06 — UX simplification (everyday navigation, upload flow, money history)
- Brief (user): simplify the whole ordinary-user experience for first-time and low-literacy users while preserving functionality, data (Boutique Yasmine included), calculations, rewards logic and backend authorization.
  - Dedicated pages for uploading, reviewing extracted data, the financial history and record detail.
  - Compact progress; missions catalog and rewards on their own pages; limited navigation.
  - Test the workflows and update the docs.
- Decisions recorded before coding: D35–D40.
- Built, backend:
  - `services/history.py` and `api/routes_history.py`.
  - Importer: `source_kind=auto`, the confirmed-only duplicate rule and confirm guard, `set_invoice_payment` with `PUT /imports/{id}/payment`, editable `issuer_name` (drops the registry match), error aliases, no-op corrections ignored.
  - `MERCHANT_CORRECTION_REQUEST` rule (dismissable) and the summary next-step links.
  - 9 tests.
- Built, frontend:
  - `Shell` (History tab, back link, actions), `lib/records.ts` (`useHash`), `components/History.tsx`, `components/DocumentReview.tsx`.
  - Pages `/merchant/records`, `/records/add`, `/records/review`, `/records/item`, `/merchant/rewards`.
  - Simplified pages: Home (two missions, no lessons card), Missions (why it helps; rewards moved), Pay (Recent tab), Progress (explanation), My account, Partner connections (no wide table), Detailed records (hash preselect, demo tools folded).
  - Contextual lesson links on Save and the Pay result.
  - Visible input focus.
- Verified: see "Verified commands" (UX simplification rows).
- Not done: human visual review, real-phone camera test, commit (not requested).
- Follow-up (D41): the user's live Gemini test of a partly paid invoice showed "Partly paid" with no amount and no remaining balance.
  - Cause: no paid-amount field in the extraction schema, and no payment row for `partial`.
  - Fixed in the schema, prompt, planner and review pre-fill. Verified with tests, a replay of the stored result, and one live Gemini call.
  - The user's import #20 (unconfirmed) still holds the old reading. Uploading the same file again re-reads it (D38).

### 2026-12-06 — Phase 3 (voice accounting, 30-day learning challenge)
- Brief (user): implement Phase 3 from PHASE_3.md / PHASE_3_PROMPT.md / PHASE_3_DOC_UPDATE.md / LEARNING_SEED.json.
  - Tunisian voice accounting through direct Gemini audio and Pydantic, with review and confirmation into the history, as 30% self-reported evidence with no wallet effect.
  - 30 bilingual micro-lessons on the existing reward engine: 10 XP a day, badges, one 5 DT payout at 30 days.
  - French and Tunisian Arabic (RTL); no screenshots; honest dialect results.
- P3-0 baseline: 120 passed, 2 skipped. Decisions D42–D47 were recorded before coding.
- Built: see "Phase 3 as built". Verified: see "Verified commands" (Phase 3 rows) and "Phase 3 voice evaluation".
- Fixes found during verification:
  - The quota (429) message.
  - Precise microphone error mapping (NotAllowedError, NotReadableError).
  - Overflow at 200% text: section headers and button text now wrap.
  - The no-score-effect test is now asserted on an account with records (a reward payout is a non-revenue record).
- Not done:
  - real Tunisian clips (none available)
  - native-speaker language review
  - human visual review
  - commit (not requested)
