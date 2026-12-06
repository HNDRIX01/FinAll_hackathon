# Persistent documentation update instructions

Do not overwrite earlier agent-written documentation or assume filenames beyond those present. Merge the following into the relevant existing files; keep previous completed milestones and implementation-specific decisions.

- README.md: Inclusion is an institution-agnostic general financial inclusion app; three pillars Recover, Grow, Empower. Add Phase 3 voice and Learn features, run instructions, locale and environment setup, demo scenario, simulated reward disclosure and limitations. Keep financial passport supporting role and role-based UX.
- SKILLS.md / relevant SKILL.md: document actual audio format handling, Gemini/Pydantic adapter and validation, confidence policy, review/commit, reconciliation, learning schema/seed, grading, Africa/Tunis clock, idempotent XP and 5 DT campaign payout, and tests. No secrets or real user recordings.
- AGENTS.md: context recovery required, preserve existing functionality, one objective per page, no raw JSON/analytics in user dashboard, consent controls, no score effect from quiz, no wallet mutation from voice, no MCP/agents/screenshots. Remove obsolete instructions that defer these now-authorized Phase 3 features; retain all unrelated constraints.
- PROGRESS.md: add P3-0 to P3-5 with actual status, commands run, results, changed routes, migration/seed status, remaining blockers, model/audio checks and next action. Never mark untested items done. Keep prior progress.
- Existing AGENT_PROMPT.md if applicable: note Phase 3 now authorized, avoid stale Phase 1-only or Phase 2-only constraints. Preserve older historical instructions as historical where useful.

At completion, document the exact demo seed/clock steps, which real Tunisian clips were tested and what failed, current supported browser formats, learning reward terms, and any deviations from this spec. No claim of production readiness, regulatory approval, real partner data or confirmed sponsor funding. Keep these Phase 3 files as persistent product context.
