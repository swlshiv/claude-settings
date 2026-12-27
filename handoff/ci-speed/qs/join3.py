import re

P = '/home/user/claude-settings/.claude/worktrees/compliance-rows-rest/lint/compliance_probes.py'
s = open(P).read()
pat = re.compile(r'<<<<<<< [^\n]*\n(.*?)=======\n(.*?)>>>>>>> [^\n]*\n', re.S)
parts = pat.findall(s)
assert len(parts) == 3, len(parts)

# 1: probe_ios. ios_sources stays the one reader, and also gives the specs it could not read.
one = '    pbx, specs, lost_specs = ios_sources(root, files)\n'
# 2: the moved helpers live in lint/workflow_steps.py; the three new functions stay here.
assert parts[1][0] == ''
two = parts[1][1][parts[1][1].index('def ci_facts('):]
assert two.count('\ndef ') == 2 and 'def ci_literals(' in two and 'def ci_unread(' in two
# 3: the branch-name tests, then the literals through their one reader.
lines = parts[2][0].split('\n')
assert lines[-2].startswith('    inner = re.sub(r"\'[^\']*\'|')
three = '\n'.join(lines[:-2]) + '\n' + parts[2][1]
new = iter([one, two, three])
s = pat.sub(lambda m: next(new), s)


def swap(old, put):
    global s
    assert s.count(old) == 1, (s.count(old), old[:70])
    s = s.replace(old, put)


swap('''    """(the tracked Xcode projects, the XcodeGen specs for iOS): a repo with either has an iOS app."""
    return ([f for f in files if PBXPROJ.search(f)],
            [f for f in files if XCODEGEN.search(f) and re.search(r"\\biOS\\b", read(root, f) or "")])
''', '''    """(the tracked Xcode projects, the XcodeGen specs for iOS, the specs that cannot be read): a repo with one of the
    first two has an iOS app."""
    specs = {f: read(root, f) for f in files if XCODEGEN.search(f)}
    return ([f for f in files if PBXPROJ.search(f)],
            [f for f, text in specs.items() if text is not None and re.search(r"\\biOS\\b", text)],
            [f for f, text in specs.items() if text is None])
''')
swap('''        pbx, specs = ios_sources(root, files)
''', '''        pbx, specs, lost_specs = ios_sources(root, files)
        if lost_specs and not (pbx or specs):
            unread = "%s cannot be read, so it is not known whether this is an iOS app" % lost_specs[0]
''')
swap('''    inner = ci_facts(unwrap(expr) or "", event, actions, unlabeled)
    return not inner or not CI_IF_FORM''', '''    inner = CI_HEAD_REF_TEST.sub("True", ci_facts(unwrap(expr) or "", event, actions, unlabeled))
    return not inner or not CI_IF_FORM''')
open(P, 'w').write(s)
s = open(P).read()
swap('''(projects_yml.get(f) if f in specs else raw.get(f))''', '''(read(root, f) if f in specs else raw.get(f))''')
open(P, 'w').write(s)
assert 'projects_yml' not in s
