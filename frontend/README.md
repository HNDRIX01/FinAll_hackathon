# Inclusion frontend (Next.js 16.5)

Role-separated UI for the Phase 1 + Phase 2 synthetic demo: a deliberately simple everyday-user app (wallet, savings, missions, rewards, a compact Financial Progress card), plus separate analyst, partner institution, sponsor, demo-operator and reviewer areas. Product, policy and full setup: see the root [README.md](../README.md), [SKILLS.md](../SKILLS.md) (section 12) and [PROGRESS.md](../PROGRESS.md).

## Run

```bash
npm install
npm run dev          # http://localhost:3000 (backend must run on http://localhost:8000)
npm run build        # production build + TypeScript check
npm run lint         # ESLint
```

The API base URL defaults to `http://localhost:8000/api/v1`. Override it at build/dev time with `NEXT_PUBLIC_API_URL`. The backend's `CORS_ORIGINS` must include the frontend origin.

## Routes

| Route | Role | What it does |
|---|---|---|
| `/` | all | Demo sign-in (11 synthetic accounts, password `demo1234`); redirects to the role's home (`ROLE_HOME` in `lib/api.ts`) |
| `/merchant` | ordinary user | **Home**: wallet balance (spendable, savings, points shown separately), Send / Receive / Save, active missions, rewards, compact Financial Progress card (≤ 3 plain indicators, one next step; no score or percentages) |
| `/merchant/pay` | ordinary user | Send (registered recipient → amount → confirm → receipt with mission outcome; one idempotency key per payment), receive (Inclusion ID, optional amount), history with receipts and refunds of incoming sales |
| `/merchant/save` | ordinary user | Savings goals (affordability confirmation, suggested amounts), deposit/withdraw any time, pause/resume, optional sponsor match, month-by-month progress and bonuses |
| `/merchant/missions` | ordinary user | Missions with plain terms, join, progress and reward state; personalised suggestions (deterministic or validated AI); rewards summary and history |
| `/merchant/learn` | ordinary user | Short lessons with quizzes; points once per lesson; never affects the assessment |
| `/merchant/progress` | ordinary user | Financial Progress in plain language, links to own records and detailed report, partner access requests (approve with narrowed scope, decline, revoke) |
| `/merchant/profile` | ordinary user | Account details and reference, links to uploads/connections, all recorded transactions and the detailed report |
| `/merchant/report` | ordinary user (secondary) | **My detailed report**: the full Phase 1 analytics for the owner (score, evidence, coverage, monthly history, obligations) |
| `/merchant/sources` | ordinary user | Phase 1: simulated partner connectors, uploads, import review, completeness review and recurring obligations |
| `/merchant/transactions` | ordinary user | Phase 1: canonical history with provenance, simulated in-app payments, manual entries |
| `/merchant/reviews` | ordinary user | Phase 1: own review flags (keep existing / exclude / dismiss) |
| `/merchant/passport` | ordinary user | Phase 1 snapshots, share with a **verified** institution choosing scope items, revoke, HTML report, JSON download |
| `/analyst` | analyst | Open a purpose-bound case (applicant reference, purpose, justification, ≤ 8 h), then the full Phase 1 dashboard, flags, imports, coverage, snapshots, grants, requests and audit trail for that case only |
| `/institution` | institution | Request an applicant's report (purpose, scope, duration), track requests, open approved scope-filtered reports and HTML exports; shares the user started |
| `/sponsor` | sponsor | Own campaigns: create (draft), activate, pause, budget (reserved/issued/released) and aggregate metrics only |
| `/demo` | demo_admin | Demo clock (+1 day / +1 month), incoming customer or friend payment, shop refund, top-up (demo funds, not income) |
| `/reviewer` | reviewer | Phase 1 review queue across merchants with all actions |

## Implementation notes

- Next.js 16.5 with `cacheComponents`. Every route is a static client page. Data is fetched in effects through `lib/api.ts`, and selection lives in component state rather than in URL params. This avoids the request-time APIs (`useSearchParams`, `usePathname`, dynamic params) and `Date`/`Math.random` during render, which this Next version rejects outside Suspense. Read `node_modules/next/dist/docs/` before changing routing (see `AGENTS.md`).
- The bearer token is kept in `sessionStorage`. This is acceptable for the demo only; identity and roles are always enforced by the backend.
- Money arrives as integer millimes and is formatted by `lib/format.ts`. The UI never computes scores, confidence, rewards or eligibility; it only displays API output. Hiding a link is never the access control: every page's data comes from role-checked endpoints.
- Value-moving requests (`/wallet/transfers`, refunds, savings deposit/withdraw, demo scenarios) go through `postIdem`, which sends an `Idempotency-Key`; the Pay page keeps one key per confirmed payment so a retry can never pay twice.
- Charts (Recharts) use a validated three-colour palette on a light surface, with a single TND axis, a legend and a table view. There is no dark theme.
