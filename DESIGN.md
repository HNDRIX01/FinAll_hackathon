---
name: Inclusion
description: Everyday money app for financially underserved people in Tunisia. Warm, confident, plain.
colors:
  navy: "#384B70"
  slate-teal: "#507687"
  ivory: "#FCFAEE"
  crimson: "#B8001F"
  crimson-hover: "#9A0019"
  ink: "#2A3550"
  ink-muted: "#5B6680"
  paper: "#FFFEF8"
  line: "#E3DFCC"
  teal-ink: "#3A5B6A"
  sidebar: "#F5F2E2"
  success: "#2E6A4C"
  success-soft: "#E6F0E9"
  warning: "#7C580D"
  warning-soft: "#FBF3DC"
  error: "#902319"
  error-soft: "#FBEDE9"
typography:
  balance:
    fontFamily: "Atkinson Hyperlegible Next, ui-sans-serif, system-ui, sans-serif"
    fontSize: "3.5rem"
    fontWeight: 800
    lineHeight: 1
    letterSpacing: "-0.04em"
  page-title:
    fontFamily: "Atkinson Hyperlegible Next, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.75rem"
    fontWeight: 800
    lineHeight: 1.15
    letterSpacing: "-0.02em"
  section:
    fontFamily: "Atkinson Hyperlegible Next, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.125rem"
    fontWeight: 700
    lineHeight: 1.35
  body:
    fontFamily: "Atkinson Hyperlegible Next, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.5
  small:
    fontFamily: "Atkinson Hyperlegible Next, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: 1.45
rounded:
  control: "12px"
  panel: "16px"
  slab: "22px"
  pill: "9999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "16px"
  lg: "24px"
  xl: "32px"
components:
  button-cta:
    backgroundColor: "{colors.crimson}"
    textColor: "#FFFFFF"
    rounded: "{rounded.control}"
    height: "48px"
    padding: "0 20px"
  button-cta-hover:
    backgroundColor: "{colors.crimson-hover}"
  button-primary:
    backgroundColor: "{colors.navy}"
    textColor: "{colors.ivory}"
    rounded: "{rounded.control}"
    height: "44px"
    padding: "0 16px"
  button-secondary:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.teal-ink}"
    rounded: "{rounded.control}"
    height: "44px"
  input:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    height: "44px"
  wallet-slab:
    backgroundColor: "{colors.navy}"
    textColor: "{colors.ivory}"
    rounded: "{rounded.slab}"
    padding: "20px 28px"
  panel:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.panel}"
    padding: "16px 20px"
---

# Design System: Inclusion

## Overview

Inclusion is an Operate surface for people who may have little formal financial experience and who mostly use a phone. The system's job is to answer three questions at a glance: where am I, what matters now, and what can I do next.

The north star is **the passbook**. The wallet is one recognizable navy object holding:
- the account label
- the amount in dinars
- savings and reward points, kept visibly apart
- Send money, the screen's single crimson action

A perforated stub below it carries the one next step. Everything else is quiet. Working screens use readable labels, aligned amounts and divided lists on an ivory canvas, not grids of identical cards.

## Colors

The four brand tokens are fixed. Every other colour is derived from them for a specific role.

### Primary
- **Navy** `#384B70`: headings, navigation, the wallet slab, the default (navy-filled) button, focus rings. Ivory text on navy measures 8.3:1.
- **Crimson** `#B8001F`: one primary action per screen (Send money, Confirm and send, Start saving when it is the only goal action, Approve and share, Sign in), the active bottom-tab marker, and the wordmark tile. Never decoration, and never an error.

### Secondary
- **Slate-teal** `#507687`: secondary buttons (outline), chips, the Financial progress panel tint, points, links. When used as small text it darkens to **teal-ink** `#3A5B6A` (6.4:1 on ivory).

### Neutral
- **Ivory** `#FCFAEE`: the canvas.
- **Paper** `#FFFEF8`: raised surfaces.
- **Line** `#E3DFCC`: dividers.
- **Sidebar** `#F5F2E2`: the second neutral layer.
- **Ink** `#2A3550`: body text (11:1).
- **Ink-muted** `#5B6680`: secondary text (5.6:1).

### Named Rules
- **One crimson per screen.** If two things look primary, one is navy.
- **Errors are brick, not crimson.** Errors use `#902319` on `#FBEDE9`, always with an alert icon and the word "Problem:".
- **States speak.** Success, warning and error always carry an icon and words, never colour alone.
- **Tailwind scales are remapped**, in `frontend/app/globals.css` under `@theme`. This lets every page inherit the brand without per-file rewrites:

  | Tailwind scale | Maps to |
  |---|---|
  | slate | navy-tinted neutrals |
  | emerald | slate-teal |
  | blue | navy |
  | amber | ochre (warning) |
  | red | brick (errors) |
  | violet | plum (verification) |

  New code should prefer the semantic names: `navy`, `crimson`, `ink`, `paper`, `line`, `teal-ink`, `success`.

## Typography

There is one family: **Atkinson Hyperlegible Next**. It is self-hosted as a variable font (200–800) in `frontend/public/fonts`, with no CDN. It was chosen because it distinguishes similar characters (1/l/I, 0/O), which matters for money and for readers with limited reading confidence.

### Hierarchy
- **Balance:** 3.5rem (4.5rem from `sm`), weight 800, tracking −0.04em, tabular numerals. It is used only inside the wallet slab.
- **Page title:** 1.75–2rem, weight 800.
- **Section:** 1.125rem, weight 700.
- **Body:** 1rem, line height 1.5.
- **Small:** 0.9375rem, the smallest running text. 0.8125rem is reserved for badges and tab labels.

### Named Rules
- **Amounts are tabular.** Use the `.amount` class (`tabular-nums`) and `money()` / `tnd()` from `lib/format.ts`. Write amounts in English, for example `1,234.500 DT`, or `25 DT` on everyday screens. Always use "DT"; never write `TND` in the UI.
- **Points never wear a currency.** Points always have a star and "pts" (the `Points` component).
- No all-caps labels and no eyebrow labels above headings.

## Layout

- **Phones (below `lg`):**
  - a 56 px top bar holding the wordmark, the "Simulated money" tag and the account button; it wraps at large text sizes
  - a fixed 64 px bottom tab bar (Home, Pay, Save, Missions, History) with safe-area padding. Financial progress, rewards and the detailed pages are one tap away from Home, History and My account, never extra tabs
  - form actions sit in a sticky bar above the tab bar
- **Desktop (`lg` and up):** a 15.5rem sidebar, with content up to 72rem. Home and the everyday screens use a 12-column split: the main task in 7 columns, supporting information in 5.
- Grid children may shrink (`.grid > * { min-width: 0 }`), and wide tables scroll inside their own wrapper. No page scrolls sideways at 390 px or at 200% text.

## Elevation & Depth

The system is mostly flat, separated by lines and tints. Two shadows exist: the wallet slab (`0 12px 32px -18px rgba(42,53,80,.55)`) and the sign-in panel. The active Pay tab gets a 1 px lift.

## Shapes

- 12 px: controls.
- 16 px: panels and lists.
- 22 px: the wallet slab and sign-in panel.
- Fully round: chips, tags and the mission and balance pills.
- The perforation (a row of punched half-circles) appears only where the slab joins its next-step stub.

## Components

- **Buttons** (`buttonCls` / `Button` / `ButtonLink` in `components/ui.tsx`). Variants:
  - `cta`: crimson, the single primary action.
  - `primary`: navy.
  - `secondary`: teal outline on paper.
  - `quiet`: a text link.
  - `danger`: brick outline.

  Sizes are sm (36 px), md (44 px) and lg (48 px). Submit buttons stay enabled and validate on submit.
- **Inputs:** 44 px high, paper background, navy border on focus, `aria-invalid` turns the border brick. `Field` renders the label, a hint, or an inline error with an icon.
- **Navigation:** sidebar rows with icon and label (active row is navy-filled); bottom tabs with an icon, a label and a crimson top marker when active.
- **Lists:** divided rows inside one paper panel, each row with an icon disc, name, a muted line and a right-aligned amount.
- **Feedback:**
  - `ErrorBox` (role alert, "Problem:" with a recovery action)
  - `Notice` (tinted, with an icon)
  - success lines (role status, check icon)
  - `EmptyState` (dashed outline, icon, title, next action)
  - `Loading` (skeleton plus a polite status)
- **Everyday records** (2026-12-06):
  - **History rows:** an icon disc by type, the counterparty or title, a muted line, a status in words with an icon, and the amount signed for money in and out. Invoices are unsigned and marked "Bill"; they are never shown as money out. Rows are grouped under month headings. The "New" pill marks records just saved.
  - **Upload area:** a dashed paper panel holding the only crimson action (Choose a file), with Take a photo on touch devices and three short reassurance lines. Reading shows three staged steps (done, now, next) and a Cancel button.
  - **Review form:** plain questions as labels ("Who is the supplier?", "Has it been paid?"). Each field carries its own missing or "please check" message. Secondary fields sit under "More details". One crimson Confirm and save, plus a quiet "Remove this upload".
  - **Record detail:** a large signed amount, a payment or payout block, a details list, a verification panel in words (shield, check, clock or alert), sources with Open original, and "Something wrong?".
  - **Sub-pages** show a back link ("‹ History") above the title.
- **Phase 3 screens** (2026-12-06):
  - **Recording page:** one large crimson round microphone button (the screen's only crimson element), a large tabular timer while recording, a navy Stop button, replay through the native `<audio>` element, and a quiet Cancel.
  - **Voice review cards:** amber questions box first, then plain fields. A card waiting for an answer gets an amber border; an excluded card is dashed. One crimson Confirm.
  - **Daily lesson card:** the lesson text on an emerald tint, the question as a heading, three large radio cards (2 px borders; success green or amber after grading), feedback in words with an icon.
  - **Language switch:** a pill group with Français and تونسي, `aria-pressed`. Arabic uses the system Arabic faces with line height 1.7, and amounts stay LTR.
- **Signature components:**
  - the wallet slab with its stub (Home)
  - the three-step send flow with its review table (Pay)
  - the milestone row of 1, 3, 6 and 12 months (Save)
  - the navy rewards slab (Rewards), linked from a compact navy card on Missions
- **Icons:** authored 24 px line icons in `components/Icon.tsx`, at stroke 1.75. No emoji or Unicode glyphs as icons.

## Do's and Don'ts

- **Do** put recipient, amount, currency, fee, total and the simulation notice together before any money is confirmed.
- **Do** give every empty state a next action, and every error a recovery.
- **Do** move focus to the new step, error or result after an action.
- **Don't** add a second crimson element to a screen.
- **Don't** show the score, confidence percentages or charts on everyday screens. They live in "My detailed report" and the analyst area.
- **Don't** show points in DT, or money without its currency.
- **Don't** animate layout properties. Motion is 150–220 ms colour and opacity changes, plus the single `settle-in` reveal of a result. Reduced motion disables all of it.
