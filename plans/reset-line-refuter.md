**HOLDS WITH CHANGES** (the refuter scale calls this `revise`). The plan reaches the outcome, but one premise is overstated, one premise is missing and unchecked, and a simpler route exists.

The input held only the two files plus the process instructions. It had no extra parts.

**Premises, checked on origin/main:**
- **P1 holds.** The reason the owner confirmed covers only an agent's own worktree (`agent-worktree-discard-is-noted.md:27-31`).
- **P3 holds.** Reviewer and design-reviewer are read-only, yet both have `isolation: worktree` (`reviewer.md:7`, `design-reviewer.md:7`).
- **P2 is overstated.** Plan line 13 says no guard covers the caller-checkout types. That is wrong for `--hard`, `--merge` and `--keep`:
  - The shared checkout and hand-made worktrees refuse them (`guard.py:6000-6012`, decision `:14-16`).
  - Only two cases are unguarded. Soft and mixed resets are allowed everywhere. A discarding reset in a caller tree under `.claude/worktrees/` is allowed and only noted (`guard.py:6005-6007`).
  - Risk 1 in the plan still stands, so the split keeps its reason.
- **Missing premise: an agent's type tells you where it runs.** This is unknown for Workflow `agent()` spawns, for three reasons:
  - The agent file's model pin does not reach a Workflow `agent()` call (`docs/decisions/agent-model-cap.md:125`).
  - `CLAUDE.md:41` makes the caller set `isolation: 'worktree'` itself.
  - The worktree-home rule allows everything for an agent with no isolation (`guard.py:7080`).
  - The consequence: a Workflow builder or reviewer spawned without isolation would lose the line while working in the caller's checkout.
  - The plan's proposed test only proves the agent files carry `isolation: worktree`. It does not prove the spawn ran isolated.
- **All other citations hold:** `agent_brief.py:21,24,34,86,104`, the six `isolation:` lines, `guard_shared_tree.py:205,222`, `guard_pointer.py:51-55`, `guard.py:558-563,7334-7335,7495-7499`, and the stale counts in decision line 17. PR 3879 head 0f22185 has `stash_check` at line 370 and `reset_check` at line 385.

**Simpler route:** keep one line for every type, and ban only the resets that discard work. For example: "Never run git stash, git reset --hard/--merge/--keep, git checkout <path>, or git restore."
- **Acts:** one line in `agent_brief.py` and its test pins. No third mode, no type set, no set-equals-agent-files test, and no type-to-checkout premise.
- **Keeps the outcome:** only those three modes touch the working tree (`guard_shared_tree.py:217-220`). The unstage and soft-reset incidents stop being reported as broken rules.
- **Gives up:** own-worktree agents are still told not to hard reset, which the October rulings allow. No incident needed it. Caller-checkout agents are no longer warned about a soft reset that moves `main` in the pointer checkout (plan Risk 2). That loses no uncommitted work.
- **To meet rule `building-allow-list-is-the-constant`:** build the flag list from `RESET_DISCARD_FLAGS`, not a typed copy.

**Gaps:**
- The plan must say that `READ_ONLY` stays unchanged and the new set is separate. The guard imports `READ_ONLY` for two rules, readonly-shell-write and brief-destructive-git (`guard.py:4659,8138`).
- Miscite: the "same for every type" comment is at `test_agent_brief.py:309`, not `:311`.
- Add the Workflow-isolation premise to the plan's Risks, or pick the simpler route, which does not depend on it.
- The cwd route stays unconfirmed. The worktree-home rule learns an agent's home "from this call or an earlier one" (`guard.py:7081`), so the start event may not know the agent's tree.

**Deviations:** I made one `gh api` read of PR 3879, which the task brief names.

Files: `/Users/shivinate/Developer/claude-settings/hooks/agent_brief.py`, `/Users/shivinate/Developer/claude-settings/hooks/guard.py`, `/Users/shivinate/Developer/claude-settings/hooks/guard_shared_tree.py`, `/Users/shivinate/Developer/claude-settings/docs/decisions/agent-model-cap.md`