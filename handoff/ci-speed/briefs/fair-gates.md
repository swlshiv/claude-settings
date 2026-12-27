# Lane `lane/fair-gates`: what the banchi pass of Dec 25 found wrong in the shared checks

Read briefs/common.md first. Base: origin/main, once PR 5849 is on it. Source: the report of the banchi session (its pull request swlshiv/banchi#1340, merged 02:11 CST Dec 25, 2026). Fresh read-only copies of the six child repos stand in /tmp/claude-0/s/536499221305/scratchpad/strict/<name>, each at its origin/main. `python3 /tmp/claude-0/s/536499221305/scratchpad/qs/queue-steps.py <checkout> <root>...` prints each step behind a "may not run on merge_group" line, with its `if:`.

## 1. The checks fail from the installed copy

`~/.claude/lint` and `~/.claude/skills` point into `~/.claude/installs/<id>/`, which holds hooks, lint, skills and agents, and no CLAUDE.md, no docs/children.txt and no lint/testing. So from there `compliance_probes.py ci`, `restates`, `supersede` and `lag` read unknown ("rule text: No such file"), and `skills/ci-hygiene/pick_check.py` dies with `No module named 'tracked_tree'`. A session types that path, because the skills name `~/.claude/lint/...` for other tools.
hooks/child_start.py has the way out already: `code_root` takes the pointer checkout when its own folder has no docs/children.txt. Do the same in compliance_probes.py and pick_check.py: when run as a script from a copy with no docs/children.txt, run the same file of the pointer checkout (the clone that `@<path>/CLAUDE.md` in `<config dir>/CLAUDE.md` names) in its place, with the same arguments and exit code. One shared function for the pointer: look first for the one that exists (hooks/agent_brief.py or the test `pointer_home_check` in hooks/test_agent_brief.py names it). No pointer, or one that cannot be read: one line that says to run it from the claude-settings clone, exit 2. A run from a checkout stays as it is and pays nothing.
The strict verdict line names the parent commit: from an installed copy it must name the clone's.

## 2. `ci: queue-ready`: a gate inside a job, in a repo whose queue runs everything

banchi's main has a merge queue. Three jobs read "a step may not run on merge_group", and no honest edit clears it:
- `design-check`: twelve steps carry `if: steps.gate.outputs.run == 'true'`. The step `gate` runs always, and its script writes `run=${RUN}`, where `RUN` is an `env:` expression: `needs.already-passed.outputs.skip != 'true' && needs.browser-scope.outputs.run != 'false'`.
- `already-passed`: its lookup step runs on a push only. Its output `skip` is read by other jobs, so `push_only` does not excuse it.
- `design-check-passed`: an `actions/upload-artifact` step behind a gate of the same form.

The question of the row is: can a merge queue run pass with a test step skipped? So:
a. **An output of a step that does not run on merge_group is empty there.** `already-passed.skip` is '' on a queue run. Read it as '' wherever an `if:` or an `env:` expression reads it, through the job's `outputs:` map. A push-only step whose output is read is then excused: the readers are judged with the empty value.
b. **A gate step.** For `steps.<id>.outputs.<name>` in a step's `if:`: when the step `<id>` is an earlier step of the same job that runs on merge_group, and its script writes `<name>=` from one `env:` value that is an expression, judge that expression on merge_group, with (a). True for every value of what stays unread: the step runs. Otherwise unknown, as today. The script is read for that one write only: two writes of the name, a write behind a shell `if`, or a value that is not exactly that variable is unread.
c. **`browser-scope.run` stays unread** (a Python script computes it), so `design-check` still reads unknown after (a) and (b). That is right: a wrong answer of the classifier would skip twelve test steps in the queue. The line must then say what clears it. The honest edit is one term in the gate: `github.event_name == 'merge_group' || (...)`. So the "may not run" line names the job, the first such step, its `if:`, and this edit, in one line of at most 300 characters. The same words help home, degen, ios-adblock and q_max on the day that their CI goes on: there the edit is the shared queue-scope action or a base that is set on merge_group. Name the one that fits: a `steps.` gate, or a `needs.<scope job>.outputs.` value.
d. **A step that proves nothing cannot leave a merge unproven.** `actions/upload-artifact`, `actions/download-artifact`, `actions/cache` and its save and restore, and the `setup-*` actions are no test. For this row, a skipped one is light. Look at what `ci_light_step(step, False)` holds, and extend that home, not a second list. `docker rm` and a `run:` step stay as they are.

e. **A step that only a hand-started run can run** (found in mailaudit, by the compliance session, 03:12 CST Dec 25, 2026; main 84cb07b1a7, .github/workflows/checks.yml, job `screens`, step "keep the recorded base boxes": `if: ${{ !cancelled() && inputs.record }}`). `inputs.<name>` is empty on a merge_group run, and `github.event_name == 'workflow_dispatch'` is false there. Such a term, as one part of an `&&` chain with no `||`, keeps the step out of every queue run. It passes as a push-only step does (`push_only`), under the same condition on its outputs, as (a) says. Red cases: that step passes; `inputs.record || always()` does not; `inputs.record == ''` does not (it is true on a queue run); a workflow that another one calls (`workflow_call`, whose inputs a caller can set) does not. Copy strict/mailaudit may be older than that main: write the case from the words above.

Red cases: each of the three banchi jobs as it stands (already-passed and design-check-passed pass, design-check unknown with the edit named); design-check with the edit passes; a gate whose expression is false on merge_group is a gap or unknown, never a pass; a gate that writes the name twice; a gate behind its own `if:`; a push-only output that a reader needs to be 'true' to run a test.

## 3. `ci: draft-skip`: a step that the ready pass reads from the draft

banchi's `merge.readyChecks` lists its unit step, and `merge N --ready` reads that step's result from the draft run. `lag` tells a repo to list its test steps there. Then `draft-skip` reads "job checks runs on a draft with a test or build step" as a gap. The two rows pull against each other. A step whose name `merge.readyChecks` lists, in a job that the merge tool reads it from, is meant to run on a draft: no gap for it. Any other test or build step of a draft run stays a gap. Read the names as the merge tool does (`ready_job_groups` in merge/merge_ready_pass.py). A macOS job stays a gap, listed or not: say so in the line.
Confirmed for a child repo: `merge 1340 --ready` in banchi printed "pass Unit tests: read from the draft run on GitHub" (its session, 02:14 CST Dec 25).

## 4. `hookpaths`: the advice alone breaks hooks in a worktree

The line says: anchor it with "$CLAUDE_PROJECT_DIR". That variable stays the folder where the session was launched. In a worktree, a hook that reads the tree it sits in then reads the wrong tree. banchi found the right form: `scripts/run-hook.sh`, named through $CLAUDE_PROJECT_DIR, runs the script of the checkout that the current folder is in, and falls back to its own copy (strict/banchi/scripts/run-hook.sh and its .claude/settings.json).
Take that script in as the one shared snippet, in the skill where a child's hook setup is told (compliance-check, or ci-hygiene's snippets.md: look for the home that exists), with a test that runs it from a subfolder, from a worktree and from outside. The advice line then says: "run it through a run-hook.sh named by "$CLAUDE_PROJECT_DIR" (skill ..., section ...)". The probe keeps passing both forms.

## Texts

The module docstring's `ci` and `hookpaths` parts, skill compliance-check probes.md, decision strict-run where it lists what the `ci` probe reads (lane 4), and skill ci-hygiene where it tells a repo to gate steps in a job.

## Proof

`qs/ci-six.sh <checkout> <out folder>` runs ci, hookpaths and lag on the six copies (read only, about 60 s). Compare base and head, and list each line that changes. Expected: banchi loses `already-passed` and `design-check-passed`, its `design-check` line gets the edit, its `draft-skip` gap goes; the other repos' lines change in their words only.
