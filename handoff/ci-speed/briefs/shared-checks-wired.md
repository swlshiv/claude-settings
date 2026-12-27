# Lane `lane/shared-checks-wired`: a shared check counts only when it runs whole on every pull request

Read briefs/common.md first (its first two paragraphs name another job; its rules bind here too). Base: today's origin/main.

**Why.** The strict run (`lint/compliance_probes.py`, probe `ci`, item `shared-checks`) asks only that a child repo's workflows hold the `uses:` line of each shared check. So a repo reads in shape while the check is switched off or never starts. The owner, 14:57 CST Dec 26, 2026, on the list of such holes: "ull already have my approval to tackle that full list + mechanically resolving it so things dont ever fall out of compliance". The list, with evidence and one refuter's reading per hole: /tmp/claude-0/s/536499221305/scratchpad/qs/unchecked-list.md. Read holes 32 and 33 there.

**Two reads to add, in the item `shared-checks`:**
1. **Hole 32, the inputs.** A code-check step with no `base:` skips its comment check and its scope check and stays green. ste-lint takes `fail: false` and `exclude`; zizmor takes `paths`. Each of these must be judged. Read every shared action's `action.yml` under actions/ for inputs that narrow it or make it report only: the list of such inputs comes from those files or stands in one place beside them with a check that keeps it equal, never as a loose copy in the probe.
2. **Hole 33, the wiring.** A shared check counts only in a job that the rollup `all-jobs-passed` needs, in a workflow that a pull request starts (and a merge queue, where the repo has one). Reuse the probe's own readers of triggers, `needs:` and `if:` (`ci_used_actions`, `ci_items` and those beside them). Write no second workflow reader.

**What an answer must do.** Each miss names the workflow, the job, the step and the one edit that clears it, and that edit must be possible in the child. What cannot be read is unknown, never a pass and never a gap.

**Judge the real hits by hand before the row blocks.** Known: ios-adblock .github/workflows/checks.yml:170 (zizmor `paths`), degen .github/workflows/checks.yml:235 (ste-lint `exclude`), and both repos' checks.yml start only by workflow_dispatch while decision private-repos-no-ci keeps private repos' CI off on purpose. A private repo with its CI off by that decision must not get a new gap that says "turn it on": say what the row does there, by what the probe already does for the pull-request item. For an `exclude` or a `paths`: decide from what they leave out whether it narrows the check in fact. A read that is mostly false alarms stays a hand row; say so.

**Files.** lint/compliance_probes.py: the functions of the item `shared-checks` only. Hands off: `draft-skip`, `ci_light_step`, `needs_no_test`, `--also` (lane child-reads-2 edits them now), `probe_words`, `probe_ios`, `probe_design`, the copies reader, the cites, the slugs and record rows, `rule_scope` (another session). In `GROUPS`, the docstring list and the usage touch no neighbour line. New test cases stand in their own test class.

**Records.** The row's text wherever the skill compliance-check or ci-hygiene describes `shared-checks`, in place, and decision strict-run if it says what the item reads.

**Cost.** The probe stays a read of tracked files: no network, no new process per workflow.

**Done when:** each breach above is red first and named; controls pass: a code-check with `base:`, a check in a called workflow (`workflow_call`) whose caller is needed, a matrix job, a job skipped only on drafts; the probe runs on the six child clones, base against head, and the report lists each line that changed with its judgement.
