# Concept: git-shared-trees

Built from commit 8546c09080b4c0efb8e888db3ddeaa4955cc1089

Git shared trees covers branches, worktrees, pushes, deletes and archive branches. A member implements a shared-trees rule (no destructive git, archive then delete, kill only yours, own ports and data, delete names an absolute path), or governs a branch, worktree, push or branch delete. Each ruling or record that does so is a member below: a ruling by its id in the ruled store, a record by its slug. The rulings list is on the branch `pages`, not on main; see the GLOSSARY row "generated index".

## Members

- record: branch-redundant-by-patch
- record: a-kill-by-pid-needs-an-owned-pid
- record: agent-worktree-discard-is-noted
- record: archive-then-delete-join
- record: default-branch-read-order
- record: lanes-start-in-tool-worktrees
- record: stale-safe-force-push
- record: stash-stack-is-a-shared-subject
- record: two-worktrees-one-branch
- record: worktree-setup-is-per-repo
- record: plain-push-asks
- record: when-a-worktree-may-be-removed
- record: worktree-reuse
- record: session-record-gone-folder
- record: agent-outside-home-tree-stops
- record: brief-destructive-git
- record: merge-deletes-batch-lanes
- record: refuse-git-after-missing-cd
- record: rm-after-cd-names-absolute-path
- record: rm-on-a-variable-needs-a-guard
- record: reuse-needs-checkout-proof
- record: pointer-edit
- record: guard-linked-node-modules
- record: git-env-set-refused
- record: pipe-hides-git-failure
- record: auto-mode-owner-acts
- record: rm-path-wrapper
- record: janitor-one-machine-wide-sweep
- ruling: r45
- ruling: fast-forward-clean-start
- ruling: dead-host-lock-keeps-tree
- ruling: own-476-c-refuse-cd-missing-folder
- ruling: handed-in-push-fourth-way
- ruling: push-batch-held-is-a-refusal
- ruling: own-agent-owned-processes
- record: readonly-agent-moves-no-checkout
- record: cloud-branch-delete

## Rulings

<!-- concept-rulings:begin -->
Built from store commit d50d342f863c79ca28c7897680f16ec7141616c5

Built from records commit 8546c09080b4c0efb8e888db3ddeaa4955cc1089

- owner, 2026-11-18T21:17:51-06:00: `"986 blind agents opinion is approved"` — store handed-in-push-fourth-way, step handed-in-push-needs-record
- owner, 2026-11-16T13:36:41-06:00: `"C: Refuse only a cd into a missing folder (Recommended)"` — store own-476-c-refuse-cd-missing-folder, step git-write-after-failed-cd
- owner, 2026-11-13T14:37:00-06:00: `"i agree ensure that triage marks that (14:37 CST) | if the excel lesson is specific to excel ... the takeaway ... is more broad (14:36 CST)"` — store own-agent-owned-processes, step agent-owned-processes
- owner, 2026-11-12T21:59:00-06:00: `"Q6 B — but theres probs some nuance here ponder it!"` — store fast-forward-clean-start, step fast-forward-clean-start
- owner, 2026-11-11T14:25:00-06:00: `"im good with either an actions workflow or a github token -- github token seems better? im very ambivalent to tokens being in all my cloud sessions its just a github token; Write access to this GitHub API path is not permitted through this proxy; i think my answer is G right -- the table view isn't too releveant if we have other ways around it right?; sure k is fine; . In the R44 child-repo sweep, a session on the owner's computer moves every repo's main to a ruleset that requires only all-jobs-passed and blocks deletion and force-push of main. Cause: a classic rule with many checks failed to"` — store r45, step merge-reads-ruleset
- owner, 2026-11-09T13:38:00-06:00: `"The coordinator chose a refusal, not an ask."` — store push-batch-held-is-a-refusal, step lane-push-frozen-in-batch
- owner, 2026-11-07T15:05:00-06:00: `"a live-form lock whose pid is dead keeps the tree unless the agent's stop row and idle proof exist (owner pick 15:05 CST Nov 7, confirmed 07:51 CST Nov 12)"` — store dead-host-lock-keeps-tree, step backlog-drain
- record, no date: A branch is redundant by patch, not by ancestry, ruling text: `` The sweep (`janitor-one-machine-wide-sweep`, the janitor is one machine-wide sweep) reaps a local branch when the branch is an ancestor of the base, or when `gi… `` — branch-redundant-by-patch, no step
- record, 2026-10-10: A kill by pid needs a pid this session started, ruling text: `` Rule `shared-trees-no-machine-wide-kill` says to kill only your own processes. `kill` with a literal pid is refused under rule `machine-wide-kill` when the pid … `` — a-kill-by-pid-needs-an-owned-pid, no step
- record, 2026-10-03: A discard or remove in a worktree, ruling text: `` Owner rulings: 2026-10-03 (the agent-owned worktree), 2026-10-11 ("Allow per-file", the untracked link), 2026-10-17 11:40 CDT (the per-file allow outside `.clau… `` — agent-worktree-discard-is-noted, no step
- record, no date: A remote branch delete after its archive push runs only when `&&` joins it, ruling text: `` The guard rule in `hooks/guard.py` for a delete after an archive push (its pinned id is the roadmap step's slug, kept in code and tests) refuses a remote branch… `` — archive-then-delete-join, no step
- record, 2026-10-16: Default branch read order, ruling text: `Owner, 2026-10-16: the branch-delete rule, the janitor sweep and the push guard read the default branch in this order.` — default-branch-read-order, no step
- record, no date: "The act." — lanes-start-in-tool-worktrees, no step
- record, 2026-11-08: "An agent's call." — lanes-start-in-tool-worktrees, no step
- record, no date: "Passes." — lanes-start-in-tool-worktrees, no step
- record, no date: "Not read." — lanes-start-in-tool-worktrees, no step
- record, 2026-11-08: "A variable target." — lanes-start-in-tool-worktrees, no step
- record, no date: "The refusal" — lanes-start-in-tool-worktrees, no step
- record, no date: "The pointer remedy" — lanes-start-in-tool-worktrees, no step
- record, no date: "An owner override lifts it" — lanes-start-in-tool-worktrees, no step
- record, 2026-11-23: A forced push is safe when it cannot overwrite newer work, ruling text: `The owner gets no prompt for a safe push, and no push overwrites newer remote work with a stale copy.` — stale-safe-force-push, no step
- record, no date: The stash stack is a shared subject, ruling text: `` CLAUDE.md says: "A stash entry belongs to no branch." The guard reads `git stash` against the whole stack, not only the working tree. `` — stash-stack-is-a-shared-subject, no step
- record, 2026-11-07: Two worktrees never hold one branch, ruling text: `Coordinator, 2026-11-07 14:29 CST, under lane override-plain-ask: the incident below gets its guard now.` — two-worktrees-one-branch, no step
- record, 2026-12-22: Session setup is one shared command, and each repo builds on it, ruling text: `Owner, 2026-12-22 23:08 CST (relayed): a repo's worktree setup "should've just pointed to claude-settings for this".` — worktree-setup-is-per-repo, no step
- record, 2026-11-23: A plain push is refused for main, an agent branch or an every-branch push that would update main or send an agent branch, and allowed for a stray branch, ruling text: `No plain push asks.` — plain-push-asks, no step
- record, 2026-12-23: When a worktree may be removed, ruling text: `` An agent's worktree is a folder directly under `<repo>/.claude/worktrees/` named `agent-*`, or `wf_<run>-<n>` for a workflow agent (`sweep._is_agent_worktree`).… `` — when-a-worktree-may-be-removed, no step
- record, 2026-12-28: Worktree reuse: a new agent claims a finished agent's tree, ruling text: `owner, 2026-12-28 11:20 CST: keep Windows Defender as light on this PC as we can, as part of the brake work.` — worktree-reuse, no step
- record, 2026-11-24: A session record whose folder is gone stands in no tree, ruling text: `A session record whose folder is gone stands in no tree, for a removal that the dirty, locked and unmerged keeps also guard (owner, 20:53 CST Nov 24 2026).` — session-record-gone-folder, no step
- record, 2026-09-06: An agent outside its home tree must stop, ruling text: `Each session writes only inside its own checkout.` — agent-outside-home-tree-stops, no step
- record, 2026-11-08: A spawn brief never orders a working-tree discard, ruling text: `` Rule `brief-destructive-git` in `hooks/guard_brief.py` refuses an Agent, Task or Workflow spawn to a writing role whose brief orders a working-tree discard (rul… `` — brief-destructive-git, no step
- record, 2026-10-25: A merge deletes its own branch only, ruling text: `Owner pick A for R42 part 2 (per-lane merge).` — merge-deletes-batch-lanes, no step
- record, 2026-11-16: Refuse a git write after a cd into a missing folder, ruling text: `` The guard refuses a git write after a `cd` only when the `cd` names a folder that is missing at check time. `` — refuse-git-after-missing-cd, no step
- record, 2026-10-27: A recursive delete after a cd names an absolute path, ruling text: `` Rule `rm-after-cd` in `hooks/guard.py` refuses a recursive `rm` (`-r`, `-R`, `--recursive`) with a relative target, when a `cd` joined by `;`, `&&` or a newline… `` — rm-after-cd-names-absolute-path, no step
- record, 2026-10-11: rm on a variable path needs a `:?` guard, ruling text: `` Bypass-mode sessions must not wait on the owner for Claude Code's critical-path `rm` prompt (owner ruling 2026-10-11). `` — rm-on-a-variable-needs-a-guard, no step
- record, no date: A test server is reused only with proof of its checkout, ruling text: `Lanes run in separate worktrees of one clone.` — reuse-needs-checkout-proof, no step
- record, 2026-11-09: "The mistake." — pointer-edit, no step
- record, no date: "The harm." — pointer-edit, no step
- record, no date: "The rule." — pointer-edit, no step
- record, no date: "Liftability." — pointer-edit, no step
- record, no date: "Value." — pointer-edit, no step
- record, no date: "What protects it now." — pointer-edit, no step
- record, 2026-10-20: Refuse an install or recursive delete through a linked node_modules, ruling text: `Yes.` — guard-linked-node-modules, no step
- record, 2026-10-14: A command that sets a git location variable is refused, ruling text: `` No agent command may set `GIT_DIR`, `GIT_WORK_TREE` or `GIT_INDEX_FILE`. `` — git-env-set-refused, no step
- record, no date: The guard refuses a piped git write with a command after it, ruling text: `` The `pipe-hides-git-failure` rule in `hooks/guard_stream.py` refuses a shell command (Bash or PowerShell) where a git write has its output piped into another co… `` — pipe-hides-git-failure, no step
- record, 2026-10-30: Which acts auto mode allows with no ask, ruling text: `Owner, 2026-10-30 16:24 CDT, relayed by the coordinator session: the auto-mode classifier keeps refusing the coordinator's routine acts, which the owner always …` — auto-mode-owner-acts, no step
- record, no date: "Fail-open." — rm-path-wrapper, no step
- record, no date: "Line endings." — rm-path-wrapper, no step
- record, no date: "One copy, in `janitor/`." — janitor-one-machine-wide-sweep, no step
- record, no date: "Parent and child." — janitor-one-machine-wide-sweep, no step
- record, no date: "A test run's leftover process is stopped once its folder is gone." — janitor-one-machine-wide-sweep, no step
- record, no date: "Stale registrations are pruned by git's own word." — janitor-one-machine-wide-sweep, no step
- record, 2026-12-23: "A stale agent lock does not keep a worktree." — janitor-one-machine-wide-sweep, no step
- record, no date: "Worktree removal." — janitor-one-machine-wide-sweep, no step
- record, no date: "Every `--confirm` run leaves a trace." — janitor-one-machine-wide-sweep, no step
- record, 2026-12-15: "One installer core, two thin installers." — janitor-one-machine-wide-sweep, no step
- record, no date: "The daily job's logs have a reader and no cap." — janitor-one-machine-wide-sweep, no step
- record, no date: "A branch leaves "checked out" with its worktree, in the same run." — janitor-one-machine-wide-sweep, no step
- record, no date: "`--tier1` is the one mode that acts without `--confirm`." — janitor-one-machine-wide-sweep, no step
- record, no date: "Leftover folders are deleted only when proven twice." — janitor-one-machine-wide-sweep, no step
- record, no date: "The sweep never runs code a repository supplies." — janitor-one-machine-wide-sweep, no step
- record, no date: "Automatic, and a repository opts out." — janitor-one-machine-wide-sweep, no step
- record, no date: "The default branch." — janitor-one-machine-wide-sweep, no step
- record, 2026-11-04: "Two triggers." — janitor-one-machine-wide-sweep, no step
- record, no date: "A reaped branch leaves a tombstone." — janitor-one-machine-wide-sweep, no step
- record, no date: "Liveness." — janitor-one-machine-wide-sweep, no step
- record, no date: "Proof." — janitor-one-machine-wide-sweep, no step
- record, no date: "Other tiers have their own records." — janitor-one-machine-wide-sweep, no step
- record, no date: A read-only agent moves no checkout it does not own, ruling text: `` Rule `readonly-shell-write` in `hooks/guard_readonly.py` also refuses a git verb that changes files or a branch, and `gh pr checkout`, run by a read-only agent … `` — readonly-agent-moves-no-checkout, no step
- record, 2026-11-11: A workflow deletes the merged and archived branches the cloud cannot, ruling text: `The cloud relay refuses a branch delete (ruling r45, how cloud sessions delete branches).` — cloud-branch-delete, no step
<!-- concept-rulings:end -->
