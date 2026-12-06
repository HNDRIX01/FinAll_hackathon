"""Seed configuration for the SIMULATED mission ecosystem (PHASE_2.md section 4).

Values are configurable demo settings with no sponsor commitment. Only missions whose
events exist in the platform are seeded as active; the other PHASE_2.md missions
(BILL_PAYER, HISTORY_RECOVERY, SUPPLIER_RELIABILITY, EMERGENCY_FUND, RECORDKEEPING,
MERCHANT_ADOPTION) are documented as future work, never shown as fake active cards."""

from __future__ import annotations

LEVELS = [(0, "Starter"), (100, "Builder"), (350, "Explorer"), (800, "Achiever")]

SPONSOR = {"name": "Demo Inclusion Sponsor Fund (SYNTHETIC)", "kind": "other"}
SPONSOR_POOL_FUNDING_MILLIMES = 10_000_000  # 10,000 DT aggregate demo budget

CAMPAIGNS = [
    {"code": "DEMO-ONBOARDING", "name": "Digital payments starter (SYNTHETIC)",
     "description": "Rewards first and repeated everyday digital purchases and first customer receipts.",
     "budget_cash_millimes": 3_000_000, "points_budget": 500_000},
    {"code": "DEMO-SAVINGS", "name": "Savings journeys (SYNTHETIC)",
     "description": "Milestone bonuses and a capped 5% match on retained own savings.",
     "budget_cash_millimes": 6_000_000, "points_budget": 100_000},
    {"code": "DEMO-LITERACY", "name": "Learn the basics (SYNTHETIC)",
     "description": "Points for finishing short financial lessons. No cash, no score effect.",
     "budget_cash_millimes": 1_000_000, "points_budget": 200_000},
    {"code": "DEMO-LEARN30", "name": "30-day money challenge (SYNTHETIC)",
     "description": "10 points per daily lesson; a one-time 5 DT simulated sponsor reward after 30 distinct days. "
                    "No score effect, no spending required.",
     "budget_cash_millimes": 500_000, "points_budget": 300_000},
]

MERCHANT_PURCHASE = ["GROCERY", "FOOD", "SUPPLIER"]
EVERYDAY = ["GROCERY", "FOOD"]

TEMPLATES = [
    {"code": "FIRST_PAYMENT", "title": "Make your first digital purchase", "category": "payments",
     "rule": "first_merchant_purchase", "campaign": "DEMO-ONBOARDING",
     "params": {"categories": MERCHANT_PURCHASE, "min_amount_millimes": 5000},
     "reward_points": 50, "reward_cash_millimes": 1000, "cash_hold_hours": 0,
     "period": "lifetime", "auto_enroll": True, "joinable": False,
     "description": "Pay a registered shop at least 5 DT with your Inclusion wallet.",
     "terms": "Active automatically for every user. Counts your first settled purchase of at least 5 DT at a "
              "registered grocery, café or supplier. Transfers to people, top-ups, rewards and savings do not count. "
              "Paid once, right away, if the sponsor budget is funded; taken back if the purchase is refunded. "
              "The 5 DT minimum is a filter, not a suggestion to spend more."},
    {"code": "GROCERY_HABIT", "title": "Grocery habit", "category": "payments",
     "rule": "distinct_day_purchases", "campaign": "DEMO-ONBOARDING",
     "params": {"categories": ["GROCERY"], "target_days": 5, "window_days": 30, "min_amount_millimes": 1000},
     "reward_points": 100, "reward_cash_millimes": 2000, "cash_hold_hours": 24,
     "period": "window", "auto_enroll": False, "joinable": True,
     "description": "Pay for groceries digitally on 5 different days within 30 days.",
     "terms": "Joining starts a 30-day window. Only one grocery purchase per calendar day counts, so splitting a "
              "purchase never helps. Buy only what you already need: spending more earns nothing extra. The cash "
              "part is held for 24 hours, then paid if the purchases were not refunded. Once per 30-day window."},
    {"code": "CASHLESS_START", "title": "Cashless start", "category": "payments",
     "rule": "everyday_purchases", "campaign": "DEMO-ONBOARDING",
     "params": {"categories": EVERYDAY, "target_count": 10, "min_distinct_days": 5, "window_days": 30,
                "min_amount_millimes": 1000},
     "reward_points": 150, "reward_cash_millimes": 2000, "cash_hold_hours": 24,
     "period": "window", "auto_enroll": False, "joinable": True,
     "description": "Make 10 everyday digital purchases on at least 5 different days within 30 days.",
     "terms": "At most one purchase per shop per day counts. Groceries and cafés count; transfers to people, "
              "top-ups, rewards and savings do not. Cash part held 24 hours. Once per 30-day window."},
    {"code": "FIRST_MERCHANT_RECEIPT", "title": "Your first digital sale", "category": "merchant",
     "rule": "first_customer_receipt", "campaign": "DEMO-ONBOARDING",
     "params": {"min_amount_millimes": 1000},
     "reward_points": 50, "reward_cash_millimes": 0, "cash_hold_hours": 0,
     "period": "lifetime", "auto_enroll": True, "joinable": False,
     "description": "Receive your first digital payment from a registered customer for a sale.",
     "terms": "Active automatically for business accounts. Counts the first settled payment from a registered "
              "customer that carries a sale reference. Money from friends or family, top-ups and rewards do not "
              "count. Points only; taken back if the sale is refunded."},
    {"code": "SAVINGS_JOURNEY", "title": "Savings journey", "category": "savings",
     "rule": "savings_journey", "campaign": "DEMO-SAVINGS",
     "params": {"milestones": {"1": 2000, "3": 5000, "6": 8000, "12": 15000}, "max_total_millimes": 30000},
     "reward_points": 0, "reward_cash_millimes": 0, "cash_hold_hours": 0,
     "period": "per_goal", "auto_enroll": False, "joinable": False,
     "description": "Save the monthly amount you chose. Bonuses at 1, 3, 6 and 12 qualifying months.",
     "terms": "Starts when you create a savings goal. A month qualifies when your own deposits minus withdrawals "
              "reach your monthly amount and your savings reach the total planned so far. Withdraw any time with no "
              "fee and keep bonuses already paid; later milestones then need your savings rebuilt. Paused months do "
              "not count and simply extend the journey. Bonuses 2 + 5 + 8 + 15 DT (30 DT total) if the sponsor "
              "budget is funded. No interest; simulated money."},
    {"code": "MATCHED_SAVINGS", "title": "Sponsor match on savings", "category": "savings",
     "rule": "matched_savings", "campaign": "DEMO-SAVINGS",
     "params": {"match_pct": 5, "cap_millimes": 60000, "retention_days": 7},
     "reward_points": 0, "reward_cash_millimes": 0, "cash_hold_hours": 0,
     "period": "per_goal", "auto_enroll": False, "joinable": True,
     "description": "The sponsor adds 5% of new savings you keep for at least 7 days (up to 60 DT per goal).",
     "terms": "Checked when each monthly period closes. Only new own savings above the highest amount already "
              "matched count, and only the part kept during the last 7 days of the period, so withdrawing and "
              "re-depositing never earns twice. Capped at 60 DT per goal and by the campaign budget."},
    {"code": "FINANCIAL_LITERACY", "title": "Learn the basics", "category": "learning",
     "rule": "lesson_completion", "campaign": "DEMO-LITERACY", "params": {},
     "reward_points": 30, "reward_cash_millimes": 0, "cash_hold_hours": 0,
     "period": "per_lesson", "auto_enroll": False, "joinable": False,
     "description": "Finish a short lesson and answer its quiz.",
     "terms": "30 points once per lesson, after you answer the quiz correctly. Points are for learning only and "
              "never change any financial assessment."},
]

TEMPLATES.append(
    {"code": "LEARN_30_DAY", "title": "30-day money challenge", "category": "learning",
     "rule": "daily_learning", "campaign": "DEMO-LEARN30", "params": {"target_days": 30},
     "reward_points": 0, "reward_cash_millimes": 5000, "cash_hold_hours": 0,
     "period": "per_cycle", "auto_enroll": False, "joinable": False,
     "description": "Answer one short money question a day. 10 points per day; 5 DT after 30 different days.",
     "terms": "Start from the Learn page. One credited lesson per calendar day (Tunis time); a wrong answer can be "
              "retried. Missing a day keeps your progress: the challenge simply takes longer. 10 points per credited "
              "day, badges at 7, 14 and 21 days, and a one-time 5 DT simulated sponsor reward after 30 different "
              "days if the campaign budget is funded. No purchase, deposit or loan is needed. Points and rewards "
              "never change any financial assessment."})

FUTURE_MISSIONS = ["BILL_PAYER", "HISTORY_RECOVERY", "SUPPLIER_RELIABILITY", "EMERGENCY_FUND", "RECORDKEEPING",
                   "MERCHANT_ADOPTION"]

# Local lessons: short, plain language. Answers are validated by the server.
LESSONS = [
    {"code": "budget_basics", "title": "Make a simple monthly budget", "minutes": 3,
     "body": ["A budget is a plan for your money. Write what comes in each month and what must go out first: rent, "
              "food, bills and debts.",
              "Keep a small amount aside before you spend on extras. Even 10 DT a month is a good start.",
              "Check your plan once a week. If something changes, change the plan — that is normal."],
     "quiz": [
         {"q": "What should you pay first in a budget?", "options": ["Extras and gifts", "Essentials like rent, "
          "food and bills", "Whatever is on sale"], "answer": 1},
         {"q": "How often is it useful to check your budget?", "options": ["Once a week", "Once every few years",
          "Never"], "answer": 0},
         {"q": "If your income changes, your budget should…", "options": ["stay the same", "be thrown away",
          "be adjusted"], "answer": 2},
     ]},
    {"code": "saving_safely", "title": "Why a small savings habit helps", "minutes": 3,
     "body": ["Savings help when something unexpected happens, like a repair or a medical cost.",
              "Choose an amount you can really afford. Saving a little every month beats saving a lot once.",
              "It is fine to use your savings in an emergency. You can rebuild them afterwards."],
     "quiz": [
         {"q": "What is a good savings amount?", "options": ["The biggest possible amount", "An amount you can "
          "afford every month", "Nothing until you are rich"], "answer": 1},
         {"q": "Using savings in an emergency is…", "options": ["a failure", "what savings are for", "forbidden"],
          "answer": 1},
         {"q": "Which habit builds savings best?", "options": ["Small regular amounts", "Waiting for a big win",
          "Borrowing to save"], "answer": 0},
     ]},
    {"code": "payment_safety", "title": "Pay digitally, safely", "minutes": 3,
     "body": ["Check the name of the person or shop before you confirm a payment.",
              "Never share your password or one-time code, even with someone who says they work for a bank or app.",
              "Keep your receipt. If something looks wrong, ask the shop or support for help."],
     "quiz": [
         {"q": "Before confirming a payment you should…", "options": ["check the recipient's name",
          "share your code", "pay twice to be sure"], "answer": 0},
         {"q": "Someone calls and asks for your one-time code. You…", "options": ["give it", "never share it",
          "post it online"], "answer": 1},
         {"q": "Why keep a receipt?", "options": ["To prove what you paid", "It has no use", "To share passwords"],
          "answer": 0},
     ]},
]
LESSON_PASS_MIN_CORRECT = 3  # all three answers correct; unlimited retries, reward only once


def level_for(points: int) -> dict:
    name, floor, nxt = LEVELS[0][1], 0, None
    for i, (threshold, label) in enumerate(LEVELS):
        if points >= threshold:
            name, floor = label, threshold
            nxt = LEVELS[i + 1] if i + 1 < len(LEVELS) else None
    return {"level": name, "level_floor": floor, "next_level": nxt[1] if nxt else None,
            "points_to_next_level": (nxt[0] - points) if nxt else None}
