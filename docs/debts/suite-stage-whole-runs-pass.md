# Whole test runs in another form pass the check that keeps them to CI

**What.** The rule `agent-full-lint` refuses a whole run of a long test file. It misses four forms:

- a run by folder (`pytest lint/`, `unittest discover`, `node --test dir/`) (PR 4732 review);
- a run under `caffeinate` (the same review), `caffeinate -i bin/cheap-lints` included (PR 5787 review);
- a slice of the file piped into a shell (`sed -n ... | bash`). On Dec 24, 2026 a test-author ran two cases of the simulator suite this way, before the rule refused the plain form (PR 5680 review);
- a file named by a shell variable, such as `for c in <files>; do python3 "$c"; done`, in a call or in a script file that `bash` runs. On Dec 25, 2026 a reviewer ran whole test files this way in a check of PR 5872, `hooks/test_stall_watch_stop.py` among them, though its brief said narrowed runs only. The rule then refused a plain whole run of a listed file, and the reviewer stopped.

The simulator suite has no switch for one case (read lint/test_sim_test.sh, which takes no argument), and decision `lanes-run-no-full-ci-job` allows no local run of it. So its new cases have no red run before the merge queue, and an agent looks for another way.

**Where.** `_suite_stage` in `hooks/guard_stream.py`. The simulator suite is lint/test_sim_test.sh.

**Decision.** `lanes-run-no-full-ci-job` (no session or agent runs a full CI job by its own choice).

**Retire.** Cases of the guard family agent-full-lint, each red first, refuse the four forms. The simulator suite takes a case name, and a run of one named case passes the rule.

Seen: 2026-12-25 x3
