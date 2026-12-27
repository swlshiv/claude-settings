import re
B='/tmp/claude-0/s/536499221305/scratchpad/qs/'
s=open(B+'lane-builder-js-merge.js').read()
s=s.replace('builder-js-merge','wake-names-head')
s=s.replace('then the whole brief and the plan files it names','then the whole brief')
s=s.replace('Prior work: none found for keep both added blocks in typescript test conflict','Prior work: none found for swept worktree missing folder')
s=s.replace('Files: tests/guard/s23300-builder-test-merge.py, the mutant files under hooks/mutants/, and GUARD_MODULE_FAMILIES in hooks/mutate_guard.py if a new module is needed','Files: hooks/test_ci_wake.py, hooks/test_stall_watch_stop.py or the suite that reads the green line, the guard cases of rule merge-confirm-repo under tests/guard/, and the mutant files under hooks/mutants/')
s=s.replace('decision builders-cannot-edit-tests | decision mutants-one-file-per-rule | debt builder-diff-auto-merge-reflog','decision ci-wait-reads-run-status | decision merge-confirm-repo | docs/notes/wake-confirm-needs-head.md')
s=re.sub(r' Main moved a day since:.*?then build on that\.  ',' ',s)
s=re.sub(r'A container restart stopped an earlier agent.*?nothing it ran is proven\.\n','',s,flags=re.S)
s=re.sub(r'Hunt first for a lost or changed test that passes:.*?ignores the diff3 setting\. Then hunt for false alarms that stay, for a printed remedy that the guard itself refuses, and for a record that says more than the code does\.',
 'Hunt first for a verdict that changed: a call that merge-confirm-repo refused before and lets through now, or the other way. Then for a wake that names a wrong head (the merge commit, another pull request, a head that moved while the watch waited), a gh call that answers for another repo after the folder is gone, an old green line that stall_watch no longer reads, a printed remedy that another rule refuses, and a record that says more than the code does.',s,flags=re.S)
open(B+'lane-wake-names-head.js','w').write(s)
