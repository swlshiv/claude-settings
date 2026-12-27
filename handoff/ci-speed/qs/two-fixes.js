export const meta = {
  name: 'two-round-one-fixes',
  description: 'Build the app rows fixes, and fix the push guard lane: tests, build, fix check',
  phases: [{ title: 'Tests' }, { title: 'Build' }, { title: 'Review' }],
}
const OUT = { type: 'object', properties: { head: { type: 'string', description: 'full SHA pushed to the lane branch' }, report: { type: 'string' }, unknown: { type: 'array', items: { type: 'string' } }, blocked: { type: 'string' } }, required: ['head', 'report', 'unknown'] }
const VERDICT = { type: 'object', properties: { head: { type: 'string' }, verdict: { type: 'string', enum: ['PASS', 'FAIL'] }, findings: { type: 'array', items: { type: 'object', properties: { gap: { type: 'string' }, file: { type: 'string' }, problem: { type: 'string' }, fix: { type: 'string' }, blocks: { type: 'boolean' } }, required: ['gap', 'file', 'problem', 'fix', 'blocks'] } }, unknown: { type: 'array', items: { type: 'string' } } }, required: ['head', 'verdict', 'findings', 'unknown'] }

const app = async () => {
  const b = await agent(`Task: build F1, F2, F3 and F5 of the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/fix-app.md: the ci checks row, a condition that was not read on a ready pull request, and its small findings. Read common.md and Part A of fair-rest.md in that folder first. F4 is done: head 07aeadb5a392545a438040d31fde3ad6ce1c9330 holds origin/main, merged by hand (the ci runner item joins main's stated SDK with this lane's unread-file handling; check that sdk_statement treats a file it cannot read as this lane does).
Prior work: lane/fair-app-rows (its earlier commits and red tests, all to keep) | pull requests: unknown to the search
The red tests came in a87a4b42691d5827a0f97ebb4804a940ae7734a9: Ios.test_a_compile_that_no_unlabeled_ready_pull_request_starts_is_no_ci_check (7 red), Ios.test_ci_without_package_tests_or_app_compile_is_red (2 red), Ios.test_ship_wrapper_is_red (2 red), Playwright.test_an_install_file_that_cannot_be_read_is_unknown_and_named (1 red).
In your own worktree: git fetch origin lane/fair-app-rows, then check out FETCH_HEAD detached. Never edit a test file. When a test is wrong, report it, do not edit it.
Done-check: classes Ios, Playwright, LaneCap, Excel and Design pass; the proof section of the brief on the six clones. Run each through ~/.claude/bin/verdict. The machine is busy: leave the full cheap-lints to CI, and run only the lints that read a file you changed. Commit, then in a later call push with git push origin HEAD:lane/fair-app-rows.
Push to: lane/fair-app-rows
Return the pushed head and a report under 25 lines.`, { label: 'build:fix-app', phase: 'Build', agentType: 'builder', model: 'sonnet', isolation: 'worktree', schema: OUT })
  if (!b || b.blocked) return { stopped: 'build', b }
  const r = await agent(`Task: fix check of branch lane/fair-app-rows at head ${b.head}: is each finding of /tmp/claude-0/s/536499221305/scratchpad/briefs/fix-app.md fixed, and does the fix break nothing new? Read common.md and Part A of fair-rest.md in that folder first.
Prior work: the branch under review, round 1 FAIL at 40a2e18807b6c2bf54b0bdd9c7b88da97fcf4732 | pull requests: unknown to the search
The builder's report: ${b.report}
Push to: none
Read only: git fetch origin lane/fair-app-rows main, then git show --remerge-diff 07aeadb5a392545a438040d31fde3ad6ce1c9330 (the merge of main, resolved by hand) and git diff origin/main...${b.head}. Do not switch a branch. Never replay a passing run. Hunt for another condition form that still counts as running, a good repo that now fails or reads unknown (try the real clones), a row lost in the merge, a stale sentence.
Done-check: a verdict on this exact head. FAIL only for a defect that blocks; list smaller ones with blocks false.`, { label: 'review:fix-app', phase: 'Review', agentType: 'reviewer', model: 'sonnet', schema: VERDICT })
  return { b, r }
}

const push = async () => {
  const t = await agent(`Task: do the test-author's part of the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/fix-push.md: the red-run push guard reads the commit message file. Read common.md in that folder first.
Prior work: lane/push-guard-reads-file (its cases in tests/guard/s43400-red-run-push.py and tests/guard/s43410-red-run-commit.py: extend and re-point them) | debts push-chain-misses-file-message and red-run-trailer-flag-skipped | pull requests: unknown to the search
In your own worktree: git fetch origin main lane/push-guard-reads-file, then check out origin/lane/push-guard-reads-file detached, then git merge --no-edit origin/main (a clash in a product file: stop and report it). The re-pointed case passes on this head. Show each new case red for the right reason where the head lacks the behaviour, or show it red under a mutant where the head already has it, and name that run in the commit. Never leave a red run to CI.
Done-check: only the cases that wait for the builder are red in GUARD_FAMILY=red-run. Commit, then in a later call push with git push origin HEAD:lane/push-guard-reads-file.
Push to: lane/push-guard-reads-file
Return the pushed head and a report under 20 lines.`, { label: 'tests:fix-push', phase: 'Tests', agentType: 'test-author', model: 'sonnet', isolation: 'worktree', schema: OUT })
  if (!t || t.blocked) return { stopped: 'tests', t }
  const b = await agent(`Task: do the builder's part of the brief /tmp/claude-0/s/536499221305/scratchpad/briefs/fix-push.md: the red-run push guard reads the commit message file. Read common.md in that folder first.
Prior work: lane/push-guard-reads-file (its earlier commits and cases, all to keep) | debts push-chain-misses-file-message and red-run-trailer-flag-skipped | pull requests: unknown to the search
The cases are at ${t.head}. The test-author's report: ${t.report}
In your own worktree: git fetch origin lane/push-guard-reads-file, then check out FETCH_HEAD detached. Never edit a test file. When a test is wrong, report it, do not edit it.
Done-check: the proof line of the brief, each run through ~/.claude/bin/verdict. The machine is busy: leave the full cheap-lints to CI, and run only the lints that read a file you changed. Commit, then in a later call push with git push origin HEAD:lane/push-guard-reads-file.
Push to: lane/push-guard-reads-file
Return the pushed head and a report under 20 lines.`, { label: 'build:fix-push', phase: 'Build', agentType: 'builder', model: 'sonnet', isolation: 'worktree', schema: OUT })
  if (!b || b.blocked) return { stopped: 'build', t, b }
  const r = await agent(`Task: fix check of branch lane/push-guard-reads-file at head ${b.head}: is each finding of /tmp/claude-0/s/536499221305/scratchpad/briefs/fix-push.md fixed, and does the fix break nothing new? Read common.md in that folder first.
Prior work: the branch under review, round 1 FAIL at e39cfc80acc7c7ba1c2c2679b033994e70f95db2 | pull requests: unknown to the search
The builder's report: ${b.report}
Push to: none
Read only: git fetch origin lane/push-guard-reads-file main, then git diff e39cfc80acc7c7ba1c2c2679b033994e70f95db2 ${b.head} for the lane's files, and git diff origin/main...${b.head}. Do not switch a branch. Never replay a passing run. Hunt for a good commit that is now refused, a bypass that should be closed, a crash on an odd file, a reader that guard_cite needed and lost, a stale sentence.
Done-check: a verdict on this exact head. FAIL only for a defect that blocks; list smaller ones with blocks false.`, { label: 'review:fix-push', phase: 'Review', agentType: 'reviewer', model: 'sonnet', schema: VERDICT })
  return { t, b, r }
}

const [a, p] = await parallel([app, push])
return { app: a, push: p }
