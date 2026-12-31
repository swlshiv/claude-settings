---
id: pending
slug: iphone-runs-in-two-places
---

# An iPhone build or test runs on the Mac or on a GitHub Mac

## The ruling

- Owner, 2026-12-30 17:11 CST: "im not saying replace the mac it should just be a just as viable option for when i need it similar to how CI sometimes runst hings a local lint/test could run in claude settings but when theres heavy load it always goes to CI etc."
- Owner, 2026-12-30 17:10 CST: "ensure that as part of compliance check for repos that ios functions that they get the proper onboarding so that way less is needed locally at any time to run builds/stuff".

## What holds now

- One command, two places. A repo's own make target and the shared tools run the same on the owner's Mac and on a GitHub Mac. Not yet run on a real GitHub runner.
- `actions/sim-boot` is the one home of booting a phone simulator on a GitHub Mac. It takes `devices` (`duo`, `pro` or both), writes `SIM_UDID_DUO` and `SIM_UDID_PRO`, and puts `sim-test`, `screen-check`, `duo-fold`, `compile-queue` and `native-check-post` on PATH and in `~/.claude/bin`. `bin/sim-test` then uses the booted device with no lease (decision `sim-test-is-the-one-boot-path`). It refuses outside GitHub Actions. Test: `actions/sim-boot/test_sim_boot.py`, on a fake `xcrun`.
- The starter writes `.github/workflows/iphone.yml`: one job on `xcode-27` that boots a Duo and runs `make native-check`, started by hand or by adding the label `iphone-ci`. Test: `skills/ios-apps/tests/test_new_app.py`. Not yet run on a real GitHub runner. The `slow tests` probe reads `github.event.label.name == '<name>'` as a named-label test.
- `bin/native-check-post` is the one poster of the commit status `native-check`. It posts success only, on the head commit's own tree, from the owner's Mac or from a GitHub Mac job, and a GitHub Mac status links its run. The starter's `iphone.yml` posts through it after `make native-check` passes. On the Mac, the starter's `make native-check` posts through it after its checks pass; a refused post leaves the run green with no status. No merge tool change: a repo's own gate reads the status. Test: `lint/test_native_check_post.py`, on a fake `gh` and `uname`.
- The `ios` probe prints a `github route` item for each iOS repo: `pass` or `warning`, never counted. Test: `lint/test_compliance_probes.py`.
- A private repo waits for its CI switch (decision `private-repos-no-ci`).
- When UI tests run stays as decisions `swift-tests-at-milestones` and `opt-in-ci-templates-composite` have it: no pull request starts them unasked.

## Not built yet

- degen still posts its status through its own `scripts/native_record_post.py`, and its reader trusts a job's status only from a `milestone.yml` run. So an `iphone.yml` run does not count there yet. degen's later change:
  - Its Mac run posts through `native-check-post` (`--part`, `--description`, `--preflight`).
  - Its reader accepts a status from an `iphone.yml` run.
  - Its milestone legs still post nothing under `GITHUB_ACTIONS`. `native-check-post` posts from a GitHub job, so degen's Makefile must not call it there.
- The compile queue's wait message and the load brake's refusal do not name the GitHub route.
- mailaudit, degen, home and ios-adblock do not use `actions/sim-boot` yet.

## What would date it

The owner drops one of the two places, or a GitHub Mac image no longer lists an iPhone Duo or iPhone 18 Pro.

Cost: per job that uses the action, three `simctl` reads, then a create, a boot and a bootstatus per device (unmeasured in minutes).

Kind: process
Home: actions/sim-boot/action.yml
