# Product

<!-- impeccable:product-schema 1 -->

> Written 2026-12-05 from the repository docs (README.md, PHASE_2.md, PROGRESS.md) and the redesign brief. The user asked the agent to choose the design direction, so no interview was held. Facts marked *(inferred)* come from those documents, not from a direct answer.

## Platform

web

## Users

- **Primary:** financially underserved people and very small businesses in Tunisia: shopkeepers, artisans, online sellers, farmers. They have little formal credit history, and many have limited financial literacy. Their everyday jobs are paying a shop or a person, receiving money, putting a little aside, and seeing whether their history is becoming useful. First-time users must understand what they can do without a tutorial; returning users go straight to a payment. *(inferred from README "Why Inclusion exists" and PHASE_2.md section 2)*
- **Secondary, separate areas:**
  - financial analysts (purpose-bound detailed view)
  - partner institutions (consent-gated reports)
  - sponsors (campaign budgets and aggregate metrics)
  - a demo operator (demo clock and scenarios)
  - an operator reviewer (evidence review queue)

## Product Purpose

Inclusion is an independent, all-in-one financial inclusion platform. It helps people take part in digital finance, build healthy money habits (payments, savings, missions, short lessons), recover their economic history, and share a complementary financial assessment with an authorised institution only when they choose. Success means a first payment, repeated use, savings kept, and a documented history the person controls.

## Positioning

Inclusion turns records people already have (courier payouts, supplier invoices, ledgers, in-app payments) into a verified history, and keeps that history the person's own. The person sees a simple progress picture. Analysts see the full assessment only through an audited case. Partners see it only after explicit, scoped, time-limited consent. Rewards never change the assessment.

## Operating Context

- Phone first: everyday tasks happen on small screens, often in a shop between customers. *(inferred)*
- Desktop for the analyst, partner, sponsor and operator areas.
- Everything is a synthetic demo: simulated wallet, money, partners, sponsors and time. No real money moves, and this must be said where a person makes a money decision.

## Capabilities and Constraints

- Ordinary user:
  - Pay (send to registered shops and people, receive, history, receipts, refunds of incoming sales); transfers have no fee.
  - Save (goals, deposits, withdrawals at any time, milestones, sponsor match).
  - Missions and rewards: points are not money and never affect the assessment.
  - Learn: short lessons with quizzes.
  - Financial progress: at most three plain indicators and one next step, plus partner consent decisions.
  - Profile and own records: uploads, transactions, corrections, the detailed report, snapshots and sharing.
- Amounts are Tunisian dinars, stored as integer millimes (1 DT = 1,000 millimes).
- The UI language is English, with minimal French terms. Arabic is not implemented.
- Stack (existing): Next.js 16.5 static client routes, Tailwind 4, FastAPI backend. Routes, API contracts, data and financial calculations must be preserved.

## Brand Commitments

- Product name: **Inclusion** (working name, formerly BASMA). Internal identifiers stay unchanged.
- Colour tokens are fixed by the redesign brief:

  | Token | Value | Role |
  |---|---|---|
  | `--color-navy` | `#384B70` | Headings, navigation, primary text, anchors |
  | `--color-slate-teal` | `#507687` | Secondary interactions, supporting surfaces |
  | `--color-ivory` | `#FCFAEE` | Main canvas; text on dark fills |
  | `--color-crimson` | `#B8001F` | One primary action, or a small brand accent |

- Voice: warm, confident, plain. Familiar verbs (send, receive, save, join). No jargon on everyday screens.

## Evidence on Hand

- Synthetic demo personas and data are seeded by `backend/scripts/seed_demo.py`. The main persona is Boutique Yasmine (online shop).
- There are no real users, testimonials, partners or outcomes. Never fabricate them; label demo data as simulated.

## Product Principles

1. Everyday first: the next useful money action is always one tap away.
2. Plain language before precision: details appear when they become relevant, and the full report stays reachable.
3. Money, points and the assessment are visibly different things.
4. Nothing about a person's history leaves without their explicit, scoped consent.
5. Honest simulation: every money decision says that no real money moves.

## Accessibility & Inclusion

- Readers with limited financial literacy, and possibly limited reading confidence: short sentences, familiar verbs, highly legible numerals, and states given in words, not colour alone.
- WCAG 2.2 AA contrast, touch targets of at least 44 px for primary controls, full keyboard use, respect for reduced motion, and layouts that survive 200% text size. *(inferred standard)*
