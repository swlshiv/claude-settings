import re
B = '/tmp/claude-0/s/536499221305/scratchpad/qs/'
s = open(B + 'lane-ready-rows-once.js').read()
s = s.replace('ready-rows-once', 'child-reads-2')


def sub(old, new):
    global s
    assert old in s, old
    s = s.replace(old, new)


sub('lane/ready-checks-at-merge, the branch this lane stands on, all its commits, keep them | decision lanes-run-no-full-ci-job | decision private-repos-no-ci',
    'PR 5882 (lane/fair-gates, merged as 92455e226, the reads this extends) | decision strict-run | decision design-agents | docs/notes/ci-push-only-read-gaps.md')
sub('Files: the merge/test_merge*.py suites that cover the lane lint, the ready step, the review read, the ledger and the audit, and the mutant files under hooks/mutants/ if a guard row is touched',
    'Files: lint/test_compliance_probes.py (the draft-skip cases, classes ChildCi and those beside it), skills/ci-hygiene/tests/test_test_pick_check.py (needs-no-test and --also cases)')
sub('git fetch origin main lane/ready-checks-at-merge, then git switch -c lane/child-reads-2 origin/lane/ready-checks-at-merge.',
    'git fetch origin main, then git switch -c lane/child-reads-2 origin/main.')
sub('lane/child-reads-2 (the red cases, keep its commits) | lane/ready-checks-at-merge under it | decision private-repos-no-ci | decision lanes-run-no-full-ci-job',
    'lane/child-reads-2 (the red cases, keep its commits) | PR 5882 (merged as 92455e226) | decision strict-run | decision design-agents')
s, n = re.subn(r'The diff holds two layers: .*?Judge the whole\. Hunt[^\n]*',
    'Hunt first for a wrong pass: a heavy step (a test, a build, a macOS job) that now reads light on a draft; a product file below a folder that only looks like a design folder and now needs no test; a hand reading that clears more than the one job it quotes. Then hunt for false alarms that stay, for an unknown line whose edit does not clear it, and for a record that says more than the code does. Run the probe on the read-only child clones named in common.md, base against head, and report each line that changed.', s, flags=re.S)
assert n == 1, n
assert 'ready-checks-at-merge' not in s, re.findall(r'.{60}ready-checks-at-merge.{40}', s)
open(B + 'lane-child-reads-2.js', 'w').write(s)
