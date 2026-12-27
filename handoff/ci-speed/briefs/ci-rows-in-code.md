# Lane `lane/ci-rows-in-code`: the strict ci group itself grades four audit items that only a reader's quote grades today

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: today's origin/main.

**Why.** The owner, 14:57 CST Dec 26, 2026, on the list of shared rules that the strict run never applies to a child: "ull already have my approval to tackle that full list + mechanically resolving it so things dont ever fall out of compliance". The list: /tmp/claude-0/s/536499221305/scratchpad/qs/unchecked-list.md, Holes 41, 53 and 95. The debt: docs/debts/child-ci-hand-rows.md.

**What.** Skill ci-hygiene, section "Audit a repo", items 8, 9, 14 and 16 (hand rows ci-action-pins, ci-checkout-creds, ci-pipe-exit, ci-fetch-depth). A reader quotes one good line while a second workflow breaks the item, and strict passes. A script can decide these four from the files. Each reads every tracked workflow, every tracked `action.yml` or `action.yaml` anywhere in the tree, and for the pipe item also each script that a workflow or action calls directly:

1. Each `uses:` is a full 40-character SHA, with exactly the exceptions that item 8 and the skill's step 7 name (same-repo actions, swlshiv/claude-settings actions at the ref the skill asks for).
2. Each `actions/checkout` step sets `persist-credentials: false`, with the exceptions that item 9 or its step names (a job that pushes).
3. No check's `run:` pipes into `tail` or `head` in a way that loses its exit code: `set -o pipefail`, `shell: bash` (which sets it) and a version print keep it in shape. Item 14's own words decide.
4. Each `fetch-depth: 0` names its reader, as item 16 says it. Judge whether a comment can be read by code. When only a person can judge it, code checks that the comment is there, and the hand row keeps the judgement.

Then say for each of the four whether its hand row can go, shrink, or stays. The compliance session owns probes.md and the hand rows: name each change in the report, leave those files. In skill ci-hygiene an item that code now grades says so in a few words.

**Not in this lane:** the other rows of Holes 53 and 95. In the report, name each other ci-* item that a script could decide from the files, one line each, as the next cut. waiter-loops belongs to the compliance session.

**Read first:** decisions strict-run, tool-pins, third-party action pins (search docs/decisions for "SHA"), and `ci_items` with the helpers `ci_*` in lint/compliance_probes.py: extend that reader and its step parser, no second one. zizmor already checks SHA pins under `.github/` in a child that runs it (actions/zizmor): say in the plan whether item 1 adds anything beyond the root `actions/` folder and a child whose zizmor does not run.

**If an item is mostly false alarms** on the six child clones, leave it a hand row and say so with the counts.

**Files.** lint/compliance_probes.py (new functions, their calls in the ci group), new cases in their own test class of lint/test_compliance_probes.py. Other lanes edit both files now (lane/rollup-wiring-strict, lane/ci-caps-and-scope, lane/child-tool-versions, lane/child-test-map-gaps): touch no neighbour line where that can be helped.

**Records.** Rewrite docs/debts/child-ci-hand-rows.md in place: what this lane closes goes, what stays open stays, and its Retire line names the one new test class for the closed part. Do not delete it.

**Cost.** Reads of tracked files the ci group reads already, plus action files and called scripts. No network, no process per file.

**Done when:** each breach is red first; the controls pass; the group runs on the six child clones and on claude-settings itself, and the report lists each hit with its judgement.
