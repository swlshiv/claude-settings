# Stacked-branch test pick (OFCI gripe): refuter verdict, word for word (refuter, returned 20:47 CST Dec 2, 2026): REVISE

**Verdict: revise.** Pick (a) is the right idea, but the plan has the cause in the wrong place. The claude-settings edit it leads with does nothing for OFCI on its own.

No extra parts. The file holds only the brief and the plan; the title line and the sheet-check line belong to the brief.

**1. Premises**

- **"claude-settings tools already take a base": holds, but the chain is wrong for OFCI.** `cheap-lints` passes the base on (`bin/cheap-lints:49`, `merge/merge.py:5978`, `--base origin/<base>`). From there, ci-job puts it in each step's `GITHUB_BASE_REF` (`bin/ci-job:110-114`). `select_suites` and `mutate_guard` only pick claude-settings' own `python3 hooks|merge/test_*.py` suites (`bin/ci-job:8-10`). OFCI's step is not one of those.
- **"The OFCI agents hit `cheap-lints main`": holds, but it is not the root cause.** OFCI's `.github/stamp.json` lists one ready check, `"changed tests"`. That step runs `python -I run_tests.py --changed origin/main --reach`, with `origin/main` written in (`ofci-cap-interest/.github/workflows/checks.yml:23`). Whatever base `cheap-lints` or `merge --ready` passes, OFCI ignores it. So changing `builder.md:66` and `test-author.md:24` to `cheap-lints <PR base>` changes nothing until checks.yml reads `GITHUB_BASE_REF`.
- **"Two-dot diff against the work tree": holds** (`run_tests.py:336-342`).
- **"`default_base` should take the PR base": fails.** `default_base` (`run_tests.py:345`) is the monthly run's "since last pass" base (`run_tests.py:200,722`; `docs/monthly-run.md:63-67`). Changing it departs from the monthly-run design and is not needed for this gripe.
- **"No record rules on the base, and no owner sentence rules on a record writer": holds** as far as I read. `lanes-run-no-full-ci-job.md:5` and the OFCI `CLAUDE.md:17` quote are both accurate. The brief's named "test-map" and "touched-tests" decisions do not exist under those names in `docs/decisions/`.
- **"The record writer has no test step": holds** (`agents/record-writer.md:20-26`). Why it ran tests is still unknown. The plan misses one candidate: `merge --ready` runs OFCI's `"changed tests"` on every PR, Markdown ones included (`merge.py:6001`, `6254-6274`). With the base written in, a stacked Markdown PR re-tests the whole stack there too.
- **Safety premise: unknown, and narrower than the plan states.** Under (a), the child's ready pass runs in parent+child, so tests its own changes reach do see the parent's code. The real exposure is a parent that gains commits after the child's ready pass, with nothing re-proving the child once it retargets. That is the same kind of exposure as "main moved", which `merge-needs-current-base` already accepts. The merge tool also allows merging into a base that is not the default branch (`merge.py:6246`, `6631`). I found no re-run of the ready pass on retarget; that is unknown, not confirmed absent.

**2. Simpler route**

One OFCI change, with no new check in claude-settings:
- `checks.yml:23`: change to `--changed "origin/${GITHUB_BASE_REF:-main}"`.
- `run_tests.changed_files`: diff from `git merge-base <base> HEAD`, still against the work tree.

`merge --ready` then picks by the PR base with no other edit, because it already passes `--base origin/<PR base>`. For the step before a push, add a one-line note to the role text: "`cheap-lints <your PR's base, main if none>`".

What it gives up: the role-file lint case. That is a new check against a string, which `building-guard-needs-incident` (a guard needs an incident) would have to justify. Plain text is enough until a second incident.

**3. Gaps**

- **Missing:** the `checks.yml:23` → `GITHUB_BASE_REF` link. This is the act that fixes the gripe.
- **Missing:** a red test for the `merge --ready` path. Use a fixture repo where the stacked branch adds a `.md` commit and today picks the parent's tests.
- **Not needed:** the `default_base` change, and the role-file lint case.
- The prior-work search (PRs in every state) could not be checked: no `gh` call was named, so it is unknown. The local OFCI `origin/main` is a19639b, dated 20:36 CST today, so it is probably current.

Files:
- `C:\Users\ShivamSemwal\Clones\ofci-cap-interest\.github\workflows\checks.yml`
- `C:\Users\ShivamSemwal\Clones\ofci-cap-interest\run_tests.py`
- `C:\Users\ShivamSemwal\Clones\ofci-cap-interest\.github\stamp.json`
- `C:\Users\ShivamSemwal\Clones\claude-settings\bin\ci-job`
- `C:\Users\ShivamSemwal\Clones\claude-settings\merge\merge.py`
