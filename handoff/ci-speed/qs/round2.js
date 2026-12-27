export const meta = {
  name: 'lane-round-2',
  description: 'After a failed fix check: red cases, fix, then review round 2 of the whole lane',
  phases: [{ title: 'Tests' }, { title: 'Build' }, { title: 'Review' }, { title: 'Fix' }],
}
// args: { slug, head, prior, findings, extra, hunt }
const A = args
const OUT = { type: 'object', properties: { head: { type: 'string', description: 'full SHA pushed to the lane branch' }, report: { type: 'string' }, unknown: { type: 'array', items: { type: 'string' } }, blocked: { type: 'string', description: 'set only when the stage could not do its task at all' } }, required: ['head', 'report', 'unknown'] }
const VERDICT = { type: 'object', properties: { head: { type: 'string' }, verdict: { type: 'string', enum: ['PASS', 'FAIL'] }, findings: { type: 'array', items: { type: 'object', properties: { gap: { type: 'string' }, file: { type: 'string' }, problem: { type: 'string' }, fix: { type: 'string' }, blocks: { type: 'boolean' } }, required: ['gap', 'file', 'problem', 'fix', 'blocks'] } }, unknown: { type: 'array', items: { type: 'string' } } }, required: ['head', 'verdict', 'findings', 'unknown'] }
const BRIEF = `/tmp/claude-0/s/536499221305/scratchpad/briefs/${A.slug}.md`
const BR = `lane/${A.slug}`
phase('Tests')
const t = await agent(`Round 2 of 3
Task: for the findings below on branch ${BR}, head ${A.head}, write the red case of each that can have one, by the brief ${BRIEF} (common.md in the same folder first). Findings: ${A.findings}
Prior work: ${BR}, all its commits, keep them | ${A.prior} | pull requests: unknown to the search
In your own worktree: git fetch origin ${BR}, then git switch --detach FETCH_HEAD. Edit tests and mutants only. A finding about words alone needs no case: name it in "unknown".
Done-check: each new or changed case is red by name for its own reason, by class or family in the background through ~/.claude/bin/verdict; the commit carries Red-run and Case lines; python3 lint/check_red_run.py --base "$(git merge-base origin/main HEAD)" passes. Commit, then push in a separate call with git push origin HEAD:${BR}.
Push to: ${BR}
Return the head and a report under 12 lines.`, { label: `tests-r2:${A.slug}`, phase: 'Tests', agentType: 'test-author', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!t || t.blocked) return { stopped: 'tests', t }
phase('Build')
const b = await agent(`Round 2 of 3
Task: fix the findings below on branch ${BR}, by the brief ${BRIEF} (common.md in the same folder first). Findings: ${A.findings}
${A.extra}
Prior work: ${BR}, all its commits, keep them | the red cases at ${t.head}: ${t.report} | ${A.prior} | pull requests: unknown to the search
In your own worktree: git fetch origin ${BR}, then git switch --detach FETCH_HEAD. Edit no test or mutant file. When a finding is wrong, say why, with the line that shows it.
Done-check: each finding is fixed or answered; the classes and families that cover the changed lines pass, in the background through ~/.claude/bin/verdict; ~/.claude/bin/cheap-lints --diff origin/main shows no fail. Commit, then push in a separate call with git push origin HEAD:${BR}.
Push to: ${BR}
Return the pushed head and a report under 15 lines.`, { label: `build-r2:${A.slug}`, phase: 'Build', agentType: 'builder', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!b || b.blocked) return { stopped: 'build', t, b }
phase('Review')
const r = await agent(`Round 2 of 3
Task: round 2 review of branch ${BR} at head ${b.head} against the brief ${BRIEF}. Read common.md in the same folder first, and the decision records the brief names. Round 1 failed, and its fix check failed on: ${A.findings}
Prior work: ${BR}, the branch under review | the fixer's report: ${b.report}
Read only: git fetch origin ${BR}, then read git diff origin/main...${b.head}. Do not switch a branch. Never replay a passing run. Judge the whole lane, with fresh eyes. ${A.hunt}
Done-check: a verdict on this exact head. FAIL only for a defect that blocks; list smaller ones with blocks false.`, { label: `review-r2:${A.slug}`, phase: 'Review', agentType: 'reviewer', model: 'sonnet', schema: VERDICT })
if (!r || !r.findings.length) return { t, b, r }
phase('Fix')
const ft = await agent(`Round 2 of 3
Task: for the round 2 findings on branch ${BR}, head ${b.head}, write the red case of each finding that can have one, by the brief ${BRIEF} (common.md in the same folder first). Findings: ${JSON.stringify(r.findings)}
Prior work: ${BR}, all its commits, keep them | ${A.prior} | pull requests: unknown to the search
In your own worktree: git fetch origin ${BR}, then git switch --detach FETCH_HEAD. Edit tests and mutants only. A finding about words alone needs no case: name it in "unknown".
Done-check: each new or changed case is red by name for its own reason, in the background through ~/.claude/bin/verdict; the commit carries Red-run and Case lines. Commit, then push in a separate call with git push origin HEAD:${BR}.
Push to: ${BR}
Return the head and a report under 12 lines.`, { label: `fix-tests-r2:${A.slug}`, phase: 'Fix', agentType: 'test-author', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!ft || ft.blocked) return { stopped: 'fix-tests', t, b, r, ft }
const f = await agent(`Round 2 of 3
Task: fix the round 2 findings on branch ${BR}, by the brief ${BRIEF} (common.md in the same folder first). Findings: ${JSON.stringify(r.findings)}
Prior work: ${BR}, all its commits, keep them | the red cases at ${ft.head}: ${ft.report} | pull requests: unknown to the search
In your own worktree: git fetch origin ${BR}, then git switch --detach FETCH_HEAD. Edit no test or mutant file. When a finding is wrong, say why, with the line that shows it.
Done-check: each finding is fixed or answered; the classes and families that cover the changed lines pass, in the background through ~/.claude/bin/verdict; ~/.claude/bin/cheap-lints --diff origin/main shows no fail. Commit, then push in a separate call with git push origin HEAD:${BR}.
Push to: ${BR}
Return the pushed head and a report under 12 lines.`, { label: `fix-r2:${A.slug}`, phase: 'Fix', agentType: 'builder', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!f || f.blocked) return { stopped: 'fix', t, b, r, ft, f }
const v = await agent(`Fix check
Task: fix check of branch ${BR} at head ${f.head}. Round 2 read ${b.head} and gave these findings: ${JSON.stringify(r.findings)}
Prior work: ${BR}, the branch under check | the fixer's report: ${f.report}
Read only: git fetch origin ${BR}, then read git diff ${b.head}..${f.head}. Do not switch a branch. Judge two things only: each finding is fixed, or answered with proof; and the fix brings no new defect.
Done-check: a verdict on this exact head. FAIL only for a defect that blocks.`, { label: `fix-check-r2:${A.slug}`, phase: 'Fix', agentType: 'reviewer', model: 'sonnet', schema: VERDICT })
return { t, b, r, ft, f, v }
