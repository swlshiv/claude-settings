Split of the merge tool (decision merge-split-by-family), the last of the three pull requests. Code and tests move; behaviour does not change.

Replaces #5557

It replaces pull request 5557 without that one's last commit, whose message lacked a line the red-run check asks for. A message on a pushed commit stays, so the branch starts again one commit earlier.

- The argument family (11 names) leaves `merge/merge.py` for `merge/merge_args.py`: the command line's parser and the types of its arguments. `merge.py` keeps its usage text as `USAGE`, which the parser reads, so `merge --help` prints the same text, apart from one file name that moved (`merge/merge_confirm.py`).
- The confirm family (7 names) leaves for `merge/merge_confirm.py`: `preview`, `confirm`, `confirm_merged` and the texts they print. `merge.py` loads both files and gives back every old name.
- `merge/test_merge_review_rounds.py` takes 18 review classes (195 cases; 198 before main removed the fourth review round) out of `merge/test_merge.py`.
- Proof: a script compared every test method with the head of #5556, the second split, before main removed the fourth review round. All 3,857 cases of that head are kept with the same bodies, apart from the `tm.` qualifiers.
- One checker changed: the rule audit read only a bare `except Stop`, so it lost two refusals that now sit under `except _m.Stop`. It takes both forms, with a new case that failed first.
- Wiring: one Linux step and one Windows step, the Windows split pins, two loader pins, the guard copy's file list, and the allow-rule suite's parser path. The new cases run on Windows outside the merge queue only, as before.
- Known gap, in debt `standin-other-module-silent`: the stand-in check counts only the calls in `merge/merge.py`, so a call made inside a moved family asks nothing of a stand-in.
- Run time of the new test file is unmeasured.

In the records below, this split changes only the file names they cite, or nothing.

Rules checked: auto-mode-owner-acts — no change
Rules checked: ci-job-caps — no change
Rules checked: draft-until-reviewed — no change
Rules checked: lanes-run-no-full-ci-job — no change
Rules checked: merge-needs-current-base — no change
Rules checked: no-merge-onto-red-main — no change
Rules checked: push-skip-on-proven-tree — no change
Rules checked: session-tiers — no change
Rules checked: agent-model-cap — no change
Rules checked: owner-override — no change
Rules checked: records-index-at-merge — no change
Rules checked: background-check-through-verdict — no change
Rules checked: ci-checkout-cut — no change
Rules checked: main-branch-protection — no change
Rules checked: standing-merge-grant — no change

Session: local_9c1db8db-532d-4abe-a2d5-377944ef2fcc

🤖 Generated with [Claude Code](https://claude.com/claude-code)
