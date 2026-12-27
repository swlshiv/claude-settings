P='/tmp/claude-0/s/536499221305/scratchpad/qs/lane-banchi-scripts-scored.js'
s=open(P).read()
a="if (!b || b.blocked) return { stopped: 'build', t, b }\nphase('Review')\n"
assert s.count(a)==1
head,tail=s.split(a)
new='''if (!b) return { stopped: 'build', t, b }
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
'''
tail=tail.replace('${b.head}','${b2.head}').replace("the builder's report: ${b.report}","the builder's report: ${b.report} | the test-author's report on acts 2 and 3: ${b2.report}")
tail=tail.replace('Edit tests and mutants only.','Edit tests and mutants, and hooks/mutate_shared.py and hooks/mutate_guard.py where a finding is about them (only a test-author may change those two): fix such a finding whole.')
tail=tail.replace('Edit no test or mutant file. When','Edit no test or mutant file, and neither hooks/mutate_shared.py nor hooks/mutate_guard.py: the test-author has fixed the findings about them. When')
tail=tail.replace('t, b, r','t, b, b2, r')
open(P,'w').write(head+new+tail)
print(tail.count('b2.head'))
