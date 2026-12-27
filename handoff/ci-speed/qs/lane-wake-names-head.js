export const meta = {
  name: 'wake-names-head',
  description: 'Lane wake-names-head by its brief: red tests, build, records, review, fix, fix check',
  phases: [{ title: 'Tests' }, { title: 'Build' }, { title: 'Review' }, { title: 'Fix' }],
}
const OUT = { type: 'object', properties: { head: { type: 'string', description: 'full SHA pushed to the lane branch' }, report: { type: 'string' }, unknown: { type: 'array', items: { type: 'string' } }, blocked: { type: 'string' } }, required: ['head', 'report', 'unknown'] }
const VERDICT = { type: 'object', properties: { head: { type: 'string' }, verdict: { type: 'string', enum: ['PASS', 'FAIL'] }, findings: { type: 'array', items: { type: 'object', properties: { gap: { type: 'string' }, file: { type: 'string' }, problem: { type: 'string' }, fix: { type: 'string' }, blocks: { type: 'boolean' } }, required: ['gap', 'file', 'problem', 'fix', 'blocks'] } }, unknown: { type: 'array', items: { type: 'string' } } }, required: ['head', 'verdict', 'findings', 'unknown'] }
phase('Tests')
const t = await agent(`Task: write the red tests for the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/wake-names-head.md. Read common.md in the same folder first, then the whole brief.
Prior work: none found for swept worktree missing folder
Files: hooks/test_ci_wake.py, hooks/test_stall_watch_stop.py or the suite that reads the green line, the guard cases of rule merge-confirm-repo under tests/guard/, and the mutant files under hooks/mutants/
A helper file in a fixture never takes the name of a standard module: it hides that module on the CI runner. A mutant row goes in its own file under hooks/mutants/ (decision mutants-one-file-per-rule); you own every mutant and test file, the builder edits none.
In your own worktree: git fetch origin main, then git switch -c lane/wake-names-head origin/main.
Done-check: each new case is red by name for its own reason, every other case of the guard family or class you touched passes, each run by family or class in the background through ~/.claude/bin/verdict; python3 lint/check_red_run.py --base "$(git merge-base origin/main HEAD)" passes. The commit carries Red-run and Case lines with the runs you made, never ci-pending. Commit, then push in a separate call with git push origin HEAD:lane/wake-names-head.
Push to: lane/wake-names-head
Return the pushed head and a report under 25 lines, with the contract the builder must meet.`, { label: 'tests:wake-names-head', phase: 'Tests', agentType: 'test-author', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!t || t.blocked) return { stopped: 'tests', t }
phase('Build')
const b = await agent(`Task: build the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/wake-names-head.md, its code and its records. Read common.md in the same folder first, then the whole brief.
Prior work: lane/wake-names-head (the red cases, keep its commits) | decision ci-wait-reads-run-status | decision merge-confirm-repo | docs/notes/wake-confirm-needs-head.md | pull requests: unknown to the search
A test-author pushed the red cases at ${t.head}. Its report: ${t.report}
In your own worktree: git fetch origin lane/wake-names-head, then git switch --detach FETCH_HEAD. Never edit a test or mutant file. When a test is wrong, report it.
Done-check: the families and classes named in the test-author's report pass, in the background through ~/.claude/bin/verdict; ~/.claude/bin/cheap-lints --diff origin/main shows no fail. Commit, then push in a separate call with git push origin HEAD:lane/wake-names-head.
Push to: lane/wake-names-head
Return the pushed head and a report under 25 lines.`, { label: 'build:wake-names-head', phase: 'Build', agentType: 'builder', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!b || b.blocked) return { stopped: 'build', t, b }
phase('Review')
const r = await agent(`Task: round 1 review of branch lane/wake-names-head at head ${b.head} against the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/wake-names-head.md. Read common.md in the same folder first, and the decision records the brief names.
Prior work: lane/wake-names-head, the branch under review | the builder's report: ${b.report}
Read only: git fetch origin lane/wake-names-head, then read git diff origin/main...${b.head}. Do not switch a branch. Never replay a passing run. Hunt first for a verdict that changed: a call that merge-confirm-repo refused before and lets through now, or the other way. Then for a wake that names a wrong head (the merge commit, another pull request, a head that moved while the watch waited), a gh call that answers for another repo after the folder is gone, an old green line that stall_watch no longer reads, a printed remedy that another rule refuses, and a record that says more than the code does.
Done-check: a verdict on this exact head. FAIL only for a defect that blocks; list smaller ones with blocks false.`, { label: 'review:wake-names-head', phase: 'Review', agentType: 'reviewer', model: 'sonnet', schema: VERDICT })
if (!r || !r.findings.length) return { t, b, r }
phase('Fix')
const ft = await agent(`Task: for the round 1 findings on branch lane/wake-names-head, head ${b.head}, write the red case of each finding that can have one, by the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/wake-names-head.md (common.md in the same folder first). Findings: ${JSON.stringify(r.findings)}
Prior work: none found for swept worktree missing folder
In your own worktree: git fetch origin lane/wake-names-head, then git switch --detach FETCH_HEAD. Edit tests and mutants only. A finding about words alone needs no case: name it in "unknown".
Done-check: each new or changed case is red by name for its own reason, by family or class in the background through ~/.claude/bin/verdict; the commit carries Red-run and Case lines. Commit, then push in a separate call with git push origin HEAD:lane/wake-names-head. With no case to write, push nothing and return the head you read.
Push to: lane/wake-names-head
Return the head and a report under 15 lines.`, { label: 'fix-tests:wake-names-head', phase: 'Fix', agentType: 'test-author', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!ft || ft.blocked) return { stopped: 'fix-tests', t, b, r, ft }
const f = await agent(`Task: fix the round 1 findings on branch lane/wake-names-head, by the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/wake-names-head.md (common.md in the same folder first). Findings: ${JSON.stringify(r.findings)}
Prior work: lane/wake-names-head, all its commits, keep them | the red cases at ${ft.head}: ${ft.report} | pull requests: unknown to the search
In your own worktree: git fetch origin lane/wake-names-head, then git switch --detach FETCH_HEAD. Edit no test or mutant file. When a finding is wrong, say why, with the line that shows it.
Done-check: each finding is fixed or answered; the families and classes that cover the changed lines pass, in the background through ~/.claude/bin/verdict; ~/.claude/bin/cheap-lints --diff origin/main shows no fail. Commit, then push in a separate call with git push origin HEAD:lane/wake-names-head.
Push to: lane/wake-names-head
Return the pushed head and a report under 15 lines.`, { label: 'fix:wake-names-head', phase: 'Fix', agentType: 'builder', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!f || f.blocked) return { stopped: 'fix', t, b, r, ft, f }
const v = await agent(`Task: fix check of branch lane/wake-names-head at head ${f.head}. Round 1 read ${b.head} and gave these findings: ${JSON.stringify(r.findings)}
Prior work: lane/wake-names-head, the branch under check | the fixer's report: ${f.report}
Read only: git fetch origin lane/wake-names-head, then read git diff ${b.head}..${f.head}. Do not switch a branch. Judge two things only: each finding is fixed, or answered with proof; and the fix brings no new defect.
Done-check: a verdict on this exact head. FAIL only for a defect that blocks.`, { label: 'fix-check:wake-names-head', phase: 'Fix', agentType: 'reviewer', model: 'sonnet', schema: VERDICT })
return { t, b, r, ft, f, v }
