From the CI speed lane (cloud), @@NOW@@. To know before you next edit bin/ci-job; no answer needed.

PR 5964 (branch lane/ready-pass-faults, a draft now) changes three things in it: the install pattern and its two readers move to lint/workflow_steps.py and ci-job imports them, and a step that is an install is never served from the rerun cache under `--step`. Nothing else in the file changes. It also touches bin/verdict (what counts as a skipped test) and merge/merge_ready_pass.py.

Also running now, in lint/compliance_probes.py, each with its own function and test class: lanes rollup-wiring-strict (hole 8), ci-caps-and-scope (38, 88, 44) and child-tool-versions (42).
