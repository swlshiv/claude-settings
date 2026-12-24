# Each red-run call copies the whole repo

**What.** Each `red-run` call extracts the whole commit into a new folder under `$TMPDIR`. The commit holds 4,892 files. Checked by me: `git ls-tree -r --name-only origin/main` gives 4,892 at 0082ccedb56. The number of copies is an approximate count, unchecked by me. A refuter counted about 800 copies by reviewers in 24 h, against 406 reviewer worktrees (refuter report, 01:59 CST Dec 24 2026, handoffs scratch folder, file `memory-lanes-scope.md`, section "Lane A refuter verdict"). The cost in disk and time is unmeasured. Whether these copies add to the file-event load on macOS is unmeasured: the 00:20 CST event count (`file-events-0020.txt`) has no row for them. See note `fseventsd-grows-with-file-paths`.

**Where.** `hooks/tree_export.py`, `export_tree`: the function starts at line 100, and its `git archive` call is at line 113. `bin/red-run` calls it once per call, at lines 129 and 130.

**Decision.** `readonly-agent-moves-no-checkout`, a read-only agent moves no checkout it does not own. Red-run is the route a reviewer uses for its check. The refuter names lines 22 to 24 and 29 of that decision for a rewrite (unchecked by me).

**Retire.** Fix idea: export only the paths that a check reads, or reuse one copy per head. The refuter lists checks that red-run cannot serve in the same section. No test file yet.

Seen: 2026-12-24 x1
