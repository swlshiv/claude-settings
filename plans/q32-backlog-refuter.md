**Verdict: revise.** In your scale that is STANDS WITH CHANGES. The route is sound, but the plan leaves out two more code paths that read a superseded cancel as no proof.

**Extra parts in the brief.** I judged the plan as if these were absent:
- "weigh that the change turns an UNKNOWN refusal into an allow"
- "nothing may depend on one platform (owner 10:48 CST)"

The brief also names a different verdict scale, so I mapped mine onto it. And the plan's P1 and P2 quote counts ("13 push runs", "46 runs") that do not appear in the brief file. The two texts may not match.

**Premises.**
- GitHub's concurrency behaviour holds. Without `cancel-in-progress`, a new run replaces and cancels the pending run in the group, and `queue: max` keeps up to 100 pending (GitHub's concurrency docs page).
- A cancelled run reads UNKNOWN: holds (`clear_rule.py:383`, `no-merge-onto-red-main.md:29`).
- "Waits its turn" holds (`no-merge-onto-red-main.md:71`).
- The concurrency comment and "Push and manual runs finish" hold today and need the owner's grant to change (`checks.yml:21-24`, `test-strategy-reset.md:28`).
- The stable mover needs no change: holds (`stable.yml:27-31`, `actions/stable-mover/run.sh:14-17`).
- "A replaced pending run has no job started": unknown. GitHub's docs do not say, and no cancel of that kind is in this repo's history. Measure it before the red tests fix its shape.
- "A newer run of the same group on the page, in any status": partly fails as written. The loop at `clear_rule.py:415-422` walks `judged`, which drops unfinished first attempts. The newer run must be looked up in `runs`.

**Gaps (acts the plan omits).**
1. **Push-skip base walk.** `actions/push-skip/push-skip.py:347-349` gives no base when it meets a cancelled push run. Under the plan almost every surviving push run sits above a superseded cancel, so each one loses its scope and runs the full Linux set. That eats much of the saving. The fix is to step over a superseded cancel there too. Then rewrite the base-walk bullet in `docs/decisions/push-skip-on-proven-tree.md`.
2. **Post-merge check.** `merge/merge.py:5050-5051` (`merge --main-run`) reads any cancelled run as `RUN_UNKNOWN`. That check is how each merged PR gets its proof after merge (M3, `own-merge-on-lint-pass`). A PR whose push run was superseded would read unknown for good. It must point to the run that superseded it.
3. **One home.** The plan defines "superseded" once, but three readers need it: `judge`, `proven_base` and `--main-run`. Put the test in `clear_rule.py` and call it from all three (rule `building-one-home-per-capability`).
4. **CI wake.** `hooks/ci_wake.py:467-472` can send "CI cancelled on <sha>". Unknown whether it watches main's push runs. If it does, superseded cancels become false-alarm wakes.

**Simpler route.** None found that keeps the outcome. Every-other runs and a cap of N are worse for the reasons the plan gives. A merge queue is a larger change, not a simpler one.

**Weighing UNKNOWN to allow.** The allow is narrow: cancelled, no job started, and a newer run of the same group exists. The verdict then comes from the same run it would use if that run were still going (`no-merge-onto-red-main.md:71`), so I see no new safety hole in `judge`. The risk sits in gaps 1 and 2, where a superseded run would still read as no proof.

**Plan's other acts.** The red tests, the `RERUN_REMEDY` wording at `merge/merge.py:373`, the record rewrites, and the bisect cost after a red main are all needed. I found nothing extra.

Files:
- /Users/shivinate/Developer/claude-settings-group-plans/q32-backlog-plan.md
- /Users/shivinate/Developer/claude-settings-group-plans/q32-backlog-brief.md