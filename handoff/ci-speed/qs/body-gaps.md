## Summary

The owner asked for a review of skill `ci-hygiene` against our code (15:16 CST Dec 24, 2026). It found five places where the code was wrong and the skill right. This fixes them:

- **Browser cache on a Mac and on Windows.** `actions/playwright-setup` cached the Linux folder on every system, so a Mac or Windows runner saved nothing. It now picks the folder by system.
- **GitHub's preview Mac images.** The compliance probe read a job on `xcode-27` as not a Mac job, so a draft that starts one went unseen. home, mailaudit and degen use that label. The `ci runner` item still wants the pinned image, as for any other label.
- **The iOS starter workflow** set three time caps and had no hang stop, which decision `hang-stop` forbids. It also compared with a base commit that goes stale when main moves. A new app no longer starts with audit findings.
- **Write permission.** `branch-sweep.yml` and `impeccable-sync.yml` gave write access to the whole workflow. Only the one job that needs it has it now.
- **Help text.** `merge --touched-tests` said that a mutation test runs with no hang stop. It has one.

## Test plan

- Red first: each new case failed on 76dc04e851, then passed. Two older cases expected the old shape and were re-pointed, each shown red on four mutants.
- `actions/playwright-setup/test_action.py`, `skills/ios-apps/tests/test_new_app.py`, `lint/test_branch_sweep.py`, `merge/test_merge_lane_touched.py`, and the Ios and ChildCi classes of `lint/test_compliance_probes.py`: PASS.
- Not run: a real browser cache on a Mac or Windows runner, and a real run of the starter workflow.

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
