export const meta = {
  name: 'touched-tests-shards',
  description: 'Lane touched-tests-shards by its brief: red tests, build, records, review, fix, fix check',
  phases: [{ title: 'Tests' }, { title: 'Build' }, { title: 'Review' }, { title: 'Fix' }],
}
const OUT = { type: 'object', properties: { head: { type: 'string', description: 'full SHA pushed to the lane branch' }, report: { type: 'string' }, unknown: { type: 'array', items: { type: 'string' } }, blocked: { type: 'string' } }, required: ['head', 'report', 'unknown'] }
const VERDICT = { type: 'object', properties: { head: { type: 'string' }, verdict: { type: 'string', enum: ['PASS', 'FAIL'] }, findings: { type: 'array', items: { type: 'object', properties: { gap: { type: 'string' }, file: { type: 'string' }, problem: { type: 'string' }, fix: { type: 'string' }, blocks: { type: 'boolean' } }, required: ['gap', 'file', 'problem', 'fix', 'blocks'] } }, unknown: { type: 'array', items: { type: 'string' } } }, required: ['head', 'verdict', 'findings', 'unknown'] }
phase('Tests')
const t = await agent(`Task: write the red tests for the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/touched-tests-shards.md. Read common.md in the same folder first, then the whole brief.
Prior work: mail aad94139d737 | actions/touched-tests (extend it, no second runner) | the seconds splitter of the hook and lint suites | skill ci-hygiene snippets | pull requests: unknown to the search
Files: the suite of actions/touched-tests (lint/test_touched_tests.py or the one beside the action), by class
A helper file in a fixture never takes the name of a standard module: it hides that module on the CI runner. A mutant row goes in its own file under hooks/mutants/ (decision mutants-one-file-per-rule); you own every mutant and test file, the builder edits none.
In your own worktree: git fetch origin main, then git switch -c lane/touched-tests-shards origin/main.
Done-check: each new case is red by name for its own reason, every other case of the guard family or class you touched passes, each run by family or class in the background through ~/.claude/bin/verdict; python3 lint/check_red_run.py --base "$(git merge-base origin/main HEAD)" passes. The commit carries Red-run and Case lines with the runs you made, never ci-pending. Commit, then push in a separate call with git push origin HEAD:lane/touched-tests-shards.
Push to: lane/touched-tests-shards
Return the pushed head and a report under 25 lines, with the contract the builder must meet.`, { label: 'tests:touched-tests-shards', phase: 'Tests', agentType: 'test-author', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!t || t.blocked) return { stopped: 'tests', t }
phase('Build')
const b = await agent(`Task: build the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/touched-tests-shards.md, its code and its records. Read common.md in the same folder first, then the whole brief.
Prior work: lane/touched-tests-shards (the red cases, keep its commits) | mail aad94139d737 | actions/touched-tests (extend it, no second runner) | the seconds splitter of the hook and lint suites | skill ci-hygiene snippets | pull requests: unknown to the search
A test-author pushed the red cases at ${t.head}. Its report: ${t.report}
In your own worktree: git fetch origin lane/touched-tests-shards, then git switch --detach FETCH_HEAD. Never edit a test or mutant file. When a test is wrong, report it.
Done-check: the families and classes named in the test-author's report pass, in the background through ~/.claude/bin/verdict; ~/.claude/bin/cheap-lints --diff origin/main shows no fail. Commit, then push in a separate call with git push origin HEAD:lane/touched-tests-shards.
Push to: lane/touched-tests-shards
Return the pushed head and a report under 25 lines.`, { label: 'build:touched-tests-shards', phase: 'Build', agentType: 'builder', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!b || b.blocked) return { stopped: 'build', t, b }
phase('Review')
const r = await agent(`Task: round 1 review of branch lane/touched-tests-shards at head ${b.head} against the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/touched-tests-shards.md. Read common.md in the same folder first, and the decision records the brief names.
Prior work: lane/touched-tests-shards, the branch under review | the builder's report: ${b.report}
Read only: git fetch origin lane/touched-tests-shards, then read git diff origin/main...${b.head}. Do not switch a branch. Never replay a passing run. Hunt first for a test file that no shard runs, or that a green shard hides: a rounding edge, one file with many shards, a list that differs between two shards of one run, a malformed value read as all. Then for a caller with no input whose behaviour changed.
Done-check: a verdict on this exact head. FAIL only for a defect that blocks; list smaller ones with blocks false.`, { label: 'review:touched-tests-shards', phase: 'Review', agentType: 'reviewer', model: 'sonnet', schema: VERDICT })
if (!r || !r.findings.length) return { t, b, r }
phase('Fix')
const ft = await agent(`Task: for the round 1 findings on branch lane/touched-tests-shards, head ${b.head}, write the red case of each finding that can have one, by the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/touched-tests-shards.md (common.md in the same folder first). Findings: ${JSON.stringify(r.findings)}
Prior work: mail aad94139d737 | actions/touched-tests (extend it, no second runner) | the seconds splitter of the hook and lint suites | skill ci-hygiene snippets | pull requests: unknown to the search
In your own worktree: git fetch origin lane/touched-tests-shards, then git switch --detach FETCH_HEAD. Edit tests and mutants only. A finding about words alone needs no case: name it in "unknown".
Done-check: each new or changed case is red by name for its own reason, by family or class in the background through ~/.claude/bin/verdict; the commit carries Red-run and Case lines. Commit, then push in a separate call with git push origin HEAD:lane/touched-tests-shards. With no case to write, push nothing and return the head you read.
Push to: lane/touched-tests-shards
Return the head and a report under 15 lines.`, { label: 'fix-tests:touched-tests-shards', phase: 'Fix', agentType: 'test-author', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!ft || ft.blocked) return { stopped: 'fix-tests', t, b, r, ft }
const f = await agent(`Task: fix the round 1 findings on branch lane/touched-tests-shards, by the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/touched-tests-shards.md (common.md in the same folder first). Findings: ${JSON.stringify(r.findings)}
Prior work: lane/touched-tests-shards, all its commits, keep them | the red cases at ${ft.head}: ${ft.report} | pull requests: unknown to the search
In your own worktree: git fetch origin lane/touched-tests-shards, then git switch --detach FETCH_HEAD. Edit no test or mutant file. When a finding is wrong, say why, with the line that shows it.
Done-check: each finding is fixed or answered; the families and classes that cover the changed lines pass, in the background through ~/.claude/bin/verdict; ~/.claude/bin/cheap-lints --diff origin/main shows no fail. Commit, then push in a separate call with git push origin HEAD:lane/touched-tests-shards.
Push to: lane/touched-tests-shards
Return the pushed head and a report under 15 lines.`, { label: 'fix:touched-tests-shards', phase: 'Fix', agentType: 'builder', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!f || f.blocked) return { stopped: 'fix', t, b, r, ft, f }
const v = await agent(`Task: fix check of branch lane/touched-tests-shards at head ${f.head}. Round 1 read ${b.head} and gave these findings: ${JSON.stringify(r.findings)}
Prior work: lane/touched-tests-shards, the branch under check | the fixer's report: ${f.report}
Read only: git fetch origin lane/touched-tests-shards, then read git diff ${b.head}..${f.head}. Do not switch a branch. Judge two things only: each finding is fixed, or answered with proof; and the fix brings no new defect.
Done-check: a verdict on this exact head. FAIL only for a defect that blocks.`, { label: 'fix-check:touched-tests-shards', phase: 'Fix', agentType: 'reviewer', model: 'sonnet', schema: VERDICT })
return { t, b, r, ft, f, v }
