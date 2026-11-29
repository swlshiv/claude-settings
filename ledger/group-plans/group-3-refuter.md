**HOLDS WITH CHANGES**

The brief and the plan contain no extra parts. I checked the plan against /Users/shivinate/Developer/claude-settings at origin/main 6ada05f809.

**Premises that hold:**
- The 10 s limit is real (hooks/git_reads.py:30), and the remove call that hits it is janitor/sweep.py:2792.
- The guard refuses only `--hard`, `--merge` and `--keep` (hooks/guard_shared_tree.py:205, 217-222).
- The standing line still names `git reset` (hooks/agent_brief.py:24). The test lines to re-point are hooks/test_agent_brief.py:78, 311-312 and 378.
- A home for the trash name and the detached delete already exists (janitor/sweep.py:3018-3034, janitor/agent_end_reap.py:334-384).
- The owner rulings are as cited (claude-settings-gripes-owner-decisions.md:9, 18, 52, 60).
- The debt to close is at docs/debts/notes.md:336.
- One cite is off: the inline relock lines that the mutant anchors on are janitor/sweep.py:2802-2803, not 2775-2776. The risk itself holds.

**Premise that fails, part (b) "a stop row proves the agent finished":**
- The decision record requires more than a row. The row must not be older than the agent's transcript; an older row means the agent was resumed (docs/decisions/when-a-worktree-may-be-removed.md:69). `agent_finished` does that check (janitor/agent_end_reap.py:553-566).
- The plan's test is only "no row means keep". A resumed agent still has its old row, so it would pass, and the debt this part targets names that exact case (docs/debts/notes.md:614).
- The import as written would break. agent_end_reap.py imports sweep at the top (:68) and uses it while loading (:343). So sweep cannot import agent_end_reap at its own top.

**Simpler route for (b):** take the plan's own option (b) and make it the recommendation. Set `own_lock_rule` to False by default (janitor/sweep.py:890, 3221), or delete the route.
- The agent-end reap already frees finished agents' trees through `finished_host_lock`, with the full proof (janitor/sweep.py:1033-1034). The merge tool already turns the route off (merge/merge.py:4032).
- This needs no new read and no import, deletes code, and closes the debt.
- What it gives up: an own-locked tree that the agent-end reap missed waits until the host's lock goes stale.
- If the owner keeps option (a), it must call `agent_finished`, transcript check included, not `stopped_agents`.

**Gaps:**
1. **Item 1, the branch cut.** `git worktree move` keeps the tree registered until it is pruned. Two branch deletes follow the removal in the same pass: the sweep's branch cut (janitor/sweep.py:3339-3375) and the merge tool's `cut_local` after `remove_held_tree` (merge/merge.py:2643-2645, 2662).
   - Git refuses to delete a branch that a registered worktree uses. I read that from git's own behaviour; it is unmeasured here.
   - The fix: unregister the tree before the branch cut, for example remove the trash tree's `.git` file, then call the existing `git worktree prune` home (janitor/sweep.py:2904-2911). The other choice is to say that branches now wait one more pass.
   - merge/merge.py is a third caller of `remove_worktree` and is missing from the files.
2. **Item 1, the later pass.** "A later pass finishes trash-named trees" has no home. `find_trash` scans only folders inside registered trees (janitor/sweep.py:3083-3096). A trash-named tree would go through `decide_worktree` and could be moved again under a second trash name.
3. **The reset line.** The line goes to every agent type (flag True, hooks/agent_brief.py:22-24), read-only types included (:34). The ruling's reason is the agent's own worktree (docs/decisions/agent-worktree-discard-is-noted.md:27-31). A read-only agent may run in its caller's checkout, where no guard stops `reset --soft` or `--mixed`. Drop `reset` for writer types only.
4. **Part (b) debt.** It should also delete debt `own-lock-frees-quiet-running-agent` (docs/debts/notes.md:614). The plan omits it.
5. **Part (a) cost.** "The one ps read already there" is cached only inside a sweep run (`_memo`, janitor/sweep.py:2304-2311). On macOS `processes_in` reads working folders through `_all_cwds_macos`, not `ps` (janitor/sweep.py:2432-2436). Whether the agent-end reap runs inside a sweep run is unknown, so the cost of one extra `ps` per tree is unmeasured.

**Unknown:** whether draft PR 3800 is still open. My brief names no gh call, so I made none. The ruling (owner-decisions:18) does reject the option that PR builds.