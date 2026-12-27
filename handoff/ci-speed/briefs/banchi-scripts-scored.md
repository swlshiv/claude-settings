# Lane `lane/banchi-scripts-scored`: the mutation report says the truth about banchi's scripts

Read common.md in this folder for the repo, the commit form and the report. Its list of ids does not apply here. Base: origin/main. The child clone /home/user/swlshiv/banchi is read only (it may lag its main; read a file live with `gh api repos/swlshiv/banchi/contents/<path>`).

**The gap (mail 434a64bf4e92 of banchi's cloud session, 18:32 CST Dec 26, 2026).** `--changed` with profile banchi on its change #1392 (`scripts/browser-scope.py`, `scripts/docs_audit/registry_scopes.py`): 10 mutants made, 10 not run, exit 1, "no suite reaches it". Both files have self-tests, and banchi's picker names them. In `REPLAY_PROFILES["banchi"]` (hooks/mutate_guard.py) the part `py` holds those files as product, its suites are harness/tests only, and the self-tests sit in the part `scripts`, which is `pick_only`. So the report's reason and its `untested:` lines are false: they say that a wrong edit gets through, where a self-test may catch it.

**Two ways; the plan picks one and says why:**
1. Score them: a Python or shell self-test needs no Mac, browser or node, so the reason that a part is `pick_only` may not hold for `scripts`. The parts `selftest_py` and `selftest_sh` already hold a runner for them. Measure how long the self-tests of a few files take and whether they pass in a sparse checkout.
2. Say it: when the picker names only suites that no scored part holds, the row's reason reads "its suites are pick_only, not scored", and the line is not listed as `untested`.
Way 2 is owed in any case for the parts that stay `pick_only` (browser suites, other repos). Way 1 only when it is cheap and true.

**Must stay true:** a mutant that truly has no suite still reads "no suite reaches it" and stays in `untested`. No share counts a mutant that did not run as caught. pick_check.py and actions/touched-tests read the same table: their verdicts for the six child repos do not change, or each change is named and judged. The nightly mutation runs of other repos do not change.

**Not in this lane:** the report scores no changed lines by itself in a repo with a merge queue (a draft, a ready run and a queue run all skip that step). Say in the plan whether a cheap fix exists; build nothing for it.
