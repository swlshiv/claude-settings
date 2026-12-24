# When a worktree may be removed

## The ruling

Four idle limits. 30 min: agent-end reap. 1 h: unattended `--confirm`, a merged tree. 4 h: session-end agent rule. 24 h: unattended `--confirm`, a pushed tree that is not merged. Pushed is enough (HEAD need not be merged) for the agent-end reap and the `agent-*` rule only. A dirty tree goes only after its dirty state is archived to its origin ("A dirty tree", below), and a tree with unpushed commits only after they are ("Unpushed commits", below). Both go only in a full sweep run with no deadline.

Four routes remove a worktree. One is the unattended `--confirm` run. Two remove a tree under `.claude/worktrees/agent-*` without both of its conditions: the agent-end reap and the session-end sweep's agent rule. No route runs a remover a repo supplies (decisions `the-janitor-is-one-machine-wide-sweep` and `uniform-over-variants`, owner 2026-10-27 12:51 CDT). The merge tool also removes the worktree that holds the branch it merged (owner, 2026-10-25, step c44). It calls the sweep's `--fast` judgment with `--attended` for that one tree, so there is no idle wait. The tree goes when it is clean and its HEAD is in the merged head. No lock, live session or process may hold it, and it may not be the caller's cwd. A session record whose folder is gone stands in no tree, but a process inside still holds it (owner ruling, 20:53 CST Nov 24 2026; decision `session-record-gone-folder`). On the four routes, a failed read keeps the tree, except one process whose cwd cannot be read: it is out of scope, not inside.

A fast sweep (`--fast`) of a clone keeps every linked worktree whose HEAD is not in the default branch, and compares no patch. One `git rev-list` finds all those trees (`_unmerged_heads` in `janitor/sweep.py`), so none of them costs a git process of its own. When that read fails, the sweep keeps every linked worktree. A tree whose patch is in the default branch under another commit id waits for the full sweep. The merge tool's judgment of the one tree that holds the merged branch still compares patches. Owner, 2026-12-23 14:16 CST, "Gotcha please fix", to the finding that the after-merge sweep ran `git cherry` on each such tree. Measured 2026-12-23 on the Mac, one tree at a time, at a load of about 250 on 15 CPUs: about 26 minutes for some 165 trees before, in an after-merge run, and 106 s for 142 trees after, in a run that removed nothing (n 1 each).

### Idle limits, side by side

Every idle limit reads idle the same way: the newest mtime of the worktree's own `index`, `HEAD` and `logs/HEAD`. A younger tree is kept. A time that cannot be read keeps the tree.

| Idle limit | Route | Case it governs | Why this limit |
|---|---|---|---|
| 30 min or more | Agent-end reap, at each SubagentStop | A finished agent's worktree. The ending agent's own worktree waits the same limit. | A follow-up message to a finished agent resumes it in its own worktree. A hook cannot remove the tree its own shells stand in, so the ending agent's tree waits for a later hook. |
| 1 hour | Unattended `--confirm` run: the daily job and SessionEnd | Every worktree this route removes, together with the merged-or-pushed test below. | Unrecorded. |
| 4 hours | Session-end sweep, agent rule (`sweep.py --confirm`, no `--attended`) | A finished agent's worktree at `<repo>/.claude/worktrees/agent-*`, in the repository whose session ended. | Unrecorded. |
| 24 hours | Unattended `--confirm` run | A pushed tree that is not merged. A merged tree goes at 1 hour. | Pushed proves that a copy exists, not that the work is done. The remote keeps every commit. |

Each route keeps its own limit. A clean, pushed agent worktree that is not merged is governed by the agent-end reap (30 min) and the agent rule (4 hours). The unmerged 24-hour limit applies to it only on the unattended run.

### Safe work

- Remove only a clean folder where every commit on HEAD is on a remote branch (a detached HEAD counts). Pushed is enough for the agent-end reap and the session-end `agent-*` rule: HEAD need not be merged into the default branch (owner ruling, 2026-10-18 02:03 CDT). The unattended run needs more, as below. With no remote, every worktree stays. A route may add a merged or idle test of its own, as the unattended run does below.
- This covers every worktree reap, locked or not. `--confirm` unlocks, then removes, with `--force` only for a dirty tree after its archive ("A dirty tree"). If removal fails, the sweep restores the lock. After a cut-short remove, `_restore_cut_short` writes the deleted tracked files back from the index, never with `--force` (owner, 2026-10-15, review point 4).
- Shared-tree guard: `git worktree remove` passes a tree whose dirty files all equal blobs in pushed commits. The commits are HEAD, its merge-base with the default branch, and HEAD's reflog (20 entries). The tree has no unpushed commit and no untracked file. The locked, live-session and process reads still apply. Risk kind: incident, 2026-11-01 22:41 CST. Home: `git_reads.dirty_paths_are_pushed_copies`. Cost: at most 14 fixed git process starts per `git worktree remove` call on a dirty tree, then one `ls-tree` per candidate tried (at most 22) and one `for-each-ref` per matched candidate. No files written. No other call pays it. A test in `hooks/test_guard.py` proves the bound.
- A stale agent lock is judged by the rule in `the-janitor-is-one-machine-wide-sweep`.
- Owner grant, 2026-10-13 15:56 CDT: option A. The janitor's dirty test, which decides what counts as dirty, stays as it is. No junk-pattern change. A dirty tree that passes every check is archived, then removed ("A dirty tree", below): the owner's 02:30 and 02:33 words of 2026-11-29 CST, relayed by the Sim Manager and not typed in this lane, held the earlier closed rule stale.
- Re-measure `q_max` after the lane `worktree-hook-paths` merges. It is unmeasured until then.
- Fetch, owner ruling 2026-10-19 (CDT): `sweep.py` runs `git fetch --prune` in each repo before it judges a tree. It moves only remote-tracking refs. It drops a remote head the clone lacks, and keeps no tree as unreadable for it. Why: a local `origin/*` ref lags the remote, and the live read cannot test a head the clone lacks.
  - Orchestrator's call, 2026-10-19: the fetch runs in preview mode too.
  - Orchestrator's call, 2026-10-19: it passes `--no-tags`. Its timeout is 10 s, or the time left to the run deadline if that is less.
  - Orchestrator's call, 2026-10-19: a failed fetch adds `: fetch failed` to the reason of a tree kept as `unreadable-subject`. It keeps no other tree. The sweep judges other trees on the refs as they stand.

Reason for leaving the dirty test and the junk patterns alone: most `q_max` leftovers come from false refusals in this clone's worktree-remove hook, not from dirt. The dirty trees there held live work, and a removal lost it. The archive now protects that work ("A dirty tree").

### A dirty tree

Owner words, 2026-11-29 CST, relayed by the Sim Manager and not typed in this lane. 02:30: "I'm pretty sure this has to be stale". 02:33: "the check does literally supposed to say may be stale now -- if anything you're quoting something from october that's very clearly going against what we've discussed since no?". 02:36: "i lean to every repo -- what's the losS?". 02:39: "why cant it be every repo including public with some exclusive carveouts like if a worktree gets 'tagged' private/secret etc?". The Sim Manager read these as holding the 2026-10-13 sentence "A dirty tree is never reaped" stale. At 12:11 CST the owner typed "approved" in the Sim Manager chat, relayed to this lane, on option "(a) Every repo, with the built carve-outs (recommended, your lean). A tree is kept when it carries a .no-archive tag, a secret-named file, a token-shaped change, or is large. Gain: one behaviour everywhere. Lose: a secret the three checks miss goes public." So every origin archives, public ones included, and the repository's visibility is not read. The outcome the old sentence protected was work that a removal loses. The archive protects it now: the dirty state sits on the origin before the tree goes (rules `shared-trees-archive-then-delete` and `verification-recovery-independent-of-state`). The risk the owner accepted: a secret that the name, token-shape and size checks all miss goes to a public origin.

Owner words, Dec 23 2026, typed in the building session's chat. 14:45 CST: "mechanize the rule in code then so that it's not just prose?" (rule `shared-trees-archive-then-delete`). 15:11 CST: "good correct", to the question "Do I take b on both: archive each helper's own tree at its end, and archive detached dirty trees too?". At 15:10 CST he said that this day's discussion weighs more than the November limits of this record.

Where it runs: the sweep (`janitor/sweep.py`) in a full run with no deadline: the daily job and a person's run. Not the SessionEnd run (its budget has no room for a push), not the agent-end reap, not the merge tool's fast judgment. Each still keeps a dirty tree.

When it runs: a dirty tree that passes every other check of the route (no lock, no live session, idle limit met, pushed, no process inside).

The archive:

- One commit of the dirty state on top of HEAD, built in a temp index, so the tree's index, branch and files do not move. Tracked edits, deletes and untracked files go in. Git-ignored files do not. An index-only delete whose file is still on disk archives that file. When the index differs from HEAD, the commit has a second parent: a commit of the index's own tree on HEAD. A staged blob that the files on disk no longer hold stays reachable from the archive.
- Pushed to `archive/<branch>` on the tree's own origin. A ref of that name whose commit the pushed one contains is moved forward, never forced. Any other taken name gets `-1`, `-2` and on (`ARCHIVE_COPY_SUFFIX` in `hooks/guard_push_delete.py`). The push sends no tag and no submodule, and stops only on a hang (`hang-stop`).
- The sweep reads the remote ref back with `git ls-remote`. The tree goes only when it equals the pushed commit.
- Right before the `--force`, `remove_worktree` reads the tree again (`dirty_tree_unchanged`): the tree of the files on disk and the tree of the index must equal what the archive took, or, for a tree with build output only, nothing outside the build folders may have changed. A file written after the archive keeps the tree, and the archive stays on origin.
- Removal goes through `remove_worktree` with one `--force`, set only after those proofs. One `--force` does not lift a lock: the unlock step runs first, as before.
- Build output stays out: every folder `build_dir_names` names (`build-dirs-reaped-at-agent-end`), ignored or not, and every trash folder, unless git tracks a file in it. A tree whose only dirty state is that output is removed with no archive and no push.

Keeps, each with a printed reason that starts `dirty:`:

- An origin that does not take the push (none, or one that refuses it): the failed push keeps the tree. No origin is read for its host or its visibility, and the retired `archiveDirtyPublic` key in `.claude/janitor.json` is ignored.
- `.no-archive` in the tree root, or `noArchive: true` in the repository's `.claude/janitor.json`.
- An untracked or newly added (on disk or staged) file with a secret name: `.env*` except `.env.example`, key and certificate files, credential stores, cloud keys and infra state (`SECRET_FILE_PATTERNS` in `names_secret_file`, `hooks/guard_env.py`, the one list).
- A token shape (`SECRET_SHAPES` in `skills/waiting-page/export_page.py`; the `email` and `address` shapes name a person, not a credential, and keep nothing) in the whole content of any file the archive would hold: every untracked file, every changed tracked file as it is on disk, and every index blob that differs from HEAD (`_content_scan` in `janitor/sweep.py`). A binary file is scanned as bytes, so a token in plain ASCII keeps the tree, and one in UTF-16 or compressed form is not seen. A file the scan cannot read keeps the tree as unknown: over 1 MiB, past 32 MiB read in all from that tree, not a regular file (a pipe or a socket is never opened), or unreadable. A link is not followed; its target text is scanned. The archive runs the scan again just before it builds the commit. A token already committed in a tracked file keeps the tree when that file is changed: the scan reads the file, not the diff.
- A token shape in the name of an untracked or newly added file.
- A failed check of the commits of HEAD that origin's branches lack ("Unpushed commits"), since the push sends them too.
- A submodule or a nested repository, which the archive commit stores as a pointer only.
- A failed push, a read-back that does not match, or a tree that changed after the archive.

A detached HEAD archives under `archive/<folder name>`.

Cost, per full run: no `gh` call. For each archived tree: at most one push when its name is free, at most two more pushes, one `ls-remote` and one `merge-base` for each taken name, and at most one `ls-remote` for the read-back. Each secret check adds at most one `ls-remote` and three `git log` runs for the commits of HEAD. Files written, for each archived tree: the state tree is built at most twice (for the commit, and for the check before the `--force`), each time in a temp index file that is deleted at once, with a loose object for each file on disk that origin's object store lacks (`add -A`) and for each tree. Each `write-tree` of the tree's own index writes loose tree objects. `commit-tree` writes the archive commit, and the staged commit before it when the index differs from HEAD. Those objects stay in the repository's object store until git prunes them. Nothing else on disk is written. Local git reads on each dirty candidate are unmeasured. The content scan reads each file on disk once per scan, at most 1 MiB a file (`ARCHIVE_SCAN_FILE_BYTES`) and 32 MiB a tree (`ARCHIVE_SCAN_TOTAL_BYTES`), no process start; staged blobs add two `cat-file` starts a scan. The judge and the archive each scan, so a tree is scanned at most twice. The caps bound the regex time on a candidate and keep a sweep run from reading a big dump. A file over a cap is more likely data than notes, and a tree keeps rather than push it unread. A preview pushes nothing and writes none of the archive. No test pins these counts.

### Unpushed commits

A clean tree with commits that neither a remote head nor the default branch holds is archived, then removed, with its local branch.

Where it runs: a full sweep run with no deadline, the same as for a dirty tree, and the agent-end reap for the ending agent's own tree only. The SessionEnd run, a preview, `--fast` and the merge tool push nothing.

The sweep archives a tree only when all of these hold:

- It sits directly under `<repo>/.claude/worktrees/` and is clean.
- It has no lock, no live session and no process inside.
- It is idle 4 hours (an `agent-*` tree) or 24 hours (any other), with `--attended` too.
- Origin lists no branch of the tree's branch name.
- It has no `.no-archive` file, and its repository has no `noArchive`.
- The secret checks pass on the commits that no listed head reaches: each file name they add or change (secret names and token shapes), each commit message, and each line a commit adds, a merge's own lines included (`_unpushed_leaks`; the name list and token shapes of "A dirty tree"). Removed and context lines are not read. A binary file that a merge commit itself changes keeps the tree, since git shows no lines for it. A diff over 32 MiB (`ARCHIVE_SCAN_TOTAL_BYTES`) keeps the tree.

The commit that was scanned is the one pushed, to `archive/<branch>`, or `archive/<folder name>` for a detached HEAD, with the move forward, the `-1` to `-19` suffixes and the read-back of "A dirty tree" (`_push_archive`, one home for both). The sweep then judges the tree again by the rules above, where it now reads as pushed, and removes it without `--force`. A HEAD that moved since keeps the tree, and the archive stays. The local branch goes with a tombstone and a restore-log line, unless a protected prefix holds it. Every keep has a reason that starts `unpushed:`, or is `unreadable-subject`.

At agent end, the reaper pushes the own tree's commits under the same secret checks, origin-branch test and opt-outs, when the tree is clean and no live session stands in it (`archive_own_tree`). A Claude agent lock does not stop the push; any other lock does. The tree stays. There is no idle wait and no process check, since a push changes nothing in the tree. A failed push or a secret leaves the commits unpushed.

Risk accepted with "A dirty tree": a secret that the name and token-shape checks miss goes to the origin, a public one included.

Cost, per full run, for each tree that reaches the archive check: at most one `ls-remote` and three `git log` runs, each with a temp file for its input, and, for a tree that is archived, at most one push and one read-back `ls-remote` (at most two more pushes, one `ls-remote` and one `merge-base` for each taken name), then a second judgment of the tree. Files written: a tombstone ref and a restore-log line for each branch deleted. Per agent end, only when the own HEAD is on no remote-tracking ref: at most the same reads and pushes. Every other agent end adds at most one local `git branch -r --contains`. No test pins these counts.

### Unattended run

Owner ruling, 2026-10-01: every `--confirm` run, the daily job and SessionEnd included, needs both of these to remove a worktree:

- Merged, or pushed and idle 24 hours. Merged means HEAD holds no commit that the default branch lacks. The test is the redundancy test of `a-branch-is-redundant-by-patch-not-by-ancestry`, by ancestry or by patch, read in the worktree. A fast sweep tests ancestry only (above). A pushed tree has every commit on a remote branch that the remote lists now (`git ls-remote`, after the run's fetch, see Safe work). A listed head that the clone lacks is dropped: it cannot hold a commit of the tree. It is removed once it is idle 24 hours, merged or not (owner ruling, 2026-10-09), because the remote keeps every commit. A remote that cannot be read keeps the tree. Git-ignored files went with the tree, a local secrets file too (owner ruling, 2026-10-09); changed by the owner, 2026-11-30 12:24 CST: only throwaway ones go (owner: "our removers keep any tree that holds an ignored file outside build and package folders, with the reason shown").
  - A tree with any other git-ignored entry is kept, with reason `ignored-kept`. The reason names the first three such entries and ends with their total (`total: N`, or `showing 3 of N` when it cut the list).
  - Throwaway, a build folder: `DEFAULT_BUILD_DIRS`, or the repo's `buildDirs` in `.claude/janitor.json`.
  - Throwaway, a package or cache folder: a whole path part at any depth, one of `node_modules`, `__pycache__`, `.venv`, `.ruff_cache`, `.mypy_cache` or `.pytest_cache` (`PACKAGE_DIRS`). The three cache names are the Sim Manager's pick (13:56 CST Nov 30, undoable, not an owner word).
  - Throwaway, a named file: `.claude/settings.local.json` (`THROWAWAY_PATHS`), matched from the tree root only. A nested copy keeps the tree.
  - Throwaway, a reap trash folder: a name ending `.reap-trash-` and 12 hex characters.
  - Throwaway, an env file on the allow list. The test is on the file's own name, at any depth, and is case-sensitive. The name must be exactly `.env`, or `.env.` followed by `local`, `development`, `test`, `production` or `staging`, optionally followed by `.local`. So `.env.local` and `.env.development.local` go. `.env.bak` and `.env.save` keep the tree. A remover errs toward keeping (machine lane's pick).
  - Throwaway, a symlink whose target resolves outside the tree, a dangling target included, whatever its name and with no `buildDirs` entry (owner, 17:02 CST Dec 4 2026, Q106a "approved"). The link is a pointer, so its target is not the tree's to keep. A real folder is judged by name. A link whose target lies inside the tree is judged by name. A Windows junction and a Windows directory symlink follow the symlink rule (machine lane's reading of that ruling, applied by step `sweep-unlinks-junction-husk`, Dec 6 2026). For a junction, `git worktree remove` exits 0 and leaves the tree folder holding only the junction. The shared remover, `remove_worktree` (the sweep, the agent-end reap and the merge tool all call it), then clears that folder: it unlinks the junction and never follows it. It keeps the folder when it finds a real file in it, and records that as a leftover, never as an error: an error keeps the branch. A dangling junction is removed whole by git, so it leaves no folder.
  - A secret file with no env name (`credentials.json`, `*.pem`, `.npmrc`) is not throwaway. It keeps the tree: the safe side.
  - The remover does not call `is_env` (hooks/guard_env.py). That test is a `.env` prefix test, except `.env.example`, so it also holds `.env.bak` and `.envelope.xlsm`. A guard errs toward refusing, so the broad test fits there. A remover errs toward keeping, so it takes the allow list.
  - `PACKAGE_DIRS` is kept apart from `DEFAULT_BUILD_DIRS` because the agent-end reap deletes build folders from live trees, and packages must survive there (machine lane's pick, 2026-11-30 12:19 CST).
  - The keep covers our three removers (the sweep, the agent-end reap, the merge tool), which share `decide_worktree`. It does not cover the desktop app's own worktree cleanup.
- Idle 1 hour.

The worktree must also be fully pushed or archived first ("Unpushed commits"), and clean or archived first ("A dirty tree"). No live session and no process may be inside. An unreadable process is judged by `unattended-sweep-stops-proven-orphans`. The lock must be gone, or its host process must be gone.

Strict is the default. A job that an older installer wrote passes no flag, so it is strict at once, with no reinstall. A person who wants the old rules passes `--attended`. The launchd plist, the Task Scheduler task and the SessionEnd hook never pass it. The agent-end reap takes no flag.

Reason: pushed proves that a copy exists. It does not prove that the work is done. The reasons for the other conditions are in `the-janitor-is-one-machine-wide-sweep`.

### Agent-end reap

Owner rulings, 2026-10-15 and 2026-10-16 (including the 30 min wait, 00:47 CDT).

At each SubagentStop, the reaper (`janitor/agent_end_reap.py`) removes each finished agent's worktree that is idle 30 min or more. The ending agent's own worktree is not removed at its own end; its unpushed commits are pushed at once ("Unpushed commits"). It waits the same idle limit as the others, and so do its build folders (`build-dirs-reaped-at-agent-end`). A later agent end, or the session-end sweep, removes it. Reason: the hook cannot remove the tree its own shells stand in, so a tree is removed only from a later hook, whose cwd is in another tree. The wait also keeps follow-ups working: a message to a finished agent resumes it in its own worktree, and a removed worktree makes the agent stop (`an-agent-outside-its-home-tree-must-stop`).

**Order.** The reaper judges the least recently judged tree first, by rotation, not by a per-tree time. Each run takes git's list of worktrees and starts just past the tree the repo's cursor names, then wraps to the top. The cursor is one line in `state/agent-end-cursor-<key>.txt`, beside the payload log; `<key>` is a hash of the repo's real path. The cursor names the newest tree the run judged that it kept, and the run writes it after each such tree, so a run the app's hook limit kills still leaves its place. A tree whose removal failed counts as kept. A run that kept no tree writes no cursor, so the old cursor stands. A missing or unreadable cursor, or one that names no listed tree, gives git's order from the top. The order changes no tree's keep-or-remove verdict (`test_order_changes_no_decision`).

Owner ruling, 2026-11-25 19:11 CST, in the consultant's chat (chat inbox item `fb-1911-1`): the owner typed "approved" on this option, which makes the agent-end reaper judge the least recently judged tree first: "(a) Yes, merge it after review (recommended). Gain: every tree gets judged; about 28 to 34 GB freed. Lose: a live lane's tree could be hit by the known debt (a tree removed with no record of who did it) more often."

Measure behind the ruling: 44 of 80 trees were never judged under git's order. Cost per agent end: at most one lock file open (the file is kept, at most one per repo, empty). When a tree is queued, the stage reads push state at most once (`test_the_stage_reads_push_state_once`), in place of a `git rev-list` per judged tree, even when no tree reaches the push check; the process starts of that read (`git rev-list`, `git ls-remote` per remote, `git remote`, `git cat-file --batch-check` and the `git rev-parse` reads that name the repo) are not pinned. No `git cherry` runs on a queued tree (`test_agent_end_runs_no_patch_read`). The ending agent's own unpushed tree has its own reads, `git cherry` included ("Unpushed commits"). The cursor is read at most once, then written through a temp file and a rename at most once per kept tree judged. Each write holds one path of at most 4096 characters and a newline. No timer and no long-lived process. The next run reads the cursor. The test `test_a_run_writes_at_most_one_cursor_file_of_bounded_size` in `janitor/test_sweep.py` proves at most one cursor file and at most one lock file per judging run, and a size of at most 160 bytes a tree plus 256 on its fixture. That a killed holder frees the lock is not pinned by a test: the kernel drops the lock with the process. The 4096 cap is `CURSOR_MAX_CHARS` in the code; that test checks a looser bound.

**One stage per repo, and a cheap one** (owner, 15:00 CST Dec 23 2026: "yup work through all 5", finding 5: killed stages left no cursor). The stage takes a lock that is tried once, `state/agent-end-cursor-<key>.txt.lock` (`one_stage_per_repo`). A second agent end of the same repo skips the trees, with a skip row, and still stops its own agent's processes. The kernel frees the lock when its holder is killed. The stage reads push state once for all queued HEADs (`sweep.prime_pushed`). It runs no patch read (`git cherry`); the ancestry read stays. `test_a_second_stage_in_the_same_repo_skips`, `test_the_stage_reads_push_state_once` and `test_agent_end_runs_no_patch_read` in `janitor/test_sweep.py` prove these. Given up: a squash-merged tree on no live remote head, such as one whose remote branch was deleted after the merge, waits for the daily run or a person's sweep.

Accepted risk: debt `live-lane-tree-removed-untraced` (a live lane's tree removed under it, with no record of the remover). The owner's approval accepts it.

Unmeasured: the "about 28 to 34 GB freed" in the option. One read on 2026-11-25 found `.claude/worktrees` at 2.9 GB, 2.54 GB of it in 56 agent trees. The 28 to 34 GB figure is not confirmed.

Owner ruling, 2026-10-15 19:43 CDT: remove the tree even when it holds git-ignored files, such as build output, packages or `.env.local`. Changed by the owner, 2026-11-30 12:24 CST: only throwaway ignored files go with the tree; any other ignored file keeps it (see Merged, or pushed and idle 24 hours). The same ruling wants the agent's own shells stopped first. That half is built, gated by a per-agent process marker: see "A finished agent's tree" below.

A worktree is removed only when all of these hold. A read that cannot tell keeps it.

- It is idle 30 min or more.
- It is clean: no uncommitted and no untracked file.
- It is pushed and unlocked, or it is locked by this session's host and the agent is proven finished (next section).
- No live session uses it (read 2 of the reaper, `agent-end-reap-stops-what-a-finished-agent-left`), and no process has a cwd inside it. A session record whose folder is gone stands in no tree (decision `session-record-gone-folder`). The sweep's unknown record read keeps the tree (`unreadable-subject`, its keep reason). A finished agent's marked processes are the exception (next section). A `git worktree remove` that a session runs is read by the guard. A live process in the tree refuses it, whatever the record read says. A failed process read refuses it with the shared-tree deny. An unknown session-record read is a noted allow (`subject-unread`), on a forced remove only. An unforced remove passes with no note, because git itself refuses a dirty or locked tree.

#### A finished agent's tree

Coordinator picks, 2026-11-07 14:43 CST and 15:05 CST (pick B), under the owner's ruling of 2026-10-15 19:43 CDT. A finished agent's own shells, such as a dev server, have the live host as parent. At a later agent end, a tree locked by the host is unlocked and removed only when all of these hold:

- The agent's own SubagentStop row is in the agent-end payload log (`state/agent-end-payloads.jsonl`), and the row's `at` is not older than the agent's transcript. An older row is from before the agent was resumed. A missing row keeps the tree.
- The agent is not listed as running in the SubagentStop payload's `background_tasks` (each entry has `id`, `type`, `status`, `agent_type` and `description`; `id` is the agent id). A running entry keeps the tree. A missing or malformed field keeps it too. This is an extra safety, not the proof.
- `<transcript_path minus .jsonl>/subagents/agent-<id>.jsonl` exists and has been idle 30 min or more.
- The tree is clean and pushed. This route keeps a dirty tree: only the sweep's full run archives one ("A dirty tree").
- Each process with a cwd inside the tree is proven the agent's own (the marker rule below), or no process has one.

A process inside keeps the tree unless the marker rule proves it the agent's own. A session's own process (the host, its tool shells, a sibling lane's shell) has a cwd and a parent chain like the agent's shell, so the parent chain alone proves nothing. `background_tasks` is not proof that an agent still runs either. 64 of 213 mid-run (payload, agent) pairs were unlisted in `background_tasks`, with quiet gaps of 6.4-16.2 min (measured 2026-11-07 from the session payload log). That is why the stop row is required.

**The marker rule.** The stall-watch hook (`hooks/stall_watch.py`) puts `export CLAUDE_AGENT_ID=<agent_id>` in front of the wrapper of each background agent Bash call; a worktree agent's call gets the marker alone, with no wrapper (decision `stall-watch`, Worktree agents get the marker only). Each process the job execs then holds that id, the agent marker, in its exec-time environment (`hooks/proc_env.py`, `AGENT_TAG_NAME`, `entry_value`). A foreground call is not rewritten, because Claude Code checks permission rules on a hook's rewritten input; its processes are unmarked. The reaper (`sweep.host_child_stops`, `sweep.agent_mark`) stops the processes inside a finished tree only when all of these hold, and any failed read keeps the tree and stops nothing:

- The tree's basename is `agent-<id>` with `<id>` 17 hex characters. Any other name keeps.
- Each pid inside holds the agent marker equal to that id, or holds none and a marked pid inside the tree descends from it (found by climbing parents from each marked pid, at most 64 steps, stopping at PID 1 or the host). A background job's `( )` subshell is such a pid: it is a fork, so unmarked, and the processes it execs are marked. An unmarked pid no marked pid descends from keeps the tree, and so does any other id.
- This process and its ancestors are never in the stop list.

The parent of a left-behind job is any pid, not the host: an orphan lands on PID 1, so a proof that climbed to the host would never fire. The marker proves the pid, and the descent proves its unmarked shell.

The unlock comes first (`sweep.unlock_for_removal`, which the removal path in `reap_worktrees` calls before `stop_and_settle` stops a process in the tree; `handle` signals `_decide`'s orphan pids earlier, with no unlock); a failed one stops nothing. `sweep.host_child_stops` lists the pids deepest first. `stop_and_settle` in `janitor/agent_end_reap.py` signals them in that order and reads the process table again. A read with an empty table ends the wait, and the tree may be removed. The first read that still shows a pid only records those pids. A later read that still shows a pid, and where none of the recorded pids has gone since the read before, ends the wait with the tree kept (no progress; `handle` passes `math.inf`, so no clock ends the wait; decision `hang-stop`). A pid that first shows after that first read never counts as progress. A pid still alive, or a failed read of the table, puts the lock back and keeps the tree (`sweep.relock_worktree`, called from `reap_worktrees`). The row's reason names which, and `relocked` says whether the lock went back (`reap_worktrees` sets it).

Measured facts (Linux, 2026-11-07): an orphaned server lands on PID 1, not on the host. Each Bash call is its own session leader, so a process group or session id cannot span calls. An export reaches the children the call execs and not the call's own bash. The job's `( )` subshell is a fork, so it is unmarked, and the children it execs are marked. The harness sets no agent marker. The macOS read of the marker was measured for one process on Nov 29 (`hooks/proc_env.py` `entry_value`, 05:43 CST). Unmeasured: the macOS read for other processes (where it fails to read, the process reads as unmarked, so a marked server there is not proven and the tree is kept, which is the safe side), and whether an `export` line before a foreground agent call prompts in a local default-mode session (debt note, foreground agent servers). Windows reads nothing, so every process is unmarked and the tree is kept.

Cost, at a later agent end, per finished tree with a process inside: an environment read per pid listed inside. Also a `ps` read per ancestor climbed from each marked pid (shared ancestors are not read again), and none for an unmarked pid. macOS adds an `lsof` batch for the cwds, in the enumeration. No timer, no file. The spawn-count test in `janitor/test_sweep.py` pins the `ps` count.

The live lock reads `claude agent agent-<id> (pid N start S)`, where S is clock ticks since boot, field 22 of `/proc/<N>/stat` (measured: host 159, start 181). On Linux the host proof matches S against that field: a match is the live host. A mismatch or a dead pid names no live host, so no process can be ruled out as the agent's. The tree is kept unless the finish proof above holds (coordinator pick, 2026-11-07 15:05 CST, confirmed 2026-11-12 07:51 CST; the owner may overturn it). The date-form lock `(pid N start <date>)` with a dead pid is still a stale lock on its own. A platform that cannot read it (macOS, Windows, where the unit is unmeasured) leaves the host unproven: the lock stays and the tree is kept. The lock is re-read and lifted just before the removal; a failed re-read or unlock keeps the tree. An unlocked tree keeps the rule above.

Code: `janitor/agent_end_reap.py` (`stopped_agents`, `agent_finished`, `stop_and_settle`, `reap_worktrees`, `cursor_path`, `read_cursor`, `write_cursor`, `resume_after_cursor`, `one_stage_per_repo`, `archive_own`), `janitor/sweep.py` (`decide_worktree` and its parameter `finished_host_lock`, `decide_agent_end_worktree`, `archive_own_tree`, `host_child_stops`, `agent_mark`).

Session start warns when more than 50 agent worktrees exist. An agent leaves its worktree clean, and a later agent end removes it once its commits are pushed. The builder agent definition says so. The test-author commits and pushes to the branch its brief names.

### Session-end sweep, agent rule

Owner ruling, 2026-10-14: the session-end sweep (`sweep.py --confirm`, no `--attended`) removes a finished agent's worktree. It runs in the repository whose session ended, and no other (owner ruling `watchers-sessionend-250a`, one repo at SessionEnd, machine-wide only in the daily job; confirmed by `own-828-a-sessionend-this-repo-only`, this repo only at session end, 2026-11-14 19:57:58 CST; the janitor decision `the-janitor-is-one-machine-wide-sweep`, "Two triggers", says the same). The check is `SweepsOnlyTheEndingSessionsRepository` in `janitor/test_session_end_sweep.py`. The daily job's run of the same command covers every repo. The rule ADDS to the removals of the unattended run. It never narrows them. It removes a tree only when all of these hold:

- Its path is `<repo>/.claude/worktrees/agent-*`, a branch or a detached HEAD.
- It is clean, unlocked, and idle 4 hours. No live session and no process has a cwd inside it. A session record whose folder is gone stands in no tree (decision `session-record-gone-folder`).
- Its tip is on GitHub, read after the run's fetch (see Safe work). Two reads must both pass: `git ls-remote --heads` read now lists a head that holds HEAD (owner ruling 2026-10-14: the read is live, never a local `origin/*` ref alone; a listed head the clone lacks is dropped), and `git branch -r --contains HEAD` is not empty.

A read that fails or cannot tell keeps the tree. The report line names its path and the reason `unreadable-subject`. The sweep runs no script the repo supplies, whatever its `package.json` defines.

Reason: a lane pushes `HEAD:<lane>` from a local branch of another name, so a branch-upstream read called many trees never pushed. An agent's tree under `<repo>/.claude/worktrees/` is named `agent-<something>`, so this rule covers it. A checkout with another name under that folder is not covered.

Kind: process
Home: janitor/sweep.py
Home: janitor/agent_end_reap.py
