# Opt-in CI templates are composite actions

## The ruling

Ten templates any repo can adopt live in one home and one shape: a composite action under
`actions/<name>/`, or a plain file where the template is no CI step.

| Template | Home |
| --- | --- |
| All-jobs-passed check | `actions/all-jobs-passed` |
| CI done comment on a red run | `actions/ci-done-comment` |
| Nightly CI alarm | `actions/ci-alarm` (also holds `issue.sh`, the one open-or-comment helper; opt-in `dropped-start` flags a ready pull request with no real `all-jobs-passed` run and no `checks.yml` run still going; a run still going, queued or ended with `action_required` is silent) |
| Weekly README link check | `actions/readme-links` (calls `ci-alarm/issue.sh`) |
| Ruling kind check on a pull request | `actions/ruling-kind` (runs `lint/check_ruling_kind.py` on the caller's checkout) |
| Hidden-starts check | `actions/hidden-starts` (runs `lint/check_no_window_spawn.py`, scope child, on the caller's checkout; decision `spawns-use-no-window`) |
| Main-ref refusal hook | `githooks/main-ref` (its `install.sh` copies it) |
| Boot phone simulators on a GitHub Mac | `actions/sim-boot` (decision `iphone-runs-in-two-places`) |
| Pre-commit secrets and symlink hook | `githooks/pre-commit` (its `install.sh` copies it) |
| Skip locally, fail in CI | `testing/skip-locally-fail-in-ci.mjs` |

Why composite, not `workflow_call`:

- `actions/ste-lint` and `actions/stamp` are composite and q_max consumes them with `uses: <repo>/actions/<name>@stable`. A second shape would be a second home.
- The check must be a CI step in the caller's own job. Its check name stays fixed, and the caller sets `needs` and `if: always()`. A reusable workflow adds a nested job name and cannot read the caller's `needs`.
- The caller keeps the trigger, `permissions`, runner and `timeout-minutes`. A reusable workflow would hide the grant that zizmor should see.
- Logic lives in a script beside `action.yml`. The test runs that script, so the test and the action cannot drift.

The main-ref hook lets local main move only to a commit origin already has. `gh pr merge` runs on GitHub and moves no local ref.

The pre-commit hook reads the index. It refuses a staged environment file, which a wildcard stage (`git add -A`, `git add .`) takes in, and a symlink that is absolute or points outside the repo. The mistake: a wildcard stage commits secrets to a public repo, and an outside symlink lets a later write or delete reach past the repo (banchi decision D47, 2026-08-29: a symlink lost a 133 MB mirror; source: the child-guard-promotion plan, banchi row 20, PR #1119). The env name test is `names_env_file` in `hooks/guard_env.py`, read from the installed hooks. `PRE_COMMIT_GUARD=off` lets one commit through.

`checks.yml` runs the ten tests. It calls two of the templates, `all-jobs-passed` and `ci-done-comment`. It calls the second because this repo's own sessions wait on its CI (decision ci-wait-reads-run-status, "The cloud wake"). CI templates are opt-in per repo, so a repo with no CI is never stuck on red checks. `full-run-alarm.yml` runs the nightly alarm after a scheduled or dispatched `checks` run on `main` (commit `95d24db8006`).

Each template ships a test that goes red on its defect (`test_action.sh`, `test_comment.py`, `test_readme_links.py`, `test_sim_boot.py`, `test_hook.sh`, `test_pre_commit.sh`, `skip-locally-fail-in-ci.test.mjs`).

Kind: process
Home: rule:building-one-home-per-capability
