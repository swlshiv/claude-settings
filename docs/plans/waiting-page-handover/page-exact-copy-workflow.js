export const meta = {
  name: 'page-exact-copy',
  description: 'Build the exact git copy of the waiting page: failing tests, then code, then a round 1 review',
  phases: [{ title: 'Tests' }, { title: 'Build' }, { title: 'Review' }],
}
const NOTES = '/Users/shivinate/Library/Application Support/Claude-Work/side-session-notes/local_072434c6-b316-4775-a642-90bebfd0e80a/page-exact-copy-build-brief.md'
const COMMON = `Task: the waiting page's git copy is exact by machine, repo swlshiv/claude-settings.
Read the whole brief first: "${NOTES}". It holds the design, the cases and what is out of scope.
Prior work: #5611 (open) | claude/switch-stop-proofs. #5613 (open) | claude/page-mail-uncapture. #5583 (merged) | its export change is on main. The branch build/page-exact-copy holds only the ruling's record so far.
Governing ruling: decision page-moves-off-claude-artifacts, as origin/build/page-exact-copy holds it. Owner, 19:11 CST Dec 23, 2026: "that's very wrong it should just be mechanically correct".
Another session owns #5611 and #5613. They edit hooks/feedback_guard.py, lint/_transcript.py and the decision record. Read both diffs with gh pr diff, never edit those branches, keep your edits to those three files small, and do nothing twice that they already do.
Branch: work in your own worktree only. Run git fetch origin, then stand detached on origin/build/page-exact-copy. Push with git push origin HEAD:refs/heads/build/page-exact-copy. Never force. Never touch another worktree. If main is not in the branch yet, merge origin/main once.
The repo is public: no real page text, no account address, no token in a file, a fixture or a message. Never run the export against the live page, and never write to origin/roadmap.
The Mac is busy. Run single test cases only, each through ~/.claude/bin/compile-queue run -- <cmd>, in the background when it may take over 2 minutes. If a run waits in the queue, commit, push and read GitHub's run instead, except for a red run.
Failure classes (rule outcomes-tests-are-statements): a red test is a stale claim to re-point, or a defect to fix.
Never weaken a safety hook. A refusal is information: read its text and follow its remedy.
`
const OUT = {
  type: 'object',
  properties: {
    done: { type: 'boolean' },
    head: { type: 'string', description: '40-hex head pushed to origin/build/page-exact-copy' },
    summary: { type: 'string' },
    open: { type: 'array', items: { type: 'string' }, description: 'what is not done, or doubtful' },
  },
  required: ['done', 'head', 'summary', 'open'],
}
const REVIEW = {
  type: 'object',
  properties: {
    verdict: { type: 'string', enum: ['PASS', 'FAIL'] },
    head: { type: 'string' },
    findings: { type: 'array', items: { type: 'object', properties: {
      level: { type: 'string', enum: ['BLOCKER', 'NIT'] }, where: { type: 'string' }, what: { type: 'string' }, proof: { type: 'string' },
    }, required: ['level', 'where', 'what', 'proof'] } },
  },
  required: ['verdict', 'head', 'findings'],
}
phase('Tests')
const tests = await agent(`${COMMON}
Your part: write the failing tests only, never product code. Cover every case the brief lists under "Cases". Put them where the repo already tests each file (skills/waiting-page/test_export_page.py, and the existing suites for lint/layout.py and the export_check of hooks/feedback_guard.py). Do not weaken an existing case. Fixtures are made-up transcripts of small size, in the real record shape: read that shape from the code that parses it (lint/_transcript.py, hooks/swlshiv_precompaction.py), and from a db_list result's keys only, never its text.
Show each new case red on the old code. The commit message carries Red-run:, Case: and Verified: lines and Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>, in one last paragraph. Push. Report the head, the cases, and the exact interface the tests expect, so the builder can meet it.`,
  { label: 'tests', phase: 'Tests', agentType: 'test-author', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!tests || !tests.done) return { stopped: 'tests', tests }
phase('Build')
const build = await agent(`${COMMON}
Your part: write the code and the text (items 1 to 9 of the brief) that turn the tests green. Never edit a test file; if a test is wrong, say which and why, and stop there for that case.
The test-author's report: ${JSON.stringify(tests)}
State the cost in the record, as the brief says. Fetch first and start from the newest origin/build/page-exact-copy. Run each new case, then the cheap lints: verdict bin/cheap-lints --diff origin/main, in the background. Commit with Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>. Push. Open no pull request.`,
  { label: 'build', phase: 'Build', agentType: 'builder', model: 'sonnet', isolation: 'worktree', schema: OUT })
if (!build || !build.done) return { stopped: 'build', tests, build }
phase('Review')
const review = await agent(`Round 1 of 3. Code review. ${COMMON}
Your part: review only. Edit, commit and push nothing. Judge the diff of origin/main...${build.head} against the brief and the decision.
The builder's report: ${JSON.stringify(build)}
Hunt a way that a copy could still be incomplete, stale, of another page or hand-picked and yet export with no word: a cut cursor chain, a truncated or tooLarge result, a list by a subagent, a repeated or mixed set, text in a document that looks like a tool result, a session with several transcript copies, a transcript cut by a compaction. Hunt also a false refusal of an honest export, a slow read of a 288 MB transcript, a deletion that main would not make, a weakened check, and a sentence in the record or docs that the code makes false. Do not replay a passing run. PASS means no blocker.`,
  { label: 'review', phase: 'Review', agentType: 'reviewer', model: 'sonnet', schema: REVIEW })
return { tests, build, review }
