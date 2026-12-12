# Git-ignored files in worktrees: brief and plan (12:13 CST Nov 30, 2026)

## Brief (Sim Manager to the Plan agent, word for word)

Task: design how claude-settings should treat git-ignored files that live in a worktree, so that removing a worktree never destroys something of the owner's that exists nowhere else, and so that the answer does not rest on sessions remembering a rule.

Incident (Nov 30, 2026): worktree excel-ui-kit/.claude/worktrees/coord-1118 was removed between Nov 23 and Nov 30. Its tracked work was on main. Its git-ignored `local/` folder held the owner's backups of live files and a built workbook; they are gone. Which cleanup removed it is unknown (the janitor sweep, the merge tool's post-merge removal, or the desktop app's own worktree cleanup).

The owner's words, 12:07 CST Nov 30, on the option "a rule that backups and built files never live in a worktree, with the sweep unchanged": "does this have to stay on sessions remembering? I just dont know if things that are gitignored ought to be living inunique worktrees -- i'm trying to think of scenarios on this".

Repo: claude-settings, main d161a76ce6. Records and code named: docs/decisions/when-a-worktree-may-be-removed.md (lines 39-42 and 64-67: owner rulings of 2026-10-09 and 2026-10-15, ignored files are removed with the tree, "such as build output, packages or `.env.local`"); janitor/sweep.py near 785-940 and 2891; hooks/git_reads.py:203-207; janitor/test_sweep.py:8278 and :1625; the merge tool's post-merge removal; draft PR 4057 (archives DIRTY trees only).

Asked for: scenarios; options as mechanisms, not remembered rules ((a) keep the tree, (b) rescue then remove, (c) a write-time guard, (d) link folders to one shared place, (e) a combination), each with cost, misses, false alarms, the app's own cleanup, and whether it reopens the two rulings; a recommendation with the smallest first step that would have saved the lost files; premises with file:line.

Governing rulings, as arguments: a guard is built against a mistake Claude is likely to make, and names the mistake and the harm; a guard that goes red when nothing is wrong is spent; one home per capability; tracking must cost less than what it watches; a repo changes to fit a shared tool, never the tool to fit a repo.

## Plan (Plan agent, Opus, word for word)

New evidence first:
- **Second incident on record.** The kit's own `CLAUDE.md:39-41` already holds the remembered rule ("save outside every agent worktree... Two built files were lost this way on 2026-11-13"). A rule sessions must remember has now failed twice, so `building-guard-needs-incident` is met.
- **Lead on the remover, not proof.** `~/.claude/state/janitor-runs.jsonl` shows the sweep removed 2 worktrees in excel-ui-kit at 03:17 CST Nov 28. Those are its only removals in that repo after the 12:19 CST Nov 23 handoff that still named coord-1118. The log holds counts only, no paths (debt `live-lane-tree-removed-untraced`).

**1. Scenarios**

| Kind (source) | Class | Reason to live in a worktree? |
|---|---|---|
| Build output: `native/build`, `.build`, `DerivedData` (`sweep.py:3205`) | throwaway | yes, per-tree |
| Packages, venv, caches, `__pycache__/` (`worktree-setup-is-per-repo.md:5`) | reproducible at a cost (reinstall) | yes, per-tree |
| `.env.local`, copied-in secrets (`when-a-worktree-may-be-removed.md:66`, `ios-ship-is-one-shared-tool.md:14`) | reproducible from the main checkout or vault | only as a copy; the original belongs outside |
| Ignored real sources, generated code (`docs/debts/notes.md:528`) | irreplaceable if hand-edited; frequency unmeasured | no |
| Kit `local/` test copies of workbooks (kit `CLAUDE.md:38,47`) | throwaway | yes: an isolated copy per agent |
| Kit `local/` built workbooks for the owner | reproducible at a cost (rebuild) | no |
| Kit `local/` backups of live files | irreplaceable | no |
| Logs, PR drafts, screenshots in `local/` (seen in the main checkout's `local/`) | throwaway to low | no |
| `~$*` lock files, `*.bak` (kit `.gitignore:2-3`) | throwaway; `*.bak` unmeasured | no |
| `.claude/` tool state inside a tree | unmeasured | unmeasured |

Other repos' ignore files were not read: unmeasured. The answer to the owner's question: every kind with a reason to be per-tree is throwaway or reproducible, and every irreplaceable kind has none. The catch is that both share one folder and one file type, so path cannot tell them apart.

**2. Options**

- **(a) Keep the tree.** Add an ignored read to the clean test (`sweep.py:923`).
  - Cost: trees pile up; the 50-tree warning fires.
  - False alarms: every agent tree with a `local/` test copy stays for good, so the keep is spent.
  - Misses: the app's cleanup.
  - Reopens both rulings outright.
- **(b) Rescue, then remove.** Before removal, move non-throwaway ignored entries out of the tree.
  - Cost: one `git status --porcelain --ignored` per tree being removed, plus one rename per entry (same volume, no bytes copied).
  - False alarms: none that refuse; throwaway test copies get rescued too, so the rescue folder grows.
  - Misses: the app's cleanup and a session's own `git worktree remove`.
  - Rulings: the tree still goes and build output, packages and secrets still die with it, but the sentence at lines 41 and 66 changes. It needs the owner's word.
- **(c) Write-time guard.** Refuse a non-build ignored write inside a worktree.
  - False alarms: every test copy the kit tells sessions to make in `local/` (kit `CLAUDE.md:38`). A backup and a test copy are both `.xlsm` copied from OneDrive, so the guard goes red when nothing is wrong. Reject.
  - Covers the app's cleanup. Does not touch the rulings.
- **(d) Link durable folders to one shared place.** Uses the native `worktree.symlinkDirectories` setting (`worktree-setup-is-per-repo.md:15`), set per repo.
  - The only option that covers every remover, the app included.
  - Misses: hand-made trees, since the setting is the tool's.
  - Cost: parallel agents share one folder and can overwrite each other's copies. So link a new durable folder (say `keep/`), not `local/`.
  - Unmeasured on Windows: whether the link is a symlink or a junction, whether any remover follows it (that would destroy the shared folder), and whether the kit's `local/` ignore pattern, which matches directories only, would leave a symlink untracked and the tree dirty.
  - Does not touch the rulings.
- **(e) Recommended: (b) now, (d) after one measure, (c) never.**

**3. Recommendation**

First step: the rescue inside `remove_worktree` (`sweep.py:2964`, before the remove at `:2974`). It is the one home the sweep, the agent-end reap and the merge tool all pass through (`merge.py:2809`), so `merge.py` needs no change.

- Read `git_reads.porcelain(path, ignored=True)` and take the `!! ` lines.
- Delete with the tree: `build_dir_names` folders, trash names, a fixed package and cache set, and env-named files.
- `os.rename` the rest to `<config>/janitor/rescued/<repo-key>/<tree>-<stamp>/`.
- A failed rename keeps the tree, with reason `ignored-kept`.
- Append one row naming remover, tree and destination. This also retires the untraced-remover debt.

This saves the lost files only if the remover was ours; nothing in our code saves them from the app. The step that settles that is the measure in Next.

Tests that must go red first (test-author, `janitor/test_sweep.py`):
1. A sibling of `:8278`: a clean pushed tree with ignored `local/backup.xlsm`, `.env.local` and `build/out.bin`. The tree is removed, the backup is byte-equal under the rescue root, and the other two exist nowhere.
2. A raised `os.rename` keeps the tree and loses nothing.
3. The merge route (`remove_held_tree`) rescues the same file.
4. The row names remover, path and destination.
5. A tree with no ignored entry costs exactly one extra git start and no rename.
6. New anchors in `janitor/mutate_sweep.py`.

The existing `:8278` must stay green. Its fixture uses bare `build/`, which is not in `DEFAULT_BUILD_DIRS`, so the fixed throwaway set must hold it.

Proving check: test 1 is the incident replayed. Live: a `--confirm` preview prints `would rescue` for a tree seeded with `local/x`.

**4. Premises**

1. Ignored files go with the tree, by owner ruling: `docs/decisions/when-a-worktree-may-be-removed.md:41`, `:66`.
2. The clean test never reads ignored files: `janitor/sweep.py:802`, `:923`; the flag is off by default at `hooks/git_reads.py:203-207`.
3. A test asserts the removal: `janitor/test_sweep.py:8278-8299`.
4. The merge tool removes through the sweep, attended and fast: `merge/merge.py:2806-2809`.
5. All three routes share `remove_worktree`, whose marker holds a time only: `docs/debts/live-lane-tree-removed-untraced.md:4`; `janitor/sweep.py:2964-2974`.
6. The run log holds counts, not paths: `janitor/sweep.py:2711-2717`.
7. The sweep calls no WorktreeRemove hook, and the reap leaves it unwired: `docs/decisions/the-janitor-is-one-machine-wide-sweep.md:12`; `janitor/agent_end_reap.py:8`.
8. The build scan skips links: `janitor/sweep.py:3236`.
9. The repo opt-out file has one reader, with a `buildDirs` key: `janitor/sweep.py:260-281`.
10. The guard's checkout rules judge a write's checkout, not its ignore state: `hooks/guard_checkout.py:17-46`.
11. PR 4057 leaves ignored files out of its archive and covers the full sweep only (PR body, Behaviour).
12. The secret-name helper PR 4057 cites is not on main; `hooks/guard_env.py` has `is_env` (`:49`).

Open in the plan: the owner's word to amend the two ruling sentences as in (b); the rescue folder's lifetime (keep until the owner deletes, the planner's lean, or a time limit, which only defers the loss); one live measure in a scratch repo of what the app's cleanup and `git worktree remove` do to a linked folder, then decide (d).

Not read by the planner: the app's cleanup behaviour; other repos' ignore files.

## Refuter (Opus, 12:17 CST Nov 30): REVISE

Holds: all three removers in our code pass through `remove_worktree` (janitor/sweep.py:2964; callers sweep.py:3615, agent_end_reap.py:742, merge.py:2809); the rulings; the clean test; the test at test_sweep.py:8278; the run log holds counts only, so "the sweep removed it" is a lead.

Fails:
- The rescue folder `<config>/janitor/rescued/` sits in a folder the installer lands (landed-dirs.txt:15) and a refresh deletes every file the source lacks (install.ps1:568-574): the next install would wipe the rescued files.
- `is_env` is at hooks/guard_env.py:1853, not :49.
- Unknown, not weighed: Claude Code has a WorktreeRemove hook event, unwired (agent_end_reap.py:8). If the app's cleanup fires it, one hook covers every remover.

Simpler routes:
1. Fix where the files are made: the kit's backup and build steps write to the primary checkout's `local/` (found from git's shared folder). A kit-only change (the repo fits the shared tool), covers every remover, touches no ruling. Unknown: whether those steps are scripted or done by hand.
2. Keep the tree instead of moving files: same throwaway filter, reason `ignored-kept`. No rescue folder, no rename, no lifetime question, no secrets gathered in one place. Costs disk and tree count; the 50-tree warning shows it.

Must-fixes if rescue is built: measure first whether the app's cleanup fires WorktreeRemove and removes with --force; no second throwaway list (extend the opt-out file's `buildDirs` reader, sweep.py:260-281, or build_dir_names :3218; do not add bare `build/` to pass :8278); relock on a failed rename (as :2981-2987); if `git worktree remove` fails after the rescue, move the files back or rescue by copy; name the secret-file risk (credentials.json, *.pem, .npmrc gathered in one folder) and pick the folder's lifetime first.
