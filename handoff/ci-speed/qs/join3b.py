import sys

W = '/home/user/claude-settings/.claude/worktrees/compliance-rows-rest/'


def swap(rel, old, put):
    s = open(W + rel).read()
    assert s.count(old) == 1, (rel, s.count(old), old[:70])
    open(W + rel, 'w').write(s.replace(old, put))


P = 'lint/compliance_probes.py'
LAG = '''        pbx, specs, lost_specs = ios_sources(root, files)
        if lost_specs and not (pbx or specs):
            unread = "%s cannot be read, so it is not known whether this is an iOS app" % lost_specs[0]
'''
PLAIN = '''        pbx, specs, _ = ios_sources(root, files)
'''
if sys.argv[1] == 'merge':
    swap(P, '    inner = CI_HEAD_REF_TEST.sub("True", ci_facts(unwrap(expr) or "", event, actions, unlabeled))\n',
         '    inner = ci_facts(unwrap(expr) or "", event, actions, unlabeled)\n')
    swap(P, LAG, PLAIN)
elif sys.argv[1] == 'test':
    swap('lint/test_compliance_probes.py',
         '''        for rel in ("tools/get.sh", "Makefile"):
            repo = self.child()
''',
         '''        repo = self.child()
        with open(os.path.join(repo.root, "project.yml"), "wb") as handle:
            handle.write(b"targets:\\n  App:\\n    platform: iOS  # caf\\xe9\\n")
        repo.git("add", "-A")
        code, out = repo.run("lag")
        self.assertEqual((code, out.startswith("lag: unknown")), (2, True), "an unread project.yml is no app: %r" % out)
        self.assertIn("project.yml", out)
        for rel in ("tools/get.sh", "Makefile"):
            repo = self.child()
''')
else:
    swap(P, PLAIN, LAG)
