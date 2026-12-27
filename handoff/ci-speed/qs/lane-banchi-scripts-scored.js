export const meta = {
  name: 'banchi-scripts-scored',
  description: 'Lane banchi-scripts-scored by its brief: red tests, build, records, review, fix, fix check',
  phases: [{ title: 'Plan' }, { title: 'Tests' }, { title: 'Build' }, { title: 'Review' }, { title: 'Fix' }],
}
const OUT = { type: 'object', properties: { head: { type: 'string', description: 'full SHA pushed to the lane branch' }, report: { type: 'string' }, unknown: { type: 'array', items: { type: 'string' } }, blocked: { type: 'string' } }, required: ['head', 'report', 'unknown'] }
const VERDICT = { type: 'object', properties: { head: { type: 'string' }, verdict: { type: 'string', enum: ['PASS', 'FAIL'] }, findings: { type: 'array', items: { type: 'object', properties: { gap: { type: 'string' }, file: { type: 'string' }, problem: { type: 'string' }, fix: { type: 'string' }, blocks: { type: 'boolean' } }, required: ['gap', 'file', 'problem', 'fix', 'blocks'] } }, unknown: { type: 'array', items: { type: 'string' } } }, required: ['head', 'verdict', 'findings', 'unknown'] }
const PLAN = { type: 'object', properties: { plan: { type: 'string', description: 'acts, files, the exact answer texts, the red cases and controls, the judged hits per child repo, the risks; under 9000 characters' }, stop: { type: 'string', description: 'set only when the row cannot be built without mostly false alarms: why, and what lands instead' } }, required: ['plan'] }
const REFUTE = { type: 'object', properties: { verdict: { type: 'string', enum: ['HOLDS', 'HOLDS WITH CHANGES', 'FAILS'] }, changes: { type: 'string', description: 'each change that binds, one per line' }, why: { type: 'string' } }, required: ['verdict', 'changes', 'why'] }
phase('Plan')
const BRIEF = '/tmp/claude-0/s/536499221305/scratchpad/briefs/banchi-scripts-scored.md'
const p = await agent(`Task: plan the brief ${BRIEF}. Read common.md in the same folder first, then the whole brief and the records it names. Read the code from origin/main (git show origin/main:<path>).
Prior work: lane/banchi-mutation-runner, pull request 5932 on main (keep it) | decision strict-run | mail 434a64bf4e92 | pull requests: unknown to the search
Read only. Done-check: every act names its function and file, every answer text is written out.
Push to: none`, { label: 'plan:banchi-scripts-scored', phase: 'Plan', agentType: 'Plan', model: 'opus', schema: PLAN })
if (!p) return { stopped: 'plan' }
const q = await agent(`Task: try to refute this plan against its task brief ${BRIEF} (read it and common.md in the same folder, nothing else but the code the plan cites). Look for a false premise, a breach the plan lets pass, a false alarm it brings to a child repo, and a simpler route.
Prior work: the plan below | pull requests: unknown to the search
Push to: none
The plan, word for word:
${p.plan}${p.stop ? '\nThe planner says to stop: ' + p.stop : ''}`, { label: 'refute:banchi-scripts-scored', phase: 'Plan', agentType: 'refuter', model: 'opus', schema: REFUTE })
if (!q || q.verdict === 'FAILS') return { stopped: 'refuted', p, q }
const PLANNED = `\nThe plan (follow it; where the refuter's changes differ from it, the changes win): ${p.plan}\nThe refuter's changes: ${q.changes}`
phase('Tests')
const t = await agent(`Task: write the red tests for the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/banchi-scripts-scored.md. Read common.md in the same folder first, then the whole brief.${PLANNED}
Prior work: lane/banchi-mutation-runner, pull request 5932 on main (keep it) | decision strict-run | mail 434a64bf4e92 | pull requests: unknown to the search
Files: the suites that cover hooks/mutate_shared.py --changed and the REPLAY_PROFILES table, by class, never whole; hooks/mutate_shared.py and hooks/mutate_guard.py
A helper file in a fixture never takes the name of a standard module: it hides that module on the CI runner. A mutant row goes in its own file under hooks/mutants/ (decision mutants-one-file-per-rule); you own every mutant and test file, the builder edits none.
In your own worktree: git fetch origin main, then git switch -c lane/banchi-scripts-scored origin/main.
Done-check: each new case is red by name for its own reason, every other case of the guard family or class you touched passes, each run by family or class in the background through ~/.claude/bin/verdict; python3 lint/check_red_run.py --base "$(git merge-base origin/main HEAD)" passes. The commit carries Red-run and Case lines with the runs you made, never ci-pending. Commit, then push in a separate call with git push origin HEAD:lane/banchi-scripts-scored.
Push to: lane/banchi-scripts-scored
Return the pushed head and a report under 25 lines, with the contract the builder must meet.`, { label: 'tests:banchi-scripts-scored', phase: 'Tests', agentType: 'test-author', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!t || t.blocked) return { stopped: 'tests', t }
phase('Build')
const b = await agent(`Task: build the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/banchi-scripts-scored.md, its code and its records. Read common.md in the same folder first, then the whole brief.${PLANNED}
Prior work: lane/banchi-scripts-scored (the red cases, keep its commits) | lane/banchi-mutation-runner, pull request 5932 on main (keep it) | decision strict-run | mail 434a64bf4e92 | pull requests: unknown to the search
A test-author pushed the red cases at ${t.head}. Its report: ${t.report}
In your own worktree: git fetch origin lane/banchi-scripts-scored, then git switch --detach FETCH_HEAD. Never edit a test or mutant file. When a test is wrong, report it.
Done-check: the families and classes named in the test-author's report pass, in the background through ~/.claude/bin/verdict; ~/.claude/bin/cheap-lints --diff origin/main shows no fail. Commit, then push in a separate call with git push origin HEAD:lane/banchi-scripts-scored.
Push to: lane/banchi-scripts-scored
Return the pushed head and a report under 25 lines.`, { label: 'build:banchi-scripts-scored', phase: 'Build', agentType: 'builder', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!b) return { stopped: 'build', t, b }
const b2 = await agent(`Task: write acts 2 and 3 of the plan for the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/banchi-scripts-scored.md. Read common.md in the same folder first, then the whole brief.${PLANNED}
Prior work: lane/banchi-scripts-scored, all its commits, keep them (the red cases, the action and the records) | lane/banchi-mutation-runner, pull request 5932 on main (keep it) | mail 434a64bf4e92 | pull requests: unknown to the search
These two files, hooks/mutate_shared.py and hooks/mutate_guard.py, are mutation tests, which only a test-author may change. So this part is yours, though it is the code that the red cases test. The contract is in the red-case report: ${t.report}
The branch stands at ${b.head}. Its builder left a patch file in the scratchpad (acts-2-3-proposal.patch) that came from an edit it was not allowed to make. Do not read or use it: write the change yourself from the plan, the contract and the code.
Then add the planted faults that the plan names (the named-empty test, the pick_only test, the not_run count), each killed. Then the plan's done-check on the real case: --changed with profile banchi on banchi's change 1392, from the read-only clone if it holds that commit; else say unknown.
In your own worktree: git fetch origin lane/banchi-scripts-scored, then git switch --detach FETCH_HEAD.
Done-check: PickOnlyPartTests, ReportSummaryTests, hooks/test_mutate_shared.py, the picker suite of skill ci-hygiene and the suite of actions/touched-tests pass, by class where a file is heavy, in the background through ~/.claude/bin/verdict; ~/.claude/bin/cheap-lints --diff origin/main shows no fail. Commit, then push in a separate call with git push origin HEAD:lane/banchi-scripts-scored.
Push to: lane/banchi-scripts-scored
Return the pushed head and a report under 25 lines.`, { label: 'core:banchi-scripts-scored', phase: 'Build', agentType: 'test-author', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!b2 || b2.blocked) return { stopped: 'core', t, b, b2 }
phase('Review')
const r = await agent(`Task: round 1 review of branch lane/banchi-scripts-scored at head ${b2.head} against the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/banchi-scripts-scored.md. Read common.md in the same folder first, and the decision records the brief names.${PLANNED}
Prior work: lane/banchi-scripts-scored, the branch under review | the builder's report: ${b.report} | the test-author's report on acts 2 and 3: ${b2.report}
Read only: git fetch origin lane/banchi-scripts-scored, then read git diff origin/main...${b2.head}. Do not switch a branch. Never replay a passing run. Hunt first for a mutant that did not run and reads as caught, for a line with no suite that is no longer listed as untested, and for a change in what pick_check.py or actions/touched-tests says about a child repo.
Done-check: a verdict on this exact head. FAIL only for a defect that blocks; list smaller ones with blocks false.`, { label: 'review:banchi-scripts-scored', phase: 'Review', agentType: 'reviewer', model: 'sonnet', schema: VERDICT })
if (!r || !r.findings.length) return { p, q, t, b, b2, r }
phase('Fix')
const ft = { head: '6fab87cca054eab7ec3a64e3e976d5386faffcca', report: 'F2 and F3 done by a test-author, pushed: a name under another part\'s suite_filter counts only when the filter keeps it (hooks/mutate_shared.py), and a file with both a pick_only suite and another scored part\'s suite is pinned (PickOnlyPartTests, red first on 16ae504c80). Open for you: F1, merge origin/main into the branch and keep both sentences of the log paragraph (a merge commit needs the line Red-run: none: <reason>); F4, name the gap about banchi scripts/docs_audit/selftest_*.py in your report.' }
if (!ft || ft.blocked) return { stopped: 'fix-tests', t, b, b2, r, ft }
const f = await agent(`Task: fix the round 1 findings on branch lane/banchi-scripts-scored, by the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/banchi-scripts-scored.md (common.md in the same folder first). Findings: ${JSON.stringify(r.findings)}
Prior work: lane/banchi-scripts-scored, all its commits, keep them | the red cases at ${ft.head}: ${ft.report} | pull requests: unknown to the search
In your own worktree: git fetch origin lane/banchi-scripts-scored, then git switch --detach FETCH_HEAD. Edit no test or mutant file, and neither hooks/mutate_shared.py nor hooks/mutate_guard.py: the test-author has fixed the findings about them. When a finding is wrong, say why, with the line that shows it.
Done-check: each finding is fixed or answered; the families and classes that cover the changed lines pass, in the background through ~/.claude/bin/verdict; ~/.claude/bin/cheap-lints --diff origin/main shows no fail. Commit, then push in a separate call with git push origin HEAD:lane/banchi-scripts-scored.
Push to: lane/banchi-scripts-scored
Return the pushed head and a report under 15 lines.`, { label: 'fix:banchi-scripts-scored', phase: 'Fix', agentType: 'builder', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!f || f.blocked) return { stopped: 'fix', t, b, b2, r, ft, f }
const v = await agent(`Task: fix check of branch lane/banchi-scripts-scored at head ${f.head}. Round 1 read ${b2.head} and gave these findings: ${JSON.stringify(r.findings)}
Prior work: lane/banchi-scripts-scored, the branch under check | the fixer's report: ${f.report}
Read only: git fetch origin lane/banchi-scripts-scored, then read git diff ${b2.head}..${f.head}. Do not switch a branch. Judge two things only: each finding is fixed, or answered with proof; and the fix brings no new defect.
Done-check: a verdict on this exact head. FAIL only for a defect that blocks.`, { label: 'fix-check:banchi-scripts-scored', phase: 'Fix', agentType: 'reviewer', model: 'sonnet', schema: VERDICT })
return { p, q, t, b, b2, r, ft, f, v }
