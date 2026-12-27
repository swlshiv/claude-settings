export const meta = {
  name: 'child-reads-2',
  description: 'Lane child-reads-2 by its brief: red tests, build, records, review, fix, fix check',
  phases: [{ title: 'Tests' }, { title: 'Build' }, { title: 'Review' }, { title: 'Fix' }],
}
const OUT = { type: 'object', properties: { head: { type: 'string', description: 'full SHA pushed to the lane branch' }, report: { type: 'string' }, unknown: { type: 'array', items: { type: 'string' } }, blocked: { type: 'string' } }, required: ['head', 'report', 'unknown'] }
const VERDICT = { type: 'object', properties: { head: { type: 'string' }, verdict: { type: 'string', enum: ['PASS', 'FAIL'] }, findings: { type: 'array', items: { type: 'object', properties: { gap: { type: 'string' }, file: { type: 'string' }, problem: { type: 'string' }, fix: { type: 'string' }, blocks: { type: 'boolean' } }, required: ['gap', 'file', 'problem', 'fix', 'blocks'] } }, unknown: { type: 'array', items: { type: 'string' } } }, required: ['head', 'verdict', 'findings', 'unknown'] }
phase('Tests')
const t = await agent(`Task: write the red tests for the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/child-reads-2.md. Read common.md in the same folder first, then the whole brief.
Prior work: PR 5882 (lane/fair-gates, merged as 92455e226, the reads this extends) | decision strict-run | decision design-agents | docs/notes/ci-push-only-read-gaps.md | pull requests: unknown to the search
Files: lint/test_compliance_probes.py (the draft-skip cases, classes ChildCi and those beside it), skills/ci-hygiene/tests/test_test_pick_check.py (needs-no-test and --also cases)
A helper file in a fixture never takes the name of a standard module: it hides that module on the CI runner. A mutant row goes in its own file under hooks/mutants/ (decision mutants-one-file-per-rule); you own every mutant and test file, the builder edits none.
In your own worktree: git fetch origin main, then git switch -c lane/child-reads-2 origin/main.
Done-check: each new case is red by name for its own reason, every other case of the guard family or class you touched passes, each run by family or class in the background through ~/.claude/bin/verdict; python3 lint/check_red_run.py --base "$(git merge-base origin/main HEAD)" passes. The commit carries Red-run and Case lines with the runs you made, never ci-pending. Commit, then push in a separate call with git push origin HEAD:lane/child-reads-2.
Push to: lane/child-reads-2
Return the pushed head and a report under 25 lines, with the contract the builder must meet.`, { label: 'tests:child-reads-2', phase: 'Tests', agentType: 'test-author', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!t) return { stopped: 'tests', t }
const READING = `A reading of the row ci-heavy-on-draft clears steps, not whole jobs, and one reading may clear several:
- The finding holds one or more quotes joined by \`" and "\`, such as: pass - "make ci-check-static" and "python3 scripts/revert.py" (ran git grep -n ...). The grader proof_fault already accepts this form for a \`ran\` source, so the table keeps one reading per row.
- A quote clears a step only when it equals a whole line of that step's \`run:\` script (a leading "run: " or "- run: " may stand in the quote). So "run:", "runs-on: ubuntu-latest", "make" or a comment line clears nothing.
- A job's unknown line goes only when every step the probe could not weigh is cleared. A step already read as heavy, and a macOS job, stay a gap.
- The unknown line prints the command to quote.`
const t2 = await agent(`Task: add cases to branch lane/child-reads-2, on top of ${t.head}, by the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/child-reads-2.md (common.md in the same folder first), for this design, which settles how one reading clears several light jobs:
${READING}
Prior work: lane/child-reads-2, the red cases of an earlier test-author, keep its commits: ${t.report} | decision strict-run | pull requests: unknown to the search
Files: lint/test_compliance_probes.py, class ChildCi, beside test_a_committed_hand_reading_of_a_jobs_own_line_clears_its_unknown_line
In your own worktree: git fetch origin lane/child-reads-2, then git switch --detach FETCH_HEAD.
Cases: two jobs cleared by one reading with two quotes; one quote of the two leaves the other job unknown; two unweighed steps in one job need both; a quote that is only part of a line, a runs-on line, or the word "run:" clears nothing. Re-point an older case of this branch only where it contradicts the design.
Done-check: each new case is red by name for its own reason or is a control that you name as one, run by class in the background through ~/.claude/bin/verdict; python3 lint/check_red_run.py --base "$(git merge-base origin/main HEAD)" passes. The commit carries Red-run and Case lines. Commit, then push in a separate call with git push origin HEAD:lane/child-reads-2.
Push to: lane/child-reads-2
Return the pushed head and a report under 12 lines.`, { label: 'tests-2:child-reads-2', phase: 'Tests', agentType: 'test-author', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!t2) return { stopped: 'tests-2', t }
phase('Build')
const b = await agent(`Task: build the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/child-reads-2.md, its code and its records. Read common.md in the same folder first, then the whole brief.
Prior work: lane/child-reads-2 (the red cases, keep its commits) | PR 5882 (merged as 92455e226) | decision strict-run | decision design-agents | pull requests: unknown to the search
Test-authors pushed the red cases at ${t2.head}. Their reports: ${t.report}
${t2.report}
The design of the hand reading, which binds:
${READING}
Also yours: point 4 of the brief, the note correction in docs/notes/ci-push-only-read-gaps.md. The unknown line itself teaches the form of the reading, and decision strict-run describes it in place. Do not change the text of the hand row in skill ci-hygiene: a changed row makes every repo's reading of it stale, and another session owns the hand rows.
In your own worktree: git fetch origin lane/child-reads-2, then git switch --detach FETCH_HEAD. Never edit a test or mutant file. When a test is wrong, report it.
Done-check: the families and classes named in the test-author's report pass, in the background through ~/.claude/bin/verdict; ~/.claude/bin/cheap-lints --diff origin/main shows no fail. Commit, then push in a separate call with git push origin HEAD:lane/child-reads-2.
Push to: lane/child-reads-2
Return the pushed head and a report under 25 lines.`, { label: 'build:child-reads-2', phase: 'Build', agentType: 'builder', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!b) return { stopped: 'build', t, b }
const t3 = await agent(`Task: re-point one case on branch lane/child-reads-2, on top of ${b.head}: skills/ci-hygiene/tests/test_test_pick_check.py, class Excused, the subtest "a design folder the repo's layout moved". It moves the design folder by .claude/layout-extras.json, and lint/layout.py refuses that with LayoutError, so the subject (a moved design folder is honoured) is tested by a route that no repo has. Only legacy-repos in lint/layout.json can move a layout kind. Test the subject by that route if a fixture can state it without a change to product code; else drop the subtest and say so.
Prior work: lane/child-reads-2, all its commits, keep them | the builder's report: ${b.report} | pull requests: unknown to the search
In your own worktree: git fetch origin lane/child-reads-2, then git switch --detach FETCH_HEAD. Edit that test file only.
Done-check: class Excused passes, in the background through ~/.claude/bin/verdict; python3 lint/check_red_run.py --base "$(git merge-base origin/main HEAD)" passes. Commit, then push in a separate call with git push origin HEAD:lane/child-reads-2.
Push to: lane/child-reads-2
Return the pushed head and a report under 8 lines.`, { label: 'tests-3:child-reads-2', phase: 'Build', agentType: 'test-author', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!t3) return { stopped: 'tests-3', t, b }
b.head = t3.head
phase('Review')
const r = await agent(`Task: round 1 review of branch lane/child-reads-2 at head ${b.head} against the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/child-reads-2.md. Read common.md in the same folder first, and the decision records the brief names.
Prior work: lane/child-reads-2, the branch under review | the builder's report: ${b.report}
Read only: git fetch origin lane/child-reads-2, then read git diff origin/main...${b.head}. Do not switch a branch. Never replay a passing run. Hunt first for a wrong pass: a heavy step (a test, a build, a macOS job) that now reads light on a draft; a product file below a folder that only looks like a design folder and now needs no test; a hand reading that clears more than the one job it quotes. Then hunt for false alarms that stay, for an unknown line whose edit does not clear it, and for a record that says more than the code does. Run the probe on the read-only child clones named in common.md, base against head, and report each line that changed.
Done-check: a verdict on this exact head. FAIL only for a defect that blocks; list smaller ones with blocks false.`, { label: 'review:child-reads-2', phase: 'Review', agentType: 'reviewer', model: 'sonnet', schema: VERDICT })
if (!r || !r.findings.length) return { t, b, r }
phase('Fix')
const ft = await agent(`Task: for the round 1 findings on branch lane/child-reads-2, head ${b.head}, write the red case of each finding that can have one, by the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/child-reads-2.md (common.md in the same folder first). Findings: ${JSON.stringify(r.findings)}
Prior work: PR 5882 (lane/fair-gates, merged as 92455e226, the reads this extends) | decision strict-run | decision design-agents | docs/notes/ci-push-only-read-gaps.md | pull requests: unknown to the search
In your own worktree: git fetch origin lane/child-reads-2, then git switch --detach FETCH_HEAD. Edit tests and mutants only. A finding about words alone needs no case: name it in "unknown".
Done-check: each new or changed case is red by name for its own reason, by family or class in the background through ~/.claude/bin/verdict; the commit carries Red-run and Case lines. Commit, then push in a separate call with git push origin HEAD:lane/child-reads-2. With no case to write, push nothing and return the head you read.
Push to: lane/child-reads-2
Return the head and a report under 15 lines.`, { label: 'fix-tests:child-reads-2', phase: 'Fix', agentType: 'test-author', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!ft || ft.blocked) return { stopped: 'fix-tests', t, b, r, ft }
const f = await agent(`Task: fix the round 1 findings on branch lane/child-reads-2, by the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/child-reads-2.md (common.md in the same folder first). Findings: ${JSON.stringify(r.findings)}
Prior work: lane/child-reads-2, all its commits, keep them | the red cases at ${ft.head}: ${ft.report} | pull requests: unknown to the search
In your own worktree: git fetch origin lane/child-reads-2, then git switch --detach FETCH_HEAD. Edit no test or mutant file. When a finding is wrong, say why, with the line that shows it.
Done-check: each finding is fixed or answered; the families and classes that cover the changed lines pass, in the background through ~/.claude/bin/verdict; ~/.claude/bin/cheap-lints --diff origin/main shows no fail. Commit, then push in a separate call with git push origin HEAD:lane/child-reads-2.
Push to: lane/child-reads-2
Return the pushed head and a report under 15 lines.`, { label: 'fix:child-reads-2', phase: 'Fix', agentType: 'builder', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!f || f.blocked) return { stopped: 'fix', t, b, r, ft, f }
const v = await agent(`Task: fix check of branch lane/child-reads-2 at head ${f.head}. Round 1 read ${b.head} and gave these findings: ${JSON.stringify(r.findings)}
Prior work: lane/child-reads-2, the branch under check | the fixer's report: ${f.report}
Read only: git fetch origin lane/child-reads-2, then read git diff ${b.head}..${f.head}. Do not switch a branch. Judge two things only: each finding is fixed, or answered with proof; and the fix brings no new defect.
Done-check: a verdict on this exact head. FAIL only for a defect that blocks.`, { label: 'fix-check:child-reads-2', phase: 'Fix', agentType: 'reviewer', model: 'sonnet', schema: VERDICT })
return { t, t2, b, t3, r, ft, f, v }
