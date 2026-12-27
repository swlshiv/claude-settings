export const meta = {
  name: 'lane-small-fix',
  description: 'One small fix on a reviewed lane: red case, fix, fix check',
  phases: [{ title: 'Tests' }, { title: 'Build' }, { title: 'Check' }],
}
// args: { slug, head, prior, finding, testExtra, buildExtra, hunt }
const A = args
const OUT = { type: 'object', properties: { head: { type: 'string', description: 'full SHA pushed to the lane branch' }, report: { type: 'string' }, unknown: { type: 'array', items: { type: 'string' } }, blocked: { type: 'string', description: 'set only when the stage could not do its task at all' } }, required: ['head', 'report', 'unknown'] }
const VERDICT = { type: 'object', properties: { head: { type: 'string' }, verdict: { type: 'string', enum: ['PASS', 'FAIL'] }, findings: { type: 'array', items: { type: 'object', properties: { gap: { type: 'string' }, file: { type: 'string' }, problem: { type: 'string' }, fix: { type: 'string' }, blocks: { type: 'boolean' } }, required: ['gap', 'file', 'problem', 'fix', 'blocks'] } }, unknown: { type: 'array', items: { type: 'string' } } }, required: ['head', 'verdict', 'findings', 'unknown'] }
const BRIEF = `/tmp/claude-0/s/536499221305/scratchpad/briefs/${A.slug}.md`
const BR = `lane/${A.slug}`
phase('Tests')
const t = await agent(`Task: write the red case for one finding on branch ${BR}, head ${A.head}, by the brief ${BRIEF} (common.md in the same folder first). Finding: ${A.finding}
${A.testExtra}
Prior work: ${BR}, all its commits, keep them | ${A.prior} | pull requests: unknown to the search
In your own worktree: git fetch origin ${BR}, then git switch --detach FETCH_HEAD. Edit tests and mutants only.
Done-check: each new case is red by name for its own reason, by class or family in the background through ~/.claude/bin/verdict; the commit carries Red-run and Case lines; python3 lint/check_red_run.py --base "$(git merge-base origin/main HEAD)" passes. Commit, then push in a separate call with git push origin HEAD:${BR}.
Push to: ${BR}
Return the head and a report under 10 lines.`, { label: `tests:${A.slug}`, phase: 'Tests', agentType: 'test-author', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!t || t.blocked) return { stopped: 'tests', t }
phase('Build')
const b = await agent(`Task: fix one finding on branch ${BR}, by the brief ${BRIEF} (common.md in the same folder first). Finding: ${A.finding}
${A.buildExtra}
Prior work: ${BR}, all its commits, keep them | the red cases at ${t.head}: ${t.report} | ${A.prior} | pull requests: unknown to the search
In your own worktree: git fetch origin ${BR}, then git switch --detach FETCH_HEAD. Edit no test or mutant file. When the finding is wrong, say why, with the line that shows it.
Done-check: the finding is fixed or answered; the classes and families that cover the changed lines pass, in the background through ~/.claude/bin/verdict; ~/.claude/bin/cheap-lints --diff origin/main shows no fail. Commit, then push in a separate call with git push origin HEAD:${BR}.
Push to: ${BR}
Return the pushed head and a report under 10 lines.`, { label: `build:${A.slug}`, phase: 'Build', agentType: 'builder', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!b || b.blocked) return { stopped: 'build', t, b }
phase('Check')
const v = await agent(`Fix check
Task: fix check of branch ${BR} at head ${b.head}. The last checked head is ${A.head}. The finding since: ${A.finding}
Prior work: ${BR}, the branch under check | the fixer's report: ${b.report}
Read only: git fetch origin ${BR}, then read git diff ${A.head}..${b.head}. Do not switch a branch. Judge two things only: the finding is fixed, or answered with proof; and the fix brings no new defect. ${A.hunt}
Done-check: a verdict on this exact head. FAIL only for a defect that blocks.`, { label: `fix-check:${A.slug}`, phase: 'Check', agentType: 'reviewer', model: 'sonnet', schema: VERDICT })
return { t, b, v }
