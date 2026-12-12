**Verdict: HOLDS WITH CHANGES (revise).** The plan does lead to the outcome. One premise rests on an unproved cause, and item A has gaps that change what it does.

**Parts beyond plan content:** the "Deviations" paragraph (plan.md:69) is the planner's own process note. I set it aside when judging the plan. Checked against `/Users/shivinate/Developer/claude-settings` at 6ada05f809, which is HEAD; the `origin/main` ref does not resolve.

**Premises**
- **P1 (11 skills):** holds. `~/.claude/skills` has 11 links plus `synced/`. They match the 11 non-mod dirs of `skills/` on main.
- **P2 (5 mods enabled):** holds, but the line numbers are from the live checkout (ea85468485), not main. On main, the mods are at `settings.json:478-482` and the theme at `:514`. Lines 454-460 on main are a PermissionDenied hook.
- **P3, P4:** hold as stated. The source conflict is real: queue.md:78 against role-plan.md:79. No theme mod exists under `mods/`.
- **"Simpler route" premise:** fails as cited. `lint/check_glossary.py:69-71` checks retired glossary names, not decision or rule cites. The cite-drift check on main is `lint/stale_cites.py`, and it only covers deleted paths and Python names. The conclusion still stands (no new check), but on the planner's probe, not on that file.
- **A, leading cause (agentId):** unknown, and the plan's evidence is too narrow.
  - `guard.log` has 6 refusals with agents=0 between Nov 22 and 24, not 2.
  - The gripe's own cases are sessions e4acf18d (Nov 23 03:16, Mailaudit), 9cabc97c (15:38 and 17:00, Sim Manager's "1 task") and dfdaddbf (17:06). The plan reads only 0f96ceda, which no gripe names.
  - The `session.receive` hook (`register.mjs:159-164`) deletes without checking agentId. Whether the host ever delivers an agent's notice there is unknown. That decides whether the agentId cause is real.
- **Other causes the plan does not test:**
  - `bgTasks` (`register.mjs:27`) is never cleared on clear or resume. Lines 47-59 reset the tracker only, so a resumed conversation inherits the old one's task ids.
  - `taskNotice` (`lib.mjs:360-365`) reads only the first `<task-id>`. A message carrying several notices would leak every id after the first. Whether the host ever bundles notices is unknown.
  - Whether a Workflow end notice carries `<task-id>` is unknown.

**Gaps**
- **A, step 1:** confirm the cause on each case the gripe names (e4acf18d, 9cabc97c, dfdaddbf), not on 0f96ceda alone. Test all three causes above. One fix may not cover every case.
- **A, safety hole not named:** an agent's background Bash can still run after the agent ends. Whether it does is unknown. If it does, the fix leaves it uncounted and the box opens while work runs, which is the Oct 26 incident in `session-board-mod-limits.md:54`. The plan calls the change only "loosens a false alarm". Its review needs this hole weighed (rule `roles-review-cap-three`), plus a test of the post-agent case.
- **A, red test:** the helper `bashBackground` (`session-board.test.mjs:1227-1230`) takes no agentId, so it needs a parameter. That is a test-file edit for the test-author.
- **A, scope add not stated:** the gripe is in no queue group. queue.md:78 names none, and only the feedback-inbox check-in gripe is queued, in group 7. The plan adopts the gripe without saying so. It also overrides the facts file's fix ("box count skips check-ins", facts.md:188-189). That override is right, since `register.mjs:117` adds no check-in, but the plan should state it.
- **E:** no act is given if the owner answers Q1 = b.

**Simpler route**
- **C (impeccable pin):** one REST read of the last run of `.github/workflows/impeccable-sync.yml` replaces an Explore audit. That makes 9 audits instead of 10, and nothing is lost.
- The rest of the audit fan-out is already minimal for parallel work.

Nothing was started, so nothing needs stopping.

Files:
- /Users/shivinate/Developer/claude-settings/mods/session-board/hooks/register.mjs
- /Users/shivinate/Developer/claude-settings/mods/session-board/hooks/lib.mjs
- /Users/shivinate/Developer/claude-settings/mods/session-board/session-board.test.mjs
- /Users/shivinate/Developer/claude-settings/docs/decisions/session-board-mod-limits.md
- /Users/shivinate/.claude/guard.log