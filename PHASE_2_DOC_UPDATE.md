# Persistent documentation update instructions

These are patch instructions for the existing repository, NOT replacement Phase 1 files. The actual implementation is not available to the author of this handoff. Preserve current setup, user data and verified progress. Agent should apply these changes after inspecting the repository.

## README.md
- Rename visible product to Inclusion; use: "Inclusion is an independent all-in-one financial inclusion platform for Tunisia. It helps users participate in digital finance, build healthy financial habits, recover economic history and share complementary financial assessments with authorized institutions."
- Add module map: Pay (simulated wallet), Save (goals), Rewards (missions/points/campaigns), Learn (literacy), Financial Passport (existing history/evidence/score/sharing). Explain not a real bank/wallet/lender; simulation only, no confirmed partnerships.
- Link PHASE_2.md as active implementation specification. Change obsolete Phase 1-only restrictions to Phase 2 active; Phase 1 preserved. Preserve detailed financial formulas, evidence policy, API docs, actual commands and architecture.
- Record the mandatory UX principle: everyday user sees wallet, savings, missions and compact Financial Progress (at most three plain-language indicators and one next action), detailed analytics in authorized financial analyst/admin dashboard, and consent-scoped on-demand reports for verified partners. Preserve secondary self-access to records, corrections and detailed reports. Sponsor roles do not imply access to financial assessments.
- Update workflow to include wallet events feeding canonical history and mission eligibility in parallel, reward credits not operating revenue, user-visible demo label. Do not delete Phase 1 explanation.

## AGENTS.md
Append or integrate this active scope directive (remove contradictory Phase 1-only directive):
> Inclusion (formerly BASMA): Phase 2 is active. Read PHASE_2.md and PHASE_2_PROMPT.md together with README, SKILLS and PROGRESS. Preserve Phase 1 and its scoring/evidence policy; inspect current state and test before changes. Implement simulated wallet, savings, mission/reward engine and campaign controls with existing stack. No real rails, MCP or autonomous agents. Financial score, evidence confidence, points and cash rewards are distinct. Keep progress and actual test results current. User-visible branding Inclusion; internal identifiers remain compatible unless deliberate migration. Keep the individual dashboard simple; full analytics for authorized financial analysts/admins, and institution reports only on demand with explicit scoped user consent. Enforce backend role/ownership/grant checks and preserve self-access/correction. Follow the mandatory UX/access section of PHASE_2.md.

## SKILLS.md
- Replace active Phase 1-only limitation and "stop before Phase 2" with Phase 2 active, retain old Phase 1 sections as historical engineering rules. Existing authentication, ownership, financial classification, dedup, Pydantic and consent invariants remain binding.
- Add Phase 2 engineering summary: integer millimes; atomic paired debit/credit; server-resolved recipients and business categories; idempotent event + reward issuance; budget caps; synthetic provenance; savings own principal and period/retention checks; no points/rewards in score; no recursive rewards; Gemini recommends only, deterministic evaluator and fallback. Link PHASE_2.md for full contracts.
- Add role-specific response schemas, summary data minimization, analyst authorization, separate sponsor role, scoped consent request/grant/expiry/revocation checks, audit and secure report export tests. Preserve Phase 1 score logic.
- Record actual new routes, tables, migration/seed commands and testing conventions after implementation.

## PROGRESS.md
Do not overwrite current Phase 1 checklist or claim completion without checking. Record "Phase 1 reported complete by user; verification: [actual test results]" and actual gaps. Add P2-0 audit/rename and user-summary/analyst/partner access separation, P2-1 wallet, P2-2 missions/campaigns, P2-3 savings, P2-4 recommendations/learning, P2-5 end-to-end acceptance. Start all unverified Phase 2 milestones unchecked. Log commands, files, dates, test outcomes, blockers and next action. Phase 3 richer education/voice/opportunities remains future.

## AGENT_PROMPT.md
Keep historical prompt if useful, label superseded and link PHASE_2_PROMPT.md as current execution directive. Remove any ambiguity about old Phase 1-only instruction. Keep the new Phase 2 files in repo root for future sessions.
