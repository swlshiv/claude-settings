# Lane pending-red-cost: the "Pending red run check" costs up to 32 minutes

Prior work: bin/item-search --prior-work pending red runs step slow whole test file -> none (total: 0) | pull requests: unknown to the search
Push to: lane/pending-red-cost

Measured, 19:07 to 19:58 CST Dec 26, 2026: in PR #5959 (runs 52035686429, attempts 1 and 2) the job "Linux: lint checks" finished every
other step within 5 minutes and then waited for "Pending red run check". The branch holds two lines `Red-run: ci-pending:
hooks/test_stall_watch_stop.py` with no class. `.github/scripts/pending-red-runs.py` runs the whole file for each line at the
commit, at its parent and at HEAD, one after another: the first line took 16 minutes (01:08:50Z to 01:24:50Z). PR #5970, with no such
heavy line, had the same job done in 3 min 20 s. The ready run proves the same lines again.

Acts, each keeps the proof whole (decision red-run-trailer-on-test-commits):
1. Run the HEAD run once per distinct command, not once per line.
2. Run the copies of one line, and the lines, side by side, as far as the runner's cores allow. Output stays in line order.
3. Name the slow step: while it runs, print which line and which of the three runs it is on, so a reader does not take it for a hang.
4. Judge, and build only if it is sound: a line whose commit adds or changes cases in a file and names no class or case is proven with the
   classes that the commit's added lines stand in. A whole-file run is then needed only when no class can be read. Never pass a line
   that the whole-file run would refuse: say in the plan which cases could differ.
5. Judge only: the ready run of a head whose draft run already proved the same lines.

Not in scope: a time cap. The owner ruled hang stops only (decision hang-stop).
Files: .github/scripts/pending-red-runs.py, its suite, lint/check_red_run.py only if act 4 needs it, the decision's cost line.
Proof: the suite; a measured before and after on the two lines of PR #5959's branch.

Added 20:20 CST, from PR #5965 (run 52038343791, job 160901359857):
- hooks/test_stall_watch_stop.py is a `@case` suite (hooks/case_runner_test.py). Words after the file narrow nothing there; the env MUTATE_ONLY does (`named_cases`). suite-seconds.json says 67 s for the file, but each pending run took about 290 s with 5.8 GB read: find out why the copy costs four times as much.
- The line of ac8f3ed was refused: "already red at the parent". The parent was red only by another case (GU12), which ac8f3ed itself repairs. The new case was red for its own reason. Act 6: judge the red per case where the runner prints case names: a line is proven when a case fails at the commit that does not fail at the parent. Never pass a line whose failing cases all fail at the parent too.
