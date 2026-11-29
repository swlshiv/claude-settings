HOLDS WITH CHANGES (revise). Item 1 has a simpler route, one premise for item 2 partly fails, and lane D is not docs-only. No extra parts in the brief or plan.

**Premises**
- Item 1 holds. The gap is real: `watch_pr` only asks whether the repo has no active workflow (`hooks/ci_wake.py:625`). Degen and home have only manually triggered workflows (degen `.github/workflows/checks.yml` on origin/main). The wait ends "no run yet" (`ci_wake.py:444`), and that verdict keeps the Stop wait open (`hooks/stall_watch.py:1118-1119`). A "CI none on <sha>" line already closes the wait (`stall_watch.py:902`).
- "A default ready list is unworkable" holds. Child repos call ste-lint and code-check as remote `uses:` steps, and the ready run skips those (`docs/decisions/draft-until-reviewed.md:11`).
- The page freshness check is silent, and its decision rules "prints nothing". Both hold (`skills/waiting-page/stale_pages.py:550-553`, `docs/decisions/page-stale-publish.md:18`).
- The roster reader matches only `session_[0-9]…` ids. Holds (`hooks/own_session.py:207`).
- "No decision rules `@stable` pins" is true, but it misses the point. Decision `action-pins-follow-sessions` (CI pins follow the session's tools) rules SHA pins. The pin check reads only 40-hex pins (`hooks/action_pin.py:11`, used by `bin/ste-changed`). So `ci-hygiene/SKILL.md:284` matches a live ruling. It is not just a stale line.
- Item 2 partly fails. The plan prints `READY_NO_CHECKS_LINE` from cheap-lints and `--fast-checks`. That line ends "so the draft step runs none" (`merge/merge.py:5290`), which is wrong outside the draft step. The merge guard also reads it as proof of a ready run (`hooks/guard_merge.py:2338`), and cheap-lints promises to print no line the guard reads (`bin/cheap-lints:9-10`).
- The plan says the stale test for `--fast-checks` is in `merge/test_merge.py`, "case name unknown". It is case F7 at `merge/test_lane_lint.py:4801`. The usage text at `merge.py:269` and the docstring at `:5614` need the same edit.

**Simpler route (lane A, item 1)**
- `guard_merge.pinned_required(where)` (`hooks/guard_merge.py:292-302`) already returns "none" from the repo's stamp. `ci_wake` already imports `guard_merge` (`ci_wake.py:658`). The hooks already use this function for "a repo that runs no CI" (`guard_merge.py:592`).
- One call before `wait_for` does the job. It needs no base ref in `pr_fields`, no stdout wrap and no `base_config` errors to handle.
- It gives up: it reads the checkout's stamp, not origin/<base>'s, as the queue asked. If the origin read is wanted, extend `pinned_required`. Rule `building-one-home-per-capability` says extend the existing home before building a second reader.

**Simpler route (lane E)**
- Fold the `local_` id fix into role-plan lane 3a. That lane already reads the roster to decide who holds the triage lock (`claude-settings-role-definitions-plan.md:9`). This saves a lane and avoids two lanes editing the same files.

**Gaps**
- Lane B: give the no-list case its own line, or a neutral template beside `READY_NO_CHECKS_LINE` in `merge.py`. The guard must not read it.
- Lane B: keep the "no stamp.json" case as unknown. Only the "no key" and "empty list" cases in `lint/test_cheap_lints.py:162` should change.
- Q1: option (a), exit 0, makes the problem quieter. The Banchi case asks for the opposite (`claude-settings-gripes.md:230`: "refuses or warns loudly"; two CI reds would have been caught locally). Change the recommendation to (b), or name that trade-off.
- Lane D: it must also rewrite `action-pins-follow-sessions` and say what happens to the pin check under `@stable`. That changes a check's verdict, so it is not docs-only. Q3 should name that decision.
- The other-repo act "bump the frozen pins" conflicts with the `@stable` principle. Under Q3 (yes), those pins move to `@stable`, not to a newer SHA.

Files:
- /Users/shivinate/Developer/claude-settings/hooks/ci_wake.py
- /Users/shivinate/Developer/claude-settings/hooks/guard_merge.py
- /Users/shivinate/Developer/claude-settings/merge/merge.py
- /Users/shivinate/Developer/claude-settings/merge/test_lane_lint.py
- /Users/shivinate/Developer/claude-settings/bin/cheap-lints
- /Users/shivinate/Developer/claude-settings/hooks/action_pin.py
- /Users/shivinate/Developer/claude-settings/docs/decisions/action-pins-follow-sessions.md