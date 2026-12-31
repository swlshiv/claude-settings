# A listed checkout follows origin/main and runs that repo's after-main

Question: how does a merge reach a checkout on the owner's computer that a program loads from, with no act of his?

## Ruling

Owner, 14:22 CST Dec 27, 2026, relayed by his Mac session: "Have that be mechanized if possible please". The main follower (`hooks/follow_main.py`) does it. No repo name is in the code: `<config dir>/follow-main.txt` lists one checkout path per line (a `~` or relative line is read against the home folder), and a session on that computer writes it. A machine with no list does nothing and says nothing.

Owner, 18:50 CST Dec 27, 2026, relayed by triage: he picked C on page item 1430, "keep fetching as it is, no scheduled job on the Mac" (triage's words for the option). His note: "Oh that's fine". So a merge made in the cloud waits for one of the events under "When".

## What it does

- Where: local sessions only.
- When: a `startup` or `resume` start, and a prompt that finds, in a listed checkout's `refs/remotes/origin/main`, a commit that the state file has not acted on. A prompt reads files only (decision `stale-install-cost`). No timer.
- One detached runner at a time per machine, under `<config dir>/follow-main.lock`.
- Per checkout: fetch origin main, move a build worktree under the user's cache folder to the fetched commit, fast-forward the checkout when it stands on `main` and `hooks/clean_forward.py` may move it (decision `fast-forward-clean-start`), then run the build worktree's `tools/after-main <sha> --into <checkout>`. The checkout's state never stops the build.
- The hang stop ends a build that hangs (decision `hang-stop`).
- Result: `<config dir>/follow-main-state.json` holds per checkout the commit, `done`, `held` or `failed`, the time, and for the last two the cause and the log path. An `after-main: held ` line of the script, or a checkout that did not move, is `held`. For a checkout on another branch, the cause names that branch. A checkout that holds the commit already is `done`, whatever its branch. A failed run's cause also names what was held.
- Each session prints a held or failed result once, at its next prompt. A run that succeeds ends it.
- A failure never breaks a start or a prompt: the hook prints one line.
- A run that cannot write its state leaves `unrecorded` in the cache folder. Each session then prints one line, and starts at most one more runner per commit. When the config folder cannot be written either, each prompt prints the line and none starts a runner.

## Cost

No timer. The runner is the only process that outlives its hook, and it ends with its build (`hooks/follow_main.py` `run`, cases in `hooks/test_follow_main.py`).

- Process starts, at a local start with a list (not pinned): one python for the trigger and one for the runner.
- With no list, a start runs a shell test only, and a prompt opens one missing file (unmeasured in time).
- Process starts, at a prompt with nothing new (`test_after_a_run_a_prompt_is_quiet_and_a_start_still_starts_one_runner` pins `prompt`): none.
- At a prompt that sees a new commit it starts the runner (not pinned as a count: while a runner is at work, each such prompt starts one that ends at once on the lock).
- Git calls per run and checkout, measured with a git shim, not pinned: 5 when the checkout holds the commit already, 15 when it moves. `tools/after-main` and what it starts come on top.
- Network calls: one fetch per checkout per run, not pinned.
- Files written, not pinned: per run the state file once, one log per checkout (overwritten) and the lock file; the build worktree, kept and reused; and `follow-main-seen` in the config folder, only when a prompt prints a line or starts a runner after an unrecorded run, at most 100 lines; `unrecorded` in the cache folder, only after a run that could not write.

What it saves against this cost is unmeasured.

## Limits

- A merge made in the cloud lands at the next session start on that computer, or at a prompt after something there fetched origin/main.
- A live session that stands in the listed checkout holds the checkout. The build still runs.
- A failed run is not tried again until the next session start or a newer commit.
- A start while a runner is at work is dropped, so a merge that lands in that moment waits for the next event.

## Considered

The merge tool's `afterMerge` setting (`merge/merge_after_land.py`) runs a command after a local merge and prints a failure to the merging session. It misses every merge made from the cloud, so it cannot do this alone.

Two refuters (Dec 27, 2026) proposed a job on the Mac that fetches every 15 minutes, or a prompt that starts a background fetch and never waits. The owner picked neither (see Ruling).

## Proof

`hooks/test_follow_main.py`, and `LocalSession::test_local_prompt_on_a_moved_listed_checkout_starts_one_runner_and_no_git` in `hooks/test_reinstall_stale.py`.

Kind: process
Home: hooks/follow_main.py
