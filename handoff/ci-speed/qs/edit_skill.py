p = 'skills/compliance-check/SKILL.md'
s = open(p).read()


def r(a, b, n=1):
    global s
    assert s.count(a) == n, (s.count(a), a[:90])
    s = s.replace(a, b)


r('''Audit the current repo (the child) against the global rules (the parent). Read and report
only. Never edit, commit, fetch, or run a `--fix` in the child.
''', '''Audit the current repo (the child) against the global rules (the parent). Read and report. The one file you write in the
child is the scorecard of step 4, committed on a branch, never on its `main`. Never fetch or run a `--fix` there, and
edit no other file.

Most of claude-settings reaches a child with no act there. `arrives.md`, beside this file, says what does, and what a
repo must hold for the rest. This check looks for the rest.
''')
r('''- Group: the id prefix. `outcomes`, `roles`, `parallelism`, `shared-trees`, `git`,
  `verification`, `tokens`, `building`, `speak`, `output`, `reports`. These are the 11 bold
  headings of `CLAUDE.md`. The style file adds `style`.
''', '''- Group: the id prefix, such as `outcomes`, `shared-trees` or `git`. `gh-write-cloud` scores under `git`, and
  `questions-go-to-owner` under `output`. The style file adds `style`.
''')
i = s.index('A `guard` or `check` rule has a mechanism in the parent.')
j = s.index('Probe only what lives in the child')
s = s[:i] + '''A mechanism in the parent covers the child only when it acts there. Mark a rule `parent-covered`, and do not probe it,
when both hold:

1. The mechanism reaches the child. It is a guard rule, a hook that `settings.json` runs, or `merge/merge.py`. Or it is
   a check that the child's own CI runs through a shared action: `actions/code-check` holds
   `building-comments-say-why`, and `actions/stamp` holds `git-slug-then-claim-number`. Any other `check` or `ci`
   mechanism reads claude-settings only. Probe the child for that rule, or list it as uncovered.
2. The install on this machine is live. `python3 <parent>/lint/compliance_probes.py hooks <parent>` prints `in shape`;
   it reads `${CLAUDE_CONFIG_DIR:-~/.claude}/settings.json`, the file `install.sh` writes. And
   `python3 ${CLAUDE_CONFIG_DIR:-~/.claude}/hooks/probe.py --command-file <file> --cwd <child>`, with
   the line `git reset --hard origin/main` in that file, answers `deny shared-tree`. It judges the line and never runs it.

If the install is not live, report the rule as a finding in the parent's install. If a read fails, mark the rule
`unknown`. Say in the report that this proves the install of this one machine.

''' + s[j:]
r('- `Words`: each retired word the child uses, read live', "- `Words`: each retired word that the child's change adds, read live")
r('''graded on its pull request run, draft skip and merge
  queue readiness (`probes.md`, CI).
''', '''graded on its pull request run, draft skip, merge
  queue readiness, edited-tests job and hang stops (`probes.md`, CI).
- `Facts`: each `Facts:` line in the child's records, read against GitHub (`probes.md`, Facts).
''')
r('for the owner to prune. It has no grade.', 'for the owner to prune. It has no grade, so it goes in the report and never into `scorecard`.')
r('''### The strict command
''', '''### The strict command

Run it last, after step 4, with the scorecard committed and a clean tree. Its output is the verdict. It is not input for
`scorecard`: pipe each probe's own output there.
''')
r('`strict: fail` exits 1: a gap, `not rolled out`,', '`strict: fail` exits 1: a gap, a `known gap`, `not rolled out`,')
r('''### Hand readings
''', '''A private repo with `requiredChecks` "none" cannot pass as it stands. Make the commit that turns CI on in the local clone,
read the hand rows and run strict on that commit (decision `strict-run`). On a pass, tell the owner, and push it on his
word (decision `private-repos-no-ci`).

### Hand readings
''')
r("`child` is the child's `HEAD` when you read the rows.", "Keep the group line at `in shape`, also when a row is a gap: each row carries its own grade. `child` is the child's\n`HEAD` when you read the rows.")
r('It needs `GITHUB_TOKEN` |', 'It needs `GITHUB_TOKEN` or `GH_TOKEN` |')
r('then Layout, Design, Copies, iOS, Words, Supersede, CI, Test-pick and the Caution listing:', 'then Layout, Design, Copies, iOS, Excel, Words, Supersede, CI, Test-pick and Facts:')
r('Layout, Design, iOS, Words, Supersede, CI and Test-pick list each item under the', 'Layout, Design, iOS, Excel, Words, Supersede, CI, Test-pick and Facts list each item under the')
r('lines into `python3 lint/compliance_probes.py scorecard <child root>`.', 'lines into `python3 <parent>/lint/compliance_probes.py scorecard <child root>`.')
r('Its grade is pass, gap or partial, not a group score.', 'Its grade is the one the probe prints, such as pass, gap, partial, known gap, unknown or n/a, not a group score.')
r('''Give each finding one lane the
orchestrator can brief:''', '''Give each finding one lane that a
coordinator can brief:''')
i = s.index('Keep each lane under 40 lines of change.')
s = s[:i] + '''One lane holds one finding, or the findings that change the same files. A finding that needs an
owner ruling is a question with options and a recommendation, not a lane. No lane turns CI on in a private repo before
the owner is told (decision `private-repos-no-ci`). A finding that several repos share, and that one change in
claude-settings could end for all of them, goes to claude-settings, not to a lane in each repo.
'''
open(p, 'w').write(s)

p = 'skills/compliance-check/copies.md'
s = open(p).read()
r('| Exit | Score for the Building group |', '| Exit | Score for the Copies group |')
open(p, 'w').write(s)
