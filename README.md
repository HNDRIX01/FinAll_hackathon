# Inclusion (working name, formerly BASMA | بصمة)

**Recover the past. Recognize the present. Build the future.**

> FinALL hackathon — finance for all. This repository describes an independent financial inclusion platform for Tunisia. "Inclusion" is a working name (the product was first called BASMA). Phase 1 is implemented as a **synthetic demo**: partners, in-app payments, merchants and institutions are simulated. No real integration exists, and no score or confidence value has been validated against real outcomes. See [PROGRESS.md](PROGRESS.md) for what was actually verified and the known gaps.

## Run locally (Phase 1 synthetic demo)

Tested on Windows with Python 3.12.10, Node.js 24.21 and npm 11.19, using SQLite. PostgreSQL is optional and untested (see below).

**Backend** (from `backend/`):

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      macOS/Linux: source .venv/bin/activate
pip install -r requirements.lock.txt        # exact tested versions, incl. pytest/ruff/httpx
# create backend/.env from ../.env.example if you do not have one; set JWT_SECRET so logins survive --reload
alembic upgrade head                        # creates backend/inclusion_demo.db
python scripts/seed_demo.py                 # demo accounts; Merchant A starts EMPTY for the golden path
#   python scripts/seed_demo.py --golden    # alternative: also runs the whole golden path for Merchant A
uvicorn app.main:app --reload --port 8000   # API http://localhost:8000/api/v1 · OpenAPI docs http://localhost:8000/docs
```

Seeding is idempotent. To reset, stop the server, delete `backend/inclusion_demo.db` and `backend/storage/`, then run `alembic upgrade head` and the seed again. The synthetic fixtures are committed; `python scripts/generate_fixtures.py` regenerates them deterministically.

**Frontend** (from `frontend/`): `npm install`, then `npm run dev` and open http://localhost:3000. Set `NEXT_PUBLIC_API_URL` if the API is not at `http://localhost:8000/api/v1`.

**Demo accounts** (password `demo1234` for all, synthetic): `merchant.a@demo.inclusion.test` (online boutique, golden path, starts empty), `merchant.b@…` (other tenant, for isolation), `merchant.c@…` (self-reported only), `farmer.d@…` (seasonal olive farmer), `institution.a@…` (bank), `institution.b@…` (microfinance), `reviewer@demo.inclusion.test` (operator reviewer). All use the `@demo.inclusion.test` domain.

**Golden path in the UI** (demo files are in `backend/fixtures/uploads/`):
1. Sign in as Merchant A. The dashboard shows an empty passport: the score is *unavailable*, not zero.
2. *Sources*: grant consent and *Retrieve & preview* for the simulated courier and the FST supplier, then confirm each import.
3. Upload `supplier_export_ges_….csv` as a supplier export, `stamped_invoice_….png` and `handwritten_ledger_2026-10.png` as scanned documents (tick "reviewed", then confirm), and `delivery_export_sdx_overlap_….csv` as a courier export. That last one is corroborated and nothing is created twice. Then upload `invoice_copy_mismatch_….pdf`, which creates a conflict, and upload it again, which is detected as a duplicate. Save the completeness review.
4. *Transactions*: simulate a settled app payment (100% source confidence) and a pending one (excluded until its callback).
5. *Reviews*: the conflict is shown side by side. A merchant cannot accept its own higher figure. Sign in as the reviewer and resolve it with *Keep existing* and a reason.
6. Dashboard: the score becomes complete. Evidence reliability and verified coverage are shown in a separate panel.
7. *Passport*: generate a snapshot and share it with Institution A. Sign in as Institution A to view the same snapshot (same SHA-256). Revoke it as the merchant: the institution's access is now denied. Institution B never sees it.

The synthetic history covers **2024-12-01 → 2026-11-30**. The default assessment window is the last 12 complete calendar months before today. If you run the demo after November 2027, set the period to 2025-12-01 → 2026-11-30 on the dashboard and passport pages.

**Document extraction.** The default `EXTRACTION_PROVIDER=mock` is offline and deterministic, works only for the bundled synthetic fixtures, and is labelled "MOCK extraction" in the UI. For live Gemini, set `EXTRACTION_PROVIDER=gemini`, `GEMINI_API_KEY` and `GEMINI_MODEL` in `backend/.env` (never commit it), then restart. Upload synthetic documents only. Live check: `RUN_GEMINI_LIVE=1 python -m pytest -m live_gemini -q` (validated with `gemini-3.5-flash-lite`; re-validate any other model).

**Tests and checks:** in `backend/`, run `python -m pytest -q` and `python -m ruff check .`. In `frontend/`, run `npm run build` and `npm run lint`.

**PostgreSQL (untested):** run `docker compose up -d db` at the repo root and `pip install "psycopg[binary]>=3.2"`, set `DATABASE_URL=postgresql+psycopg://inclusion:inclusion@localhost:5432/inclusion`, then run `alembic upgrade head` and the seed. Record the outcome in PROGRESS.md.

## 1. Why Inclusion exists

Many economically active Tunisians lack a conventional financial history. Cash payments, informal economic activity, weak financial literacy, limited digital adoption and fragmented records make it difficult for financing providers to understand their activity. A lack of documentation is not the same as a lack of repayment capacity. A merchant with years of cash-on-delivery sales, a farmer with seasonal harvest sales, or an artisan with paper records may have substantial evidence outside the banking system.

Inclusion converts authorized existing evidence into a portable financial passport and helps users build their future financial history. It serves online merchants, small shops, artisans, farmers and eventually other underserved individuals. The initial vertical is a small online merchant with cash-on-delivery and supplier activity; architecture is extensible to other sectors.

Inclusion is not a lender, bank, wallet provider or replacement for a lender's underwriting. It provides supplementary financial indicators, a transparent support score, evidence quality measures and source-backed reports. Institutions make their own decisions using their existing processes. No approval or repayment guarantee. BIAT, Kashy, Finlogik and other institutions are potential partners, not exclusive dependencies or confirmed integrations. No sponsor-specific architecture. The user controls authorized sharing with a chosen institution.

## 2. Product roadmap and scope

| Pillar | Development priority | Scope |
|---|---:|---|
| Recover & Recognize | 60% | Historical data ingestion, in-app financial activity, normalization, evidence verification, anomaly detection, financial analytics, complementary score, portable passport and institution interface |
| Grow | 25% | Advanced rewards, savings and digital-payment missions, merchant adoption, retention |
| Empower | 15% | Financial literacy, Tunisian-language assistance, accessible accounting, relevant financial opportunities |

**Implement only the first pillar now.** The percentages are product effort priorities, not score weights. Create domain boundaries for future modules; do not implement reward payments, lending, real payment rails, or real commercial integrations unless specifically instructed later.

Future Grow: personalized goals adapted to income and seasonality, e.g. save 20 TND if affordable, pay an existing utility bill digitally, maintain records, complete a savings plan, accept genuine merchant payments. Rewards could include capped sponsor-funded cashback, fee reductions, vouchers or education. Never reward spending for its own sake, artificial transfers, debt acquisition or repeated split transactions. Prevent collusion, duplicates and abuse; use budgets, eligibility and settled event ids. Mission participation or literacy quizzes are not creditworthiness features. Genuine resulting financial activity can be evaluated independently.

Future Empower: Arabic/Tunisian dialect and French financial education at the point of need; explain cash flow, saving, fees, borrowing and repayment; voice-to-ledger entry (self-reported until verified); merchant budgeting; financial-health improvement suggestions. Inclusive onboarding and low-complexity UX. Avoid shaming users or equating literacy with creditworthiness.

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

Merchant sees source connections, upload preview/review, transactions, source quality, disputed records, financial dashboard and score explanation. Passport snapshot includes user/merchant identifier, sector, time period, generated timestamp, score version, score/status, subscores, confidence, verified coverage, revenue/expenses/cash flow, existing known obligations, period/source coverage, exclusions, review status and explainable recommendation limited to further assessment, missing data or potential concerns. Example: "Documented commercial activity is available for institutional review. Confirm outstanding obligations and affordability." Never generate approval/denial or false verification claims. Provide downloadable JSON/printable HTML report initially; PDF export optional. Keep access to originals controlled; don't embed private customer data.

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
