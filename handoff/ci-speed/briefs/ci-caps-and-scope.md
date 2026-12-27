# Lane `lane/ci-caps-and-scope`: the strict ci group finds a time cap in a command, and a step that skips on a push or a failed scope

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: today's origin/main (it holds pull request 5942, the last change of the same probe).

**Why.** The owner, 14:57 CST Dec 26, 2026, on the list of shared rules that the strict run never applies to a child: "ull already have my approval to tackle that full list + mechanically resolving it so things dont ever fall out of compliance". The list: /tmp/claude-0/s/536499221305/scratchpad/qs/unchecked-list.md; read Holes 38, 88 and 44 there. The debts: docs/debts/child-ci-time-caps.md (88, 44) and docs/debts/child-ci-scope-if.md (38).

**Part 1, time caps (88 and 44).** Decision hang-stop: a CI job, step or lint run stops only on a hang, never on total time (owner, 23:30 CST Dec 13, 2026). The ci group reads `timeout-minutes` only. It must also read a `timeout N <command>` or `gtimeout N` in a `run:` script and in a script that a workflow calls directly. A test runner's own per-test or per-suite limit is a hang guard by skill test-practices, practice P5: that stays in shape. Playwright's `globalTimeout` caps a whole run: say in the plan which side it falls on, by the decision's words. A curl `--max-time`, a server warm-up and `timeout` as a name in text are no cap.

**Part 2, step conditions (38).** Skill ci-hygiene, steps 3, 16 and 19: a CI step's scope `if:` also runs on events other than a pull request, and a failed detect job runs the check: skip only on an exact 'false'. A step with `if: needs.scope.outputs.code == 'true'` skips the suite on a push and on the daily run when the flag is empty, and when the scope job failed. The ci group evaluates conditions for draft and queue runs already (`ci_items`): extend that reader, no second one. Judge a push run, a schedule run and a failed scope job, for steps and jobs that run a check. A scope job that sets the flag to 'true' by default on those events is in shape where the probe can read that; where it cannot, unknown with the edit that clears it.

Known hits to judge by hand: ios-adblock .github/workflows/checks.yml:55 and degen's :267; both scope jobs default the flag to true, so neither skips a suite today.

**If part 2 is mostly false alarms,** land part 1 and leave hole 38 a hand row: say so in the plan, with the counts.

**Files.** lint/compliance_probes.py (new functions, their calls in the ci group), and new cases in their own test classes of lint/test_compliance_probes.py, one class per part. Other lanes edit the same files now (lane/rollup-wiring-strict, lane/suites-run-cases): touch no neighbour line where that can be helped.

**Records.** Rewrite each debt in place so that its Retire line names its one test class; keep its Holes line; do not delete it. Skill ci-hygiene's audit items and the group table of compliance-check change only where a sentence becomes false. Hand rows belong to the compliance session: name a change in the report, leave the files.

**Cost.** Reads of files that the ci group reads already, plus the scripts a workflow calls. No network.

**Done when:** each breach is red first; the controls above pass; the group runs on the six child clones and the report lists each hit with its judgement.
