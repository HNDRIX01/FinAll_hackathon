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
| `/merchant` | ordinary user | **Home**: the wallet slab (what you can spend; savings and points kept apart; crimson Send money; Receive and Save), a stub with one next step, recent activity ("See all" opens History), at most two missions for you, compact Financial progress (≤ 3 plain indicators; no score or percentages) |
| `/merchant/pay` | ordinary user | Tabs: Send (who → how much → review with amount, currency, "No fee", total and the simulation notice → "Sent" with mission outcome and a payment-safety lesson link; one idempotency key per reviewed payment), Receive (Inclusion ID with copy, optional amount), Recent (wallet receipts, refunds of incoming sales). `#receive` / `#recent` open those tabs; the old `#history` opens Recent |
| `/merchant/save` | ordinary user | Savings goals (affordability confirmation, suggested amounts), deposit/withdraw any time, pause/resume, optional sponsor match, month-by-month progress and bonuses |
| `/merchant/missions` | ordinary user | Mission catalog: what to do, why it helps, progress, what you gain, join; personalised suggestions (deterministic or validated AI); a link card to Rewards |
| `/merchant/learn` | ordinary user | **30-day challenge** (FR / تونسي, RTL): terms and funding status before starting; progress, badges, today's lesson and question (three options, hint and retry after a wrong answer, +10 points when correct); done-for-today and finished states with the simulated 5 DT reward status; link to practice; the 3 earlier English lessons under "Other lessons" (anchors such as `#saving_safely` still work) |
| `/merchant/learn/practice` | ordinary user | Practice any of the 30 lessons; graded by the server; no points or reward |
| `/merchant/rewards` | ordinary user | Rewards: points, cash rewards paid or on hold, badges, reward history (moved out of Missions) |
| `/merchant/progress` | ordinary user (secondary) | Financial progress in plain language, "How is this worked out?", links to own records and detailed report, partner access requests (approve with narrowed scope, decline, revoke). Reached from Home, History and My account (not a tab) |
| `/merchant/records` | ordinary user | **History**: everything recorded, grouped by month, newest first (wallet payments, courier payouts with parcels folded in, invoices with paid/partly paid/not paid, expenses, sales, savings moves). Filters All / Money in / Money out / Bills and documents / Savings; search and dates on request. Primary action: Add a document. `#added-<import>` shows what was just saved |
| `/merchant/records/add` | ordinary user | **Add a document**: upload area only (choose a file, take a photo on touch devices, drop a file); type detected by the backend (`source_kind=auto`); staged reading messages, cancel, retry, plain errors; a secondary "type a cash sale or expense" form |
| `/merchant/records/review` | ordinary user | **Check what we read** `#<import>`: plain questions for the detected type (invoice: supplier, amount, issued, paid / partly paid / not paid with paid date and amount, more details; receipt; notebook lines with leave out; exports and partner records as a summary with every line on request). Unsaved corrections kept per import; Confirm and save applies corrections, then confirms once. Without an id: uploads waiting for a check |
| `/merchant/records/item` | ordinary user | **Record** `#<event>`: amount and direction, payment block or payout breakdown, details, verification status in words, sources with Open original, Something wrong? (correction request), technical details link |
| `/merchant/records/new` | ordinary user | **Add activity**: two choices, speak about your activity (`/merchant/voice`) or scan/upload a document (`/merchant/records/add`); typing it, partner connections and recordings waiting for a check are secondary links |
| `/merchant/voice` | ordinary user | **Record my activity** (FR / تونسي, RTL): privacy note, large microphone button, timer (60 s limit), stop/cancel, replay, re-record, send; audio-file upload fallback; staged reading messages with cancel; plain errors for blocked/missing/busy microphone, empty or long clips, unsupported format, AI unavailable or busy |
| `/merchant/voice/review` | ordinary user | **Check your activities** `#<draft>`: one card per activity (description, amount, type, money in/out where needed, paid/unpaid/partial with remaining amount, date with "was it today?", counterparty), plain questions for unclear wording, possible duplicates, which open bill a supplier payment is for; include/remove per card; confirm once with an idempotency key; transcript as secondary detail. Without an id: recordings waiting |
| `/merchant/profile` | ordinary user | **My account**: details and partner reference, sign out, links to every secondary page (progress, rewards, records to check, partner connections, detailed report, snapshots, detailed records) |
| `/merchant/report` | ordinary user (secondary) | **My detailed report**: the full Phase 1 analytics for the owner (score, evidence, coverage, monthly history, obligations) |
| `/merchant/sources` | ordinary user (secondary) | Partner connections (permission, get records → review page) and missing months / regular payments (completeness declaration). Uploads moved to `/merchant/records/add` |
| `/merchant/transactions` | ordinary user (secondary) | **Detailed records**: the technical canonical history with provenance and confidence; `#<id>` preselects a record; demo tools for simulated app payments |
| `/merchant/reviews` | ordinary user | Phase 1: own review flags (keep existing / exclude / dismiss) |
| `/merchant/passport` | ordinary user | Phase 1 snapshots, share with a **verified** institution choosing scope items, revoke, HTML report, JSON download |
| `/analyst` | analyst | Open a purpose-bound case (applicant reference, purpose, justification, ≤ 8 h), then the full Phase 1 dashboard, flags, imports, coverage, snapshots, grants, requests and audit trail for that case only |
| `/institution` | institution | Request an applicant's report (purpose, scope, duration), track requests, open approved scope-filtered reports and HTML exports; shares the user started |
| `/sponsor` | sponsor | Own campaigns: create (draft), activate, pause, budget (reserved/issued/released) and aggregate metrics only |
| `/demo` | demo_admin | Demo clock (+1 day / +1 month), incoming customer or friend payment, shop refund, top-up (demo funds, not income); learning shortcut (set a user to 29 of 30 days, demo mode only) |
| `/reviewer` | reviewer | Phase 1 review queue across merchants with all actions |

## Implementation notes

- Next.js 16.5 with `cacheComponents`. Every route is a static client page. Data is fetched in effects through `lib/api.ts`, and selection lives in component state rather than in URL params. This avoids the request-time APIs (`useSearchParams`, `usePathname`, dynamic params) and `Date`/`Math.random` during render, which this Next version rejects outside Suspense. Read `node_modules/next/dist/docs/` before changing routing (see `AGENTS.md`).
- Design system: [DESIGN.md](../DESIGN.md).
  - Brand tokens and a Tailwind palette remap are in `app/globals.css`.
  - Shared components are in `components/ui.tsx`, icons in `components/Icon.tsx`.
  - The font (Atkinson Hyperlegible Next) is self-hosted in `public/fonts`.
  - Phones get a bottom tab bar (Home, Pay, Save, Missions, Progress); desktop gets a sidebar.
  - Every page passes `title` and `intro` to `Shell`.
- The bearer token is kept in `sessionStorage`. This is acceptable for the demo only; identity and roles are always enforced by the backend.
- Money arrives as integer millimes and is formatted by `lib/format.ts`. The UI never computes scores, confidence, rewards or eligibility; it only displays API output. Hiding a link is never the access control: every page's data comes from role-checked endpoints.
- Value-moving requests (`/wallet/transfers`, refunds, savings deposit/withdraw, demo scenarios) go through `postIdem`, which sends an `Idempotency-Key`; the Pay page keeps one key per confirmed payment so a retry can never pay twice.
- Charts (Recharts) use a validated three-colour palette on a light surface, with a single TND axis, a legend and a table view. There is no dark theme.
