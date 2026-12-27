export const meta = {
  name: 'ci-caps-and-scope',
  description: 'Lane ci-caps-and-scope by its brief: red tests, build, records, review, fix, fix check',
  phases: [{ title: 'Plan' }, { title: 'Tests' }, { title: 'Build' }, { title: 'Review' }, { title: 'Fix' }],
}
const OUT = { type: 'object', properties: { head: { type: 'string', description: 'full SHA pushed to the lane branch' }, report: { type: 'string' }, unknown: { type: 'array', items: { type: 'string' } }, blocked: { type: 'string' } }, required: ['head', 'report', 'unknown'] }
const VERDICT = { type: 'object', properties: { head: { type: 'string' }, verdict: { type: 'string', enum: ['PASS', 'FAIL'] }, findings: { type: 'array', items: { type: 'object', properties: { gap: { type: 'string' }, file: { type: 'string' }, problem: { type: 'string' }, fix: { type: 'string' }, blocks: { type: 'boolean' } }, required: ['gap', 'file', 'problem', 'fix', 'blocks'] } }, unknown: { type: 'array', items: { type: 'string' } } }, required: ['head', 'verdict', 'findings', 'unknown'] }
const PLAN = { type: 'object', properties: { plan: { type: 'string', description: 'acts, files, the exact answer texts, the red cases and controls, the judged hits per child repo, the risks; under 9000 characters' }, stop: { type: 'string', description: 'set only when the row cannot be built without mostly false alarms: why, and what lands instead' } }, required: ['plan'] }
const REFUTE = { type: 'object', properties: { verdict: { type: 'string', enum: ['HOLDS', 'HOLDS WITH CHANGES', 'FAILS'] }, changes: { type: 'string', description: 'each change that binds, one per line' }, why: { type: 'string' } }, required: ['verdict', 'changes', 'why'] }
phase('Plan')
const BRIEF = '/tmp/claude-0/s/536499221305/scratchpad/briefs/ci-caps-and-scope.md'
const p = await agent(`Task: plan the brief ${BRIEF}. Read common.md in the same folder first, then the whole brief and the records it names. Read the code from origin/main (git show origin/main:<path>).
Prior work: debt child-ci-time-caps | debt child-ci-scope-if | decision hang-stop | decision strict-run | lane/child-reads-2 (on main, the same probe) | pull requests: unknown to the search
Read only. Done-check: every act names its function and file, every answer text is written out.
Push to: none`, { label: 'plan:ci-caps-and-scope', phase: 'Plan', agentType: 'Plan', model: 'opus', schema: PLAN })
if (!p) return { stopped: 'plan' }
const q = await agent(`Task: try to refute this plan against its task brief ${BRIEF} (read it and common.md in the same folder, nothing else but the code the plan cites). Look for a false premise, a breach the plan lets pass, a false alarm it brings to a child repo, and a simpler route.
Prior work: the plan below | pull requests: unknown to the search
Push to: none
The plan, word for word:
${p.plan}${p.stop ? '\nThe planner says to stop: ' + p.stop : ''}`, { label: 'refute:ci-caps-and-scope', phase: 'Plan', agentType: 'refuter', model: 'opus', schema: REFUTE })
if (!q || q.verdict === 'FAILS') return { stopped: 'refuted', p, q }
const PLANNED = `\nThe plan (follow it; where the refuter's changes differ from it, the changes win): ${p.plan}\nThe refuter's changes: ${q.changes}`
phase('Tests')
const t = await agent(`Task: write the red tests for the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/ci-caps-and-scope.md. Read common.md in the same folder first, then the whole brief.${PLANNED}
Prior work: debt child-ci-time-caps | debt child-ci-scope-if | decision hang-stop | decision strict-run | lane/child-reads-2 (on main, the same probe) | pull requests: unknown to the search
Files: lint/test_compliance_probes.py (two new classes of their own) and lint/compliance_probes.py
A helper file in a fixture never takes the name of a standard module: it hides that module on the CI runner. A mutant row goes in its own file under hooks/mutants/ (decision mutants-one-file-per-rule); you own every mutant and test file, the builder edits none.
In your own worktree: git fetch origin main, then git switch -c lane/ci-caps-and-scope origin/main.
Done-check: each new case is red by name for its own reason, every other case of the guard family or class you touched passes, each run by family or class in the background through ~/.claude/bin/verdict; python3 lint/check_red_run.py --base "$(git merge-base origin/main HEAD)" passes. The commit carries Red-run and Case lines with the runs you made, never ci-pending. Commit, then push in a separate call with git push origin HEAD:lane/ci-caps-and-scope.
Push to: lane/ci-caps-and-scope
Return the pushed head and a report under 25 lines, with the contract the builder must meet.`, { label: 'tests:ci-caps-and-scope', phase: 'Tests', agentType: 'test-author', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!t || t.blocked) return { stopped: 'tests', t }
phase('Build')
const b = await agent(`Task: build the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/ci-caps-and-scope.md, its code and its records. Read common.md in the same folder first, then the whole brief.${PLANNED}
Prior work: lane/ci-caps-and-scope (the red cases, keep its commits) | debt child-ci-time-caps | debt child-ci-scope-if | decision hang-stop | decision strict-run | lane/child-reads-2 (on main, the same probe) | pull requests: unknown to the search
A test-author pushed the red cases at ${t.head}. Its report: ${t.report}
In your own worktree: git fetch origin lane/ci-caps-and-scope, then git switch --detach FETCH_HEAD. Never edit a test or mutant file. When a test is wrong, report it.
Done-check: the families and classes named in the test-author's report pass, in the background through ~/.claude/bin/verdict; ~/.claude/bin/cheap-lints --diff origin/main shows no fail. Commit, then push in a separate call with git push origin HEAD:lane/ci-caps-and-scope.
Push to: lane/ci-caps-and-scope
Return the pushed head and a report under 25 lines.`, { label: 'build:ci-caps-and-scope', phase: 'Build', agentType: 'builder', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!b || b.blocked) return { stopped: 'build', t, b }
phase('Review')
const r = await agent(`Task: round 1 review of branch lane/ci-caps-and-scope at head ${b.head} against the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/ci-caps-and-scope.md. Read common.md in the same folder first, and the decision records the brief names.${PLANNED}
Prior work: lane/ci-caps-and-scope, the branch under review | the builder's report: ${b.report}
Read only: git fetch origin lane/ci-caps-and-scope, then read git diff origin/main...${b.head}. Do not switch a branch. Never replay a passing run. Hunt first for a wrong pass: a cap or a skipping condition in a spelling that a workflow author would write in normal work, and still reads in shape. Then for a false alarm on a child repo: run the group on the read-only child clones named in common.md, and judge each hit.
Done-check: a verdict on this exact head. FAIL only for a defect that blocks; list smaller ones with blocks false.`, { label: 'review:ci-caps-and-scope', phase: 'Review', agentType: 'reviewer', model: 'sonnet', schema: VERDICT })
if (!r || !r.findings.length) return { p, q, t, b, r }
phase('Fix')
const ft = await agent(`Task: for the round 1 findings on branch lane/ci-caps-and-scope, head ${b.head}, write the red case of each finding that can have one, by the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/ci-caps-and-scope.md (common.md in the same folder first). Findings: ${JSON.stringify(r.findings)}
Prior work: debt child-ci-time-caps | debt child-ci-scope-if | decision hang-stop | decision strict-run | lane/child-reads-2 (on main, the same probe) | pull requests: unknown to the search
In your own worktree: git fetch origin lane/ci-caps-and-scope, then git switch --detach FETCH_HEAD. Edit tests and mutants only. A finding about words alone needs no case: name it in "unknown".
Done-check: each new or changed case is red by name for its own reason, by family or class in the background through ~/.claude/bin/verdict; the commit carries Red-run and Case lines. Commit, then push in a separate call with git push origin HEAD:lane/ci-caps-and-scope. With no case to write, push nothing and return the head you read.
Push to: lane/ci-caps-and-scope
Return the head and a report under 15 lines.`, { label: 'fix-tests:ci-caps-and-scope', phase: 'Fix', agentType: 'test-author', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!ft || ft.blocked) return { stopped: 'fix-tests', t, b, r, ft }
const f = await agent(`Task: fix the round 1 findings on branch lane/ci-caps-and-scope, by the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/ci-caps-and-scope.md (common.md in the same folder first). Findings: ${JSON.stringify(r.findings)}
Prior work: lane/ci-caps-and-scope, all its commits, keep them | the red cases at ${ft.head}: ${ft.report} | pull requests: unknown to the search
In your own worktree: git fetch origin lane/ci-caps-and-scope, then git switch --detach FETCH_HEAD. Edit no test or mutant file. When a finding is wrong, say why, with the line that shows it.
Done-check: each finding is fixed or answered; the families and classes that cover the changed lines pass, in the background through ~/.claude/bin/verdict; ~/.claude/bin/cheap-lints --diff origin/main shows no fail. Commit, then push in a separate call with git push origin HEAD:lane/ci-caps-and-scope.
Push to: lane/ci-caps-and-scope
Return the pushed head and a report under 15 lines.`, { label: 'fix:ci-caps-and-scope', phase: 'Fix', agentType: 'builder', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!f || f.blocked) return { stopped: 'fix', t, b, r, ft, f }
const v = await agent(`Task: fix check of branch lane/ci-caps-and-scope at head ${f.head}. Round 1 read ${b.head} and gave these findings: ${JSON.stringify(r.findings)}
Prior work: lane/ci-caps-and-scope, the branch under check | the fixer's report: ${f.report}
Read only: git fetch origin lane/ci-caps-and-scope, then read git diff ${b.head}..${f.head}. Do not switch a branch. Judge two things only: each finding is fixed, or answered with proof; and the fix brings no new defect.
Done-check: a verdict on this exact head. FAIL only for a defect that blocks.`, { label: 'fix-check:ci-caps-and-scope', phase: 'Fix', agentType: 'reviewer', model: 'sonnet', schema: VERDICT })
return { p, q, t, b, r, ft, f, v }
