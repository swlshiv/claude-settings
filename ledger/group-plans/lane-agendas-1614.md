# Lane agendas for the collision check (owner 16:13 CST Nov 26)

## Consultant (16:14 CST)
- ACTIVE PR 3981 guard-loader-cached, draft 12040a040a: hooks/launch_guard.py, hooks/guard.py (one comment), settings.json, install.sh, install.ps1, hooks/test_guard.py, hooks/test_guard_beat.py, hooks/mutate_guard.py, hooks/test_install_src.sh, tests/guard/s35642-fail-closed.py, s43723-override-lift-notice.py, s43700-compaction-audit-clears.py.
- ACTIVE PR 3988 kill-test-reaps-holders, draft 5a4dc23f81 (after 3981, owner tbd): hooks/test_guard_beat.py, hooks/test_guard.py, tests/guard/s05163-kill.py, docs/notes.
- HELD: PR 3986 (checks.yml, actions/ci-alarm/test_clear_rule.py); nit lanes merge/merge.py, janitor/sweep.py (not branched); batch_verdict slice merge/combine_train.py, merge/merge.py (not branched); drafts 3968, 3982 (checks.yml), 3973, 3975, 3961, 3962, 3963 (owner rules), 3952, 3925, 3953, 3918.

## Roles (16:15 CST)
- ACTIVE PR 4011 detached-launch-per-job, ready a7d0c91762: docs/decisions/detached-launch-refused.md, hooks/guard.py, hooks/guard_core.py, hooks/guard_kill.py, hooks/mutate_guard.py, tests/guard/s05163-kill.py.
- HELD drafts 3933, 3907, 3934, 3920, 3924 (hooks/guard.py, mutate_guard.py), 3892 (desktop-sends-count: report_guard page writer), 3967, 3987 (checks.yml, call_judge, reply_judge); branch model-grant-scope-by-judge (PR 1c, Opus).

## Guard split lane (16:14 CST)
- ACTIVE PR 4016 checkout move, cd6455ad63: hooks/guard.py, hooks/guard_checkout.py, hooks/mutate_guard.py, hooks/test_mutate_ci.py.
- Branch guard-move-checkout superseded: archive after 4016.
- QUEUED: 9 family moves, 2 rule merges (guard_stream.py, guard_merge.py), lane-by-slug fix (guard_cite.py), phase 2 RULES table (all guard modules).

## Collision check (Sim Manager, 16:17 CST)
- Active now, all three touch hooks/guard.py and hooks/mutate_guard.py: PR 4011 (Roles), PR 4016 (guard split), PR 3981 (Consultant). Order: 4011 (ready, on CI) first, then 4016, then 3981; each merges main after the one before lands.
- Cross-lane file clash: tests/guard/s05163-kill.py in PR 4011 (Roles) and PR 3988 (Consultant). PR 3988 goes after PR 4011 and merges main first.
- Same topic twice: Roles' held PR 3892 (desktop-sends-count, pick guard counts delivered sends) and queued R0b (pick guard fixes) are one item; R0b builds on PR 3892 after the reset.
- After the reset: guard split phase 2 (RULES table in every guard module) and the family moves collide with Roles' PR 3924 (guard.py, mutate_guard.py) and any guard edit; phase 2 goes last, with others drained first. Roles' PR 3987 and the Consultant's PR 3986, 3968, 3982 all touch .github/workflows/checks.yml: one at a time.
- Ledger: no lane keeps a record of merged work in its agenda. OK.
