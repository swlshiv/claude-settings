export const meta = {
  name: 'upload-keeps-green',
  description: 'Lane upload-keeps-green by its brief: red tests, build, records, review, fix, fix check',
  phases: [{ title: 'Tests' }, { title: 'Build' }, { title: 'Review' }, { title: 'Fix' }],
}
const OUT = { type: 'object', properties: { head: { type: 'string', description: 'full SHA pushed to the lane branch' }, report: { type: 'string' }, unknown: { type: 'array', items: { type: 'string' } }, blocked: { type: 'string' } }, required: ['head', 'report', 'unknown'] }
const VERDICT = { type: 'object', properties: { head: { type: 'string' }, verdict: { type: 'string', enum: ['PASS', 'FAIL'] }, findings: { type: 'array', items: { type: 'object', properties: { gap: { type: 'string' }, file: { type: 'string' }, problem: { type: 'string' }, fix: { type: 'string' }, blocks: { type: 'boolean' } }, required: ['gap', 'file', 'problem', 'fix', 'blocks'] } }, unknown: { type: 'array', items: { type: 'string' } } }, required: ['head', 'verdict', 'findings', 'unknown'] }
phase('Tests')
const t = await agent(`Task: write the red tests for the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/upload-keeps-green.md. Read common.md in the same folder first, then the whole brief.
Prior work: mail c847c6bda519 of the lead banchi session (its words stand in the brief) | actions/mutation-report | skill ci-hygiene | pull requests: unknown to the search
Files: the suite of actions/mutation-report (search actions/mutation-report/test_* first)
A helper file in a fixture never takes the name of a standard module: it hides that module on the CI runner. A mutant row goes in its own file under hooks/mutants/ (decision mutants-one-file-per-rule); you own every mutant and test file, the builder edits none.
In your own worktree: git fetch origin main, then git switch -c lane/upload-keeps-green origin/main.
Done-check: each new case is red by name for its own reason, every other case of the guard family or class you touched passes, each run by family or class in the background through ~/.claude/bin/verdict; python3 lint/check_red_run.py --base "$(git merge-base origin/main HEAD)" passes. The commit carries Red-run and Case lines with the runs you made, never ci-pending. Commit, then push in a separate call with git push origin HEAD:lane/upload-keeps-green.
Push to: lane/upload-keeps-green
Return the pushed head and a report under 25 lines, with the contract the builder must meet.`, { label: 'tests:upload-keeps-green', phase: 'Tests', agentType: 'test-author', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!t || t.blocked) return { stopped: 'tests', t }
phase('Build')
const b = await agent(`Task: build the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/upload-keeps-green.md, its code and its records. Read common.md in the same folder first, then the whole brief.
Prior work: lane/upload-keeps-green (the red cases, keep its commits) | mail c847c6bda519 of the lead banchi session (its words stand in the brief) | actions/mutation-report | skill ci-hygiene | pull requests: unknown to the search
A test-author pushed the red cases at ${t.head}. Its report: ${t.report}
In your own worktree: git fetch origin lane/upload-keeps-green, then git switch --detach FETCH_HEAD. Never edit a test or mutant file. When a test is wrong, report it.
Done-check: the families and classes named in the test-author's report pass, in the background through ~/.claude/bin/verdict; ~/.claude/bin/cheap-lints --diff origin/main shows no fail. Commit, then push in a separate call with git push origin HEAD:lane/upload-keeps-green.
Push to: lane/upload-keeps-green
Return the pushed head and a report under 25 lines.`, { label: 'build:upload-keeps-green', phase: 'Build', agentType: 'builder', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!b || b.blocked) return { stopped: 'build', t, b }
phase('Review')
const r = await agent(`Task: round 1 review of branch lane/upload-keeps-green at head ${b.head} against the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/upload-keeps-green.md. Read common.md in the same folder first, and the decision records the brief names.
Prior work: lane/upload-keeps-green, the branch under review | the builder's report: ${b.report}
Read only: git fetch origin lane/upload-keeps-green, then read git diff origin/main...${b.head}. Do not switch a branch. Never replay a passing run. Hunt first for a red report that now reads green: the key on the wrong step, a report whose exit code the upload hides. Then for a download that the newer version breaks, for a child repo that reads the artifact, and for a sentence that says more than the code does.
Done-check: a verdict on this exact head. FAIL only for a defect that blocks; list smaller ones with blocks false.`, { label: 'review:upload-keeps-green', phase: 'Review', agentType: 'reviewer', model: 'sonnet', schema: VERDICT })
if (!r || !r.findings.length) return { t, b, r }
phase('Fix')
const ft = await agent(`Task: for the round 1 findings on branch lane/upload-keeps-green, head ${b.head}, write the red case of each finding that can have one, by the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/upload-keeps-green.md (common.md in the same folder first). Findings: ${JSON.stringify(r.findings)}
Prior work: mail c847c6bda519 of the lead banchi session (its words stand in the brief) | actions/mutation-report | skill ci-hygiene | pull requests: unknown to the search
In your own worktree: git fetch origin lane/upload-keeps-green, then git switch --detach FETCH_HEAD. Edit tests and mutants only. A finding about words alone needs no case: name it in "unknown".
Done-check: each new or changed case is red by name for its own reason, by family or class in the background through ~/.claude/bin/verdict; the commit carries Red-run and Case lines. Commit, then push in a separate call with git push origin HEAD:lane/upload-keeps-green. With no case to write, push nothing and return the head you read.
Push to: lane/upload-keeps-green
Return the head and a report under 15 lines.`, { label: 'fix-tests:upload-keeps-green', phase: 'Fix', agentType: 'test-author', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!ft || ft.blocked) return { stopped: 'fix-tests', t, b, r, ft }
const f = await agent(`Task: fix the round 1 findings on branch lane/upload-keeps-green, by the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/upload-keeps-green.md (common.md in the same folder first). Findings: ${JSON.stringify(r.findings)}
Prior work: lane/upload-keeps-green, all its commits, keep them | the red cases at ${ft.head}: ${ft.report} | pull requests: unknown to the search
In your own worktree: git fetch origin lane/upload-keeps-green, then git switch --detach FETCH_HEAD. Edit no test or mutant file. When a finding is wrong, say why, with the line that shows it.
Done-check: each finding is fixed or answered; the families and classes that cover the changed lines pass, in the background through ~/.claude/bin/verdict; ~/.claude/bin/cheap-lints --diff origin/main shows no fail. Commit, then push in a separate call with git push origin HEAD:lane/upload-keeps-green.
Push to: lane/upload-keeps-green
Return the pushed head and a report under 15 lines.`, { label: 'fix:upload-keeps-green', phase: 'Fix', agentType: 'builder', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!f || f.blocked) return { stopped: 'fix', t, b, r, ft, f }
const v = await agent(`Task: fix check of branch lane/upload-keeps-green at head ${f.head}. Round 1 read ${b.head} and gave these findings: ${JSON.stringify(r.findings)}
Prior work: lane/upload-keeps-green, the branch under check | the fixer's report: ${f.report}
Read only: git fetch origin lane/upload-keeps-green, then read git diff ${b.head}..${f.head}. Do not switch a branch. Judge two things only: each finding is fixed, or answered with proof; and the fix brings no new defect.
Done-check: a verdict on this exact head. FAIL only for a defect that blocks.`, { label: 'fix-check:upload-keeps-green', phase: 'Fix', agentType: 'reviewer', model: 'sonnet', schema: VERDICT })
return { t, b, r, ft, f, v }
