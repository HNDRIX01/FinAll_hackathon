# Inclusion (working name, formerly BASMA) — Project state

Last updated: 2026-12-05.

## Current state in one paragraph

Phase 1 (Recover & Recognize) is implemented end to end on synthetic data. The FastAPI backend, the deterministic evidence, reconciliation and score engines, the simulated partner adapters, the mock and Gemini extraction paths, the passport snapshots with sharing, and a Next.js UI for merchant, institution and reviewer all work locally on SQLite. The verifications are listed below with their actual results. PostgreSQL has not been run; browser click-through has not been automated (see gaps). Phases 2 and 3 (Grow, Empower) are documented only. The project folder is **not a git repository**: nothing has been committed.

## Milestones

- [x] **M0 — Bootstrap and health check.** `backend/` (FastAPI, Pydantic v2, SQLAlchemy 2 sync, Alembic) and `frontend/` (Next.js 16.5, TypeScript, Tailwind 4, Recharts). Pinned deps (`backend/pyproject.toml`, `backend/requirements.lock.txt`, `frontend/package-lock.json`), `.env.example`, `.gitignore`, `GET /api/v1/health`, Alembic migration `0001`.
- [x] **M1 — Models, auth, consent, simulated native payments.** Demo users with PBKDF2 hashes, JWT, roles merchant/institution/reviewer, owner checks, audit log, consents, partner registry, canonical events. Payment simulator: idempotency keys (same key + different payload → 409), pending/settled/failed, idempotent callbacks, refunds ≤ original, own-account transfers not counted as sales, split-transaction flag.
- [x] **M2 — Imports and AI extraction.** Private storage with magic-byte sniffing, size/page limits and SHA-256; CSV/XLSX deterministic parsers with per-row errors; mock extractor plus Gemini adapter (strict Pydantic); preview → correct/exclude → confirm (documents need `reviewed=true`); cancel; duplicate file detection; self-reported ledger entries.
- [x] **M3 — Partner adapters, reconciliation, evidence engine.** Read-only mock courier (`mock-delivery-sdx`) and supplier (`mock-supplier-fst`) adapters with consent checks (owner, partner, scope, range, expiry, revocation), pagination, rejected-record reporting and unavailability. `mock-supplier-ges` is export-only (CSV upload). Evidence policy v1 tiers and penalties; cross-source corroboration without double counting; conflicts quarantined with side-by-side values; 12 deterministic anomaly rules; review actions with reasons and audit.
- [x] **M4 — Analytics and complementary score.** Pure functions (`app/services/analytics/engine.py`) for monthly cash/accrual views, obligations, evidence metrics and the 35/25/20/20 score, with explicit statuses and null-not-zero handling. Seasonal profile shows a descriptive pattern only.
- [x] **M5 — Passport, sharing, institution UI, golden path.** Immutable versioned snapshots (SHA-256), grants (≤180 days), revocation, institution portal, printable HTML report and JSON export, full UI.
- [ ] Phase 2 — Grow (rewards and adoption): deferred, not started.
- [ ] Phase 3 — Empower (literacy and accessible accounting): deferred, not started.

## Verified commands and outcomes

All runs used synthetic data only.

| Command (working dir) | Result |
|---|---|
| `python -m pytest -q` (backend) | **80 passed, 2 skipped**. The 2 skips are the live Gemini tests, which are skipped by default. Re-run 2026-12-05 after the last backend change. |
| `RUN_GEMINI_LIVE=1 python -m pytest -m live_gemini -q` (backend) | **2 passed** with `GEMINI_MODEL=gemini-3.5-flash-lite`, run earlier in this session with the user's key in `backend/.env` |
| `python -m ruff check .` (backend) | All checks passed (2026-12-05, after fixing alembic import classification) |
| `alembic check` (inside `test_alembic_migration_matches_models`) | No new upgrade operations: the migration matches the models |
| `npm run build` (frontend) | Compiled; TypeScript passed; 9 static routes (`/`, `/merchant`, `/merchant/sources`, `/merchant/transactions`, `/merchant/reviews`, `/merchant/passport`, `/institution`, `/reviewer`, `/_not-found`) |
| `npm run lint` (frontend) | No problems |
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
12. **Default assessment window:** the last 12 complete calendar months relative to today. The synthetic data ends 2026-11-30, so after 2027-11 the default window will be mostly empty; pick the period explicitly (dashboard and passport pages have period inputs).
13. **Frontend:** static client routes with client-side fetching (Next 16.5 `cacheComponents` rejects request-time APIs outside Suspense); demo token in `sessionStorage`; light theme only (chart palette validated for the light surface); no Google fonts (offline-friendly).
14. **Passwords:** stdlib PBKDF2-SHA256 (240k iterations), with no extra dependency.
15. **Ruff:** `alembic` declared `known-third-party`, because the local `backend/alembic/` folder otherwise makes import sorting unstable.

Policy values are unchanged from README: tiers 100/95/90/75/70/45/30, penalties 10/15/10, score weights 35/25/20/20, 25% margin → C = 100, 24 months → B = 100, minimum 3 due obligations, ≥ 50% verified coverage for a complete status.

## Current local environment state (2026-12-05; not in git, may differ on your machine)

- `backend/inclusion_demo.db` already contains the full golden-path run for Merchant A (about 2,080 events, one snapshot v1, score 88.6), so Merchant A no longer starts empty. To demo from scratch: stop the backend, delete `backend/inclusion_demo.db` and `backend/storage/`, then `alembic upgrade head` and `python scripts/seed_demo.py`.
- `backend/.env` holds a Gemini key and `GEMINI_MODEL=gemini-3.5-flash-lite` (git-ignored, never print it). `EXTRACTION_PROVIDER` is still the default `mock` there unless the user changed it, which is why uploading a non-fixture document gave an empty preview.
- An experimental upload of `invoice.png` (imports #18 and #19) was deleted at the user's request.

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

## Next actions

1. Manual browser click-through of the golden path (commands in README "Run locally"). Fix any UX issues found.
2. If a paid Gemini model is chosen: set `GEMINI_MODEL`, run `RUN_GEMINI_LIVE=1 python -m pytest -m live_gemini -q` and the golden path with `EXTRACTION_PROVIDER=gemini`.
3. Optional: run against Postgres (`docker compose up -d db`, `pip install "psycopg[binary]>=3.2"`, set `DATABASE_URL`, `alembic upgrade head`, run the tests) and record the outcome here.
4. Optional: expose partner attestations (route + UI) as summary-level evidence only.
5. Then stop: Phase 2 and 3 remain backlog unless explicitly requested.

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
