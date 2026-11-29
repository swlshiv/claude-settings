# A DerivedData folder whose workspace is gone is reaped after an hour

## The ruling

The machine-wide sweep (`the-janitor-is-one-machine-wide-sweep`) removes an Xcode DerivedData folder whose project no longer exists. The code is `derived_data_pass` and `find_derived_data` in `janitor/sweep.py`. The root is `~/Library/Developer/Xcode/DerivedData`, or the folder named by the env variable `JANITOR_DERIVED_DATA`. A missing root gives no row and no error.

Each real subfolder of the root gets one row, kind `derived-data`. A link gets a KEEP row and is never followed. A file in the root gets no row. A folder is REAP only when every check holds. Any other result keeps it, and the row gives the reason.

1. **Its `info.plist` parses** (`plistlib`) and `WorkspacePath` is an absolute path. No `info.plist`, a plist that does not parse, a plist with no `WorkspacePath` and a relative path all keep. The reason names unknown.
2. **The workspace is gone.** The first two components of its path exist (an unmounted `/Volumes/X` keeps), and `stat` says the path is absent. Any other `stat` error keeps.
3. **The folder and its `info.plist` are idle one hour or more** by mtime (`DERIVED_DATA_IDLE_SECONDS`).
4. **No live session record has its cwd inside it** (`git_reads.worktree_live_session`, `absent_is_out` on, as the trash reap sets it). An unreadable session read keeps.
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

Cost (unpinned): per run, one listdir of the root, one plist read and a few stats for each subfolder, one walk for the size of each REAP folder, and no file written. A folder that passes every check before the process read adds one `lsof +D` batch for all such folders and one fresh `lsof -d cwd`, the only process starts, and no test pins them (unpinned).

Tests. `janitor/test_sweep.py`, class `DerivedDataReapTests`, pins a case for each check above, for the link, for the missing root and for the empty root. It does not pin the deadline keep, the SessionEnd skip or the exit code of a failed removal.

Kind: process
Home: janitor/sweep.py
