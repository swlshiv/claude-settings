# Group 10 plan (guard and remedy wording), Opus Plan, 21:48 CST 2026-11-24, origin/main 6ada05f809

PARTIAL: one item ruled and ready, one partly fixed and partly waits on the 11-25 cull, one to close.

## Premises
1. All three items in hooks/guard.py. Fails: item 3 text at hooks/guard_push_delete.py:1693-1696; "nothing ran" belongs in `refuse()` at hooks/guard_core.py:2343.
2. Other-checkout item waits on the owner (facts:160). Fails: owner ruled 2026-11-23 13:19 CST (read-only always allowed) and 14:55 CST (only the exact maker may write in a tree it made; record in `.git/worktrees/<name>/`; never delete under the exemption; parent never writes in a live agent's tree) (owner-decisions:149-152). Not yet in decision an-agent-outside-its-home-tree-must-stop, which still refuses `cd X && <anything>` at :33.
3. Refusal-cost waits on the 11-25 judgment (gripes:187). Holds for the `-q` half only (docs/debts/notes.md:406).
4. Conflict-markers commit+push still costs a round trip. Fails: decision commit-refuses-conflict-markers:12 lets it through on a clean tree; tests/guard/s17500-conflict-markers.py:548.
5. Draft #3580 waits on owner (notes:523). Fails: note now notes:521 and is about sha lease reach; #3580's premise stale since settings.json:64 allows `--force-with-lease --force-if-includes` (PR #2350, decision auto-mode-owner-acts:143-147).
6. EnterWorktree cannot enter a hand-made tree. Fails on paper: tool description allows `path` for a tree made by `git worktree add` under `.claude/worktrees/`. Not tested live.

## 1. Items
(a) Other-checkout guard blocks work in the caller's own worktree. Still real.
- Defect: any `cd` into another checkout refused, reads included (guard.py:7375-7380, 7414-7416; refusal guard.py:8509-8517). No shell read-only reader; only READ_ONLY_TOOLS (guard_core.py:62).
- Fix A (ruled 13:19): skip the cd act when every segment is a known read. One new allow list beside SHELL_WRITE_HINT (guard.py:7115): cat, ls, grep, head, tail, wc, find without -delete/-exec, pwd, test, git status/log/diff/show/rev-parse. Reuse `_READ_VERBS` (guard_merge.py:978). make, npm install, mkdir, git fetch stay refused.
- Fix B (ruled 14:55): exemption for the session's own hand-made tree. Pending record keyed (session_id, agent_id) at the add; adopt into `.git/worktrees/<name>/claude-maker` only once that folder exists. Never covers the tree root (root_ok, guard.py:7316). Dropped while another live session stands in the tree (worktree_live_session, hooks/git_reads.py:803).
- Files: hooks/guard.py, hooks/mutate_guard.py:1812 (re-point mutant), decision :33-34, docs/map/hooks.md.
- Red tests in tests/guard/s32594-worktree-home.py (exact file unknown): A allows `cd <other> && cat f && git status` and the Banchi triage cat/grep -l/head loop; keeps refused make, mkdir, git fetch, unknown word. B allows maker Write and cd into own tree; refuses sibling session, maker's agent, `rm -rf <tree>`, missing `.git/worktrees/` folder.
- Failure class: defect plus stale test (mutant).
(b) Refusal costs on one-line changes. Partly real.
- Conflict-markers half fixed on main; close.
- `-q` half real (guard.py:1472-1478, 6067); goes to the 11-25 cull (notes:406). No lane.
- "Refused chain ran nothing" real; refuse() never says it (guard_core.py:2385-2400). Fix C: one fixed sentence in refuse(), "Nothing in this call ran." Red test on a chained refusal's text. Defect.
(c) Refusal after a rebase does not point to the sanctioned push. Not a guard defect.
- Git rejected the push (gripes:197); guard remedy already names a sanctioned form (guard_push_delete.py:1695).
- Cause: lane brief said "no force-push, ask first" (gripes:41; group 1 lane 2).
- Stale note auto-mode-refuses-lane-force-push (notes.md:1271). Fix D: delete that line; add "(decision stale-safe-force-push)" to PUSH_REASON; test-author updates tests/guard/s08727-push-delete.py first.
- Failure class: stale record.

## 2. Lanes
- A then B (same function and cases); each changes a verdict: fresh reviewer, net-value test at round 3; each records its ruling in the decision.
- C and D in parallel with A. C text-only, merges on green. D record + reason text, merges on green.
- `-q` half to the 11-25 cull.

## 3. Owner questions (none blocking)
- Q1 how far reads go: main-session `cd` persists, so a read-only cd leaves the session in the other checkout. (a) agents any read, main sessions only in a subshell `( cd X && ... )`; (b) every read. Rec (a). Departs from the 13:19 wording.
- Q2 B's value: EnterWorktree with `path` may already reach a hand-made tree. (a) build B; (b) hold B until a measured case. Rec (b).

## 4. Drop or close
- Close draft #3580 (3707 behind, idle since 11-16, premise stale; ruling own-draft-rebase-lanes 11-14 23:07 CST). Archive branch lease-remedy-form-d first.
- Close the conflict-markers half.
- Move "delete .build/DerivedData in finished agent worktrees" to groups 8 and 6.

## 5. Risks
- Positive read list drifts; new words default to write.
- Reused worktree path may carry a stale maker record; record in `.git/worktrees/<name>/` dies with the tree.
- C touches the same refuse() lines as the "type override on refusals that block nothing" gripe; second lane rebases.
- Unknown why the Banchi read was refused; A's red case replays the recorded command (facts:632).
