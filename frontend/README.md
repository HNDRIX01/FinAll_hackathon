# Inclusion frontend (Next.js 16.5)

Merchant, institution and reviewer UI for the Phase 1 synthetic demo. Product, policy and full setup: see the root [README.md](../README.md), [SKILLS.md](../SKILLS.md) and [PROGRESS.md](../PROGRESS.md).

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
| `/` | all | Demo sign-in (synthetic accounts, password `demo1234`), product summary and roadmap |
| `/merchant` | merchant | Dashboard: score and evidence reliability in separate panels, monthly history chart and table, obligations, record states |
| `/merchant/sources` | merchant | Simulated partner connectors (consent → retrieve → preview → confirm), file upload (CSV/XLSX/PDF/image), import review wizard (edit/exclude rows, document review), completeness review and recurring obligations, import history |
| `/merchant/transactions` | merchant | Canonical history with filters and paging, evidence provenance per transaction, simulated in-app payments (pending → callback), manual self-reported entries |
| `/merchant/reviews` | merchant | Own review flags; merchant decisions limited to keep existing / exclude / dismiss |
| `/merchant/passport` | merchant | Generate immutable snapshots, share with an institution (purpose and expiry), revoke, printable HTML report, JSON download |
| `/institution` | institution | Passports shared with this institution, grant state, snapshot detail and report |
| `/reviewer` | reviewer | Review queue across merchants with all actions |

## Implementation notes

- Next.js 16.5 with `cacheComponents`. Every route is a static client page. Data is fetched in effects through `lib/api.ts`, and selection lives in component state rather than in URL params. This avoids the request-time APIs (`useSearchParams`, `usePathname`, dynamic params) and `Date`/`Math.random` during render, which this Next version rejects outside Suspense. Read `node_modules/next/dist/docs/` before changing routing (see `AGENTS.md`).
- The bearer token is kept in `sessionStorage`. This is acceptable for the demo only; identity and roles are always enforced by the backend.
- Money arrives as integer millimes and is formatted by `lib/format.ts`. The UI never computes scores or confidence; it only displays API output.
- Charts (Recharts) use a validated three-colour palette on a light surface, with a single TND axis, a legend and a table view. There is no dark theme.
