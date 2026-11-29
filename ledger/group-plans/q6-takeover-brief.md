# Brief: what the one-session-per-PR refusal tells a session that must take a PR over (Sim Manager, 10:50 CST 2026-11-25)

Owner 10:48 CST: "can you send an opus agent on this and then a refuter too, i'm good with their decision as im unsure". Decide; do not hedge. Read only. Edit nothing. Message no session.

Context: queue group 20 plans a push-time guard: a push to a ready PR that a different session owns is refused (Nov 13 incident: two cloud sessions pushed to PRs 1166 and 2366). Owner 10:38 CST: a local session's id goes on a `Session:` line. Question (group 20 Q2): what the refusal tells a session with a real reason to take the PR over: a handoff or fork that got a new session id, a lane whose owning session died, a coordinator or consultant fixing a lane's PR, an account switch that changed every session id (happened Nov 24).

Hard constraint, owner 10:48 CST: "nothing should ever be dependent on only one form of system i work on cloud and local too often for systems that only work on one and fail on another with no recourse". The answer must work the same for local desktop-app sessions, terminal sessions and cloud sessions, and give a recourse wherever a read fails.

Read:
- /Users/shivinate/Developer/claude-settings-group-plans/group-20-plan.md and group-20-refuter.md.
- claude-settings at origin/main (`git -C /Users/shivinate/Developer/claude-settings show origin/main:<file>`): hooks/guard_merge.py (ready-pr-push, `_ready_push_pulls` ~:592-616), hooks/override.py (:177, :779-791), hooks/own_session.py, docs/decisions/pr-create-session-link.md, docs/decisions/session-tiers.md, CLAUDE.md rules owner-override, guard-guards-mistakes-only (decision), git-main-only-by-pr.
- Open PR 3883 (lease-home: one holder id function): `gh api repos/shivinate7/claude-settings/pulls/3883/files --jq '.[].filename'`.
- Owner rulings: /Users/shivinate/Developer/claude-settings-gripes-owner-decisions.md (grep "Session:", "one session per PR", "speaks for me", "local and cloud").
Never read /Users/shivinate/Downloads/session-export-1795233747954/.

Weigh: the mistake the guard stops (Claude pushing to a PR another live session is writing), and that a remedy Claude follows by habit stops nothing; liveness of the owning session (how to tell it is dead, on every platform); who may hand over (owner, parent, the owning session); the cost of a hop.

Output, at most 35 lines: the decision (what the refusal prints and what the session does next, per case above); how liveness and handover are read on local, terminal and cloud, each with its recourse when the read fails; what the guard must check; the red tests; risks. Cite path:line for code claims; "unknown" for a read you could not run.
