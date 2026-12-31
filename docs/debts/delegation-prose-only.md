# Delegate-first guidance has no enforcing hook

- **What.** The delegate-first rule `roles-orchestrator-never-builds` is prose only. `lint/rule_mechanisms.json` marks it unmechanized, and no hook judges whether a session builds its own work or fanned out its reads. A session rated doing work itself as the top cause of its low parallelism (waiting-page card 1468; unmeasured). Pull request 6142 (merge 19fb8cdf75) cut two sentences from the Agent tool's description that told a session to do small work itself and not to spawn when in doubt. Pull request 6135 (merge 23565fb17d) added "Independent calls go in one turn" to the printed delegate-first line, which prints only at a coordinator or triage take.
- **Where.** `lint/rule_mechanisms.json` (entry `roles-orchestrator-never-builds`); `hooks/lease.py` (`DELEGATE_FIRST`, `DELEGATE_HATS`); `mods/session-board/hooks/lib.mjs` (`AGENT_CUT_SENTENCES`).
- **Decision.** `session-tiers` (Delegation duties: the rule's per-role duties and its no-build limit).
- **Retire.** A check that judges a session's own build act against its spawns, proven by `hooks/test_orchestrator_build.py`. That test file is not written yet.
- **Look again.** Look again if a later save with several asks-back notes is still worked one at a time.
Seen: 2026-12-30 x1
