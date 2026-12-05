"""Pure savings period evaluation (no DB). Own principal only; no interest.

Period k (1-based) of a goal anchored on `start` spans [anniversary(k-1), anniversary(k)) where
anniversaries are calendar-month anniversaries with end-of-month clamping (Africa/Tunis dates).

A period qualifies when it is not paused, net own contribution (deposits - withdrawals) >= the
monthly target, principal grew versus the opening, and the closing principal covers the
cumulative goal so far ((qualifying months + 1) x target).

Sponsor match: only new principal above the rewarded high-water mark counts, and only the part
retained during the last `retention_days` days of the period (minimum end-of-day principal), so
deposit/withdraw cycling cannot earn twice."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from app.services.wallet.clock import add_months_clamped


@dataclass(frozen=True)
class Move:
    day: date
    kind: str  # deposit | withdrawal | pause | resume
    amount: int


def period_bounds(start: date, index: int) -> tuple[date, date]:
    return add_months_clamped(start, index - 1), add_months_clamped(start, index)


def principal_at_end_of(moves: list[Move], day: date) -> int:
    return sum(m.amount if m.kind == "deposit" else -m.amount for m in moves
               if m.kind in ("deposit", "withdrawal") and m.day <= day)


def paused_during(moves: list[Move], start: date, end: date) -> bool:
    """True if a pause interval [pause_day, resume_day) overlaps [start, end)."""
    pause_from: date | None = None
    intervals: list[tuple[date, date | None]] = []
    for m in moves:
        if m.kind == "pause" and pause_from is None:
            pause_from = m.day
        elif m.kind == "resume" and pause_from is not None:
            intervals.append((pause_from, m.day))
            pause_from = None
    if pause_from is not None:
        intervals.append((pause_from, None))
    return any(p < end and (r is None or r > start) for p, r in intervals)


@dataclass
class PeriodResult:
    index: int
    start: date
    end: date
    deposits: int
    withdrawals: int
    net_own: int
    opening: int
    closing: int
    retained: int
    paused: bool
    qualified: bool
    milestone: int | None
    milestone_bonus: int
    match: int
    new_high_water: int
    reason: str


def evaluate_period(*, moves: list[Move], start_anchor: date, index: int, monthly_target: int,
                    qualifying_so_far: int, milestones: dict[str, int], bonus_paid_so_far: int, bonus_cap: int,
                    match_enabled: bool, match_pct: int, match_cap: int, matched_so_far: int, high_water: int,
                    retention_days: int) -> PeriodResult:
    start, end = period_bounds(start_anchor, index)
    last_day = end - timedelta(days=1)
    in_period = [m for m in moves if start <= m.day < end]
    deposits = sum(m.amount for m in in_period if m.kind == "deposit")
    withdrawals = sum(m.amount for m in in_period if m.kind == "withdrawal")
    opening = principal_at_end_of(moves, start - timedelta(days=1))
    closing = opening + deposits - withdrawals
    window = [last_day - timedelta(days=i) for i in range(retention_days)]
    retained = min(principal_at_end_of(moves, d) for d in window) if window else closing
    retained = max(retained, 0)
    paused = paused_during(moves, start, end)

    reasons = []
    cumulative_needed = (qualifying_so_far + 1) * monthly_target
    if paused:
        reasons.append("Paused during this period: it does not count and the journey is extended")
    if deposits - withdrawals < monthly_target:
        reasons.append(f"Net own saving {deposits - withdrawals} below the monthly amount {monthly_target}")
    if closing <= opening:
        reasons.append("Savings did not grow this period")
    if closing < cumulative_needed:
        reasons.append(f"Savings {closing} below the {cumulative_needed} planned so far; rebuild to continue")
    qualified = not reasons
    milestone, bonus = None, 0
    if qualified:
        n = qualifying_so_far + 1
        if str(n) in milestones:
            milestone = n
            bonus = max(0, min(int(milestones[str(n)]), bonus_cap - bonus_paid_so_far))
        reasons.append(f"Qualifying month {n}")

    match, new_hw = 0, high_water
    if match_enabled and not paused:
        eligible_new = max(0, retained - high_water)
        if eligible_new > 0:
            match = max(0, min(eligible_new * match_pct // 100, match_cap - matched_so_far))
            new_hw = retained
    return PeriodResult(index=index, start=start, end=end, deposits=deposits, withdrawals=withdrawals,
                        net_own=deposits - withdrawals, opening=opening, closing=closing, retained=retained,
                        paused=paused, qualified=qualified, milestone=milestone, milestone_bonus=bonus, match=match,
                        new_high_water=new_hw, reason="; ".join(reasons))
