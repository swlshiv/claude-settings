export const meta = {
  name: 'three-false-refusals',
  description: 'Lane three-false-refusals by its brief: red tests, build, records, review, fix, fix check',
  phases: [{ title: 'Plan' }, { title: 'Tests' }, { title: 'Build' }, { title: 'Review' }, { title: 'Fix' }],
}
const OUT = { type: 'object', properties: { head: { type: 'string', description: 'full SHA pushed to the lane branch' }, report: { type: 'string' }, unknown: { type: 'array', items: { type: 'string' } }, blocked: { type: 'string' } }, required: ['head', 'report', 'unknown'] }
const VERDICT = { type: 'object', properties: { head: { type: 'string' }, verdict: { type: 'string', enum: ['PASS', 'FAIL'] }, findings: { type: 'array', items: { type: 'object', properties: { gap: { type: 'string' }, file: { type: 'string' }, problem: { type: 'string' }, fix: { type: 'string' }, blocks: { type: 'boolean' } }, required: ['gap', 'file', 'problem', 'fix', 'blocks'] } }, unknown: { type: 'array', items: { type: 'string' } } }, required: ['head', 'verdict', 'findings', 'unknown'] }
const PLAN = { type: 'object', properties: { plan: { type: 'string', description: 'acts, files, the exact answer texts, the red cases and controls, the judged hits per child repo, the risks; under 9000 characters' }, stop: { type: 'string', description: 'set only when the row cannot be built without mostly false alarms: why, and what lands instead' } }, required: ['plan'] }
const REFUTE = { type: 'object', properties: { verdict: { type: 'string', enum: ['HOLDS', 'HOLDS WITH CHANGES', 'FAILS'] }, changes: { type: 'string', description: 'each change that binds, one per line' }, why: { type: 'string' } }, required: ['verdict', 'changes', 'why'] }
phase('Plan')
const BRIEF = '/tmp/claude-0/s/536499221305/scratchpad/briefs/three-false-refusals.md'
const p = await agent(`Task: plan the brief ${BRIEF}. Read common.md in the same folder first, then the whole brief and the records it names. Read the code from origin/main (git show origin/main:<path>).
Prior work: decision env-file-stays-unread | note env-guard-prose-reader-false-alarms | step env-heredoc-false-alarm (roadmap) | mail ff9fd4bb36a7 of the lead banchi session (its commands stand in the brief) | pull requests: unknown to the search
Read only. Done-check: every act names its function and file, every answer text is written out.
Push to: none`, { label: 'plan:three-false-refusals', phase: 'Plan', agentType: 'Plan', model: 'opus', schema: PLAN })
if (!p) return { stopped: 'plan' }
const q = await agent(`Task: try to refute this plan against its task brief ${BRIEF} (read it and common.md in the same folder, nothing else but the code the plan cites). Look for a false premise, a breach the plan lets pass, a false alarm it brings to a child repo, and a simpler route.
Prior work: the plan below | pull requests: unknown to the search
Push to: none
The plan, word for word:
${p.plan}${p.stop ? '\nThe planner says to stop: ' + p.stop : ''}`, { label: 'refute:three-false-refusals', phase: 'Plan', agentType: 'refuter', model: 'opus', schema: REFUTE })
if (!q || q.verdict === 'FAILS') return { stopped: 'refuted', p, q }
const PLANNED = `\nThe plan (follow it; where the refuter's changes differ from it, the changes win): ${p.plan}\nThe refuter's changes: ${q.changes}`
phase('Tests')
const t = await agent(`Task: write the red tests for the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/three-false-refusals.md. Read common.md in the same folder first, then the whole brief.${PLANNED}
Prior work: decision env-file-stays-unread | note env-guard-prose-reader-false-alarms | step env-heredoc-false-alarm (roadmap) | mail ff9fd4bb36a7 of the lead banchi session (its commands stand in the brief) | pull requests: unknown to the search
Files: the guard suite, the cases of rules other-checkout, handoff-shell-write and env-file, and their files under hooks/mutants/ once the code exists
A helper file in a fixture never takes the name of a standard module: it hides that module on the CI runner. A mutant row goes in its own file under hooks/mutants/ (decision mutants-one-file-per-rule); you own every mutant and test file, the builder edits none.
In your own worktree: git fetch origin main, then git switch -c lane/three-false-refusals origin/main.
Done-check: each new case is red by name for its own reason, every other case of the guard family or class you touched passes, each run by family or class in the background through ~/.claude/bin/verdict; python3 lint/check_red_run.py --base "$(git merge-base origin/main HEAD)" passes. The commit carries Red-run and Case lines with the runs you made, never ci-pending. Commit, then push in a separate call with git push origin HEAD:lane/three-false-refusals.
Push to: lane/three-false-refusals
Return the pushed head and a report under 25 lines, with the contract the builder must meet.`, { label: 'tests:three-false-refusals', phase: 'Tests', agentType: 'test-author', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!t || t.blocked) return { stopped: 'tests', t }
phase('Build')
const b = await agent(`Task: build the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/three-false-refusals.md, its code and its records. Read common.md in the same folder first, then the whole brief.${PLANNED}
Prior work: lane/three-false-refusals (the red cases, keep its commits) | decision env-file-stays-unread | note env-guard-prose-reader-false-alarms | step env-heredoc-false-alarm (roadmap) | mail ff9fd4bb36a7 of the lead banchi session (its commands stand in the brief) | pull requests: unknown to the search
A test-author pushed the red cases at ${t.head}. Its report: ${t.report}
In your own worktree: git fetch origin lane/three-false-refusals, then git switch --detach FETCH_HEAD. Never edit a test or mutant file. When a test is wrong, report it.
Done-check: the families and classes named in the test-author's report pass, in the background through ~/.claude/bin/verdict; ~/.claude/bin/cheap-lints --diff origin/main shows no fail. Commit, then push in a separate call with git push origin HEAD:lane/three-false-refusals.
Push to: lane/three-false-refusals
Return the pushed head and a report under 25 lines.`, { label: 'build:three-false-refusals', phase: 'Build', agentType: 'builder', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!b || b.blocked) return { stopped: 'build', t, b }
phase('Review')
const r = await agent(`Task: round 1 review of branch lane/three-false-refusals at head ${b.head} against the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/three-false-refusals.md. Read common.md in the same folder first, and the decision records the brief names.${PLANNED}
Prior work: lane/three-false-refusals, the branch under review | the builder's report: ${b.report}
Read only: git fetch origin lane/three-false-refusals, then read git diff origin/main...${b.head}. Do not switch a branch. Never replay a passing run. Hunt first for a harm that now passes: an environment file read, printed, copied or committed by a script written through a heredoc, in Python, Node or shell, by an f-string, a joined path, an unquoted heredoc, a second file that sources the first; a write into another checkout or the handoffs folder through a variable, a loop or cp -t. Never open a real environment file. Then for false refusals that stay, and for a record that says more than the code does.
Done-check: a verdict on this exact head. FAIL only for a defect that blocks; list smaller ones with blocks false.`, { label: 'review:three-false-refusals', phase: 'Review', agentType: 'reviewer', model: 'sonnet', schema: VERDICT })
if (!r || !r.findings.length) return { p, q, t, b, r }
phase('Fix')
const ft = await agent(`Task: for the round 1 findings on branch lane/three-false-refusals, head ${b.head}, write the red case of each finding that can have one, by the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/three-false-refusals.md (common.md in the same folder first). Findings: ${JSON.stringify(r.findings)}
Prior work: decision env-file-stays-unread | note env-guard-prose-reader-false-alarms | step env-heredoc-false-alarm (roadmap) | mail ff9fd4bb36a7 of the lead banchi session (its commands stand in the brief) | pull requests: unknown to the search
In your own worktree: git fetch origin lane/three-false-refusals, then git switch --detach FETCH_HEAD. Edit tests and mutants only. A finding about words alone needs no case: name it in "unknown".
Done-check: each new or changed case is red by name for its own reason, by family or class in the background through ~/.claude/bin/verdict; the commit carries Red-run and Case lines. Commit, then push in a separate call with git push origin HEAD:lane/three-false-refusals. With no case to write, push nothing and return the head you read.
Push to: lane/three-false-refusals
Return the head and a report under 15 lines.`, { label: 'fix-tests:three-false-refusals', phase: 'Fix', agentType: 'test-author', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!ft || ft.blocked) return { stopped: 'fix-tests', t, b, r, ft }
const f = await agent(`Task: fix the round 1 findings on branch lane/three-false-refusals, by the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/three-false-refusals.md (common.md in the same folder first). Findings: ${JSON.stringify(r.findings)}
Prior work: lane/three-false-refusals, all its commits, keep them | the red cases at ${ft.head}: ${ft.report} | pull requests: unknown to the search
In your own worktree: git fetch origin lane/three-false-refusals, then git switch --detach FETCH_HEAD. Edit no test or mutant file. When a finding is wrong, say why, with the line that shows it.
Done-check: each finding is fixed or answered; the families and classes that cover the changed lines pass, in the background through ~/.claude/bin/verdict; ~/.claude/bin/cheap-lints --diff origin/main shows no fail. Commit, then push in a separate call with git push origin HEAD:lane/three-false-refusals.
Push to: lane/three-false-refusals
Return the pushed head and a report under 15 lines.`, { label: 'fix:three-false-refusals', phase: 'Fix', agentType: 'builder', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!f || f.blocked) return { stopped: 'fix', t, b, r, ft, f }
const v = await agent(`Task: fix check of branch lane/three-false-refusals at head ${f.head}. Round 1 read ${b.head} and gave these findings: ${JSON.stringify(r.findings)}
Prior work: lane/three-false-refusals, the branch under check | the fixer's report: ${f.report}
Read only: git fetch origin lane/three-false-refusals, then read git diff ${b.head}..${f.head}. Do not switch a branch. Judge two things only: each finding is fixed, or answered with proof; and the fix brings no new defect.
Done-check: a verdict on this exact head. FAIL only for a defect that blocks.`, { label: 'fix-check:three-false-refusals', phase: 'Fix', agentType: 'reviewer', model: 'sonnet', schema: VERDICT })
return { p, q, t, b, r, ft, f, v }
