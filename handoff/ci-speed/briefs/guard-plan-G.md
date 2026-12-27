# Plan G. A `cd` out of the session's checkout while a workflow runs

**The refuter's changes win over the plan where they differ.**

## protects

No decision record exists for this act. The mistake is three banchi incidents, the last at 03:15 CST Dec 25, 2026 (from the brief): the main session's folder moved to another repository, and the next agent's worktree was cut from that repository. That meets rule building-guard-needs-mistake-or-grant. The words "Wanted: a guard" come from the banchi session's mail and are not an owner quote.

The nearest rule is `other-checkout` (record an-agent-outside-its-home-tree-must-stop):
- Owner, page item 143 b, 2026-11-01 17:25 CST (paraphrased in the record): the shared guard refuses a `cd` into another checkout, for every repo.
- Coordinator, not owner, 2026-11-02 10:06 CST: a clone of another repo passes, because a session's normal cross-repo work goes there and no incident names it. Three incidents now do.

## cause

Code read at origin/main 69a0eabe00.

PREMISES
- "`other-checkout` may already refuse a part": holds. It refuses a `cd` into another checkout of the same clone, or into a separate clone of the same repo.
- "A guard is the way to stop it": fails as the only route. Claude Code has a setting that ends the carry-over, and the repo does not use it (no hit for PROJECT_WORKING_DIR on main).
- "The next agent's worktree follows the session's folder": consistent with what I measured, but not proven. In this cloud session all 47 workflows and their worktrees sat in one repo.

WHAT other-checkout MISSES (hooks/guard_checkout.py)
1. A `cd` into another repository. Line 566 counts a separate clone only when _same_repo is true. This is the incident.
2. Any `cd` from a folder in no checkout (line 703, `if not own: return ""`; debt other-checkout-cwd-outside).
3. Forms it does not read: `cd "$VAR"`, `cd -`, a bare `cd`, `popd`, `chdir`, `sl`.
4. It never asks whether a workflow runs.

ROOT CAUSE
In the main session, a `cd` carries to later calls when the command succeeds and ends inside the project folder or an additional working directory (Claude Code tools reference, "What persists between commands"). Otherwise the app resets the folder and says so. Subagents never carry a `cd`. The committed settings.json lists no additionalDirectories, so the Mac's own settings or a wider start folder probably let the move persist (unknown).

MEASURED IN THIS SESSION'S TRANSCRIPT
While a workflow ran, 43 `cd` calls ended outside the session's worktree. The app reset all 43, and none moved the session to another repo. So a guard on the `cd` text would have refused harmless calls here: up to 13 that touched other repos, and 30 more if scratch folders counted.

## change

RECOMMENDED: end the carry-over with one setting, and build no guard.
Set `CLAUDE_BASH_MAINTAIN_PROJECT_WORKING_DIR` to "1" in the `env` block of settings.json. The docs say it returns to the original working directory after each Bash or PowerShell command in the main session. `cd X && command` still works, nothing is refused, and it needs no process, file or transcript read.

Step 1. Probe before any edit, under the standing Haiku probe grant (owner, 2026-12-04 23:12 CST). Use two scratch git repos A and B, start in A, add B as a working directory, and load a throwaway plugin whose hook records each call's cwd. Run `cd B` in one call and `pwd` in the next.
- Without the setting, the second call must stand in B (the defect).
- With it, the second call must stand in A.
- Repeat after EnterWorktree: the folder must return to the worktree, not to the primary checkout.
Step 2. Test-author: add the env row beside the existing ones in hooks/test_wrappers.py (near line 1269), red first.
Step 3. Builder: add the settings.json line and the README.md list entry (line 111).
Step 4. Record-writer: add a section "The session's folder does not carry over" to an-agent-outside-its-home-tree-must-stop, with the three incidents, the probe result and the cost.
Step 5. After install, one banchi session repeats the two-call probe on the Mac.

Cost to weigh: this changes every session in every repo. A session that runs `cd repo` alone and then works in later calls must name the folder in each call. A later relative write would land in the start folder. A cloud session started in /home/user felt this only before it entered a worktree: two calls here carried a `cd` that way. This is undoable, so ask a refuter, not the owner, before the build.

FALLBACK: only if the probe fails, build the guard.
- New rule id `workflow-cwd` in hooks/guard_checkout.py, called in judge() (hooks/guard.py) right after other-checkout. An owner override lifts it.
- It judges where the shell ends, not the word `cd`: dir_before_segment past the last segment (hooks/guard_core.py:1751, read only) already ends a subshell's `cd` at its parenthesis.
- It refuses when all hold: main session, foreground Bash or PowerShell, a local workflow is open, the end folder is in a checkout, and that checkout's git common dir differs from that of the folder the workflow was launched in.
- Open workflows come from scan_jobs in hooks/stall_watch.py (`flows`), extended to give each launch record's cwd. The transcript is read only when the end folder's repo differs from the current one.
- Refusal text: run it as `( cd <dir> && <command> )`, or use `git -C <dir>`. Both pass the first time.
- A move back to the launch repo always passes. An unreadable state passes.

Practices used: P1, P2, P3 (the refusal names its rule), P8 (real transcript record shapes), P12.

## red cases

- Setting, test_wrappers: settings.json env holds CLAUDE_BASH_MAINTAIN_PROJECT_WORKING_DIR = "1". Red on 69a0eabe00.
- Setting, live probe: `cd B`, then `pwd` in the next call. Stands in B without the setting (red) and in A with it (green).
- Setting, live probe control: `cd B && pwd` in one call still prints B.
- Setting, live probe: after EnterWorktree, the folder returns to the worktree.
- Fallback guard, deny: open workflow launched in repo A, `cd <repo B>`; `cd <repo B> && git log`; `pushd <repo B>`; PowerShell `Set-Location <repo B>`.
- Fallback guard, allow: `(cd <repo B> && git log)`; `git -C <repo B> log`; `cd <repo B> && git log; cd <repo A>`; the same `cd` with no workflow open, or after its completion notice; an agent's call; a `cd` in a heredoc body or a quote; a `cd` back to A from B; a scratch folder in no checkout.

## bypass

Setting: a reviewer will first try the moves it does not cover. These are EnterWorktree into another repo (the docs say the app asks first for a path outside `.claude/worktrees/`), the owner's `/cd`, and a session that was started in the wrong repo. A settings file that sets the variable to another value also undoes it.
Fallback guard: `cd "$VAR"` with an unset variable, `cd -`, `popd`, or a `cd` just before the Workflow call, when no workflow is open yet. The first three read as unknown and pass. The last is a real gap and must be named in the record.

## files

- Recommended: settings.json, hooks/test_wrappers.py, README.md, docs/decisions/an-agent-outside-its-home-tree-must-stop.md
- Fallback only: hooks/guard_checkout.py, hooks/guard.py (call and rule index), hooks/stall_watch.py (launch folder per open workflow), a new file under tests/guard/, a mutant file under hooks/mutants/, and the same decision record
- Overlap: none in the recommended route. The fallback reads hooks/guard_core.py, which the other session changes, but does not edit it. Items A and E may edit hooks/guard_stream.py; neither route here touches it.

# Refuter: refuted

- The recommended setting probably breaks the session that reported the problem. The lines file shows that session's transcript under `projects/-Users-shivinate-Developer/`. So its project folder is /Users/shivinate/Developer, the parent of banchi and banchi-design-review. Its refused commands start with `cd /Users/shivinate/Developer/banchi`. This answers the plan's first unknown: a `cd` into any repo under that parent carries over, because it stays inside the project folder.
- With CLAUDE_BASH_MAINTAIN_PROJECT_WORKING_DIR=1 each command returns to the project folder. Here that is the parent, not banchi. The plan itself assumes that a worktree is cut from the shell's current folder. Then the next isolated agent is cut from a folder that is most likely in no repository. The installed Claude Code (2.1.358) holds the error "Cannot create agent worktree: not in a git repository and no WorktreeCreate hooks are configured", and settings.json on main has no WorktreeCreate hook. The wrong repository turns into no worktree at all. Not measured live; that the parent is no repository is an inference.
- The harm is wider than banchi. agents/builder.md, test-author.md, record-writer.md, designer.md and design-reviewer.md all set `isolation: worktree`. The cloud session also starts in a parent: its first folder was /home/user, which has no .git, and it moved to /home/user/claude-settings before its first EnterWorktree. With the setting, that carried move is gone in every such session. Whether EnterWorktree with a path still works from there is unknown.
- The probe in step 1 would not catch this. It starts in repo A and adds repo B as a working directory. It never starts in a parent folder that holds A and B, and it never starts an isolated agent. It would pass, the setting would ship, and the fallback would never be built. The probe needs this case: start in a parent that is no repo, `cd A`, start an isolated agent, and read which repo its worktree came from, with and without the setting.
- What holds: `other-checkout` misses a move into another repository, because _separate_clone (hooks/guard_checkout.py) counts a clone only when _same_repo is true. It returns "" when the cwd is in no checkout (`if not own`; debt other-checkout-cwd-outside). The docs confirm the carry-over rule and the setting. The setting appears nowhere on main.
- The 43 harmless resets measured here do not describe banchi. This session had entered a worktree, so its project folder was inside one repo and a move out was reset. The banchi session's project folder is the parent, so the app resets nothing between sibling repos.
- Fallback guard: its test fits the incident better, because it compares the end folder's repo with that of the folder the workflow was launched in. It must name two gaps in its record: a `cd` just before the Workflow call, and a workflow launched from the parent folder, where no launch repo exists and the state passes as unreadable. It must also state the cost of the transcript read. `cd B && command` must stay allowed only when the call ends back in the launch repo, as the plan says.
- No owner ruling blocks either route. Ruling 143 b (2026-11-01 17:25 CST) covers a `cd` into another checkout, for every repo. The pass for another repo's clone is a coordinator's pick, not his.

## simpler route

Put the session's project folder inside the repo before it starts a workflow: start it in banchi, or call EnterWorktree on a banchi worktree first. The app then resets any `cd` to a sibling repo by itself, as it did 43 times out of 43 here. This needs no setting, no guard and no transcript read, only one line where workflow launches are described. It gives up enforcement: a session that forgets is not stopped, and a repo listed as an additional working directory still carries over. If enforcement is wanted, a check at launch is smaller than a check on every `cd`: refuse a Workflow call or an isolated spawn when the session's project folder is in no checkout. That is a new guard, and whether the hook payload shows that folder reliably is unmeasured.
