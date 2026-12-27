import re
B = '/tmp/claude-0/s/536499221305/scratchpad/qs/'
s = open(B + 'lane-ready-rows-once.js').read()
s = s.replace('ready-rows-once', 'early-red-all')


def sub(old, new):
    global s
    assert old in s, old
    s = s.replace(old, new)


sub('lane/ready-checks-at-merge, the branch this lane stands on, all its commits, keep them | decision lanes-run-no-full-ci-job | decision private-repos-no-ci',
    'archive/lane/early-red-proof (the proof, never merged) | decision run-cancel | decision ci-wait-reads-run-status | briefs/early-exit-plan.md, a refuted and changed plan')
sub('Files: the merge/test_merge*.py suites that cover the lane lint, the ready step, the review read, the ledger and the audit, and the mutant files under hooks/mutants/ if a guard row is touched',
    'Files: actions/ci-done-comment/test_comment.py, and any other suite that pins the wake step, its if: line or the permissions of a job in checks.yml (search for them first)')
sub('git fetch origin main lane/ready-checks-at-merge, then git switch -c lane/early-red-all origin/lane/ready-checks-at-merge.',
    'git fetch origin main, then git switch -c lane/early-red-all origin/main.')
sub('lane/early-red-all (the red cases, keep its commits) | lane/ready-checks-at-merge under it | decision private-repos-no-ci | decision lanes-run-no-full-ci-job',
    'lane/early-red-all (the red cases, keep its commits) | decision run-cancel | decision ci-wait-reads-run-status | briefs/early-exit-plan.md')
s, n = re.subn(r'The diff holds two layers: .*?Judge the whole\. Hunt[^\n]*',
    'Hunt first for a way that a green or innocent pull request leaves the queue: a post from a cancelled or skipped job, from an entry behind others, from a non-queue run, from a job the rollup does not need, on a failed read, or twice after a rerun. Then for a permission wider than checks: write on those jobs, a job that opts in and does not end with the wake step, a Windows job where the poster cannot run, a change that reaches another repo with the input off, and a record that says more than the code does.', s, flags=re.S)
assert n == 1, n
s = s.replace('Read common.md in the same folder first, then the whole brief.',
              'Read common.md in the same folder first, then the whole brief and the plan it names (acts 2, 3, 4 and 6; act 5 is not in this lane).')
assert 'ready-checks-at-merge' not in s
open(B + 'lane-early-red-all.js', 'w').write(s)
