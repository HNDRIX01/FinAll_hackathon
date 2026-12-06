---
version: 1
slug: "frontend-app-merchant-page-tsx"
primary_target: "frontend/app/merchant/page.tsx"
related_targets: ["frontend/app/merchant/pay/page.tsx","frontend/components/Shell.tsx"]
---

# Surface brief: ordinary-user app (Home, Pay and the everyday screens)

Scope: `/merchant` (Home), `/merchant/pay`, the shared app shell, and the everyday screens (Save, Missions, Learn, Financial progress, Profile). Mode: **Operate**, built code-first. The user chose a code-led build with no screenshots, and the brief pins the palette.

Audience and job: a first-time or returning Inclusion user with limited financial literacy, usually on a phone. They check what they can spend, pay a shop or person, receive, save, and see one next step. Constraints: simulated money labelled where decisions happen; no fees exist; points are not money; preserve every route, API call and calculation; English UI.

## Direction contract

THESIS: The wallet is a single object, a navy "passbook" slab. It holds the account label, the amount in dinars, savings and points kept visibly apart, and Send money as the one crimson action, with a perforated stub below it carrying the next step. It refuses the category default of a dashboard grid of equal cards, tracked-caps stat labels and three equal buttons.

OWN-WORLD: ivory canvas (#FCFAEE); navy (#384B70) for ink, the slab and navigation; slate-teal (#507687) for secondary actions, chips, points and supporting panels; crimson (#B8001F) only on the primary action of each screen. Atkinson Hyperlegible Next, self-hosted, carries everything, with heavy tabular numerals on amounts. Lists are divided rows on the canvas, not boxed cards. Points always wear a star mark and the "pts" unit, never "DT". Focus rings are navy, 2 px, offset.

STORY: the visitor sees what they can spend, sees that savings and points are separate from it, and knows the single most useful next step. They send money in three short steps (who, how much, review), with recipient, amount, currency, the "No fee" line and the simulation notice together before Confirm, then a clear "Sent" outcome with what it did for their missions.

FIRST VIEWPORT:
- At 390 px: a 56 px top bar (wordmark, "Simulated money" tag, account), then a one-line greeting, then the slab at full width, with the amount at 56 px/800 and the Send money crimson button full width inside it. The stub's next step starts above the fold. A 64 px bottom tab bar is fixed: Home, Pay, Save, Missions, Progress.
- At 1440 px: a navy-ink sidebar with icon and label rows. The slab and stub fill the left seven columns; Financial progress and missions in progress sit in the right five.

FORM: passbook slab and stub, the brief-pinned unit ("compose the amount, currency, account label, and next action as one recognizable unit"). seed: none (pinned).

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance
