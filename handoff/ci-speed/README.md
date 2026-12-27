# CI speed lane: start here

Written 14:00 CST Dec 27, 2026, as the owner switched accounts. This branch is for reading only: never merge it. Read this file, then
`HANDOFF.md` (rulings, premises, promises to other sessions, guards). Where they differ, this file is newer. Then read all state live by REST.

**Paths.** In `HANDOFF.md` and the briefs, `/tmp/claude-0/s/536499221305/scratchpad/briefs`, `.../qs` and `.../child-prompts` are the folders beside
this file. The checkouts, the workflow run ids (`wf_...`), the task ids, the check-ins and the session's mail address are gone with the old container: make your
own checkouts, and start each lane's next stage fresh, never with `resumeFromRunId`. `qs/wfres.py <task>` prints nothing any more: `lanes/<slug>.md` holds
what each finished stage returned (plan, refuter, red tests, build, review, fixes), word for word.

## Open pull requests in swlshiv/claude-settings, in order

| PR | Branch | State at 14:00 CST | Next act |
|---|---|---|---|
| 5986 | lane/touched-tests-shards, 5b69df8d25 | in the merge queue since 13:47 CST; both banchi sessions told | once merged: the after-merge steps and the pace |
| 5988 | lane/rollup-wiring-strict, 088fc38fa0 | draft, green; reviews posted up to d3346b4718 | fix check of d3346b4718..088fc38fa0 (one re-pointed Ios case), post it, ready, merge; then tell the compliance session (hand rows ci-rollup-job and ci-rollup-needs) and name the `workflow:` line that home, ios-adblock, degen, q_max and mailaudit lack |
| 5985 | lane/three-false-refusals, 0c41ca2cf8 | draft, fix check PASS posted, RED on Windows: run 52058676204, "guard sections" | the two handoff-sections loop cases (tests/guard/s38287-handoff-sections.py:621) pass where they must be refused. Cause unread: look at how `handoff_shell_writes` in hooks/guard_handoff.py reads a drive path with `~1` after `unrolled_loops`. Red case, small fix, fix check. Then mail the local banchi session |
| 5982 | lane/hand-reading-fresh, 3bc76a0960 | draft, conflicts with main; round 2 PASS at bcebd7ce17 (not posted), its last nit fix is a draft on archive/wip-hand-reading-fresh 4fb2e93ffc | take the fix, fix check, merge main in by hand (`qs/marks.py`), post round 2, ready. Then tell the compliance session, banchi's and q_max's: read the five new hand rows of PR 5937 |

PR 5987 merged at 23:29 CST Dec 26 and is closed out. Pace, not yet reported: 2 h 49 min; 81 agents, most at once 13; 29 minutes with no agent; load brake n/a (cloud).

## Lanes with pushed work and no pull request (brief `briefs/<slug>.md`, results `lanes/<slug>.md`)

1. code-check-unknown-red, e691db956c: round 1 PASS, two nits in debt records. Open the draft pull request.
2. kill-case-and-trap, 1da3568227: round 1 FAIL at 900dc50e9d, fixed there. A fix check is left.
3. rules-lines-uncommitted, f7f72ac6c3: red tests for F1 and F2 after a PASS round 1. The fix and a fix check are left.
4. ci-caps-and-scope, 69751edddd: red cases after a FAIL at bfe8c15fc3. The fix is begun, unchecked, on archive/wip-ci-caps-and-scope.
5. child-test-map-gaps, 941ab8fa93: red tests. The build is begun, unchecked, on archive/wip-child-test-map-gaps.
6. child-tool-versions, 180cdf9e40: red tests with main merged in. The build is left.
7. mutation-report-wait, 1139195a99: red tests. banchi's mutation report spends 26 minutes on 2 planted faults. The code is hooks/mutate_shared.py, a test file, so a
   test-author builds it, not a builder. Four old SelectTests cases are re-pointed with it. The local banchi session waits for this one.
8. ci-rows-in-code: nothing pushed. The brief and the script `qs/lane-ci-rows-in-code.js` are ready.
9. verified-needs-run, ba30b77b98: on hold for page card 1420.

## Measured, still to be written into the records

- The early exit works on a real entry: PR 5969, queue run 52054495800. It became the front at 22:16:20 CST Dec 26 and was dropped at 22:17:09; its run ended at 22:25:50.
- PR 5980 in its queue run 52056566141: checkouts in sum 515 s, against a median of 1029 s over 24 runs. The run itself took 19 min 20 s, no shorter: its longest jobs are
  "Linux: janitor and mutation suites" (18 min 16 s) and "Windows: Stop-hook guard 1/3" (17 min).
- The new time of the "Pending red run check" (PR 5987) is unmeasured: the first pull request with a `Red-run: ci-pending:` line gives it.
- Small items, nits and two guards that disagree at a usage stop (green-unqueued asks for a merge that usage-brake refuses): `qs/leftovers.md` and `HANDOFF.md`.

## Other sessions

- The compliance session leads the list of unchecked shared rules. Leave ios-adblock, home, degen and mailaudit alone until it says that its own pass there has ended.
- banchi: the cloud session "Guards Tell True" is parked, all its code is on banchi's main (last: PR 1410 there, c2fe19179, a finished trial run removes its own
  throwaway branch). Its open items, from its report of 22:46 CST Dec 26: read the logs of the first clean-up runs (that workflow is always green, so only the log shows
  what it did); one pull request with the scorecard and the janitor name, once claude-settings 5982 is on `stable`; a small gap, scripts/docs_audit/registry_scopes.py does
  not read "if make x", "while ! make x" or "timeout 60 make x"; and one for us: the merge tool left its own checkout /tmp/merge-wt-peci5n62/tree behind. The local lead session works on the product, and the preference is to take CI and compliance load off it.
- q_max and banchi's first cloud session are finished.
- The scripts in `qs/` that start with `edit`, `fix` or `join` were used once. `lane-*.js`, `round2.js`, `smallfix.js`, `mkdebt.py` and `mksmall.py` are the lane tools.
