"""Make a lane script with a plan and a refuter in front: mkhole.py <slug>."""
import re
import sys
B = '/tmp/claude-0/s/536499221305/scratchpad/qs/'
CFG = {
    'shared-checks-wired': {
        'files': 'Files: lint/test_compliance_probes.py, in a new test class of its own, and the suite of any other file the plan touches',
        'prior': 'PR 5882 (merged as 92455e226, the ci probe) | decision strict-run | decision private-repos-no-ci | /tmp/claude-0/s/536499221305/scratchpad/qs/unchecked-list.md holes 32 and 33',
    },
    'suites-run-cases': {
        'files': 'Files: the suite of lint/check_suites_have_main.py, and lint/test_compliance_probes.py in a new test class of its own',
        'prior': 'decision zero-cases-fail with lint/check_suites_have_main.py | decision strict-run | /tmp/claude-0/s/536499221305/scratchpad/qs/unchecked-list.md holes 34, 16 and 92',
    },
    'small-merge-faults': {
        'files': 'Files: merge/test_merge.py class Flow, and the suite of .github/scripts/cancel_closed_pr_runs.py (lint/test_cancel_on_close.py)',
        'prior': 'debt confirm-skips-draft-inside | debt close-reopen-leaves-red-check | pull request 5263 (return to draft cancels) | decision run-cancel',
    },
    'verified-needs-run': {
        'files': 'Files: the guard suite (tests/guard/), GUARD_MODULE_FAMILIES in hooks/mutate_guard.py, and a new file under hooks/mutants/ once the code exists',
        'prior': 'debt act-beside-its-refused-check | decision claims-carry-backing | decision mutants-one-file-per-rule',
    },
}
slug = sys.argv[1]
c = CFG[slug]
s = open(B + 'lane-child-reads-2.js').read()
s = s.replace('child-reads-2', slug)
s = re.sub(r'Files: lint/test_compliance_probes\.py \(the draft-skip cases[^\n]*', lambda m: c['files'], s)
s = s.replace('PR 5882 (lane/fair-gates, merged as 92455e226, the reads this extends) | decision strict-run | decision design-agents | docs/notes/ci-push-only-read-gaps.md', c['prior'])
s = s.replace('PR 5882 (merged as 92455e226) | decision strict-run | decision design-agents', c['prior'])
s = s.replace('a heavy step (a test, a build, a macOS job) that now reads light on a draft; a product file below a folder that only looks like a design folder and now needs no test; a hand reading that clears more than the one job it quotes.',
              'a breach of the brief that still reads in shape or unknown with no edit named; a spelling of the same breach that the read misses (an expression, a called workflow, a matrix, another quote style).')
s = s.replace("phases: [{ title: 'Tests' }", "phases: [{ title: 'Plan' }, { title: 'Tests' }")
plan = r'''const PLAN = { type: 'object', properties: { plan: { type: 'string', description: 'acts, files, the exact answer texts, the red cases and controls, the judged hits per child repo, the risks; under 9000 characters' }, stop: { type: 'string', description: 'set only when the row cannot be built without mostly false alarms: why, and what lands instead' } }, required: ['plan'] }
const REFUTE = { type: 'object', properties: { verdict: { type: 'string', enum: ['HOLDS', 'HOLDS WITH CHANGES', 'FAILS'] }, changes: { type: 'string', description: 'each change that binds, one per line' }, why: { type: 'string' } }, required: ['verdict', 'changes', 'why'] }
phase('Plan')
const BRIEF = '/tmp/claude-0/s/536499221305/scratchpad/briefs/@SLUG@.md'
const p = await agent(`Task: plan the brief ${BRIEF}. Read common.md in the same folder first, then the whole brief and the holes it names. Read the code from origin/main (git show origin/main:<path>), and judge every real hit in the six child clones by reading their files.
Prior work: @PRIOR@ | pull requests: unknown to the search
Read only. Done-check: every act names its function and file, every answer text is written out, every hit in a child repo has a judgement with file and line.
Push to: none`, { label: 'plan:@SLUG@', phase: 'Plan', agentType: 'Plan', model: 'opus', schema: PLAN })
if (!p) return { stopped: 'plan' }
const q = await agent(`Task: try to refute this plan against its task brief ${BRIEF} (read it and common.md in the same folder, nothing else but the code the plan cites). Look for a false premise, a breach the plan lets pass, a false alarm it brings to a child repo, and a simpler route.
Prior work: the plan below | pull requests: unknown to the search
Push to: none
The plan, word for word:
${p.plan}${p.stop ? '\nThe planner says to stop: ' + p.stop : ''}`, { label: 'refute:@SLUG@', phase: 'Plan', agentType: 'refuter', model: 'opus', schema: REFUTE })
if (!q || q.verdict === 'FAILS') return { stopped: 'refuted', p, q }
const PLANNED = `\nThe plan (follow it; where the refuter's changes differ from it, the changes win): ${p.plan}\nThe refuter's changes: ${q.changes}`
'''.replace('@SLUG@', slug).replace('@PRIOR@', c['prior'])
assert s.count("phase('Tests')\n") == 1
s = s.replace("phase('Tests')\n", plan + "phase('Tests')\n")
# the test-author, the builder, the reviewer and the two fixers get the plan too
n = s.count('then the whole brief.')
s = s.replace('then the whole brief.', 'then the whole brief.${PLANNED}')
s = s.replace("Read common.md in the same folder first, then the whole brief.${PLANNED} Read the code", 'Read common.md in the same folder first, then the whole brief. Read the code')
s = s.replace('and the decision records the brief names.\n', 'and the decision records the brief names.${PLANNED}\n')
s = s.replace('return { t, b, r, ft, f, v }', 'return { p, q, t, b, r, ft, f, v }').replace('return { t, b, r }', 'return { p, q, t, b, r }')
left = re.findall(r'.{40}(?:draft-skip|design-agents|needs-no-test).{40}', s)
assert not left, left
if slug in ('small-merge-faults', 'verified-needs-run'):
    s = s.replace(' and the holes it names', ' and the records it names').replace(', and judge every real hit in the six child clones by reading their files', '')
    s = s.replace(', every hit in a child repo has a judgement with file and line', '')
    s = re.sub(r' Run the probe on the read-only child clones named in common\.md[^\n]*', '', s)
open(B + 'lane-%s.js' % slug, 'w').write(s)
print(slug, 'plan inserted in', s.count('${PLANNED}'), 'prompts of', n)
