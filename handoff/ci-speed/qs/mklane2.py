import re
B='/tmp/claude-0/s/536499221305/scratchpad/qs/'
s=open(B+'lane-wake-names-head.js').read()
s=s.replace('wake-names-head','ready-rows-once')
s=s.replace("Prior work: none found for swept worktree missing folder","Prior work: lane/ready-checks-at-merge, the branch this lane stands on, all its commits, keep them | decision lanes-run-no-full-ci-job | decision private-repos-no-ci | pull requests: unknown to the search")
s=re.sub(r'Files: hooks/test_ci_wake\.py.*?hooks/mutants/','Files: the merge/test_merge*.py suites that cover the lane lint, the ready step, the review read, the ledger and the audit, and the mutant files under hooks/mutants/ if a guard row is touched',s)
s=s.replace('git fetch origin main, then git switch -c lane/ready-rows-once origin/main.','git fetch origin main lane/ready-checks-at-merge, then git switch -c lane/ready-rows-once origin/lane/ready-checks-at-merge.')
s=s.replace('decision ci-wait-reads-run-status | decision merge-confirm-repo | docs/notes/wake-confirm-needs-head.md','lane/ready-checks-at-merge under it | decision private-repos-no-ci | decision lanes-run-no-full-ci-job')
s=re.sub(r'Hunt first for a verdict that changed:.*?a record that says more than the code does\.',
 'The diff holds two layers: lane/ready-checks-at-merge, reviewed before, and this lane on top. Judge the whole. Hunt first for a merge that holds rows that never ran on its head, or a head that lint never read: a ready mark by hand, the claim stop, a failed post, a clean merge of main between lint and ready, a replaced source, a comment written by an older tool, a draft returned to draft. Then for a second lint that nobody needs, a text that says a row ran when it did not, a changed byte in the text of a repo with CI on, and a record that says more than the code does.',s,flags=re.S)
s=s.replace("Task: round 1 review of branch","Task: round 1 review of branch")
open(B+'lane-ready-rows-once.js','w').write(s)
