In each merge queue run, 13 jobs downloaded this repo's whole history with every old version of every file, though most of them never read an old file. That took a median of 54 s per job, and twice in 30 runs more than 12 minutes. One of those held pull request 5942 for 13 minutes.

- **11 of those jobs now take the history without the old file contents.** Git fetches an old file only when a step reads one. The scope job has done this for a while, and its checkout takes 9 to 10 s.
- **Two jobs keep the full download, and say why:** `checks`, because its Silent undo check reads old files one by one, and `checks-9`, because it must keep the same checkout as `checks`. Three small workflows take the filter too.
- **A failed fetch of an old file can never read as a pass.** Four places that skipped or used an older text on any failed read now skip only when the commit itself is missing, and otherwise say "unknown" or fail.
- **A test holds the rule:** a full-history checkout has the filter, or its comment says `no blob filter: <reason>`.

**Measured before:** 30 merge queue runs, read Dec 26: full history, median 54 s, longest 772 s. **After:** not measured yet. This draft's run gives the first numbers, and I read them per job before this goes ready. A job that got slower goes back to the full download. The debt retire job runs only on a ready or queue run.

**Limits:** the 11 jobs now need GitHub for each old file they read, without a login. GitHub's limit for such reads is not known.

**Tests:** the new cases pass, and each was red first. Two suites were not run here because the machine was busy; this run has them.

Rules checked: ci-checkout-cut — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
