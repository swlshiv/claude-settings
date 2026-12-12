**Decision:** split the line by where the agent runs, not by whether it writes. The six types that run in their own worktree drop "git reset" from the line. The four types that share the caller's checkout keep it, and so does any unknown type.

Premises (I could not read the `premise-format` spec, so the form is my own):
- P1 (owner ruling, 14:12 CST 2026-11-23, "drop the line"): holds only for agents in their own worktree. The reason behind it covers "an agent's own worktree" and nothing else (`docs/decisions/agent-worktree-discard-is-noted.md:27-31`).
- P2 (PR 3879 body): "No guard's verdict moves" holds. But "no agent type's context holds reset" (the new `reset_check`) fails for caller-checkout types, because no guard covers them (below).
- P3 (brief): "writer types only" fails as a split. Reviewer and design-reviewer are read-only but have their own worktree.

Per type, from origin/main:
- Drop the line: builder (`agents/builder.md:4`), test-author (`test-author.md:5`), record-writer (`record-writer.md:5`), designer (`designer.md:6`), reviewer (`reviewer.md:7`), design-reviewer (`design-reviewer.md:7`). Each has `isolation: worktree`.
  - Guard: unstage, soft and mixed resets are allowed in every tree (decision `:89-98`). A hard reset in a `.claude/worktrees/` tree is allowed and noted (`hooks/guard.py:6005-6007`).
  - The line only misleads these types. The test-author unstage incident was one of them. `reviewer.md:29` even cites `git reset --hard origin/main` as allowed in its own worktree.
- Keep the line: Explore, Plan, refuter (`explore.md`, `plan.md`, `refuter.md`; none has an `isolation` key) and claude-code-guide (`claude-code-guide.md:6`, Bash, no isolation). Per `CLAUDE.md:41`, a read-only workflow agent shares the caller's checkout.
  - No guard covers them. `reset_discards` matches only `--hard`, `--merge` and `--keep` (`hooks/guard_shared_tree.py:205,222`).
  - `worktree-home` lets a non-isolated agent do anything (`guard.py:7080`).
  - `other-checkout` fires only on a checkout other than the one holding cwd (`guard.py:7334-7335`).
  - `readonly-shell-write` judges file writes only, not git verbs (`guard.py:558-563`).
  - The pointer rule skips reset on purpose (`hooks/guard_pointer.py:51-55`).
  - These types never stage or commit, so keeping the line costs nothing.
- Keep the line for unknown or missing types (general scope). Where they run is unknown.

What PR 3879 (draft, "The standing agent brief line stops banning git reset", head 0f22185) must change:
- `hooks/agent_brief.py`: the flag can only say "every type" or "writers only" (`:21`, `:86`), and it counts unknown types as writers. Add a third mode: a set of own-worktree types that gets the no-reset line, while all other types keep today's `:24` line.
- `hooks/test_agent_brief.py`:
  - `stash_check` pins the exact line for each group.
  - `reset_check` asserts "reset" is present for the keep group and absent for the drop group.
  - Add a case that the set equals the `agents/*.md` files carrying `isolation: worktree`. That keeps one home for the list (`building-allow-list-is-the-constant`).
  - Fix the "same for every type" comment at test `:311`.
  - Record the new cases red on the old code (decision `test-practices`: tests catch a real defect first).
- `docs/decisions/agents-get-standing-rules.md`: rewrite the split in place. Line 17 is already stale: it lists 4 readers where `READ_ONLY` has 6 (`agent_brief.py:34`), and it says writers get "all nine" lines where `COMMON` has 10.
- PR body: replace "Lane pick: only the reset verb left the line" with this split and the owner's 23:04 CST handoff.

Risks:
- The guard's agent-owned allow checks path shape only, not who owns the tree (`guard.py:6005`). An Explore spawned by a lane session, whose worktree sits under `.claude/worktrees/`, can `git reset --hard` the lane's uncommitted work, and the guard only logs a note. The line is the only thing in its way.
- A soft or mixed reset by a caller-checkout agent in the live pointer checkout moves `main` with no guard. A guard for this is a candidate debt.
- The same mismatch may come back for `git restore` and `git checkout <file>`: both are allowed on named files in an agent's own worktree (decision `:35-40`), yet the line still bans them.
- A simpler route exists if confirmed: judge by the hook's `cwd` (`agent_brief.py:104`) with the path test at `guard.py:7495-7499`, instead of a type list. I don't know whether the SubagentStart cwd is the agent's own worktree; the test payload at `test_agent_brief.py:121` is a fixture.
- I did not read `merge-practices`; this plan has no merge step.

Files: `/Users/shivinate/Developer/claude-settings/hooks/agent_brief.py`, `/Users/shivinate/Developer/claude-settings/hooks/test_agent_brief.py`, `/Users/shivinate/Developer/claude-settings/docs/decisions/agents-get-standing-rules.md`