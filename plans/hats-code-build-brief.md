# Brief: land the hats code (N9, N14, N16, N17)

## The order

Owner, 19:24 CST Dec 3, 2026, by Mac mail 6fc5224afc13, on "moving the hats code up":
"tell it to land this with its own subagents if all of its lanes are busy right now".
The Mac lane's gloss of the scope: land N9 (how a session takes a hat), N14 (the lease that
proves it), and N16/N17 (local sessions merging under a hat) now.

His complaint, same mail: "so basically the prose was updated to ban rigid lanes but the code
still forces tags only cloud can make".

## The pain, as read on main today

- PR 3884 (219a92c363) landed records only. Decision `session-tiers` says a session wears hats
  picked from the request; the code still proves a hat two ways only: a role file written at an
  owner terminal launch (`bin/claude-role`, `CS_SESSION_ROLE`, hooks/session_role.py:24,75,79),
  or a cloud tag `cs-build:batch-runner` (hooks/guard_merge.py:2136 `role_proof_hit`).
- merge/merge.py:8798-8800 lists the roles; :9402-9404 is the confirm check. Rule
  `self-role-claim` (guard_merge.py:2176) refuses a mid-session claim.
- `merge --idle-lanes` needs no role (merge.py:9375, 8984). The notice "idle-lanes pass is owed"
  (merge.py:9035-9094) prints on every merge, because `roadmap/live/live.json` on origin/roadmap
  has `readAt` Nov 18 and only triage may push there (rule `roadmap-one-writer`,
  guard_merge.py:2894; triage proof :2958). No local session can take the triage hat mid-session.
- docs/decisions/session-tiers.md:23 says "Not built: the per-repo lock" and "Not built: a
  one-lane session's own merge as batch runner".
- Debt `local-triage-tier-proof` is open.

Line numbers are from reads earlier today; re-read each before you rest on it.

## The sheet items (open sheet, word for word)

- N9: how a session takes a hat, triage included (A3.4); first revive or close PR 3709 and
  PR 3286. Gate: after N1, K3, K4.
- N14: lease proves roadmap and page writes everywhere; self-role claim and roadmap-writer
  message fixed (A4.1, A4.2, A7.4). The merge-role lease replaces PR 3959 (held for good).
- N16: record-writer tier and standing holders follow the new roles; merge-role proof;
  lane-step-dup (A4.3, A4.7). Gate: after N14.
- N17: tier file goes entirely; its debt closed; lane handoff proof (A4.4, A4.5, A4.6, A4.8);
  merge.py free; the cloud tag merge proof goes with it. Gate: after N3 part, N8, N14, N16.
- step:local-hats-work-only-partly: a hatted local coordinator cannot merge (N16, N17); roster
  blind to local ids (N3 part); lease built but unread (N14, N8); how a session takes a hat open
  (N9). New gap with no id: local lanes skip the lane checks because `start_session` has no tags.
- Related, not ordered: N1 (writer stated once), N8 (lease lift by typed override).

## What the plan must give

1. Re-read on main: decision `session-tiers` (the hats, Delegation duties, each "Not built"
   line), `agent-model-cap`, debt `local-triage-tier-proof`, hooks/session_role.py,
   hooks/guard_merge.py (`role_proof_hit`, `self-role-claim`, `roadmap-one-writer`), the lease
   code that N14 calls "built but unread" (find it), merge/merge.py's role and confirm checks,
   and PR 3709, PR 3286, PR 3959 (state and diff size, by REST).
2. State the end the owner gets: a local session that the owner or a coordinator starts can take
   and prove a hat (coordinator, triage, batch runner) with no terminal relaunch and no cloud
   tag, so that it can merge under that hat and refresh the live file; the "pass is owed" notice
   stops printing once a pass runs.
3. Cut the work into the fewest PRs that each merge green alone, in landing order, each with:
   files, the test cases to write red first, the records to rewrite in place, and what it deletes.
   Say which of the sheet gates (N1, K3, K4, N3 part, N8) are real code dependencies and which
   are only ordering habits.
4. Name every guard verdict the change moves, as: act, main's verdict, new verdict. A hat is a
   safety boundary (who may merge, who may write the roadmap), so say what stops a session from
   taking a hat by mistake or from a misread task (rule `guard-guards-mistakes-only`: guards stop
   Claude's mistakes, not an attacker).
5. Add NOTHING beyond the order and the sheet items without flagging it as a question for the
   owner. List those questions, each with options.
6. Each PR runs through review rounds (decision `hold-unsafe-after-round-3`), the ready pass and
   the merge tool. Agents: test author first (red on main), then builder, then reviewer; Sonnet at
   most. No agent runs the whole quick-lint or a whole heavy suite.

## Limits

- The repo is public: no secrets or personal data.
- No new lanes; this session's own subagents build it.
- The Mac lane lands branch `start-card-matcher` (the session-start guard matcher line in
  settings.json); touch no line of that matcher.
- Another open PR, 4245, changes how the guard reads the git common dir; PR 4250 adds
  `cheap-lints --diff`. Avoid their lines or say where the plan meets them.

## Report

A plan of 120 lines or fewer: the end state, the PR list in order, the verdict table, the owner
questions, and the simplest first PR that alone stops the daily pain (the notice on every merge
and no local hat), named as such.
