# Refuter's report on the revised plan for step:cite-resolver-one-home (101c)

## Brief, word for word

C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\ledger\group-plans\cite-resolver-one-home-plan2.md

## Plan, word for word

**Verdict: revise.** No premise breaks the whole plan. But the plan's main claim about the Dec 4 incident is wrong, one Gain in Q2 is false, and a simpler route takes the resolver out of PR 1.

**Extra parts:** none. The input holds a pointer to brief2, which I read along with the three files it names, and the plan. Everything read on origin/main b49746d42f.

**1. Premises**
- P2, P4, P5, P6, P7, P9, P10: hold. Checked at guard_handoff.py:348-356, feedback_guard.py:190, settings.json:162, spawn-searches-existing-builds.md (Cost line and Known holes), guard.py:1618, :1857-1867, guard-overrides.md:10, records-prose.md:42 and cull-rules.md:28.
- P8: holds as the plan states it. `Search` keeps word stems only (search_claims.py:37-41), so the brief-claim check needs a new reader.
- P11: holds in part. docs/plans is still in use: 22 files, 6 of them with `Refuter:` lines. The check covers those, but not ledger plans.
- P12 and slice R ("the catcher is slice R"): **fails.** `MAIN_CLAIM` only decides whether the judge runs. The judge's prompt (reply_judge.py:224-225) flags only claims that a change "matches main, is main's own, or is no worse than main". Adding "exists on main" to the regex runs the judge on that reply, but nothing in the prompt asks it to flag the claim. The judge also accepts any cited "path:line on main", and a cite written from memory passes. The Dec 4 wording is unknown. If it was "existed", it matches none of the proposed phrases.
- Q2(a) "Gain: runs in CI": **fails.** check_ledger runs at ledger push time (claude-settings-ledger-work/push-ledger.py:2, :22). CI runs only its unit tests (.github/workflows/checks.yml:429).
- Q2(a) "matches practice": **fails as stated.** Only 24 of 76 `*-plan.md` files have a `*-refuter.md` beside them. Revised plans (`-plan2.md`, three today) have no pairing name at all.
- The family module for Prior work: **fails against the rule it cites.** .claude/rules/hooks.md says to extend the module that already holds the rule. `prior_work_named` and `prior_work_lane_hit` already live in the family module hooks/guard_merge.py:3955-3990, and the decision says the rule "adds no family". A new `guard_prior_work.py` with new `FAMILIES` and `GUARD_MODULE_FAMILIES` rows is a departure, and the plan does not flag it.

**2. Simpler route (PR 1)**
- Drop path and slug resolution from the Prior work raise. Keep the refusal of `n/a`, `-`, `tbd` and placeholders, plus the backed `none`.
  - The plan's own sample shows the resolver catching 0 of 29 lines: every path resolved, and PRs can only come back real or unknown.
  - It has no incident. The plan holds cite-by-id to `building-guard-needs-incident` but not this sub-check.
  - It costs git starts on every builder spawn.
- Put the new reads in guard_merge.py and move only `prior_work_agent_hit` there from guard.py. That is no new family, no ruling_home change in PR 1, and fewer files.
- What it gives up: catching a dead path or slug, which is unmeasured and has no incident. Also, the shared resolver then has no caller among the four raises except cite-by-id, which is held. The owner should see that before PR 1 is built, since the step is named for the resolver.

**3. Gaps**
- Slice R also needs a prompt edit at reply_judge.py:224, plus a measured false-alarm rate. "is on main" is a common phrase after any merge. Otherwise drop the claim that it catches Dec 4.
- The brief-claim raise (PR 3) leaves `brief_claim_hit` in guard.py:1859. The plan applies the family-module rule to Prior work but not here.
- The cloud false-alarm class for `none` is shipped unresolved: the MCP tool names are unknown. Whether `gh` reads work in a cloud session is also unknown. Settle both before PR 1, or the cloud `none` refuses.
- Backing `none` with a PR search alone is narrower than the owner's 18:18 Nov 15 ruling (PRs, branches and main). The plan should say so in its "Departs from" line.
- Q2 needs a naming rule for revised plans, and a choice: judge only new files, or refuse about 68% of existing plans.

I started no background task and wrote nothing.

Files:
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\reply_judge.py
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard_merge.py
- C:\Users\ShivamSemwal\Clones\claude-settings\hooks\guard.py
- C:\Users\ShivamSemwal\Clones\claude-settings\.claude\rules\hooks.md
- C:\Users\ShivamSemwal\Clones\claude-settings\lint\check_ledger.py
- C:\Users\ShivamSemwal\Clones\claude-settings-ledger-work\push-ledger.py
- C:\Users\ShivamSemwal\Clones\claude-settings\docs\decisions\spawn-searches-existing-builds.md
