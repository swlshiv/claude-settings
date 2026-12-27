## Summary

The owner asked for a deep review of skill `ci-hygiene` against our code, both ways, and for the skill to explain the whole life of a pull request and what the child repos need (15:16 to 15:19 CST Dec 24, 2026).

Two reviews ran, and a second agent challenged every finding. 107 of 114 alignment findings held, and 51 of 54 coverage items. This puts the confirmed ones in:

- **One table in `SKILL.md`** says what runs before a push, on a draft, at ready, at the merge and after it, with a merge queue and without one.
- **`merge.md`** (new) holds step 8 in full, ordered by situation: no queue, a queue, the cloud, a red main, a batch, a red batch.
- **`platforms.md`** (new) covers Mac runners, browsers and screen checks, packages and caches, containers, releases and secrets. Each lesson comes from q_max, ios-adblock, degen, banchi, mailaudit or home.
- **`skills/ios-apps/ci.md`** (new) covers what an Xcode job needs. It is in that skill because every app repo already loads it.
- **Corrections.** The worst: the change-detection sample missed a file that moved out of a watched folder, so a slow check could be skipped on a green run. The skill named the wrong `merge.requiredChecks` value for claude-settings. The red-main alarm lacked a permission.

Code: `CI_SKILL_FILES` in `lint/compliance_probes.py` now holds the two new files, so the rule that keeps skill text equal to its records reads them too. `lint/check_agent_models.py` points at the file that now holds the fix-check command.

`ios-apps` said UI tests never run in CI. Decision `swift-tests-at-milestones` (owner, 2026-10-27) has a GitHub Mac run the full suite at a milestone, so that sentence now says so. The probe still marks such a workflow as a gap: note `probe-gap-on-milestone-ui`.

## Test plan

- The change-detection sample, run on real merge commits: a docs-only change, a file moved out of the folder, a non-ASCII path, a queue run, an unreadable base, a schedule: 6 of 6 as expected.
- All 20 YAML blocks of the two files parse.
- `python3 merge/test_merge_lane_pass.py ReplacedDocs`, `python3 lint/test_compliance_probes.py AlignedSkillSentences AlignedScanner`, `check_agent_models`, `check_glossary`, `stale_cites`: PASS.

Rules checked: action-pins-follow-sessions — no change
Rules checked: all-repos-switch-together — no change
Rules checked: background-check-through-verdict — no change
Rules checked: child-ci-split — no change
Rules checked: ci-container-earns-its-pull — no change
Rules checked: ci-job-caps — no change
Rules checked: ci-pins-newest-interpreter — no change
Rules checked: ci-speed-no-time-targets — no change
Rules checked: ci-step2-bar — no change
Rules checked: ci-wait-reads-run-status — no change
Rules checked: cloud-lint-goes-to-ci — no change
Rules checked: draft-until-reviewed — no change
Rules checked: hang-stop — no change
Rules checked: hold-unsafe-after-round-3 — no change
Rules checked: idle-red-pr-returns-to-draft — no change
Rules checked: lanes-run-no-full-ci-job — no change
Rules checked: mac-runner-try — no change
Rules checked: machine-load-brake — no change
Rules checked: main-branch-protection — no change
Rules checked: merge-needs-current-base — no change
Rules checked: no-merge-onto-red-main — no change
Rules checked: one-browser-setup-no-apt — no change
Rules checked: pr-review-record — no change
Rules checked: private-repos-no-ci — no change
Rules checked: push-skip-on-proven-tree — no change
Rules checked: run-cancel — no change
Rules checked: session-tiers — no change
Rules checked: swift-tests-at-milestones — no change
Rules checked: test-strategy-reset — no change
Rules checked: tool-pins — no change
Rules checked: zero-cases-fail — no change

Session: https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc

🤖 Generated with [Claude Code](https://claude.com/claude-code)

https://claude.ai/code/session_01MVD32QKcn3ygdg22XRABNc
