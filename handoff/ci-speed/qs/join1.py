import re

W = '/home/user/claude-settings/.claude/worktrees/compliance-rows-rest/'


def clash(rel, new):
    s = open(W + rel).read()
    pat = re.compile(r'<<<<<<< [^\n]*\n.*?=======\n.*?>>>>>>> [^\n]*\n', re.S)
    assert len(pat.findall(s)) == 1, rel
    s = pat.sub(lambda m: new, s)
    open(W + rel, 'w').write(s)


def swap(rel, old, new):
    s = open(W + rel).read()
    assert s.count(old) == 1, (rel, s.count(old), old[:60])
    open(W + rel, 'w').write(s.replace(old, new))


clash('lint/compliance_probes.py',
      'strict: every group but scorecard and lag, and lint/find_copies.py, over one child in this process (decision\n'
      '  `strict-run`). It also runs lint/check_agent_models.py on each tracked `.claude/agents/*.md` of the child. strict does\n'
      '  not count the `lag` group yet: read all of its items in the start line or with `lag`.\n')
swap('lint/compliance_probes.py',
     '  `pin` or `at a full commit sha`, in at least four words, is shown as `pinned on purpose` and is not an item. claude-settings and another\n'
     "  owner's repo are n/a.",
     '  `pin` or `at a full commit sha`, and gives a reason (`pinned: <reason>`, or a sentence with so, because, until or\n'
     '  since), in at least four words, is shown as `pinned on purpose` and is not an item. claude-settings and another\n'
     "  owner's repo are n/a.")
clash('skills/compliance-check/SKILL.md',
      '`python3 <parent>/lint/compliance_probes.py strict <child root>` runs every probe but `scorecard` and `lag`, and the copy\n'
      "probe and `check_agent_models.py` on the child's tracked agent files, in one call (decision `strict-run`). It does not\n"
      'count the `lag` group yet: read all of its items in the start line of the child, or with `lag`. It sets the base from\n'
      "the child's `origin/main` and reads `hooks`\n")
