# A DerivedData folder whose workspace is gone is reaped after an hour

## The ruling

The machine-wide sweep (`the-janitor-is-one-machine-wide-sweep`) removes an Xcode DerivedData folder whose project no longer exists. The code is `derived_data_pass` and `find_derived_data` in `janitor/sweep.py`. The root is `~/Library/Developer/Xcode/DerivedData`, or the folder named by the env variable `JANITOR_DERIVED_DATA`. A missing root gives no row and no error.

Each real subfolder of the root gets one row, kind `derived-data`. A link gets a KEEP row and is never followed. A file in the root gets no row. A folder is REAP only when every check holds. Any other result keeps it, and the row gives the reason.

1. **Its `info.plist` parses** (`plistlib`) and `WorkspacePath` is an absolute path. No `info.plist`, a plist that does not parse, a plist with no `WorkspacePath` and a relative path all keep. The reason names unknown.
2. **The workspace is gone.** The path is read as written, never normalized. A NUL byte or a `..` in it keeps. The first two components exist (an unmounted `/Volumes/X` keeps). No existing ancestor is a link whose target is missing (that target may sit on an unmounted volume, so the folder keeps). The first component that does not exist is absent. Any other read error keeps. Every keep here names unknown, so the summary counts it. An unexpected `ValueError` or `OSError` on one folder keeps that folder as unknown and the pass goes on.
3. **The folder and its `info.plist` are idle one hour or more** by mtime (`DERIVED_DATA_IDLE_SECONDS`).
4. **No live session record has its cwd inside it** (`git_reads.worktree_live_session`). An unreadable session read keeps. The pass reads the session records once and reuses that read for every folder (`_session_records_once`).
5. **No process has its cwd or an open file inside it.** The read is `_busy_reasons`, the same batch the leftover temp step uses. A failed read keeps.

Behaviour:

- A preview prints each row and one summary line: folders to reap, their total size, and the count kept as unknown. It removes nothing.
- `--confirm` removes each REAP folder with `shutil.rmtree` within the run, which follows no link. The process read for the batch is taken fresh just before the removals. A failed removal prints `ERROR` on the row and counts toward the exit code.
- The size is one walk per REAP folder. A KEEP folder is never walked.
- Past the deadline, `--confirm` keeps every folder it would reap. The next run reaps it.
- The SessionEnd run skips this step, as it skips the leftover temp step. Only the daily job and a person's full run reap.
- Nothing outside the root is touched. A subfolder that is a link is kept, so a removal cannot leave the root through it.

Why no archive. A DerivedData folder is build output that Xcode regenerates from the project (`build-dirs-reaped-at-agent-end`: build output is regenerable, so the process and session checks are the guard). The project is gone, so nothing will ask for the folder again. A read that cannot tell keeps the folder (rule `verification-report-unknown-reads`), so a folder with no readable `info.plist` stays and shows in the summary count.

Known limit: a `--confirm` run that fails partway through a folder can delete its `info.plist` before the rest. The folder then has no `info.plist` and keeps as unknown on every later run. The person removes it.

Departs from `the-janitor-is-one-machine-wide-sweep`, its line "Leftover folders are deleted only when proven twice" ("The repository knows its own build output; the sweep does not."). A repository names its own build output there. DerivedData sits outside every repository, and once its workspace is gone no repository can own it, so the sweep judges it from the folder's own `info.plist`. This record is not that rule's home. The lane is the owner's "completely cool with a new lane for machine work" (open-work sheet). The owner approved PR 4052 (this lane's pull request) removing the 76 folders and 43.8 GB on the preview on his sheet (02:59 CST Nov 29). He typed "Approved" at 12:02 CST Nov 29, 2026, in the Sim Manager chat, in reply to the line '"yes, L7": PR 4052 removes 76 dead Xcode build folders, 43.8 GB. Reviewed draft.' The ruling reached this lane relayed by the Sim Manager. It covers PR 4052 only.

Why `absent_is_out` is on. `git_reads.worktree_live_session` allows it only for a caller that also keeps dirty, locked or unmerged trees, because a moved folder reads like a removed one. Nothing here is a worktree, so there is no such tree to lose. The process read (check 5) backs the session read, and the folder is regenerable build output. With the flag off, one record whose cwd folder is gone makes the read unmatched, and every folder keeps as unknown.

The preview lists two folders a builder probe made: `Probe-cdidicndegogrbelcvkqlnukbqgj` and `Probe-gbkqazkyoizhbwdiduffavqbipax`. Both are scratch folders. The probes are filed as debts `no-rm-xcode-library` and `ask-defaults-write-apple`.

Gap: the process read is taken once for the batch, and each removal comes after a size walk of the earlier folders. A process that starts in a later folder inside that gap is not seen.

Cost (unpinned): per run, one listdir of the root, one plist read and a few stats for each subfolder, and one size walk for each REAP folder. No file is written. The pass reads `session_records()` (`hooks/git_reads.py`) once, not once per candidate, and no test pins that. The folders that pass every check before the process read add one `lsof +D` batch (`_busy_reasons`) and one extra `lsof -d cwd`, unpinned. If the batch fails, `_busy_reasons` falls back to one `lsof +D` per folder, unpinned. Measured on one Mac with 205 folders: 124 s and 138 s for judge plus preview, 47.7 s for the judge alone in one sample, and one run past 300 s, cause unmeasured.

Tests. `janitor/test_sweep.py`, class `DerivedDataReapTests`, pins a case for each check above, for a dangling link above the workspace, a NUL byte, `..`, the unmounted-volume count in the summary, for the link, for the missing root and for the empty root. It does not pin the deadline keep, the SessionEnd skip or the exit code of a failed removal.

Kind: process
Home: janitor/sweep.py
