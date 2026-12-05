# Inclusion (working name, formerly BASMA) — Project state

Last updated: 2026-12-05 (evening, after a handoff audit).

## Start here (handoff snapshot for a new session)

- **Where we are:** Phase 1 is done. Phase 2 is built: backend, UI, and automated acceptance tests 1–7 all pass. On 2026-12-05 the backend gave 108 passed and 2 skipped, ruff was clean, and the frontend lint and build were clean. The only open Phase 2 item is a **manual browser walkthrough** of the README "Phase 2 demo" (P2-5, Next actions 1).
- **Nothing after commit `ce0894c` (Phase 1) is committed.** All Phase 2 code and docs are local changes: about 31 modified files and about 40 new ones, see `git status`. Never reset, checkout or clean the tree. Commit only when the user asks.
- **Read in this order:** AGENTS.md, then this file (decisions D16–D30, gaps, next actions), then SKILLS.md sections 11–12 (as built, conventions, gotchas), then README "Run locally" and "Phase 2 demo". PHASE_2.md holds the full contracts.
- **Demo database:** `backend/inclusion_demo.db` holds Merchant A's Phase 1 golden path plus ad-hoc Phase 2 clicks made in the UI. Its numbers no longer match the README demo, so reset it first for a clean demo (see "Current local environment state").
- **Scoring explained for humans:** `docs/Inclusion_Scoring_Explained.pdf`, which is current. `docs/Inclusion_Platform_Guide.pdf` is Phase 1 only and outdated.
- **Standing rules:** synthetic data only; never print `backend/.env`; the user-visible name is "Inclusion" (internal identifiers unchanged); record any design change with its reason in this file before proceeding; never claim a test passed unless it was run.

## Current state in one paragraph

Phase 1 (Recover & Recognize) is implemented end to end on synthetic data. The FastAPI backend, the deterministic evidence, reconciliation and score engines, the simulated partner adapters, the mock and Gemini extraction paths, the passport snapshots with sharing, and a Next.js UI for merchant, institution and reviewer all work locally on SQLite. The verifications are listed below with their actual results. PostgreSQL has not been run; browser click-through has not been automated (see gaps). **Phase 2 (Grow) is active and its backend, UI and automated acceptance tests are built** (spec: [PHASE_2.md](PHASE_2.md), directive: [PHASE_2_PROMPT.md](PHASE_2_PROMPT.md)). The simulated wallet, missions and rewards with sponsor budgets, savings journeys with matching, recommendations with deterministic fallback, lessons, the sponsor and demo-operator consoles, and the three-tier access separation are in place: a simple user home, a purpose-bound analyst dashboard, and consent-gated partner reports. Phase 1 scores are unchanged. What remains is a manual browser walkthrough (see the "Phase 2" section and gaps). Phase 3 (Empower: richer literacy, voice, opportunities) remains future. The folder is a git repository (branch `master`, one commit `ce0894c inital phase 1`); Phase 2 work is uncommitted until the user asks for a commit.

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

## Current local environment state (checked 2026-12-05 evening; not in git, may differ on your machine)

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

- **No automated browser test.** The UI is verified by build, typecheck and lint plus the HTTP contract smoke test above. A manual click-through in a browser is still worth doing before a demo.
- PostgreSQL path untested (see decision 2).
- Live Gemini validated only with `gemini-3.5-flash-lite` on the synthetic fixtures. Other or paid models are planned later by the user and must be re-validated (`RUN_GEMINI_LIVE=1`).
- Partner attestations: the adapter method `get_partner_attestation` and the `AggregateAttestation` model exist, and document attestations are stored. There is no API route or UI for partner attestations yet.
- No PDF export (printable HTML + JSON only). No Arabic UI; only minimal French terminology.
- If `JWT_SECRET` is unset, a random secret is generated per process, so `uvicorn --reload` logs users out on each reload. Set it in `backend/.env` for development.
- **Duplicate detection ignores import status** (found 2026-12-05 by the user): uploading a file under the mock extractor yields an empty preview, and that file's hash then makes any re-upload (even after switching to Gemini) a "duplicate" until the original batch and document are deleted. Fix idea: treat a file as duplicate only if its earlier batch was `confirmed`, otherwise reuse or replace the unconfirmed document. Not implemented.
- The mock extractor only recognises the 6 bundled fixture files (by SHA-256). Any other document returns an empty "unknown" result; use `EXTRACTION_PROVIDER=gemini` for real scans.
- No merchant settings page; the completeness review lives on the Sources page.
- Fraud and document-forgery detection is rule-based review signalling only; stamp authenticity is never claimed.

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

1. **Manual browser walkthrough of the README "Phase 2 demo"** (then the Phase 1 golden path) on the migrated demo DB; fix any UX issues found, then tick P2-5.
2. Optional: try `RECOMMENDATION_PROVIDER=gemini` with the configured key and record whether suggestions validate or fall back.
3. If a paid Gemini model is chosen: set `GEMINI_MODEL`, run `RUN_GEMINI_LIVE=1 python -m pytest -m live_gemini -q` and the golden path with `EXTRACTION_PROVIDER=gemini`.
4. Optional polish: smoother summary wording when status is "ready" but a non-blocking check remains; collect `reversal_due` on the next incoming credit.
5. Optional: run against Postgres (`docker compose up -d db`, `pip install "psycopg[binary]>=3.2"`, set `DATABASE_URL`, `alembic upgrade head`, run the tests) and record the outcome here.
6. Optional: expose partner attestations (route + UI) as summary-level evidence only.
7. Commit the Phase 2 work when the user asks (all of it is currently uncommitted). Phase 3 remains backlog.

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
