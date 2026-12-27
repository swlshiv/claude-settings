p = "hooks/test_ci_wake.py"
s = open(p, encoding="utf-8").read()
old = '''    # {native} is the same folder as the platform writes it, for a case that quotes it, so a backslash stays.
    text = command.replace("{base}", base.replace(os.sep, "/")).replace("{native}", base)
    payload = dict(bash(text), cwd=os.path.join(base, "session"))
'''
new = '''    payload = dict(bash(command.replace("{base}", base.replace(os.sep, "/"))), cwd=os.path.join(base, "session"))
'''
assert s.count(old) == 1
s = s.replace(old, new)
at = s.index("def folder_case(command):")
head = "    base = cd_base()\n"
i = s.index(head, at)
s = (s[:i] + head + "    # {native} is that folder as the platform writes it, for a case that quotes it, so a backslash stays.\n"
     '    command = command.replace("{native}", base)\n' + s[i + len(head):])
open(p, "w", encoding="utf-8").write(s)
